import asyncio
import ipaddress
import re
import socket
import time
from typing import Any
from collections import defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable
from urllib.parse import quote, quote_plus, unquote_plus, urljoin, urlsplit

from aiohttp import ClientSession, ClientTimeout, DummyCookieJar

from ..entry import APIEntry, APIEntryManager, SiteEntryManager
from ..log import logger
from .request_result import RequestResult
from ..text import normalize_response_text


class RemoteDataService:
    def __init__(
        self,
        api_mgr: APIEntryManager,
        site_mgr: SiteEntryManager,
        *,
        allow_private_media_urls: bool = False,
    ) -> None:
        self.api_mgr = api_mgr
        self.site_mgr = site_mgr
        self.allow_private_media_urls = allow_private_media_urls

        self.session: ClientSession | None = None

        self.default_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "*/*",
        }
        self.default_request_timeout = 60
        self.max_response_bytes = 8 * 1024 * 1024
        # Batch test pacing: sequential per site, parallel across sites.
        self.batch_site_interval_seconds = 0.2

    @staticmethod
    def _is_public_ip(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        return address.is_global and not (
            address.is_private or address.is_loopback or address.is_link_local
            or address.is_reserved or address.is_multicast or address.is_unspecified
        )

    async def _validate_media_url(self, value: str) -> None:
        parsed = urlsplit(value)
        host = parsed.hostname or ''
        normalized = host.strip().rstrip('.').lower()
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        if parsed.scheme not in {'http', 'https'} or not normalized:
            raise ValueError('二次媒体下载仅允许 HTTP 或 HTTPS 地址')
        if parsed.username is not None or parsed.password is not None:
            raise ValueError('二次媒体下载不允许包含身份凭据的地址')
        if self.allow_private_media_urls:
            return
        if normalized == 'localhost' or normalized.endswith(('.local', '.localhost')):
            raise ValueError('二次媒体下载禁止访问非公网地址')
        try:
            address = ipaddress.ip_address(normalized)
        except ValueError:
            try:
                address = ipaddress.ip_address(socket.inet_aton(normalized))
            except OSError:
                address = None
        if address is not None:
            if not self._is_public_ip(address):
                raise ValueError('二次媒体下载禁止访问非公网地址')
            return
        try:
            records = await asyncio.get_running_loop().getaddrinfo(
                normalized, port, type=socket.SOCK_STREAM,
            )
            addresses = [ipaddress.ip_address(record[4][0]) for record in records]
        except (OSError, ValueError):
            raise ValueError('二次媒体下载域名解析失败') from None
        if not addresses or not all(self._is_public_ip(address) for address in addresses):
            raise ValueError('二次媒体下载禁止访问非公网地址')

    def redact(self, value: Any, url: str = '') -> str:
        sensitive = {'key', 'apikey', 'api_key', 'token', 'secret', 'access_token', 'auth', 'cookie', 'password'}
        text = str(value)
        def replace(match):
            replacement = '***' if unquote_plus(match.group(2)).lower() in sensitive else match.group(3)
            return f'{match.group(1)}{match.group(2)}={replacement}'
        text = re.sub(r'([?&])([^=&#]+)=([^&#\s]*)', replace, text)
        sites = [self.site_mgr.match_entry(url, only_enabled=False)] if url else self.site_mgr.entries
        secrets = []
        for site in sites:
            if site:
                for secret in site.keys.values():
                    if secret not in (None, ''):
                        raw = str(secret)
                        secrets.extend((raw, quote(raw, safe=''), quote_plus(raw)))
        for secret in sorted(set(secrets), key=len, reverse=True):
            text = text.replace(secret, '***')
        return text

    async def close(self):
        if self.session is not None and not self.session.closed:
            await self.session.close()
        self.session = None

    async def _ensure_session(self) -> ClientSession:
        if self.session is None or self.session.closed:
            self.session = ClientSession(cookie_jar=DummyCookieJar())
        return self.session

    def _build_request_args(self, entry: APIEntry, runtime_params: dict[str, Any] | None = None):
        site = self.site_mgr.match_entry(entry.url)
        headers = site.get_headers() if site else self.default_headers.copy()
        keys = {key: value for key, value in site.get_keys().items() if value not in (None, '')} if site else None
        params = dict(entry.params or {})
        params.update(dict(entry.updated_params if runtime_params is None else runtime_params))
        timeout = site.timeout if site else self.default_request_timeout

        if keys:
            if site.key_mode in ('both', 'header'):
                headers.update(keys)
            if site.key_mode in ('both', 'query'):
                params.update(keys)

        return headers, params, timeout

    async def _request(
        self,
        url: str,
        *,
        headers: dict[str, Any],
        params: dict[str, Any],
        timeout: int = 60,
        media_source_host: str | None = None,
    ) -> RequestResult:
        result = RequestResult()

        try:
            session = await self._ensure_session()
            current_url = url
            for hop in range(6):
                media_headers = headers
                if media_source_host is not None:
                    await self._validate_media_url(current_url)
                    if urlsplit(current_url).netloc != media_source_host:
                        media_headers = self.default_headers.copy()
                async with session.get(
                    current_url,
                    headers=media_headers,
                    params=params if media_source_host is None else {},
                    timeout=ClientTimeout(timeout),
                    allow_redirects=media_source_host is None,
                ) as resp:
                    if media_source_host is not None and resp.status in {301, 302, 303, 307, 308}:
                        if hop >= 5:
                            raise ValueError('二次媒体下载重定向超过 5 跳')
                        location = resp.headers.get('Location')
                        if not location:
                            raise ValueError('二次媒体下载重定向缺少目标地址')
                        current_url = urljoin(current_url, location)
                        continue
                    resp.raise_for_status()

                    result.status = resp.status
                    result.content_type = resp.headers.get("Content-Type", "").lower()
                    result.final_url = str(resp.url)

                    if resp.content_length and resp.content_length > self.max_response_bytes:
                        raise ValueError("API response exceeds configured size limit")
                    chunks = bytearray()
                    async for chunk in resp.content.iter_chunked(65536):
                        chunks.extend(chunk)
                        if len(chunks) > self.max_response_bytes:
                            raise ValueError("API response exceeds configured size limit")
                    body = bytes(chunks)

                    if "application/json" in result.content_type:
                        result.raw_text = body.decode(resp.charset or "utf-8", errors="replace")
                        return result

                    if "text/" in result.content_type:
                        result.raw_text = body.decode(resp.charset or "utf-8", errors="replace").strip()
                        return result

                    result.raw_content = body
                    return result

        except Exception as e:
            logger.error("Request failed %s: %s", self.redact(url), self.redact(e, url))
            result.error = self.redact(e, url)
            return result

    async def get_data(self, entry: APIEntry, runtime_params: dict[str, Any] | None = None) -> RequestResult:
        headers, params, timeout = self._build_request_args(entry, runtime_params)

        result = await self._request(
            entry.url,
            headers=headers,
            params=params,
            timeout=timeout,
        )

        if not result.ok:
            return result

        # Reject business errors before a parse rule removes the status envelope.
        if not result.is_valid():
            result.error = result.error or "Invalid response"
            return result
        if entry.parse:
            result.parse_nested(entry.parse)

        if entry.data_type.is_binary and result.raw_text:
            source_host = urlsplit(entry.url).netloc
            media_error = None
            for url in result.extract_urls():
                media_headers = headers if urlsplit(url).netloc == source_host else self.default_headers.copy()
                downloaded = await self._request(url, headers=media_headers, params={}, timeout=timeout, media_source_host=source_host)
                if not downloaded.ok:
                    media_error = downloaded.error
                    continue
                expected = {'image': 'image/', 'audio': 'audio/', 'video': 'video/'}[entry.type]
                content_type = downloaded.content_type or ''
                if downloaded.is_binary and (content_type.startswith(expected) or content_type.startswith('application/octet-stream')):
                    return downloaded
            result.error = media_error or 'No matching media found in API response'
            return result

        result.extract_html_text()
        if result.raw_text is not None:
            result.raw_text = normalize_response_text(result.raw_text)
        return result

    def _build_test_reason(self, result: RequestResult, url: str = '') -> str:
        if result.error:
            return self.redact(result.error, url)
        if not result.status:
            return "No HTTP status"
        if result.status < 200 or result.status >= 300:
            return f"HTTP {result.status}"
        if result.is_binary and not result.raw_content:
            return "Empty binary response"
        if result.is_text and not (result.raw_text or "").strip():
            return "Empty text response"
        if not result.is_valid():
            return "Business validation failed"
        return "ok"

    @staticmethod
    def _build_result_preview(result: RequestResult, limit: int = 220) -> str:
        if result.raw_text:
            text = result.raw_text.strip().replace("\r", " ").replace("\n", " ")
            if len(text) > limit:
                return f"{text[:limit]}..."
            return text
        if result.raw_content:
            return f"<binary {len(result.raw_content)} bytes>"
        return ""

    async def stream_test_apis(
        self,
        entries: list[APIEntry] | None = None,
        persist_valid_result: (
            Callable[[APIEntry, RequestResult], Awaitable[None]] | None
        ) = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """
        Batch test APIs and yield progress events one by one.
        """
        entries = entries or self.api_mgr.list_entries()
        total = len(entries)
        if total == 0:
            yield {
                "event": "start",
                "total": 0,
                "completed": 0,
            }
            yield {
                "event": "done",
                "total": 0,
                "completed": 0,
                "valid": [],
                "invalid": [],
            }
            return

        site_to_entries: dict[str, list[APIEntry]] = defaultdict(list)
        for entry in entries:
            site_to_entries[entry.get_base_url()].append(entry)

        succeeded: set[str] = set()
        completed = 0

        yield {
            "event": "start",
            "total": total,
            "completed": completed,
        }

        queue: asyncio.Queue[
            tuple[APIEntry | None, RequestResult | Exception | None]
        ] = asyncio.Queue()

        async def site_worker(site_entries: list[APIEntry]) -> None:
            for index, entry in enumerate(site_entries):
                started = time.perf_counter()
                try:
                    result = await self.get_data(entry)
                    self.api_mgr.db.record_api_health(entry.name, ok=result.is_valid(), latency_ms=round((time.perf_counter() - started) * 1000), error=self._build_test_reason(result, entry.url))
                    await queue.put((entry, result))
                except Exception as exc:
                    self.api_mgr.db.record_api_health(entry.name, ok=False, latency_ms=round((time.perf_counter() - started) * 1000), error=self.redact(exc, entry.url))
                    await queue.put((entry, exc))

                has_more = index < len(site_entries) - 1
                if has_more and self.batch_site_interval_seconds > 0:
                    await asyncio.sleep(self.batch_site_interval_seconds)

            await queue.put((None, None))

        site_workers = [
            asyncio.create_task(site_worker(list(site_entries)))
            for site_entries in site_to_entries.values()
            if site_entries
        ]

        completed_workers = 0
        total_workers = len(site_workers)
        persist_tasks: set[asyncio.Task[None]] = set()

        async def run_persist(entry: APIEntry, res: RequestResult) -> None:
            if persist_valid_result is None:
                return
            try:
                await persist_valid_result(entry, res)
            except Exception as exc:
                logger.warning(
                    "[api_aggregator] batch persist failed name=%s: %s",
                    entry.name,
                    exc,
                )

        try:
            while completed_workers < total_workers:
                entry, result = await queue.get()
                if entry is None:
                    completed_workers += 1
                    continue

                completed += 1

                if isinstance(result, Exception):
                    yield {
                        "event": "progress",
                        "name": entry.name,
                        "url": entry.url,
                        "completed": completed,
                        "total": total,
                        "valid": False,
                        "status": None,
                        "content_type": "",
                        "final_url": "",
                    "reason": self.redact(result, entry.url),
                        "preview": "",
                    }
                    continue
                is_valid = result.is_valid()  # type: ignore
                if is_valid:
                    succeeded.add(entry.name)
                    if persist_valid_result is not None:
                        task = asyncio.create_task(run_persist(entry, result))  # type: ignore
                        persist_tasks.add(task)
                        task.add_done_callback(lambda t: persist_tasks.discard(t))

                yield {
                    "event": "progress",
                    "name": entry.name,
                    "url": entry.url,
                    "completed": completed,
                    "total": total,
                    "valid": is_valid,
                    "status": result.status,  # type: ignore
                    "content_type": result.content_type or "",  # type: ignore
                    "final_url": result.final_url or "",  # type: ignore
                    "reason": self._build_test_reason(result, entry.url),  # type: ignore
                    "preview": self._build_result_preview(result),  # type: ignore
                }

            if site_workers:
                await asyncio.gather(*site_workers, return_exceptions=True)

        finally:
            # A cancelled browser test must also cancel its per-site workers.
            for task in site_workers:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*site_workers, return_exceptions=True)
            if persist_tasks:
                await asyncio.gather(*list(persist_tasks), return_exceptions=True)

        success_names = list(succeeded)
        failed_names = [entry.name for entry in entries if entry.name not in succeeded]

        self.api_mgr.set_entries_valid(success_names, True)
        self.api_mgr.set_entries_valid(failed_names, False)

        yield {
            "event": "done",
            "total": total,
            "completed": completed,
            "valid": success_names,
            "invalid": failed_names,
            "success_count": len(success_names),
            "fail_count": len(failed_names),
        }

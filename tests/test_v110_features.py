from __future__ import annotations
import asyncio
import base64
import ipaddress
import json
import os
import socket
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
import pytest_asyncio
from aiohttp import ClientSession, DummyCookieJar, TCPConnector, web
from aiohttp.abc import AbstractResolver
from test_port import plugin
from maibot_plugin_apis.api_aggregator import APIEntry
from maibot_plugin_apis.api_aggregator.database import SQLiteDatabase
from maibot_plugin_apis.api_aggregator.data_service.remote_data import RemoteDataService
from maibot_plugin_apis.api_aggregator.data_service.local_data import LocalDataService
from maibot_plugin_apis.api_aggregator.data_service.request_result import RequestResult
from maibot_plugin_apis.api_aggregator.model import DataResource, DataType

@pytest.fixture
def remote():
    return RemoteDataService(None, SimpleNamespace(entries=[], match_entry=lambda *args, **kwargs: None))

@pytest.mark.asyncio
async def test_remote_redact_and_media_urls(remote):
    assert remote.redact("https://x.test?a=1&token=my_secret_key") == "https://x.test?a=1&token=***"
    for url in ["http://127.0.0.1/a","http://localhost/a","http://192.168.1.1/a","http://169.254.169.254/a","file:///tmp/a"]:
        with pytest.raises(ValueError): await remote._validate_media_url(url)
    remote.allow_private_media_urls=True
    await remote._validate_media_url("http://127.0.0.1/a")

def test_database_wal_incremental(tmp_path):
    db=SQLiteDatabase(tmp_path); assert db._connect().execute("PRAGMA journal_mode").fetchone()[0].lower()=="wal"
    db.batch_update_api_pool(upserts=[{"name":"a","url":"x"},{"name":"b","url":"y"}]); db.batch_update_api_pool(upserts=[{"name":"a","url":"z"}]); assert [x["name"] for x in db.api_pool]==["a","b"]

@pytest.mark.asyncio
async def test_local_limits(tmp_path):
    local=LocalDataService(tmp_path, max_cache_items_per_api=2)
    for n in range(3): await local.save_data(DataResource(DataType.TEXT,"a",text=str(n)))
    assert len(json.loads((tmp_path/"text"/"a.json").read_text()))==2 and (tmp_path/"text"/"a.index.json").exists()
    for n in range(3): await local.save_data(DataResource(DataType.IMAGE,"a",binary=bytes([n])))
    assert len(list((tmp_path/"image"/"a").glob("*.jpg")))==2 and (tmp_path/"image"/"a"/".index.json").exists()

@pytest.mark.asyncio
async def test_plugin_tool_limit(plugin):
    with pytest.raises(ValueError, match="20"):
        plugin.core.api_mgr.add_entries([{"name":str(i),"url":"https://x.test","llm_exposed":True} for i in range(21)])


@pytest.mark.asyncio
@pytest.mark.parametrize('host', [
    '127.1', '0177.0.0.1', '2130706433', '0x7f000001',
    'localhost.', 'foo.LOCAL', 'foo.LOCALHOST', '[::ffff:127.0.0.1]',
    '[::1]', '0.0.0.0', '224.0.0.1', '240.0.0.1', '',
])
async def test_media_url_blocks_non_public_literals(remote, monkeypatch, host):
    resolver = AsyncMock(side_effect=AssertionError('literal must not use DNS'))
    monkeypatch.setattr(asyncio.get_running_loop(), 'getaddrinfo', resolver)
    with pytest.raises(ValueError):
        await remote._validate_media_url(f'http://{host}/image')
    resolver.assert_not_awaited()


@pytest.mark.parametrize(('address', 'expected'), [
    ('8.8.8.8', True), ('2606:4700:4700::1111', True),
    ('::ffff:8.8.8.8', True), ('::ffff:127.0.0.1', False),
    ('100.64.0.1', False), ('169.254.1.1', False), ('192.168.1.1', False),
    ('224.0.0.1', False), ('ff02::1', False), ('::', False),
])
def test_public_ip_classification(remote, address, expected):
    assert remote._is_public_ip(ipaddress.ip_address(address)) is expected


def dns_records(*addresses):
    return [(socket.AF_INET6 if ':' in address else socket.AF_INET,
             socket.SOCK_STREAM, socket.IPPROTO_TCP, '', (address, 443))
            for address in addresses]


@pytest.mark.asyncio
@pytest.mark.parametrize('records', [
    dns_records('127.0.0.1'), dns_records('8.8.8.8', '::1'),
    dns_records('8.8.8.8', '::ffff:192.168.1.1'), [], OSError('DNS unavailable'),
])
async def test_media_url_rejects_dns_failure_or_any_private_record(remote, monkeypatch, records):
    resolver = AsyncMock(**({'side_effect': records} if isinstance(records, Exception)
                            else {'return_value': records}))
    monkeypatch.setattr(asyncio.get_running_loop(), 'getaddrinfo', resolver)
    with pytest.raises(ValueError):
        await remote._validate_media_url('https://127.0.0.1.nip.io/a')
    resolver.assert_awaited_once_with('127.0.0.1.nip.io', 443, type=socket.SOCK_STREAM)


@pytest.mark.asyncio
async def test_media_url_normalizes_dns_and_accepts_public_records(remote, monkeypatch):
    resolver = AsyncMock(return_value=dns_records('8.8.8.8', '2606:4700:4700::1111'))
    monkeypatch.setattr(asyncio.get_running_loop(), 'getaddrinfo', resolver)
    await remote._validate_media_url('https://CDN.Example.:8443/a')
    resolver.assert_awaited_once_with('cdn.example', 8443, type=socket.SOCK_STREAM)
    await remote._validate_media_url('http://134744072/a')
    await remote._validate_media_url('http://[::ffff:8.8.8.8]/a')
    assert resolver.await_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('url', ['file:///tmp/a', 'http:///a',
                                     'http://user@8.8.8.8/a', 'http://8.8.8.8:bad/a'])
async def test_media_url_invalid_even_when_private_allowed(remote, url):
    remote.allow_private_media_urls = True
    with pytest.raises(ValueError):
        await remote._validate_media_url(url)


class LoopbackResolver(AbstractResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        return [{'hostname': host, 'host': '127.0.0.1', 'port': port,
                 'family': socket.AF_INET, 'proto': socket.IPPROTO_TCP, 'flags': 0}]

    async def close(self):
        pass


@pytest_asyncio.fixture
async def media_server(remote, monkeypatch):
    requests = []
    target = {'location': '/image', 'status': 302}

    async def handler(request):
        requests.append((request.host, request.path, dict(request.headers)))
        if request.path == '/api':
            response = web.json_response({'url': f'http://public.test:{port}/redirect'})
            response.set_cookie('api_session', 'cookie_secret', domain='.test')
            return response
        if request.path == '/redirect':
            response_headers = {'Location': target['location']} if target['location'] is not None else {}
            return web.Response(status=target['status'], headers=response_headers)
        if request.path.startswith('/chain/'):
            remaining = int(request.path.rsplit('/', 1)[1])
            if remaining:
                return web.Response(status=302, headers={'Location': f'/chain/{remaining - 1}'})
        return web.Response(body=b'image-bytes', content_type='image/png')

    app = web.Application()
    app.router.add_get('/{path:.*}', handler)
    runner = web.AppRunner(app)
    await runner.setup()
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind(('127.0.0.1', 0))
    port = server_socket.getsockname()[1]
    await web.SockSite(runner, server_socket).start()
    resolver = AsyncMock(return_value=dns_records('8.8.8.8'))
    monkeypatch.setattr(asyncio.get_running_loop(), 'getaddrinfo', resolver)
    remote.session = ClientSession(connector=TCPConnector(resolver=LoopbackResolver()),
                                   cookie_jar=DummyCookieJar())
    try:
        yield SimpleNamespace(remote=remote, port=port, target=target, requests=requests, dns=resolver)
    finally:
        await remote.close()
        await runner.cleanup()


@pytest.mark.asyncio
@pytest.mark.parametrize('allow_private', [False, True])
async def test_media_redirect_to_private_is_checked_each_hop(media_server, allow_private):
    server = media_server
    server.remote.allow_private_media_urls = allow_private
    server.target['location'] = f'http://127.0.0.1:{server.port}/image'
    result = await server.remote.get_data(APIEntry({
        'name': 'redirect', 'type': 'image', 'url': f'http://public.test:{server.port}/api',
    }))
    assert result.ok is allow_private
    if allow_private:
        assert result.raw_content == b'image-bytes'
        assert server.requests[-1][1] == '/image'
    else:
        assert '非公网' in result.error
        assert [path for _, path, _ in server.requests] == ['/api', '/redirect']


@pytest.mark.asyncio
@pytest.mark.parametrize('status', [301, 302, 303, 307, 308])
async def test_media_redirect_strips_site_credentials_on_cross_host(media_server, status):
    server = media_server
    server.target.update(status=status, location=f'http://cdn.test:{server.port}/image')
    source = f'public.test:{server.port}'
    headers = {'Cookie': 'private-cookie', 'Authorization': 'Bearer secret', 'apikey': 'key-secret'}
    result = await server.remote._request(f'http://{source}/redirect', headers=headers,
                                          params={'key': 'query-secret'}, media_source_host=source)
    assert result.raw_content == b'image-bytes'
    assert server.requests[0][2]['Cookie'] == 'private-cookie'
    assert server.requests[0][2]['Authorization'] == 'Bearer secret'
    assert server.requests[-1][2].get('apikey') is None
    assert server.requests[-1][2].get('Cookie') is None
    assert server.requests[-1][2].get('Authorization') is None
    assert [call.args[0] for call in server.dns.await_args_list] == ['public.test', 'cdn.test']


@pytest.mark.asyncio
async def test_media_redirect_relative_url_keeps_same_site_headers(media_server):
    server = media_server
    source = f'public.test:{server.port}'
    result = await server.remote._request(f'http://{source}/redirect', headers={'apikey': 'private'},
                                          params={}, media_source_host=source)
    assert result.raw_content == b'image-bytes'
    assert result.final_url == f'http://{source}/image'
    assert all(headers['apikey'] == 'private' for _, _, headers in server.requests)


@pytest.mark.asyncio
@pytest.mark.parametrize(('hops', 'ok'), [(5, True), (6, False)])
async def test_media_redirect_hop_limit(media_server, hops, ok):
    server = media_server
    source = f'public.test:{server.port}'
    result = await server.remote._request(f'http://{source}/chain/{hops}', headers={},
                                          params={}, media_source_host=source)
    assert result.ok is ok
    assert len(server.requests) == 6
    if not ok:
        assert '5 跳' in result.error


@pytest.mark.asyncio
@pytest.mark.parametrize('location', ['file:///tmp/private', 'http://localhost./secret',
                                         'http://user@8.8.8.8/a', 'http://['])
async def test_media_redirect_invalid_target_is_rejected(media_server, location, caplog):
    server = media_server
    server.target['location'] = location
    source = f'public.test:{server.port}'
    result = await server.remote._request(f'http://{source}/redirect?token=top_secret_123',
                                          headers={}, params={}, media_source_host=source)
    assert not result.ok
    assert len(server.requests) == 1
    assert 'top_secret_123' not in result.error
    assert 'top_secret_123' not in caplog.text


@pytest.mark.asyncio
async def test_media_redirect_dns_is_rechecked_on_same_host(media_server):
    server = media_server
    server.dns.side_effect = [dns_records('8.8.8.8'), dns_records('127.0.0.1')]
    source = f'public.test:{server.port}'
    result = await server.remote._request(f'http://{source}/redirect', headers={},
                                          params={}, media_source_host=source)
    assert not result.ok and '非公网' in result.error
    assert len(server.requests) == 1


@pytest.mark.asyncio
async def test_media_redirect_missing_location_is_rejected(media_server):
    server = media_server
    server.target['location'] = None
    source = f'public.test:{server.port}'
    result = await server.remote._request(f'http://{source}/redirect', headers={},
                                          params={}, media_source_host=source)
    assert not result.ok and '缺少目标地址' in result.error
    assert len(server.requests) == 1


@pytest.mark.asyncio
async def test_media_default_session_does_not_store_site_cookies(remote):
    session = await remote._ensure_session()
    try:
        assert isinstance(session.cookie_jar, DummyCookieJar)
    finally:
        await remote.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(('context', 'visible'), [
    ({}, {'public'}), ({'context': {}}, {'public'}),
    ({'user_id': 'ordinary'}, {'public'}),
    ({'context': {'user_id': 'u_allow'}}, {'public', 'user'}),
    ({'context': {'user_id': 'root'}}, {'public', 'admin'}),
    ({'context': {'user_id': 'ordinary', 'group_id': 'g_allow'}}, {'public', 'group'}),
    ({'session_id': 's_allow'}, {'public', 'session'}),
])
async def test_list_tools_scopes_and_safe_defaults(plugin, context, visible):
    plugin.config.trigger.enable_llm_tool = True
    plugin.config.trigger.admin_users = ['root']
    plugin.core.api_mgr.remove_entries([entry.name for entry in plugin.core.api_mgr.entries])
    entries = [
        {'name': name, 'url': 'https://api.test', 'scope': scope, 'llm_exposed': True,
         'params': {'apikey': 'top_secret_123', 'q': '', 'optional': None, 'count': 0}}
        for name, scope in [('public', []), ('admin', ['admin']), ('user', ['u_allow']),
                            ('group', ['g_allow']), ('session', ['s_allow'])]
    ]
    entries.extend([{'name': name, 'url': 'https://api.test', 'llm_exposed': True, **flags}
                    for name, flags in [('disabled', {'enabled': False}), ('invalid', {'valid': False}),
                                        ('unexposed', {'llm_exposed': False})]])
    plugin.core.api_mgr.entries[:] = [APIEntry(entry) for entry in entries]
    result = await plugin.apis_list_tools(**context)
    assert result['enabled']
    assert {entry['name'] for entry in result['apis']} == visible
    assert 'top_secret_123' not in json.dumps(result)
    for entry in result['apis']:
        assert entry['param_names'] == ['apikey', 'q', 'optional', 'count']
        assert entry['params'] == {'apikey': '<已配置默认值>', 'q': '', 'optional': '', 'count': '<已配置默认值>'}
    assert plugin.core.api_mgr.get_entry('public').params['apikey'] == 'top_secret_123'


@pytest.mark.asyncio
async def test_cache_oversized_media_retained_in_memory_and_sent(plugin, tmp_path):
    plugin.config.data.max_cache_mb = 1
    plugin.config.data.max_media_mb = 8
    await plugin.on_unload()
    await plugin.on_load()
    assert plugin.cfg.max_response_bytes == 8 * 1024 * 1024
    assert plugin.core.local.max_cache_mb == 1
    binary = b'x' * (1024 * 1024 + 1)
    plugin.core.remote.get_data = AsyncMock(return_value=RequestResult(
        status=200, raw_content=binary, content_type='image/png'))
    fallback = AsyncMock(side_effect=AssertionError('must not fall back'))
    plugin.core.local.get_random_data = fallback
    data = await plugin.core.data_service.fetch(APIEntry({
        'name': 'oversized', 'type': 'image', 'url': 'https://api.test',
    }))
    assert data is not None and data.binary == binary
    assert data.saved_path is None and data.is_duplicate is False
    assert not list(plugin.core.local.local_dir.rglob('*.jpg'))
    fallback.assert_not_awaited()
    await plugin.send_resource(data, 'target')
    assert base64.b64decode(plugin.ctx.send.image.await_args.args[0]) == binary
    stale = DataResource(DataType.IMAGE, 'oversized', binary=binary,
                         saved_path=tmp_path / 'stale.jpg', is_duplicate=True)
    assert await plugin.core.local.save_data(stale) is stale
    assert stale.saved_path is None and not stale.is_duplicate and stale.binary == binary


@pytest.mark.asyncio
async def test_cache_eviction_protects_current_binary_even_with_oldest_mtime(tmp_path, monkeypatch):
    local = LocalDataService(tmp_path, max_cache_mb=1)
    old = await local.save_data(DataResource(DataType.IMAGE, 'old', binary=b'o' * 700_000))
    original_save = local._save_binary

    def save_with_old_mtime(data):
        saved_path, duplicate = original_save(data)
        os.utime(saved_path, (1, 1))
        return saved_path, duplicate

    monkeypatch.setattr(local, '_save_binary', save_with_old_mtime)
    current = await local.save_data(DataResource(DataType.IMAGE, 'new', binary=b'n' * 700_000))
    assert current.saved_path.is_file()
    assert current.saved_path.read_bytes() == current.binary
    assert not old.saved_path.exists()
    assert not local._load_binary_index(old.saved_path.parent / '.index.json')
    duplicate = await local.save_data(DataResource(DataType.IMAGE, 'new', binary=current.binary))
    assert duplicate.is_duplicate and duplicate.saved_path == current.saved_path
    assert duplicate.saved_path.is_file()


@pytest.mark.asyncio
async def test_cache_exact_single_file_boundary_is_saved(tmp_path):
    local = LocalDataService(tmp_path, max_cache_mb=1)
    data = await local.save_data(DataResource(DataType.IMAGE, 'exact', binary=b'x' * (1024 * 1024)))
    assert data.saved_path.is_file() and data.saved_path.read_bytes() == data.binary


@pytest.mark.asyncio
async def test_cache_protects_current_text_file(tmp_path):
    local = LocalDataService(tmp_path, max_cache_mb=1)
    await local.save_data(DataResource(DataType.TEXT, 'old', text='o' * 700_000))
    current = await local.save_data(DataResource(DataType.TEXT, 'new', text='n' * 1_100_000))
    assert current.final_text == 'n' * 1_100_000
    assert json.loads((tmp_path / 'text' / 'new.json').read_text()) == [current.final_text]
    assert not (tmp_path / 'text' / 'old.json').exists()
    assert (tmp_path / 'text' / 'new.index.json').exists()

# 验证记录

日期：2026-12-24。版本：1.1.1，插件 ID：`github.sora-maru.apis`。

## 1.1.1 插件市场审核阻断项回归

- 在本隔离 `work/publish` worktree 使用以下真实环境分别执行 `python -m pytest tests -q`，均为 **137 passed，0 failed，0 skipped**（原 76 项，新增 61 项）：
  - `C:\Users\Veeotech\Documents\ChatGPT\Maibot\work\apis-compat-venv-1500\Scripts\python.exe`，真实 SDK **2.24.0**：137 passed。
  - `C:\Users\Veeotech\Documents\ChatGPT\Maibot\work\apis-compat-venv-2160\Scripts\python.exe`，真实 SDK **2.16.0**：137 passed。
- 二次媒体 URL：拒绝旧式 IPv4、localhost / .local / .localhost、映射 IPv6 与非公网 DNS 记录；DNS 失败、空结果、混合公网和内网记录全部拒绝。域名解析使用 monkeypatch，不依赖外网。
- 本地回环 HTTP 服务模拟公网域名媒体请求：逐跳复核 301/302/303/307/308、相对地址、5 跳边界和同域名 DNS 变化；默认拦截跳入内网，显式允许内网时可下载；跨主机不传递站点密钥或 Cookie，禁用客户端 Cookie 持久化。
- 工具列表：缺失身份与普通用户不能看到不匹配的 admin / 用户 / 群组 / 会话接口；管理员和匹配身份仅可见授权接口，参数默认值脱敏且不改写管理员原配置。
- 缓存：1 MiB 缓存上限、8 MiB 媒体上限下，超限图片不落盘、内存字节完整保留且可发送；恰好 1 MiB 文件可保存；总容量淘汰跳过当次媒体与文本文件（包含刻意设置更旧 mtime 的媒体）。
- 所有改动文本文件统一 LF；本地版本 ZIP 使用现有 `tools/pack_release.py` 构建并校验 CRC、逐文件字节与 SHA-256 清单，未发布。

**验证边界：**本次不改动可见 UI，不重复执行历史版本的浏览器、独立 Host 源码或线上 QQ/LLM 端到端验证；只提交本地 commit，不 push、打 tag 或创建 Release。下列旧版记录仅代表其对应版本的历史验证。

## 1.1.0 安全性、性能、工具接入与体验升级验证

- 2026-12-24 核对最新上游正式版：**MaiBot v1.5.0**、**maibot-plugin-sdk 2.24.0**、**maibot-dashboard 1.10.12** 与 **OneBot 适配器 v1.3.5**（2026-12-23 发布，其 `_manifest.json` 已正式放行 Host `1.4.4–1.5.99`、SDK `2.19.0–2.98.99`）。
- 在三个独立隔离环境分别使用真实 **SDK 2.24.0（+ Dashboard 1.10.12）**、**SDK 2.23.0** 和 **SDK 2.16.0** 运行全套测试，**各 76 项全部通过**。新增覆盖：并发 `runtime_params` 参数隔离、二次媒体下载 SSRF 拦截与显式放行、含字母 `s` 密钥与敏感查询参数日志脱敏、站点 `key_mode`（`both`/`query`/`header`）、`/查看api` 分页与类型/关键词筛选、LLM `@Tool`（`apis_list_tools` / `apis_call` 及 20 个精选上限与 `scope` 校验）、`api_health` 持久化与孤立清理、本地缓存单接口条数/总容量淘汰、SQLite WAL 与增量 `ON CONFLICT(name) DO UPDATE` 写入、以及 3 个中文配置分组 14 个中文字段（含中文说明）Schema 校验。
- 直接加载 MaiBot **v1.5.0** 原版 `ManifestValidator`、`VersionComparator`、`load_webui_extension`、`HookDispatcher._merge_blocking_result`、`RuntimeCoreCapabilityMixin`（仅模拟底层 `send_service`）与适配器出站编码器：清单 `1.1.0` 范围（`1.5.0 / 1.4.10 / 1.3.16`）、12 个私有页面 API、1 个阻塞 Hook、2 个 LLM `@Tool` 组件（`apis_list_tools`、`apis_call`）、四类消息发送与编码契约全部通过。
- 从实际安装的 **maibot-dashboard 1.10.12 wheel** 提取原版自定义页面 SDK 与 CSP，在 `sandbox="allow-scripts allow-forms"` 隔离 iframe 对接真实插件后端，于真实 Chromium 浏览器验证桌面 `1440×1000`（iframe `1416×936`）与矮手机 `390×480`（iframe `366×416`）：站点编辑弹窗 `key_mode`（`both`/`query`/`header`）保存与回显、API 编辑器勾选 `llm_exposed` 保存、API 列表行展示 `工具` 与 `未测` 健康徽标、`#apiLlmFilter` 与 `#apiHealthFilter` 复合筛选（`1 → 0 → 1 → 621`）及清除恢复全部通过，无横向溢出，0 条页面 JS 异常。
- 通过 `python tools/pack_release.py --out-dir outputs` 构建 `maibot_plugin_apis-1.1.0.zip` 与独立 `maibot_plugin_apis-1.1.0.zip.sha256`，并通过 MaiBot v1.5.0 原版 `_archive_entries` 与解压后 `ManifestValidator` 校验、ZIP CRC 与逐文件字节一致性校验。

**验证边界：**尚未部署到真实 MaiBot 1.5.0 / QQ 实例做真实端到端消息收发回执或 LLM 实机对话工具调用，也未逐个实测全部 621 个第三方接口；默认 621 条接口与 6 个站点未重新采集外站数据。配置键保持向后兼容，升级无需覆盖默认池。

## 1.0.9 MaiBot 1.5.0 适配验证

- 2026-12-21 实时核对 GitHub latest Release 与 PyPI，最新正式版为 **MaiBot v1.5.0**（提交 `63208b6c22e29d8a2918e9624ab1ee3222bbcee7`，2026-12-20 UTC 发布，pyproject 声明 Python ≥3.12、`maibot-plugin-sdk>=2.24.0`、`maibot-dashboard==1.10.12`、`aiohttp>=3.14.3`）、**maibot-plugin-sdk 2.24.0**、**maibot-dashboard 1.10.12** 以及 **OneBot 适配器 v1.3.3**（提交 `bc3e98d1bae330d8e6ef633ad4bf14b3d727b883`，`_manifest.json` 仍声明 Host `1.4.4–1.4.99`、稳定 ID `maibot-team.snowluma-adapter`）。
- 逐项审查 1.4.10→1.5.0 与 1.10.10→1.10.12 源码差异：
  - `_manifest.json` 的 `host_application.max_version` 从 `1.4.99` 扩展至 `1.5.99`（保持 `1.3.16–1.5.99`、`sdk: 2.16.0–2.99.99`、`aiohttp>=3.9,<4` 与 Host 1.5.0 `>=3.14.3` 兼容）。
  - 核实 Host 1.5.0 `webui_schema.py` 与 1.4.10 逐字节一致：`custom_pages` 为 `WEBUI_CAPABILITIES` 页面协议能力（已在 `webui.json` 的 `required_capabilities` 声明），而非 `_manifest.json` 的 RPC `capabilities` 白名单（未在 `capabilities/registry.py` 注册），故 `_manifest.json` 保持 4 项真实 RPC 能力声明。
  - 核实 Host 1.5.0 `capabilities/core.py` 的 `_build_send_result` 在平台送达但存在入库/回调异常时保留 `sent=True` 并附加 `post_delivery_errors`，确认本插件不会误判失败或重复发送媒体。
  - 核实 `maibot-dashboard 1.10.12` 自定义页面 SDK、CSP 与 `flex-1 min-h-0` iframe 渲染逻辑与 `1.10.10` 一致。
- 在三个独立隔离环境分别使用真实 **SDK 2.24.0（配合 Dashboard 1.10.12）**、**SDK 2.23.0** 和 **SDK 2.16.0** 运行全量测试，**各 72 项全部通过**。新增 4 项覆盖 Host 1.5.0 四类消息带 `post_delivery_errors` 回执的确认行为，中文配置 Schema 保持 3 个中文分组与 10 个中文字段。
- 直接从独立参考目录加载 MaiBot **v1.5.0** 原版 `ManifestValidator`、`VersionComparator`、`load_webui_extension`、`HookDispatcher._merge_blocking_result` 及 `RuntimeCoreCapabilityMixin`（仅模拟底层 `send_service`）：验证 1.5.0/2.24.0、1.4.10/2.24.0、1.3.16/2.16.0 范围、`aiohttp>=3.14.3` 重叠、适配器 1.3.3 依赖匹配、12 个私有页面 API、阻塞 `chat.receive.after_process` 中止原因与 `modified=False`，以及四类消息（含带 `post_delivery_errors` 图片回执）契约全部通过。
- 直接加载适配器 **v1.3.3** 原版 `QQOutboundSegmentEncoder`，核验语音/视频 Base64 正确转为 OneBot `record`/`video` 消息段。
- 从实际安装的 **maibot-dashboard 1.10.12 wheel** 提取原版自定义页面 SDK 与 CSP，在 `sandbox="allow-scripts allow-forms"` 隔离 iframe 对接真实插件后端，于真实 Chromium 浏览器验证桌面 `1440×1000`（iframe `1416×936`）与矮手机 `390×480`（iframe `366×416`）：621 条 API 与 6 个站点加载、站点开关联动、API 批量启停、删除确认弹窗视口边界及 `Esc` 关闭全部通过，无横向溢出，0 条页面 JS 异常。
- 使用 MaiBot v1.5.0 原版 ZIP 安装检查规则（`_archive_entries` 与 `ManifestValidator`）校验 `maibot_plugin_apis-1.0.9.zip`，CRC 与源码逐文件字节一致性全部通过。默认 621 条接口与 6 个站点未重新采集外站数据。

**验证边界：**尚未部署到真实 MaiBot 1.5.0 / QQ 实例做真实端到端消息收发回执，也未逐个实测全部 621 个第三方接口；且 OneBot 适配器 v1.3.3 官方清单目前仍声明至 `1.4.99`，其 1.5.x 实际运行以适配器官方后续更新为准。配置值继续保留，升级无需覆盖默认池。

官方证据：[MaiBot 1.5.0 Release](https://github.com/Mai-with-u/MaiBot/releases/tag/v1.5.0)、[该版本 pyproject](https://github.com/Mai-with-u/MaiBot/blob/v1.5.0/pyproject.toml)、[适配器 1.3.3 Release](https://github.com/Mai-with-u/MaiBot-SnowLuma-Adapter/releases/tag/v1.3.3)、[SDK 2.24.0](https://pypi.org/project/maibot-plugin-sdk/2.24.0/)、[WebUI 1.10.12](https://pypi.org/project/maibot-dashboard/1.10.12/)。

## 1.0.8 最新版 Host/SDK/WebUI/适配器适配验证

- 2026-12-10 实时核对 GitHub latest Release 与 PyPI，最新正式版为 **MaiBot v1.4.10**（提交 `7be744c3a5fed7339e7db9933aca38a8262c4721`，2026-12-07 UTC 发布，pyproject 声明 Python ≥3.12、`maibot-plugin-sdk>=2.23.0`、`maibot-dashboard==1.10.10`）、**maibot-plugin-sdk 2.24.0**（2026-12-09 UTC 上传 PyPI）、**maibot-dashboard 1.10.10**（2026-12-07 UTC 上传 PyPI）以及 **OneBot 适配器 v1.3.3**（提交 `bc3e98d1bae330d8e6ef633ad4bf14b3d727b883`，2026-11-21 UTC 发布，`_manifest.json` 仍允许 Host 1.4.4–1.4.99、SDK 2.19.0–2.98.99，稳定 ID 为 `maibot-team.snowluma-adapter`）。
- 逐项审查 1.4.7→1.4.10、2.23.0→2.24.0、1.10.7→1.10.10 与 1.3.1→1.3.3 差异：SDK 2.24.0 仅新增 `ToolCapability` 内置工具禁用规则接口；Host 1.4.10 在 `chat.receive.after_process` 改为传递 `include_binary_data=False` 消息载荷并追踪 `HookDispatchResult.modified`，WebUI Schema 2 新增 `PureWindowsPath` 入口校验，ZIP 安装新增 `overwrite=True` 覆盖安装；Dashboard 1.10.10 保留相同自定义页面 SDK 与 CSP，并将 `layout="viewport"` 的 iframe 容器升级为 `min-h-0 flex-1` 弹性占满；适配器 1.3.2/1.3.3 仅修复合并转发入站与跨会话记录，出站媒体编码器未变更。
- 在三个独立隔离环境分别使用真实 **SDK 2.24.0**、**SDK 2.23.0** 和 **SDK 2.16.0** 运行全量测试，**各 68 项全部通过**。新增覆盖 Host 1.4.10 无二进制图片载荷的图文+引用触发、引用参数补全、阻塞接管原因及不返回 `modified_kwargs`。
- 直接加载 MaiBot **v1.4.10** 原版 `ManifestValidator`、`VersionComparator`、`load_webui_extension`、`HookDispatcher._merge_blocking_result` 及 `RuntimeCoreCapabilityMixin`（仅模拟最终平台 `send_service`）：验证 1.4.10/2.24.0 与 1.3.16/2.16.0 范围、适配器 1.3.3 依赖匹配、12 个私有页面 API、阻塞 `chat.receive.after_process` 中止原因与 `modified=False`，以及四类消息（文本/图片/语音/视频）请求参数与回执解包全部通过。
- 直接加载适配器 **v1.3.3** 原版 `QQOutboundSegmentEncoder`，按 Host 1.4.10 `send_service._build_message_sequence_from_custom_message` 的实际输出结构核验语音/视频 Base64 正确转为 OneBot `record`/`video` 消息段。
- 从实际安装的 **maibot-dashboard 1.10.10 wheel** 提取原版自定义页面 SDK 与 CSP，按 1.10.10 的 `flex-1 min-h-0` 容器与 `sandbox="allow-scripts allow-forms"` iframe 对接真实插件后端，在真实 Chromium 浏览器验证桌面 `1440×1000`（iframe `1416×936`）与矮手机 `390×480`（iframe `366×416`）：621 条 API 与 6 个站点加载正常，站点开关联动、API 多选批量启停、关键词筛选、删除确认弹窗边界（关闭与取消按钮全部在视口内）及 `Esc` 关闭均通过，无整页横向溢出，0 条 JavaScript 异常或控制台错误。
- 使用 MaiBot v1.4.10 原版 ZIP 安装检查逻辑（`_archive_entries` 与 `ManifestValidator`）校验 `maibot_plugin_apis-1.0.8.zip`，CRC 与源码逐文件字节一致性全部通过。默认 621 条接口与 6 个站点未重新采集外站数据。

**验证边界：**尚未部署到真实 MaiBot/QQ 实例，未执行真实 QQ 平台消息收发回执，也未逐个实测全部 621 个第三方业务接口。配置值继续保留，升级无需覆盖默认池。

官方证据：[MaiBot 1.4.10 Release](https://github.com/Mai-with-u/MaiBot/releases/tag/v1.4.10)、[该版本 pyproject](https://github.com/Mai-with-u/MaiBot/blob/v1.4.10/pyproject.toml)、[适配器 1.3.3 Release](https://github.com/Mai-with-u/MaiBot-SnowLuma-Adapter/releases/tag/v1.3.3)、[SDK 2.24.0](https://pypi.org/project/maibot-plugin-sdk/2.24.0/)、[WebUI 1.10.10](https://pypi.org/project/maibot-dashboard/1.10.10/)。

## 1.0.7 新版 Host 适配验证

- 2026-11-20 实时核对 GitHub latest Release，最新正式版为 **MaiBot v1.4.7**，固定提交 `b7f36825463413c47e61d44fe8a93427f6fe5a6f`，北京时间 2026-11-19 01:15 发布；其 pyproject 声明 Python ≥3.12、SDK ≥2.23.0、dashboard 1.10.7。
- 新版适配器以 **v1.3.1** Release 固定提交 `2583f411c33b1e58a5e7d837a95fa283072e5842` 为准，其 `_manifest.json` 允许 MaiBot 1.4.4–1.4.99，稳定 ID 仍为 `maibot-team.snowluma-adapter`。旧适配器 1.1.9 仅允许 1.3.x，不能因本插件兼容范围扩展而假定旧适配器也已支持 1.4.x。
- 在两个独立环境分别使用真实 **SDK 2.23.0** 和 **SDK 2.16.0** 执行全部测试，**各 67 项通过**。新增验证真实 PluginContext 的 RPC 请求与回执解包、多账号会话 account_id/scope、四类消息发送及单份音视频负载、配置热重载/卸载、3 个中文配置分组和 10 个中文字段。原 61 项数据池、页面 API、关键词、事务及缓存测试继续通过。
- 分别执行 v1.4.7 和 v1.3.16 原版 Manifest 模型、版本比较器、WebUI Schema 2 加载器及 Runner 生命周期准入方法。两组 Host/SDK/适配器范围均通过；页面的所有 12 个私有 API 均注册，消息 Hook 为实际运行的 blocking `chat.receive.after_process`。
- 执行 1.4.7 的原始 Hook 合并逻辑，确认 `custom_result.reason` 被记录为中止原因。使用真实 SDK 2.23.0 对接 1.4.7 原始 send.text/image/custom 能力方法，只有最终平台发送服务模拟，四类请求参数、回执结构及无引用媒体发送契约通过。
- 执行适配器 1.3.1 原始出站编码器，确认语音/视频 Base64 正确转成 OneBot record/video 消息段；旧版 1.1.9 编码器检查仍通过。
- 从实际安装的 **maibot-dashboard 1.10.7 wheel** 中提取发布产物的自定义页面 SDK 与 CSP，置于 `sandbox="allow-scripts"` iframe，对接插件后端。浏览器覆盖桌面 1440×1000、手机 390×480，实际操作 API/站点批量启停、站点开关联动、跨页选择、筛选、删除确认及取消。没有 JavaScript 页面异常或整页横向溢出。父页面模拟 Host API 转发，未启动真实配置的 MaiBot 或登录 QQ。
- 621 条默认池、6 个站点、短关键词映射及配置字段与 1.0.6 比较保持一致；本次没有刷新外站接口数据。`requirements-tested.txt` 记录新版隔离测试环境，旧 SDK 环境为兼容性回归。
- 安装包重新打开后 CRC 和每个归档成员与源码字节一致性检查通过。

**验证边界：**没有部署到用户的 MaiBot 实例，也没有真实 QQ 发送/回执或逐个调用第三方接口。以上结果是实际 SDK、Host 原始契约与隔离浏览器的本地验证，不等同于真实账号端到端验收。配置值继续保留，升级无需覆盖两个池。

官方证据：[MaiBot 1.4.7 Release](https://github.com/Mai-with-u/MaiBot/releases/tag/v1.4.7)、[该版本 pyproject](https://github.com/Mai-with-u/MaiBot/blob/v1.4.7/pyproject.toml)、[适配器 1.3.1 Release](https://github.com/Mai-with-u/MaiBot-SnowLuma-Adapter/releases/tag/v1.3.1)、[SDK 2.23.0](https://pypi.org/project/maibot-plugin-sdk/2.23.0/)、[WebUI 1.10.7](https://pypi.org/project/maibot-dashboard/1.10.7/)。

## 1.0.6 站点联动启停验证

- **61 项功能测试通过**。新增明确启停站点时同步关联 API（包括重复提交相同状态）、参数/规则/凭据/有效性保留、独立子站不受影响、重载持久化、编辑密钥/名称/地址不改写 API 开关，以及数据库失败时站点和 API 一起回滚。
- 原版 Host SDK/CSP 隔离浏览器中操作站点行开关及批量启停按钮，确认关联接口状态同步刷新；此前 API 多选、筛选、分页、确认删除和手机布局继续通过，页面无 JavaScript 错误。后端为实际移植版，Host 转发模拟，未访问外站业务接口。
- 清单/WebUI 契约和归档逐文件校验通过。真实 QQ 实例行为仍需用户环境验证。

## 1.0.5 列表多选验证

- 使用原版 Host 页面 SDK、CSP 和隔离 iframe，加真实移植版 API 后端的本地浏览器验证。实际创建测试数据并操作行勾选、部分选择状态、表头全选当前页、跨页保留、筛选清除隐藏项、批量启用和禁用、取消删除、确认删除。
- 验证 API 批量操作只影响选中项；站点批量启停和确认后的关联删除保留其他站点及接口。未访问任何外部 API。
- 检查 1440×1000 桌面及 390×480 矮手机窗口的工具栏、多选框和删除确认区，无整页横向溢出及 JavaScript 页面错误。
- 本地共 58 项功能测试通过（包含 1.0.4 的 56 项），新增多项启停与重载持久化、保留接口字段以及选择性站点关联删除。重新验证清单/WebUI 契约和归档文件一致性。

## 1.0.4 短关键词验证

- 本地共 **56 项测试通过**，包含此前的 53 项功能测试。
- 全部 621 条触发词均为 1–6 个字符，不含站点前缀；忽略大小写后仍唯一。逐词检查每个关键词以及交换大小写后的关键词都只匹配一个默认接口。
- 与 1.0.3 默认池逐条比较，仅 keywords 字段改变，URL、参数、解析规则、scope、enabled 和 valid 保持一致。
- 核验从旧默认带网站名规则自动迁移到短词时先写备份，重载后数据保留、不重复备份；自定义关键词和可能与自定义规则冲突的条目不改写。
- 重新通过 MaiBot 清单、WebUI 注册契约和安装包逐文件一致性检查。未部署至真实 MaiBot/QQ，本次不涉及外站接口有效性测试。

## 1.0.3 默认池更新验证

- 对原 README 中 10 个来源及冷雨枫林新站进行真实公开页面请求，记录 HTTP 状态、DNS 和 TLS 错误；旧枫林页面显示迁移提示，倾梦 .com 的公开目录及文档可读。当前只保留 6 个来源，逐站结果见 `DEFAULT_DATA_SOURCES.md`。
- 解析公开目录、文档及其公开参数数据，生成 **621 条配置**。冷雨枫林 29、枫雨二代 60、糖豆子 189、问情 135、星之阁 49、倾梦 159。糖豆子另外 11 条为外部文件/网页/群链接，星之阁 9 条文档显示维护且无请求地址，未编造接口。问情 3 份单独文档超时，从首页公开参数表补充。
- **全部 621 条配置**通过实际模型构造、名称唯一性、精确关键词匹配和站点归属检查；独立冷雨枫林文件为全部 29 条。导入文件小于浏览器大小限制。395 条默认启用，226 条保留为默认停用配置，原因记录在来源说明。配置内不写入文档密钥/Cookie 示例。
- **53 项本地测试通过**：在上一版基础上新增默认池覆盖/备份/保留匹配密钥和缓存、版本摘要不匹配拒绝、备份写入失败不修改数据库、运行测试时拒绝覆盖、数据库事务失败回滚、文本结果不误下载封面、签名媒体链接和凭据隔离、嵌套数组返回等检查。
- 使用真实 MaiBot v1.3.16 清单和 WebUI Schema 2 加载器校验通过；1 个消息 Hook、12 个私有页面 API，所有页面绑定均注册。3 个配置分组和全部 10 个字段继续使用中文显示名。
- 原版 SDK/CSP/sandbox iframe 浏览器回归通过，覆盖五种视口、单项/全量测试弹窗、站点地址同步和关联删除。新增默认池替换弹窗在手机视口可见，点击后备份当前数据、完成覆盖并刷新为 621 条/6 站。所有“业务测试”均映射到本地回环服务，没有批量执行外站接口。
- 归档重新打开后 CRC 及逐文件字节比对通过。

本次真实外网请求用于网站连通、目录和文档收集，**不等于全部 621 个业务接口均实测可用**。密钥和登录流程未执行；不能把默认停用条目或一次连接失败等同于永久失效。真实 MaiBot/QQ 部署验收仍需在用户实例进行。

1.0.1 补齐配置页的中文字段显示名及说明，使用真实 SDK 2.16.0 生成配置页 Schema，确认全部 3 个分组和 10 个字段均有中文显示名。1.0.2 保留这些配置。

## 1.0.2 回归验证

- **45 项功能测试通过**。新增覆盖站点基础地址与路径前缀替换、查询参数和片段保留、站点重命名、子站归属、相似路径和域名边界、批量更新预校验、数据库事务失败回滚、关联删除、重新加载后的一致性、站点测试汇总、失败不自动删除、测试取消、转义换行及旧缓存显示。确认换行处理不会绕过 JSON 的业务错误状态判断。
- 重新通过 MaiBot v1.3.16 原始清单模型、WebUI Schema 2 加载器、所有页面 action/query 注册和私有属性检查，以及适配器 1.1.9 的实际媒体编码器校验。现有 1 个消息 Hook 和 10 个私有页面 API。
- 使用原版 Host 页面 SDK、原版 CSP 和 `sandbox="allow-scripts"`，实际运行移植版后端；父页面仅模拟 API 转发及 Host 的视口通知。全部 122 个预设接口在测试数据中映射到回环服务，再加入 2 个本地测试接口，运行“测试全部 API”以检查大批量完成后的弹窗状态，**没有请求第三方 API**。
- 重现旧版在 384px iframe 中关闭按钮底边位于 409px、侧栏底边位于 493px 的裁切。新版底部关闭按钮位于约 357px，侧栏和表格可滚动至最后一项。
- 在 1654×453、1440×1000、390×844、844×390、390×480 五种视口检查了批量测试弹窗上、下关闭按钮的边界。单项结果可从右上角和底部关闭，Esc 可关闭，页面最后一行和侧栏底部可到达。
- 浏览器真实操作站点编辑器，验证修改基础地址后前端 API URL 同步刷新。通过“批量测试站点”区分回环服务的成功和 HTTP 503 失败，选择失败站点后经过确认操作，核验只删除目标站点及其 API。检查桌面、手机、横屏下确认按钮和关闭按钮可见；没有页面 JavaScript 错误。
- 重新生成自包含 HTML，打包后逐文件比较源码和归档，ZIP CRC 通过。

## 初版验证及持续有效的环境说明

## 已完成

- 原始 ZIP 共 54 个文件，CRC 检查及解压字节一致性检查通过，23 个上游 Python 文件均可进行语法解析。
- 初版的 29 项功能测试已包含在本次 45 项测试中，覆盖预设初始化、空池持久化、消息去重与冷却、/前缀及 @触发、会话路由、管理员与群范围、参数优先级、四种发送类型、失败不重复发送、缓存兜底、关闭保存、面板 CRUD/导出/导入、中文分块响应、分块上传偏移、请求上下文隔离、路径边界、空测试选择、测试任务取消，以及本地 HTTP 响应解析和大小限制。
- 使用真实 MaiBot Plugin SDK **2.16.0** 导入、生成默认配置和注册组件；不导入 AstrBot 或 Host 的 `src.*` 模块。注册正在执行的 `chat.receive.after_process` Hook 和私有页面 API。
- 使用留存的 MaiBot **v1.3.16** 原始 `PluginManifest` 模型及 `load_webui_extension` 校验通过。清单验证时仅省略需要启动 Host 的集成导入和验证服务类；模型校验定义未改动。WebUI 使用 schema 2，所有 action/query 对应实际注册的私有 API。
- 使用适配器 **1.1.9** 原始出站编码器，核验视频 DictComponent/Base64 和语音组件可转换为 OneBot `video`/`record` 消息段。
- 11 MiB 视频发送参数经 JSON 编码后小于 Host 的 **16 MiB RPC 帧限制**；音视频仅传一份媒体内容，避免 SDK 兼容别名重复占用帧空间。
- 浏览器使用实际移植后端和核心业务；采用 MaiBot v1.3.16 **原版页面 SDK 脚本、原版 CSP、`sandbox="allow-scripts"` iframe**。父页面只模拟 Host 到插件的 API 转发。已检查 1440×1000 桌面及 390×844 手机视口、编辑器、API 新增、单项预览、批量任务 start/progress/done、分块导入 180 条中文数据。没有 JavaScript 页面异常，手机页面宽度为 390px，无整页横向溢出。手机宽表保留内部横向滚动和固定操作列。
- `webui/index.html` 可由包内 `tools/build_webui.py` 重建；HTML/CSS/JS 和图片自包含，适合 Host 的隔离页面策略。
- 安装 ZIP 打包时排除字节码、测试缓存、实际配置和运行数据；重新打开后逐文件比对归档与交付源码字节。`CONTENTS.sha256` 为源码文件校验清单，ZIP 的摘要见随包 `SHA256SUMS.txt`。

## 验证边界

- **尚未部署到真实 MaiBot 实例，也没有真实 QQ 消息发送或回执。** 会话/发送能力在功能测试中模拟；编码器契约验证不能代替 SnowLuma 和 QQ 的运行测试。
- 功能测试只使用本机回环 HTTP 服务；来源检查请求了真实公开首页、目录和文档，**未对内置 621 个第三方 API 逐个执行实际业务测试**。需要密钥的站点仍需用户自行配置，免费 API 失效、网络受限、返回格式变化等情况仍可能发生。
- 视频/语音可能受到 QQ 风控、媒体编码、时长、大小、适配器和客户端能力限制。本地验证不保证所有媒体都能发送成功。
- 当前验证组合为 MaiBot 1.5.0 / SDK 2.24.0 / WebUI 1.10.12 / 适配器 1.3.3（本地契约），历史兼容回归组合涵盖 1.4.10 / 2.24.0 / 1.3.3、1.4.7 / 2.23.0 / 1.3.1 与 1.3.16 / 2.16.0 / 1.1.9；没有运行其他 Host 或平台组合。
- 原上游 3.1.2 未提供定时触发和被 @ 用户自动参数补全，本版未新增这两项功能。
- 源码发布目标为 `https://github.com/sora-maru/maibot_plugin_apis`。本验证记录不代表已发布 GitHub Release 或通过官方市场审核；具体推送结果以 Git 远端提交核验为准。

## 实例验收步骤

1. 安装到目标实例，确认 ID `github.sora-maru.apis` 正常加载，初次安装或显式替换默认数据后显示 621 个 API 配置和 6 个站点。
2. QQ 私聊和群聊分别执行 `/查看api`，测试一个可访问的文字、图片、视频和语音 API；检查媒体实际到达及失败提示。
3. 新建/编辑一个自己的测试接口，确认规则、参数、引用文字、scope 和管理员配置的行为。
4. 打开面板进行单项及小批量测试，确认进度、取消和预览；测试 JSON 导入/导出、缓存查看和删除。
5. 暂时让测试接口失败，确认有缓存时兜底、无缓存时提示不可用；关闭保存后确认旧缓存仍保留。
6. 重启或重载插件，确认已修改的数据及配置保留。

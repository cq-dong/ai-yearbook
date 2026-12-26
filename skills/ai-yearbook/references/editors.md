# 编辑器会话读取

核对日期：2026-12-25。实现文件为 `scripts/editors.py`，测试文件为 `tests/test_editors.py`。仅使用 Python 3.9+ 标准库。

## 覆盖结论

| 来源 | `source` 标识 | 读取状态 | 主要本地格式 |
| --- | --- | --- | --- |
| Cursor IDE | `cursor` | 已实现 | `globalStorage/state.vscdb` 中 `cursorDiskKV` 的 `composerData:` 与 `bubbleId:` |
| VS Code GitHub Copilot | `vscode-copilot` | 已实现 | `workspaceStorage/*/chatSessions/*.jsonl`，兼容旧 `.json` |
| Cline | `cline` | 已实现 | VS Code 扩展的 `tasks/<taskId>/api_conversation_history.json`，兼容 `ui_messages.json` 回退 |
| Roo Code | `roo-code` | 已实现 | 同 Cline 的 Roo 任务目录，兼容旧 `claude_messages.json` 与 `ui_messages.json` 回退 |
| Windsurf Cascade | 未输出 | 未实现 | 公开来源未给出稳定、可验证的纯文本会话 schema，数据涉及 protobuf 或加密载荷 |

Windsurf 的 `state.vscdb` 不作为可猜测的聊天格式读取。没有公开稳定 schema 时强行解码会把版本字段误读成对话，也会扩大读取范围，因此本实现不产出 `windsurf` 会话。未来若出现公开且可核对的格式规范，应新增独立适配器。

## 公共接口

```python
discover(home: pathlib.Path) -> Iterator[Tuple[str, pathlib.Path]]
events(source: str, path: pathlib.Path, stats: collections.Counter)
```

`discover` 只返回受支持的聊天数据库或聊天文件。`events` 逐条产出以下字典。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `source` | `str` | 上述稳定来源标识 |
| `session` | `str` | 数据库中的会话 ID，任务目录名，或聊天文件名中的会话 ID |
| `mid` | `str` | 实际存储的消息或气泡 ID，不存在时为空字符串 |
| `ts` | `str` 或数值 | 原始 ISO 时间或秒、毫秒数值。来源没有单条消息时间时为空字符串，不使用当前时间或会话时间替代 |
| `role` | `str` | 仅 `user` 或 `assistant` |
| `text` | `str` | 仅保留实际可见的对话正文，不包含推理、工具参数或工具输出 |
| `project` | `str` | 从 workspace、任务元数据或工作区标识解析，无法确定时为空字符串 |

### 时间戳规则

- Cursor 优先使用气泡自带的 `createdAt` 或 `timestamp`，其次解析 `timingInfo`。
- Cursor 的 `clientStartTime` 为绝对毫秒时直接使用。为相对耗时且存在绝对结束字段时，用绝对结束字段减去相对开始时间，得到原始事件时间。
- Cursor 的会话头 `fullConversationHeadersOnly[].createdAt` 可提供用户气泡的真实时间。三项都缺失时输出 `ts=""`。
- Copilot 的用户消息使用请求块中的 `timestamp`。回复数组没有逐条完成时间，助手事件的 `ts=""`，不把用户提交时间复制给助手。
- Cline/Roo 使用消息对象的 `ts`。缺失时输出 `ts=""`，不借用相邻消息时间。

`ts=""` 是本实现表达“来源未记录单条消息时间”的显式缺省值。它优先于伪造时间，也让下游能够单独统计无时间样本。

## 发现路径与跨平台范围

`discover(home)` 在传入的用户主目录下同时检查 macOS、Linux 与 Windows 的默认相对路径，因此合成目录结构可以在任意测试系统上验证。实际运行时只有存在的路径会被返回。

编辑器数据根目录如下。

| 系统布局 | 编辑器根目录，相对 `home` |
| --- | --- |
| macOS | `Library/Application Support/Cursor`、`Library/Application Support/Code`、`Library/Application Support/Code - Insiders`、`Library/Application Support/VSCodium`、`Library/Application Support/VSCodium - Insiders` |
| Linux 默认 | `.config/Cursor`、`.config/Code`、`.config/Code - Insiders`、`.config/VSCodium`、`.config/VSCodium - Insiders` |
| Windows 用户目录 | `AppData/Roaming/Cursor`、`AppData/Roaming/Code`、`AppData/Roaming/Code - Insiders`、`AppData/Roaming/VSCodium`、`AppData/Roaming/VSCodium - Insiders` |

| 来源 | 具体发现路径 |
| --- | --- |
| Cursor | `<Cursor>/User/globalStorage/state.vscdb` |
| Copilot | `<VS Code 发行版>/User/workspaceStorage/*/chatSessions/*.jsonl` 与旧版 `*.json`，同一文件名主干存在 `.jsonl` 时只发现 `.jsonl` |
| Cline | `<编辑器>/User/globalStorage/saoudrizwan.claude-dev/tasks/<taskId>/api_conversation_history.json`，依次回退 `ui_messages.json` |
| Roo Code | `<编辑器>/User/globalStorage/rooveterinaryinc.roo-cline/tasks/<taskId>/api_conversation_history.json`，依次回退 `claude_messages.json`、`ui_messages.json` |

自定义 `XDG_CONFIG_HOME` 或非标准便携安装目录不在当前 `discover(home)` 接口内。需要支持时，应由调用方扩展根目录或显式调用 `events`。

## 各格式实现细节

### Cursor

- 仅打开 `mode=ro` URI，并执行 `PRAGMA query_only = ON`。
- 仅执行 `SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%' OR key LIKE 'bubbleId:%'`。不会查询认证、设置、检查点、请求上下文或 diff 行。
- 使用 `fullConversationHeadersOnly` 的顺序。`grouping.isRenderable` 不为 `true` 的头直接跳过并累计 `non_renderable`。
- `type=1` 映射为用户，`type=2` 映射为助手。其他值累计 `unknown_role`。
- `capabilityType=15` 或存在 `toolFormerData` 的气泡按工具内容跳过，累计 `tool_content`。`thinking` 字段不进入正文，缺少可见正文但有思考内容时累计 `reasoning_content`。
- 项目优先取 `workspaceIdentifier.uri.fsPath`，否则用 `workspaceIdentifier.id` 对照同级 `workspaceStorage/*/workspace.json`。
- 兼容 `composerData.conversation` 内嵌气泡的旧布局，以及 V3+ 气泡独立存储布局。

版本边界。格式依据覆盖 Cursor 2 到 Cursor 3.12+ 的社区逆向规范和配套解析器。Cursor CLI 的 `~/.cursor/chats/<...>/store.db` 是另一套格式，不在本适配器内。较早版本若未在 `composerData` 中嵌入工作区标识，`project` 可能为空。未观察到的中间格式版本 `_v=2` 未作猜测性扩展。

### VS Code GitHub Copilot

- 读取单个 `.json` 会话对象，或由 `kind=0` 快照、`kind=1` 替换、`kind=2` 追加组成的 `.jsonl` 增量文件。
- `.jsonl` 第一非空行必须是 `kind=0` 且含对象型 `v`。未知 `kind` 累计 `unknown_record`，损坏路径累计 `malformed_update`。
- 用户正文取请求块 `message.text` 或文本类 `parts`。
- 助手正文只取 `response` 中无 `kind` 的纯文本片段，以及明确标记为 `markdown` 或 `text` 的片段。`thinking`、`toolInvocationSerialized`、编辑组及其他结构化 UI 项不进入正文。
- 规范指出的孤立代码围栏片段会被移除并累计 `bare_fence`。
- 项目来自 `workspaceStorage/<hash>/workspace.json` 的 `folder` 或 `workspace` URI。

版本边界。格式依据覆盖当前 `.jsonl` 与旧 `.json` 两种本地会话文件，适用于 stock VS Code、Insiders、VSCodium 与 VSCodium Insiders。VS Code 1.142 / Copilot Chat 0.70 的 Agent Host 迁移问题说明旧本地文件仍可能留在 `chatSessions`，但 Agent Host 新目录、云端会话、GitHub 远程聊天同步不在本适配器内。某些版本会在 `chatSessions` 外创建新的会话索引或宿主存储，本实现不会读取这些未公开结构。

### Cline 与 Roo Code

- 优先读取 `api_conversation_history.json`，它保留标准 `user` 与 `assistant` 角色，比 UI 展示事件更适合纯对话抽取。
- 只接受文本内容块，包括字符串内容以及 `text`、`input_text`、`output_text` 块。`thinking`、`redacted_thinking`、`reasoning`、`tool_use`、`tool_result` 及其他非文本块均排除。
- `system` 角色、摘要、压缩替换消息与截断边界消息不作为普通对话输出，分别累计 `system_role` 与 `context_marker`。
- 助手消息同时含推理字段和正文时只输出正文，推理字段单独累计 `reasoning_content`。
- 没有 API 历史时回退到 `ui_messages.json`。回退模式仅接受首条任务文本、`user_feedback`、助手 `text`、`completion_result` 和 `followup` 等可见对话类型。`tool`、命令、MCP、API 请求与 `reasoning` 类型不进入正文。
- 项目优先取任务目录 `task_metadata.json` 的 `workspace`，其次按任务 ID 匹配上一级 `state/taskHistory.json`。

版本边界。Cline 适配依据 VS Code 扩展 3.83.3 时代公开的任务目录说明。Cline Desktop、Cline CLI、JetBrains 插件可能使用独立状态库，当前不覆盖。Roo Code 适配依据归档前主分支的 `apiMessages.ts`、`taskMessages.ts`、`taskMetadata.ts` 与消息类型定义，并保留其旧 `claude_messages.json` 回退名。Roo Code 仓库于 2026-05-15 归档，本实现不推断后续分叉或新格式。

### Windsurf

- 未发现官方公开的本地 Cascade 文本会话 schema。
- 公开问题与资料显示，相关数据位于 `state.vscdb` 或以 protobuf、加密载荷保存，不同版本字段含义不稳定。
- 本实现不尝试解密，不读取任何密钥，也不对二进制字段做猜测性映射。

## 跳过统计

`stats` 直接累加英文简码。计数单位可能是消息、内容块、记录或文件，具体语义如下。

| 简码 | 触发原因 |
| --- | --- |
| `unsupported_source` | 调用方传入未知来源 |
| `unsupported_schema` | 顶层结构、文件后缀或文件名不属于受支持格式 |
| `missing_file` | 路径不存在或不是普通文件 |
| `symlink_skipped` | 拒绝跟随符号链接，避免越过发现边界 |
| `permission_error` | 文件无权读取 |
| `read_error` | 其他文件读取错误 |
| `metadata_error` | 工作区或任务元数据损坏 |
| `malformed_json` | 普通 JSON 无法解析 |
| `malformed_jsonl` | Copilot JSONL 首快照缺失或某行损坏 |
| `malformed_update` | Copilot 增量操作路径非法或目标类型不符 |
| `unknown_record` | Copilot JSONL 出现未知 `kind` |
| `sqlite_error` | Cursor 只读打开或指定聊天查询失败 |
| `invalid_item` | 列表项不是预期对象 |
| `missing_bubble` | Cursor 渲染清单引用了缺失气泡 |
| `non_renderable` | Cursor 气泡未被界面渲染 |
| `unknown_role` | 角色不在 `user` 与 `assistant` 内 |
| `tool_content` | 工具调用、命令、工具输出或 MCP 项被排除 |
| `reasoning_content` | 思考、推理或加密推理字段被排除 |
| `non_text_part` | 附件、引用、编辑组或其他非文本内容块被排除 |
| `system_role` | 系统提示词被排除 |
| `context_marker` | 摘要、压缩替换或截断标记被排除 |
| `not_dialogue` | API 状态、检查点、进度或其他非对话事件被排除 |
| `bare_fence` | Copilot 的孤立代码围栏文本片段被移除 |
| `empty_text` | 对话项没有可输出正文 |

统计按元素累加。一条消息可能同时产生 `reasoning_content` 和 `tool_content`，因为对应块的排除原因不同。

## 安全与隐私边界

- 不读取认证文件、令牌、Cookie、账号配置、设置数据库、扩展密钥或浏览器资料。
- Cursor SQLite 使用 `mode=ro` 与 `query_only`，只查询指定聊天前缀。Cline/Roo 只接受三个已知聊天文件名，Copilot 只接受 `.json` 与 `.jsonl` 会话文件。
- 发现阶段拒绝符号链接目录与文件。读取阶段再次检查目标符号链接。
- 不联网，不上传，不调用外部服务，不执行会话内的命令或代码。
- 不输出助手推理、工具参数、工具返回、系统提示词或模型内部状态。

## 来源直链

- Cursor 本地存储规范，社区逆向并由配套解析器验证，覆盖 Cursor 2 到 3.12+<br>
  https://github.com/specstoryai/getspecstory/blob/f7b4b5840d555f2584c37a210c632a7078d58262/specstory-cli/pkg/providers/cursoride/CURSORIDE-FORMAT.md
- Cursor 时间戳与消息转换实现，包含相对 `clientStartTime` 的处理<br>
  https://github.com/specstoryai/getspecstory/blob/f7b4b5840d555f2584c37a210c632a7078d58262/specstory-cli/pkg/providers/cursoride/agent_session.go
- Cursor 公开类型定义，包含 `TimingInfo`、气泡类型和工具字段<br>
  https://github.com/specstoryai/getspecstory/blob/f7b4b5840d555f2584c37a210c632a7078d58262/specstory-cli/pkg/providers/cursoride/types.go
- VS Code Copilot 本地存储规范，覆盖 `.json`、`.jsonl` 增量操作与响应种类<br>
  https://github.com/specstoryai/getspecstory/blob/f7b4b5840d555f2584c37a210c632a7078d58262/specstory-cli/pkg/providers/copilotide/COPILOTIDE-FORMAT.md
- VS Code 官方问题记录，确认 `workspaceStorage/<hash>/chatSessions/<id>.jsonl` 与 1.142 本地会话边界<br>
  https://github.com/microsoft/vscode/issues/342473
- VS Code 官方会话管理文档<br>
  https://code.visualstudio.com/docs/agents/run/sessions/manage-sessions
- Cline 官方仓库问题 #7742，记录 3.83.3 任务目录、跨平台根路径与任务文件名<br>
  https://github.com/cline/cline/issues/7742
- Cline VS Code 扩展源码入口<br>
  https://github.com/cline/cline/tree/main/apps/vscode
- Roo Code `apiMessages.ts`，确认 API 历史数组与推理字段<br>
  https://github.com/RooCodeInc/Roo-Code/blob/main/src/core/task-persistence/apiMessages.ts
- Roo Code `taskMessages.ts`，确认 `ui_messages.json` 与任务消息数组<br>
  https://github.com/RooCodeInc/Roo-Code/blob/main/src/core/task-persistence/taskMessages.ts
- Roo Code `taskMetadata.ts`，确认首条消息为任务文本及任务历史字段来源<br>
  https://github.com/RooCodeInc/Roo-Code/blob/main/src/core/task-persistence/taskMetadata.ts
- Roo Code 消息类型定义，确认 `reasoning`、`user_feedback`、工具请求等类型语义<br>
  https://github.com/RooCodeInc/Roo-Code/blob/main/packages/types/src/message.ts
- Roo Code 仓库归档状态，归档日期 2026-05-15<br>
  https://github.com/RooCodeInc/Roo-Code
- Windsurf Cascade 格式缺口，社区明确指出 protobuf schema 尚未稳定<br>
  https://github.com/vshulcz/deja-vu/issues/308
- Windsurf 本地会话研究记录，说明 Cascade 数据不是可稳定直读的 JSON<br>
  https://vshulcz.github.io/deja-vu/registry/windsurf.html

## 验证

测试仅创建合成目录、合成 JSON、合成 JSONL 与临时 SQLite 数据，不读取真实用户会话。覆盖路径发现、跨平台默认目录、JSONL 增量合并、工具与推理过滤、上下文替换消息过滤、只读 SQLite URI、原始时间戳保留、缺失时间不伪造、损坏输入统计和 Windsurf 不发现。

```bash
python3 -m unittest -v tests/test_editors.py
```

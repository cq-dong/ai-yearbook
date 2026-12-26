# 本地记录兼容层：Kimi CLI、Qwen Code、GitHub Copilot CLI、Pi、OpenClaw

`scripts/extra.py` 只依赖 Python 3.9+ 标准库，仅扫描指定目录下已知的会话位置，不读取凭证。调用方传入一个模拟或真实的主目录：

```python
from pathlib import Path
from collections import Counter
from extra import discover, events

for source, path in discover(Path("/path/to/home")):
    for message in events(source, path, Counter()):
        ...
```

`events()` 只产出 `user` 与 `assistant` 正文。每项固定包含 `source`、`session`、`mid`、`ts`、`role`、`text`、`project`；`ts` 保留原文件的 ISO 字符串或秒/毫秒数值。没有可信时间戳的消息直接跳过，绝不使用文件修改时间补造。

## 格式与证据

| `source` | 发现路径 | 兼容格式 | 官方或一手依据 |
|---|---|---|---|
| `kimi-cli` | `~/.kimi/sessions/**/wire.jsonl` | `WireMessageRecord`：顶层 `timestamp`（秒）与 `message.type/payload`；读取 `TurnBegin`、`SteerInput` 的用户文本和 `TextPart` 助手文本 | [会话实现](https://github.com/MoonshotAI/kimi-cli/blob/main/src/kimi_cli/session.py)、[目录计算](https://github.com/MoonshotAI/kimi-cli/blob/main/src/kimi_cli/metadata.py)、[wire 文件格式](https://github.com/MoonshotAI/kimi-cli/blob/main/src/kimi_cli/wire/file.py)、[事件类型](https://github.com/MoonshotAI/kimi-cli/blob/main/src/kimi_cli/wire/types.py) |
| `qwen-code` | `~/.qwen/projects/*/chats/*.jsonl` 与旧版 `~/.qwen/tmp/*/chats/*.jsonl` | `ChatRecord` JSONL：`type`、`uuid`、`sessionId`、`timestamp`、`cwd`、`message.role/parts`；用户优先取 `systemPayload.displayText` | [存储路径](https://github.com/QwenLM/qwen-code/blob/main/packages/core/src/config/storage.ts)、[聊天记录器](https://github.com/QwenLM/qwen-code/blob/main/packages/core/src/services/chatRecordingService.ts)、[Content 构造](https://github.com/QwenLM/qwen-code/blob/main/packages/core/src/genai-compat.ts) |
| `github-copilot-cli` | `~/.copilot/session-state/*/events.jsonl` | 兼容公开样例中的 `user.message` 与 `assistant.message`：取 `data.content` 和顶层 `timestamp`；从 `session.start.data.context.cwd` 读取项目 | [GitHub Docs：本地会话目录](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/session-data)、[脱敏事件样例](https://github.com/github/copilot-cli/issues/2000)、[未稳定 API 的说明](https://github.com/github/copilot-cli/issues/3551) |
| `pi` | `~/.pi/agent/sessions/**/*.jsonl` | `session` 头加树形 `message` 条目；读取 `message.role/content`，时间戳优先条目 ISO，缺失时用嵌套毫秒值 | [Pi Session File Format](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/session-format.md) |
| `openclaw` | `~/.openclaw/agents/*/sessions/*.jsonl` | 与 Pi 同源的 `session` 头加 `message` 树；读取 `message.role/content` 和条目 `timestamp`、`cwd` | [会话类型](https://github.com/openclaw/openclaw/blob/main/src/agents/sessions/session-manager-types.ts)、[JSONL 解析](https://github.com/openclaw/openclaw/blob/main/src/agents/sessions/session-manager-jsonl.ts)、[消息字段清洗](https://github.com/openclaw/openclaw/blob/main/src/agents/sessions/session-manager-codec.ts) |

## 过滤规则

- **Kimi CLI**：`context.jsonl` 保存上下文消息但没有逐条时间戳，因此本适配器只发现并读取 `wire.jsonl`。`ToolCall`、`ToolResult`、思考块和非文本 part 全部过滤；`TextPart` 是 wire 事件，可能对应连续文本片段，不假设它天然合并成完整回答。
- **Qwen Code**：只接受 `type=user` 且 `provenance` 为空或 `real_user` 的记录，并排除通知、Cron、Agent 注入、斜杠命令等内部子类型；助手只取 `role=model/assistant` 中非 `thought` 的文本 part。系统记录、`tool_result`、函数调用与空正文均过滤。文件保留分支的原始全部消息，不额外重建活动分支。
- **GitHub Copilot CLI**：`session-state` 目录有官方文档，但 `events.jsonl` 的消息 schema 尚未被承诺为稳定公共 API。适配器只兼容公开 issue 示例中的两种消息事件，并过滤来源不是 `user` 的用户事件、空正文和仅有 `toolRequests` 的助手事件。字段改名时宁愿跳过，也不猜测结构；不读取同步账户数据或 `session-store.db`。
- **Pi / OpenClaw**：只处理 `type=message` 且 `message.role` 为 `user` 或 `assistant` 的条目。系统、`toolResult`、`custom`、`custom_message`、压缩摘要与扩展状态都不进入事件流。Pi 文档说明原始条目组成树，适配器输出文件内的原始消息节点，不将 `context_edit` 或压缩后的模型上下文误当原始历史。

## `stats` 计数

调用方传入 `collections.Counter`。成功产出计 `events`；读取失败计 `unreadable_files`；坏行计 `malformed`；缺时间戳计 `skipped_no_timestamp`；正文为空或被规则过滤计 `skipped_empty_or_filtered`；结构不完整计 `skipped_unsupported`；非消息事件计 `ignored_non_message`；未知来源计 `unsupported_sources`；成功打开文件计 `files`。

## 验证

测试只创建临时合成目录，使用 `sys.path.insert` 引入适配器，不访问真实主目录：

```bash
python3 -m unittest -v tests/test_extra.py
```

覆盖内容包括路径发现、旧版 Qwen 路径、Kimi 秒时间戳与工具事件过滤、Qwen `displayText` 优先与内部记录过滤、Copilot 项目继承与空工具消息过滤、Pi/OpenClaw 树形消息及角色过滤、坏 JSON、缺时间戳和未知来源的安全处理。

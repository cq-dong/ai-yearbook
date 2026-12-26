# 云端会话官方可得性与离线导入

核查日期：2026-12-25。本文只依据公开官方文档、官方开源仓库与离线合成夹具，未登录任何账号，未调用产品服务，也未读取本机真实会话。

## 结论

- ChatGPT、Claude、Gemini、Microsoft Copilot、Perplexity 均提供官方自助数据导出路径。入口、账号资格和导出内容差异较大，不能把“能导出”理解为完整账户迁移。
- DeepSeek 的消费端“导出所有历史对话”在公开教程中路径一致，但本次没有检索到稳定的官方帮助中心操作文。其当前 v3 导出包结构由 DeepSeek 官方开源仓库 `deepseek-ai/chat-demo` 明确给出。
- 官方导出的内容只代表当时账户、工作区、活动记录和保留策略下实际返回的数据。已删除会话、未开启活动记录的历史、工作区管理员未开放的数据、附件原件和平台未导出的字段都不能由此推断。
- `scripts/cloud.py` 只读本地文件，在内存中解压候选文件，不联网、不上传。它适配 ChatGPT、Claude、DeepSeek v3 与 classic、通用 JSON、JSONL 以及尽力识别的 CSV。

## 官方可得性

| 产品 | 官方入口与账号限制 | 可拿到 | 不能推断 |
|---|---|---|---|
| ChatGPT | 网页或移动端 `Settings > Data controls > Export data`。个人 Free、Go、Plus、Pro 及符合条件的 Edu 工作区可用。未登录不可用。Business、Enterprise、Healthcare 自助导出不可用，需要联系工作区所有者。另可走 OpenAI Privacy Portal。 | 官方称最多等待 7 天，链接收到后 24 小时失效。ZIP 包含聊天 JSON、其他账户数据、可能包含文件和资源，并带本地导出查看器。较早导出可能使用 `chat.html`。 | 导出不会恢复已删除聊天。无法推断未包含在其他工作区中的内容、被删除的历史、缺失的附件原件，以及管理员未开放的工作区数据。 |
| Claude | 网页端或 Claude Desktop 的 `Settings > Privacy > Export data`。iOS 与 Android 不能发起导出。个人用户可用。Team 或 Enterprise 需要所有者开启成员导出权限。 | 导出包含对话数据、账户用户数据，以及与账户相关的语音录音和已保存月度回顾中的部分内容。大型导出可能拆成多个 ZIP。Artifact 以链接和元数据列出。 | 不包含上传文件的原始内容。Artifact 的正文、文件、保存数据、评论和旧版本不包含在导出中。导出不能导入另一个个人 Claude 账户。无法据此恢复已删除内容或不可访问的 Artifact。 |
| DeepSeek | 消费端公开教程给出的路径为 `chat.deepseek.com` 左下头像 → 系统设置 → 数据管理 → 导出所有历史对话。下载包通常名为 `deepseek_data-日期.zip`。本次未检索到稳定的 DeepSeek 官方帮助中心操作文，消费端完整步骤仍应以登录后的页面提示为准。 | 官方 `chat-demo` 仓库定义了 `export_format_version: 3` 的 ZIP。包内包含 `manifest.json`、`chat_sessions/{session_id}.json` 和会话索引。官方 demo 说明导出覆盖全部会话树与当前分支，本地图片可附带原件，非图片附件只保留元数据，API Key 不写入导出。 | 不能从公开文档推断所有消费端套餐是否具有相同限制。非图片附件没有原件。官方归档说明还指出模型、思考签名、原工具调用 ID、用量明细和非当前分支选择等运行状态不会完整保留。已删除或未被导出的会话无法推断。 |
| Gemini | 登录同一 Google 账号后使用 Google Takeout。要拿 Gemini Apps 对话，需要同时选择 `Gemini`（用于 Gems）和 `My Activity` → `All activity data included` → `Gemini Apps`。 | 官方帮助列出 Gemini 对话、生成的媒体和上传内容会进入活动记录导出。归档通常数小时内完成，也可能需要数天。下载活动记录不会删除 Google 服务器上的记录。 | 请求与生成归档之间发生的修改可能缺失。未开启或已关闭 Gemini Apps 活动记录期间的历史、管理员限制的数据、已删除内容不能推断。官方帮助没有公布 Takeout 内对话 JSON 的稳定字段规范。 |
| Microsoft Copilot | 使用个人 Microsoft 账号登录 `account.microsoft.com/privacy`，进入 `Privacy > Empower your productivity > Copilot > Your Copilot app activity history > Copilot apps`，选择 `Export all activity history`。工作或学校账号使用另一套管理说明。 | 官方说明活动历史是用户在 Copilot 输入的内容和收到的 AI 辅助回复。导出会下载 CSV 文件。Microsoft 365 应用和 Copilot Chat 在隐私仪表板中另有独立导出项。图片导出有单独说明。 | 官方文章没有公布 CSV 列名、行粒度和跨设备去重规则。无法推断活动历史之外的内容、未导出的附件正文、工作或学校租户未开放的数据，也不能假设 CSV 可直接还原会话树。 |
| Perplexity | 账户级导出依据官方 GDPR 帮助，登录后访问账户详情页，点击 `Export my data`，随后通过邮件中的链接下载。单次会话可通过会话的 `Export` 按钮导出答案。 | 账户级导出提供邮件下载链接。单次会话导出支持 PDF、Markdown 或 DOCX，官方措辞是导出该会话的回答。 | 官方没有说明账户级下载包的文件格式、字段和覆盖边界。单会话导出针对答案，不能据此推断完整原始消息树、内部推理、工具轨迹或全部附件。 |

## 离线导入契约

入口为 `events(path: pathlib.Path, stats: collections.Counter)`，返回生成器。每条事件固定包含以下字段。

| 字段 | 约定 |
|---|---|
| `source` | 产品名，例如 `ChatGPT`、`Claude`、`DeepSeek`、`Gemini`、`Microsoft Copilot`、`Perplexity`。没有产品线索的通用文件使用 `Generic JSON`、`Generic JSONL` 或 `Generic CSV`。 |
| `session` | 源会话 ID。源没有 ID 时生成 `session-` 加 16 位 SHA-256 前缀的稳定 ID。 |
| `mid` | 源消息 ID。源没有 ID 时生成 `msg-` 加 16 位 SHA-256 前缀的稳定 ID。 |
| `ts` | 保留源提供的 ISO 字符串或 Unix 秒、毫秒数。源完全缺少可用时间时不输出无时间事件，按 `missing_ts` 统计，避免伪造时间。 |
| `role` | 只允许 `user` 或 `assistant`。 |
| `text` | 只包含用户可见文本。 |
| `project` | 源提供时保留，否则为空字符串。 |

会话 ID 缺失时使用来源、文件名或 ZIP 成员名、顺序与标题生成。消息 ID 缺失时使用会话、角色、时间和正文前缀生成。同一文件重复运行时结果稳定。该 ID 用于本地去重，不表示平台级唯一身份。

## 格式适配

| 格式 | 适配规则 | 离线验证范围 |
|---|---|---|
| ChatGPT `conversations.json` | 读取 `mapping`，从 `current_node` 沿 `parent` 回溯到根，只导出当前活跃分支。兼容 ChatGPT 导出中配对出现的 system、tool、`recipient` 工具调用、`thoughts`、`reasoning_recap` 等内部消息。 | 合成夹具覆盖活跃分支选择、废弃分支排除、system、tool、reasoning 过滤、项目字段、ZIP 内编号 `conversations-*.json`。 |
| Claude `conversations.json` | 读取 `chat_messages`。逐块解析 `content`，仅保留可见 `text` 块。`thinking`、`redacted_thinking`、`tool_use`、`tool_result` 不进入正文。 | 合成夹具覆盖多块助手消息、仅思考消息、system、tool、项目字段与 ISO 时间。未用真实账户导出验证。 |
| DeepSeek v3 ZIP | 读取 `chat_sessions/*.json`，按 `current_message_id` 与 `parent_id` 选择当前分支。只取 USER 的 `REQUEST` 和 ASSISTANT 的 `RESPONSE`。剔除 `THINK`、搜索、打开网页、查找、阅读链接、模板回复。 | 合成 ZIP 覆盖当前分支、废弃分支、思考片段、工具片段、图片成员忽略与时间解析。 |
| DeepSeek classic `conversations.json` | 兼容旧式顶层数组与 `mapping` / `current_node`，剔除 `reasoning_content`，保留 `content.parts` 中的可见文本。 | 合成夹具覆盖旧格式映射树、当前节点、思考字段与废弃分支。 |
| 通用 JSON / JSONL | 支持顶层会话数组、`conversations` / `chats` / `threads` / `sessions` 包装、`messages` 数组、单会话对象和逐行 JSONL。识别 `role`、`sender`、`author` 与常见正文键。 | 合成夹具覆盖角色过滤、thinking 块、空消息、数值毫秒时间、ISO 时间、稳定 ID、`prompt` / `response` 拆分为两条事件。 |
| CSV | 按表头识别角色、正文、会话 ID、时间、项目和 prompt/response 列。能识别文件名或表头中的 Copilot 线索。 | 仅用合成 Copilot 风格表头验证。未取得官方 CSV 字段规范，也未读取真实 Copilot 导出。 |
| 其他 JSON 型导出 | 若 Gemini Takeout、Perplexity 或未来产品导出恰好包含可识别的 `messages`、`conversations`、角色与正文结构，会走通用解析。 | 未验证 Gemini My Activity 与 Perplexity 账户级下载包的原生结构。 |

## 过滤与统计

`stats` 为调用方传入的 `collections.Counter`，只记录非零跳过原因。消息同时包含可见正文和隐藏块时，可见正文照常输出，隐藏块按实际数量累计。整条消息被跳过时，按主要原因累计一次。

| 简码 | 含义 |
|---|---|
| `system` | system、developer 或指令消息。 |
| `tool` | tool、function 角色，工具调用、工具结果、搜索或工具轨迹。 |
| `reasoning` | 思维链、thinking、thoughts、analysis 或 reasoning 字段。 |
| `context` | 模型可编辑上下文、记忆或隐藏说明。 |
| `attachment` | 非文本附件块，未混入正文。 |
| `template` | DeepSeek 服务端模板回复。 |
| `empty` | 角色可识别但没有可见正文。 |
| `unknown_role` | 无法归为 user 或 assistant 的角色。 |
| `malformed` | JSON、JSONL 行、CSV 或结构损坏。 |
| `not_chat` | 非聊天元数据或无法形成消息的结构。 |
| `unsupported` | 本地文件不是可识别格式。 |
| `missing` | 路径不存在或不可读。 |
| `missing_ts` | 消息有可见正文，但缺少消息自身的创建时间，不以会话创建或更新时间替代。 |
| `file_limit` | 非 ZIP 文件超过 `MAX_FILE_BYTES`。 |
| `zip_limit` | ZIP 条目数、总解压体积、单条目体积或压缩比触发保护阈值。 |
| `bad_zip` | ZIP 损坏、CRC 错误或无法解压。 |
| `encrypted` | 加密成员，未尝试解密。 |

## ZIP 安全

- 始终使用 `zipfile.ZipFile` 直接读取成员，不调用 `extract` 或 `extractall`，不落盘解压。
- 读取前检查条目数上限 20,000、声明总解压体积上限 2 GiB、单成员上限 256 MiB。
- 对声明体积不小于 1 MiB 的成员检查压缩比，超过 500 倍时整包按 `zip_limit` 拒绝。
- 实际读取再次限制单成员字节数，并捕获损坏压缩流、CRC 与 `zlib.error`。
- 只读取 `conversations*.json`、`chat_sessions/*.json`、JSONL、CSV 等候选成员。`manifest.json`、索引、`user.json`、账号文件、图片和 `__MACOSX` 不进入解析。
- 跳过加密成员。ZIP 中即使存在路径穿越名称也不会写入磁盘，因为实现没有解压路径。

## 适配边界

- ChatGPT、Claude、DeepSeek 的测试数据均为按公开结构手工构造的合成夹具，不包含真实私人会话。测试证明了对应字段布局的离线行为，不代表已经对每个账号的实时导出逐字段验收。
- Gemini Takeout 的官方 JSON 结构本次未确认，代码没有声称提供原生 Gemini 适配器。Perplexity 账户级导出同样没有公开字段规范，代码没有声称提供原生 Perplexity 适配器。
- Copilot CSV 适配依赖通用表头猜测。微软官方帮助确认导出类型为 CSV，但没有公布列定义，因此这条路径必须保持“尽力识别”标记。
- 思维链、工具和系统消息在入口处过滤，不写入事件正文。无法从最终可见回答反推出模型内部推理、未导出的工具参数或服务器端系统提示。

## 证据直链

- OpenAI Help Center，Exporting your ChatGPT history and data，<https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data>
- OpenAI Help Center，Exporting data from a ChatGPT Edu workspace，<https://help.openai.com/articles/20001279>
- OpenAI Privacy Portal，<https://privacy.openai.com/>
- Anthropic Help Center，Export your Claude data，<https://support.claude.com/en/articles/9450526-export-your-claude-data>
- Anthropic 帮助中心中文页，导出您的 Claude 数据，<https://support.claude.com/zh-CN/articles/9450526-%E5%AF%BC%E5%87%BA%E6%82%A8%E7%9A%84-claude-%E6%95%B0%E6%8D%AE>
- DeepSeek 官方开源仓库 `chat-demo`，历史导入导出与 v3 包结构，<https://github.com/deepseek-ai/chat-demo/blob/main/src/services/chat/history/README.md>
- DeepSeek 官方开源仓库 `chat-demo`，v3 字段定义，<https://github.com/deepseek-ai/chat-demo/blob/main/src/services/chat/history/format.ts>
- DeepSeek 官方隐私政策，<https://cdn.deepseek.com/policies/en-UK/deepseek-privacy-policy.html>
- DeepSeek Harness 文档，导入 DeepSeek 对话，<https://deepseek-harness.github.io/deepseek-harness/guide/deepseek-chat-import>
- Google Gemini Apps Help，Download your Gemini Apps data，<https://support.google.com/gemini/answer/16920332?hl=en>
- Google Takeout，<https://takeout.google.com/>
- Google Takeout 帮助，<https://support.google.com/accounts/answer/3024190>
- Microsoft Support，Manage your Copilot activity history in the privacy dashboard，<https://support.microsoft.com/en-us/privacy/manage-your-copilot-activity-history-in-the-privacy-dashboard>
- Microsoft Privacy Dashboard，<https://account.microsoft.com/privacy>
- Perplexity Help Center，GDPR compliance at Perplexity，<https://www.perplexity.ai/help-center/en/articles/11564568-gdpr-compliance-at-perplexity>
- Perplexity Help Center，What is a Session，<https://www.perplexity.ai/help-center/en/articles/10354769-what-is-a-thread>

以上链接于 2026-12-25 核查。官方页面可能随产品更新，正式批量导入前应重新核对下载包结构。

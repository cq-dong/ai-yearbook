# 本地数据接入和统计口径

版本 1.0，2026-12-25。适用 Python 3.9+ 与 SQLite 3.25+。推荐 Python 3.14 或更高版本，带内置 zstd 支持。旧版本可使用系统的 `zstd` 可执行文件或当前环境的 `zstandard` 包。其他功能使用 Python 标准库，运行过程不发送网络请求。

## 使用

在解压后的 `ai-yearbook` 目录打开终端。无需安装 Skill 也能运行，Windows 上可将 `python3` 换成 `py -3`。

```sh
python3 scripts/yearbook.py --scan
python3 scripts/yearbook.py --year 2026 --tz +08:00 --out ../my-yearbook
```

打开 `../my-yearbook/report.html` 即可交互。可选月份、日期和小时，查看当天使用的工具、匹配的主题和小时意图分布。卡片只保留年度数字与小时分布。

- 不给 `--year` 和 `--tz` 时按系统本地日历年统计。固定时差可用 `+08:00`，需要夏令时应选择 IANA 名称，例如 `America/New_York`。缺 IANA 时区数据时可用 `local` 或 `UTC`。
- 加 `--home /backup/a --home /backup/b` 合并多个主目录镜像，替代默认主目录。仅包含本人有权处理的记录。不会主动连接其他机器。
- 加 `--root "Claude Code=/backup/.claude"` 补充指定产品根目录。可多次传入下表中的标准产品名。其目录层级要与原路径一致。只读备份时加 `--no-local`。
- 加 `--import "/path/to/export.zip"` 导入云端导出，可重复。仅看云端时加 `--no-local`。示例和限制见 [云端说明](cloud.md)。导入日常聊天时，其中非编程问题也会计入。
- `--html-only` 只生成 HTML。重复生成时换一个输出目录，或确认覆盖本工具的同名产物后加 `--force`。不会清理其他旧文件。对外分发只打包程序目录。

## 默认发现范围

`~` 指当前账户主目录。只扫描已知路径，跳过历史备份目录、无关工作区和其他用户账号。文件存在只证明找到了候选输入。平台、版本或清理策略不同，保留内容会有差异。

| 客户端 | 默认位置 | 采集与验证边界 |
|---|---|---|
| Codex | `~/.codex/{sessions,archived_sessions}/**/rollout-*.jsonl[.zst]` | 实际文件验证。每文件优先 `item_completed.UserMessage`，其次 `user_message`，最后回退用户 `response_item`。不叠加三套镜像。跳过明确的 subagent、guardian、自动化、非交互 exec 记录，可能漏掉人工发起的批处理。 |
| Claude Code | `~/.claude/projects/*/*.jsonl` | 实际文件验证。读取顶层用户消息，排除子目录、旁支标记、工具回调、摘要和元消息。见 [Claude Code 会话机制](https://code.claude.com/docs/en/how-claude-code-works)。 |
| DeepSeek Harness | `~/.dsh/sessions/**/session*.jsonl[.zstd]` 和 `~/.dsh/profiles/*/sessions` | 实际 v4 记录验证。读取 `user/message` 用户输入，排除有代理深度、上下文注入和机器人标记的消息。与 DeepSeek 网页账号分开。 |
| OpenCode | `~/.local/share/opencode/opencode.db`，旧版 `storage/message`、`storage/part` | 新版 `session_message` 实际文件验证，旧版 `message`、`part` 用合成数据验证。只读查询。见 [官方存储说明](https://opencode.ai/docs/troubleshooting/)。 |
| 豆包工作、千问工作台 | 限定的工作区会话文件 | 实验性识别。只有虚构样本测试。详见[工作助手](work-clients.md)。 |
| WorkBuddy、CodeBuddy | `~/.workbuddy/projects/*/*.jsonl`、`~/.codebuddy/projects/*/*.jsonl` | WorkBuddy 实际文件验证。取 `user_query` 和用户文字。CodeBuddy 仅兼容同结构，未验证其他存储版本。 |
| QoderWork、Qoder | `~/.qoderwork/projects/*/*.jsonl`、`~/.qoder/projects/*/*.jsonl` | QoderWork 实际文件验证。Qoder 仅兼容同结构。 |
| MiniMax Code | `~/.minimax/v2/sessions/**/messages.jsonl` | 根据[公开格式分析](https://vshulcz.github.io/deja-vu/registry/mcode.html)构造样例，优先取真实输入字段或 UTF-16 范围。未恢复已移入快照的历史。 |
| Gemini CLI | `~/.gemini/tmp/*/chats/session-*.json` 和逐行 JSON | 合成数据验证。见 [官方会话文档](https://geminicli.com/docs/cli/session-management/)。 |
| Cursor、VS Code Copilot、Cline、Roo Code | macOS Application Support、Linux .config、Windows AppData/Roaming 下的编辑器目录 | 合成样例验证。[详细表结构及限制](editors.md)。Windsurf Cascade 原生存储未接入。 |
| Kimi CLI、Qwen Code、GitHub Copilot CLI、Pi、OpenClaw | 各自的本地会话目录 | 合成样例验证。[路径和字段](extra.md)。 |

默认同时识别 `CODEX_HOME`、`CLAUDE_CONFIG_DIR`、`DSH_HOME`、`MINIMAX_DATA_DIR`、`XDG_DATA_HOME`、`OPENCODE_DB`。覆盖环境变量的路径与默认路径都会检查，按解析后的文件路径去重。OpenCode 的 `--root` 可直接指向数据库文件。

Workspace 一词可能表示编辑器工作区或独立产品。已覆盖上述编辑器工作区。没有匹配格式的客户端，可把已有数据整理成每行一个用户事件的 UTF-8 JSONL 再传给 `--import`。例如以下两行可直接存为 `sample.jsonl`。

```jsonl
{"source":"Workspace","session":"one","mid":"m1","ts":"2026-02-18T09:10:00+08:00","role":"user","text":"如何给 Python 项目增加测试？"}
{"source":"Workspace","session":"one","mid":"m2","ts":"2026-02-18T09:20:00+08:00","role":"user","text":"只改测试文件，验证 SQLite 查询。"}
```

来源名称使用固定列表，其他名称统一显示为“通用导入”。用稳定的 session 和 mid 辨认会话与消息。同一批多机导出尽量保留原始 ID。没有会话 ID 的文件可能被合并为一个会话。

## 数据质量与隐私

1. 只计有文字的用户消息，短回复也计入。不会把助手回答、工具返回、推理、图像或文件内容当作个人提问。支持的消息模板按规则拆开。无法确认所有无标记的用户消息都来自人工输入。客户端里使用另一家模型时仍按客户端统计。
2. 将带偏移的 ISO 时间、Unix 秒或毫秒转换到选定时区后再按年筛选。缺失、无时区或无效的时间不计入。对于有外部迁移登记的 Codex 会话，距离导入会话创建时刻前后不足 60 秒的消息标记为 `migration_time`，避免把批量写入时刻当成原始活动。这也可能漏掉导入后立刻发送的真实提问。
3. 同来源、会话、消息 ID 精确去重。缺 ID 时匹配会话、毫秒时间与文字。跨会话按同毫秒同文去重，跨来源还要求至少 16 个字符。保留不同时间的重复短指令。不同电脑的时钟偏差和缺失 ID 可能造成重复，极少数同时发送的同文也可能合并。
4. `events` 仅保存编号、来源、时间、分类特征和重复关系，`turns` 视图排除重复行。会话与工作区编号在每次生成时重新分配。文本指纹只用于进程内去重。SQL 查询在 [yearbook.sql](../sql/yearbook.sql)，视图定义在 [schema.sql](../sql/schema.sql)。所有视图对本次选定的年份生效。
5. 问题长度在剔除围栏代码、链接和部分堆栈后计算，只看开头 16,000 字符，清理后截到 2,000 字符。按月用中位数。包含至少 20 条提问和 3 个活跃日的首尾月份才自动比较。词表在 [features.py](../scripts/features.py)。意图按调试、测试、部署、设计、调研、文档、开发、跟进顺序首个匹配，未匹配单列。主题可多选。结果只表示文字特征。
6. `audit` 里文件数、内部块数、消息数属于不同单位，不能相加。来源有文件却没有提问时，先查支持的格式、年份、角色、时间和压缩支持。稀疏数据、已清理的日志、分叉与自动化都会影响趋势。相邻两次提问在 20 分钟内才计作同一段，不换算工时。
7. 输出中不保留原文、真实会话 ID 或项目路径。SQLite 仍有精确毫秒时间，HTML 与 JSON 有日期、小时和主题组合。它们适合本人核对。向他人展示前检查活动规律是否敏感。工具包和个人数据应分开存放。

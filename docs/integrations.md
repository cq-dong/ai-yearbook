# 让自建助手接入 AI Yearbook

能加载 Skill 的本地宿主可直接指向 [SKILL.md](../skills/ai-yearbook/SKILL.md)。OpenAPI 规范用于描述接口，本身没有执行本机脚本或读取会话的能力。OpenAI 兼容接口也不保证提供历史。这里通过**自有应用已经保存、已获授权的消息**接入。不需要 API Key，不启动 HTTP 服务。

## 最短路线

把应用的可见对话按时间导出为 UTF-8 JSONL，每条消息一行。下面三行就是可用文件。不要保存请求头、密钥、工具输出、系统消息或隐藏推理。

```jsonl
{"session_id":"garden-1","role":"user","timestamp":"2025-05-03T21:00:00+08:00","content":"做个浇花提醒页，只显示上次浇水时间。","project":"plant"}
{"session_id":"garden-1","role":"assistant","timestamp":"2025-05-03T21:00:15+08:00","content":"要加个一键打卡吗？","project":"plant"}
{"session_id":"garden-1","role":"user","timestamp":"2025-05-03T21:01:00+08:00","content":"算了我用纸记。","project":"plant"}
```

必填字段为字符串 `session_id`、`role`、带时区的 `timestamp` 和纯文本 `content`。只处理 user 和 assistant。可选 `id` 是会话内唯一的消息编号，`project` 是稳定的工作区别名，`source` 是客户端名。跨客户端请保持会话 ID 唯一。已识别的名称参见 [适配器](../skills/ai-yearbook/scripts/transcript.py)，未识别名称统一显示为「API 客户端」。

在仓库根目录先跑完整的虚构示例。替换文件、年份、时区即可处理自己的导出。以下参数只读取指定文件，不会扫描主目录。

```sh
python3 skills/ai-yearbook/scripts/replay.py --transcript examples/rooftop/conversations.jsonl --year 2025 --tz Asia/Shanghai --out ../yearbook-stats
```

需要完整编排时，告诉能执行命令的助手：

> 使用 ai-yearbook。数据来源只用 --transcript 指定的这个文件。年份和时区按我的记录选择，不读其他本机目录。按完整 C 版流程分批阅读并写出私有 HTML。

若已有 ChatGPT 或 Claude 等官方导出包，可尝试 `--no-local --import`。这是另一条适配路径，部分格式只取用户侧消息。详见 [云端导出](../skills/ai-yearbook/references/cloud.md)。标准输入格式不能恢复缺失的历史、附件或 token 记录。

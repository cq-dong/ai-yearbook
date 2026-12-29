# 把工作助手放进同一本年报

从 Skill 根目录运行。先用 `python3 scripts/replay.py --scan` 确认候选文件，准备完成后再核对实际保留的用户消息、配对回复与跳过项。扫描数不能代表可用会话数。各产品的云端、移动端和桌面端可能保存不同的内容。脚本不会登录账号，不提取浏览器凭据，也不扫描附件。

## 自动发现

| 来源 | 在主目录下尝试的相对路径 | 覆盖边界 |
|---|---|---|
| WorkBuddy | `.workbuddy/projects/*/*.jsonl` | 在本机日志读到双方文字。排除嵌套子任务。 |
| 豆包工作 | `Doubao/chats/日期/会话/`、`.doubao/chats/日期/会话/`、`.doubao/agent_mode/workspace/.sessions/*/trajectory.jsonl` | 实验性。日期为 YYYY-MM-DD 或 YYYYMMDD。 |
| 千问工作台 | `.qwenwork` 或 `.qwenworkcn` 下的 `chats/`、`projects/*/chats/`、`tmp/*/chats/` | 实验性。尝试聊天文件或会话目录。 |
| Qwen Code | `.qwen/projects/*/chats/*.jsonl`、`.qwen/tmp/*/chats/*.jsonl` | 与工作台分开统计，按支持的格式读取用户输入和可见助手文本。 |

两个工作台及 Qwen Code 都只用虚构样本测试过。工作台会话目录仅尝试 chat、messages、conversation、session、history、transcript、trajectory 或与会话同名的 JSON / JSONL。识别带时间的 user / assistant 文本，跳过无法识别的角色和时间。不按文件修改时间推算。找不到或版本不同，请改用本人导出。

## 指定文件

使用自己有权处理的 UTF-8 JSON 或 JSONL。每条消息保留角色、可见正文和带时区的时间。也支持 Unix 秒或毫秒、分会话的 messages 数组，以及常见的 question / answer、query / response 字段。下面是虚构示例。

```json
{"conversations":[{"id":"window","messages":[
  {"role":"user","timestamp":"2025-05-03T09:30:00+08:00","content":"海报上能留一小块空白吗？"},
  {"role":"assistant","timestamp":"2025-05-03T09:30:15+08:00","content":"留给观众自己写片名，好吗？"}
]}]}
```

把下列路径换成自己的文件。目标文件的父目录应当已存在。每份文件独立编号，同一段对话请保存在同一文件内。转换后的 JSONL 仍是私密文件。核对 user、assistant 和 invalid_time 计数，跳过数异常时先检查源格式。只有提问就只分析提问，时间无法确认就不做时间推断。

```sh
python3 scripts/client_export.py --client doubao-work --input ../doubao.json --out ../doubao-turns.jsonl
python3 scripts/client_export.py --client qwen-workbench --input ../qwen.json --out ../qwen-turns.jsonl
python3 scripts/replay.py --transcript ../doubao-turns.jsonl --transcript ../qwen-turns.jsonl --year 2025 --tz Asia/Shanghai --prepare ../private-book --full-read
```

WorkBuddy 对应 `--client workbuddy`。最后一条命令只读指定文件。用户明确要求同时读取本机才加 `--with-local`。要用主目录备份代替当前电脑，加 `--with-local --home "/backup/home"`。不要重复添加已有本机副本的同一批历史，格式变化可能使重复无法识别。准备后按 [C 版流程](annual.md) 逐包阅读、撰写、核对并渲染。仅需快速统计时，将 `--prepare ../private-book --full-read` 替换为 `--out ../quick-book`。

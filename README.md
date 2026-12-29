<div align="center">

<img src="skills/ai-yearbook/assets/enter.webp" width="116" alt="戴着橙色耳机、捧着回车键的电脑猫">

# AI Yearbook · 我和 AI 的这一年

**你对 AI 说过那么多次「再短点」。它真删到只剩一个字，你又反悔了。**

把散落在不同 AI 助手里的对话，做成一本能翻、能玩、能听的中文年度回放。

戴上耳机，点「开启回放」。两分钟的原创纯音乐《再按一次回车》从第一声钢琴陪你翻起。

[**▶ 玩一遍屋顶影院**](https://cq-dong.github.io/ai-yearbook/)　·　[**↓ 下载 Skill**](https://github.com/cq-dong/ai-yearbook/releases/latest/download/ai-yearbook.zip)　·　[看看 18 张画像](https://cq-dong.github.io/ai-yearbook/portraits/)　·　[English](README.en.md)

[![Checks](https://github.com/cq-dong/ai-yearbook/actions/workflows/checks.yml/badge.svg)](https://github.com/cq-dong/ai-yearbook/actions/workflows/checks.yml)
[![Release](https://img.shields.io/github/v/release/cq-dong/ai-yearbook?color=3542bc&label=Skill)](https://github.com/cq-dong/ai-yearbook/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.9%2B-366a59)](#用命令行试一遍)
[![License](https://img.shields.io/badge/Code-MIT-f78a4c)](LICENSE)

<a href="https://cq-dong.github.io/ai-yearbook/"><img src="docs/media/rooftop.gif" width="920" alt="第二页互动实录。点风扇把邀请文案吹成一个楼字，再把吹走的上字拖回来"></a>

<sub>虚构对话演示 · 第 2 页连按三次风扇，捡回「上」字。第 6 页试着给猫发一张电影票。</sub>

</div>

## 哪一句话，一看就知道是你？

有人找 AI 改了一个屋顶电影院的报名按钮。

> 立即报名参加露天电影放映活动 → 来屋顶看电影 → 上楼 → 楼<br>
> **「等一下，这样看着像在卖楼。还是用上楼。」**

年底，这个人又说「再短点」，这次却补了一句，**「只能删字，不能缩小字号。」**

两句话隔了十个月。把它们放在一起，才看得出他想给谁省事。

这就是 AI Yearbook 想做的事。先读回一句口头禅的上文，再把不同月份、不同助手里的选择放到一起。你可以点开原话，看看这段总结有没有说中。

<table>
<tr>
<td width="33%"><img src="docs/media/cover.webp" alt="天台的风吹掉一个字，年报封面"></td>
<td width="33%"><img src="docs/media/ticket.webp" alt="亲手给猫盖章的电影票"></td>
<td width="33%"><img src="docs/media/standards.webp" alt="两次修改之间，字号成了不能动的条件"></td>
</tr>
<tr><td align="center">一句原话开场</td><td align="center">把当时的选择再做一次</td><td align="center">翻到后来，标准变了</td></tr>
</table>

**演示用的是 48 条虚构输入和 8 条助手回复。** [看它读了什么](examples/rooftop/conversations.jsonl) · [看它怎么编排](examples/rooftop/story.json) · [下载离线演示](https://github.com/cq-dong/ai-yearbook/releases/latest/download/rooftop.html)

## 让你的助手做一份

在能读取本地文件、运行 Python 的编程助手里，复制下面这段话。想看往年，把「今年」换成具体年份。

```text
请从 https://github.com/cq-dong/ai-yearbook 读取 skills/ai-yearbook/SKILL.md，
按它的流程给我做一份今年的 AI 年度回放。先只扫描来源，告诉我能读到哪些记录。
我确认范围后，再分批读可用的双方对话，做完整 C 版。
找一句最像我的口头禅、一次我改变主意的来回、一条换了项目也没变的要求。
给我可以离线打开的 HTML。不要发布我的原话或报告。
```

<details>
<summary><strong>不方便访问 GitHub？下载 ZIP，手动放进客户端。</strong></summary>

下载 [ai-yearbook.zip](https://github.com/cq-dong/ai-yearbook/releases/latest/download/ai-yearbook.zip)，解压后把内含的整个 `ai-yearbook` 目录复制到下表的父目录。确认最终路径以 `ai-yearbook/SKILL.md` 结尾。也可以直接把解压后的路径交给助手。

</details>

### 安装到常用客户端

```sh
git clone --depth 1 https://github.com/cq-dong/ai-yearbook.git
cd ai-yearbook
python3 tools/install.py --target codex
```

最后一行按需要选一个目标。安装器只复制白名单内的文件，不读取历史，不覆盖已安装版本。可加 `--dry-run` 预览目录。Windows 可将 `python3` 换为 `py -3`。

| 客户端 | 安装参数 | 默认父目录 | 新会话里怎么说 |
|---|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | `--target codex` | `~/.agents/skills/` | `用 $ai-yearbook 做今年的回放` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `--target claude` | `~/.claude/skills/` | `/ai-yearbook` |
| [OpenCode](https://opencode.ai/docs/skills/) | `--target opencode` | `~/.config/opencode/skills/` | `加载 ai-yearbook，做我的年度回放` |
| [DeepSeek Harness](https://deepseek-harness.github.io/deepseek-harness/reference/subsystems/skills) | `--target dsh` | `~/.dsh/skills/` | `请使用 ai-yearbook 回顾这一年` |

有些客户端会同时发现共享目录。已能找到时无需重复安装。自定义路径可用 `python3 tools/install.py --into "/你的/skills目录"`。使用自建助手、OpenAI 兼容接口或 OpenAPI 应用，可按 [JSONL 接入示例](docs/integrations.md) 导入自己的历史。

> [!IMPORTANT]
> **本地统计与模型阅读有不同的隐私边界。** Python 采集和渲染脚本在本地运行。完整回放需要当前助手阅读经规则脱敏的正文，使用云模型时文本可能进入其服务。脱敏会有遗漏。工作目录和完整 HTML 请留给自己，分享前检查海报。可先选一份备份，或只用不调用模型的统计模式。[隐私说明](PRIVACY.md)

## 白天在 WorkBuddy 改稿，晚上又去千问追问？

你可以在一个助手里做整本年报。它会把不同来源的会话放在同一条时间线上。只有找得到原话的地方，才会讲你如何把一件事交给下一位助手。

| 对话来自哪里 | 能读什么 | 验证范围 |
|---|---|---|
| WorkBuddy | 本机项目会话、指定导出的双方文字 | 本机日志实测，导入用虚构样本测试 |
| 豆包工作 | 尝试识别工作区会话，也可指定 JSON / JSONL | 实验性，虚构样本测试 |
| 千问工作台（QwenWork） | 尝试识别本地聊天文件，也可指定 JSON / JSONL | 实验性，虚构样本测试 |
| Qwen Code | 新旧聊天目录中的提问与可见回复，单独统计 | 虚构样本测试 |

**试试直接这样说**

> 用 ai-yearbook 先看看这台电脑能读到哪些助手。把我指定的豆包工作、千问导出和本机记录一起做成年报。挑一次我让 AI 重来的经历，翻回当时的原话。没有的记录告诉我，别帮我编。

[导出格式、合并命令与覆盖限制](skills/ai-yearbook/references/work-clients.md) · [更多客户端](skills/ai-yearbook/references/local.md)

## 三月忙着画原型，七月怎么开始测录音了？

翻开「这一年在忙什么」，先看几段有来龙去脉的经历，再点月份回到当时的对话。同一个项目从设计走到试用、两个项目一起推进、搁了一阵又捡起来，都可以出现在同一本年报里。

在[屋顶影院演示](https://cq-dong.github.io/ai-yearbook/)里，试着点开「逐月回看」。五月聊的竟然是浇花。切到六月，才知道屋顶下雨时，怎么写通知才能让邻居少跑一趟。

完整 C 版会把每个月的例子和当时的提问对上。月历里的占比按用户输入计算，不能拿来当工时。没有记录的月份留白。只读到一个月时，不推断全年变化。[查看分析流程](skills/ai-yearbook/references/journey.md)

## 你会翻到什么？

| 一年里的线索 | 回放怎么讲 |
|---|---|
| 「继续」之前，AI 说了什么？ | 把最常用的短句做成能按的键，翻回一次真正的来回。 |
| 你把哪些工作交给了 AI？ | 比较同样长的时间段，把任务、交付物、活跃天数放在一起看。 |
| 换了助手，什么没变？ | 找跨客户端被再次用到的交接原话。只聊过同一主题时不算交接。 |
| 谁改变了谁的主意？ | 还原一次你采纳、改写或否决建议的过程。缺少回复就只讲能确认的部分。 |
| 哪个小时最容易冒出点子？ | 拨动表盘，划过日期波形，看看那个时间的输入数和关键词。 |

章节按材料展开，不限定总页数。视觉和转场保持统一，助手可根据真实经历另写小互动。演示里的风扇和猫票是为屋顶电影院写的。记录里没有类似故事时，就让它讲别的。

<table>
<tr>
<td width="31%"><img src="docs/media/card.webp" alt="晚风剪辑师海报，可另存 PNG"></td>
<td>

### 你还有哪几面？

<img src="skills/ai-yearbook/assets/portraits/review.webp" width="21%" alt="首席试用员">
<img src="skills/ai-yearbook/assets/portraits/garden.webp" width="21%" alt="灵感园丁">
<img src="skills/ai-yearbook/assets/portraits/lab.webp" width="21%" alt="实验探索者">
<img src="skills/ai-yearbook/assets/rest.webp" width="24%" alt="午夜发报员">

坚持看测试结果的「首席试用员」，每天来浇点水的「灵感园丁」，深夜还在发消息的「午夜发报员」。

Skill 内置 **18 张插画和纯音乐**，用实际记录选出 2–8 张画像，无需生图权限。最后一页能换图、看入选理由，也能导出 1080 × 1440 的纪念卡。

[翻开全部画像 ↗](https://cq-dong.github.io/ai-yearbook/portraits/)

</td>
</tr>
</table>

## 用命令行试一遍

需要 Python 3.9+、SQLite 3.25+ 和现代浏览器。以下命令从仓库根目录运行。常规历史无需安装 Python 依赖。部分平台需要时区数据，压缩历史可能需要 zstd。

```sh
# 只用内置虚构故事「林子里还有谁」，完全不读个人历史
python3 skills/ai-yearbook/scripts/replay.py --demo --out ./demo

# 只列支持的本地文件来源和数量
python3 skills/ai-yearbook/scripts/replay.py --scan

# 只统计本人本机当年记录，跳过模型阅读
python3 skills/ai-yearbook/scripts/replay.py --out ../my-yearbook
```

打开对应目录里的 `replay.html`。已经下载发布包时，也可直接运行 `python3 ai-yearbook.zip --demo --out ./demo`。**只执行脚本会得到演示或统计版**。要读对话、写故事和设计互动，请使用上面的助手流程。全文分析会消耗模型上下文和相应额度。

<details>
<summary><strong>历史放在哪里？能读云端吗？</strong></summary>

- [本机客户端](skills/ai-yearbook/references/local.md) · [编辑器与插件](skills/ai-yearbook/references/editors.md) · [更多编程助手](skills/ai-yearbook/references/extra.md)
- [本人授权的云端导出](skills/ai-yearbook/references/cloud.md) · [自建客户端与 API 导入](docs/integrations.md)。不会登录账号补抓云端记录。
- 运行 Skill 的客户端和历史来源是两回事。例如你可以在 Claude Code 里分析本机留存的 Codex 会话。不同版本的存储格式会影响覆盖，有些来源只能读到用户输入。
- 只读指定的备份主目录时使用 `--home /path/to/backup`。只读一个导出文件时使用 `--no-local --import /path/to/export.zip`。保存前请检查覆盖提示和缺失时段。

</details>

<details>
<summary><strong>复现首页样例，或给新客户端写适配器</strong></summary>

```sh
python3 tools/build_demo.py --out ./demo/rooftop.html
python3 -m unittest discover -s skills/ai-yearbook/tests
python3 tools/smoke.py
python3 tools/package.py
```

[Skill 入口](skills/ai-yearbook/SKILL.md) · [选题与证据规则](skills/ai-yearbook/references/annual.md) · [贡献指南](CONTRIBUTING.md)

</details>

**如果把你的年报做成一颗快捷键，上面会写哪几个字？** 欢迎带着一句不含隐私的答案来 [聊聊](https://github.com/cq-dong/ai-yearbook/issues/new/choose)。

代码及文档文本采用 [MIT](LICENSE)，插画与配乐可随 Skill 使用和分发，单独分发权保留。详见 [素材许可](MEDIA-LICENSE.md)。

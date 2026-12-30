<div align="center">

<img src="skills/ai-yearbook/assets/enter.webp" width="116" alt="戴着橙色耳机、捧着回车键的电脑猫">

# AI Yearbook · 我和 AI 的这一年

**你对 AI 说过那么多次「再短点」。它真删到只剩一个字，你又反悔了。**

**只装一次，把本机各个编程 Harness 的可读会话合成一份年度回放。**

在 Codex 里起的头，在 Claude Code 里改的稿，在 WorkBuddy 里追问的那一句，终于能放在一起看了。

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

## 一台电脑，一份年报

选一个能读本地文件、运行 Python 的助手，交给它下面这段话就行。**你用哪个助手启动，都会扫描同一批本机来源。** 例如从 Codex 启动，也会查找 Claude Code、OpenCode、DeepSeek Harness、WorkBuddy、豆包工作和千问等留下的记录。其他助手无需安装这个 Skill。

```text
请从 https://github.com/cq-dong/ai-yearbook 获取 skills/ai-yearbook 整个目录，按 SKILL.md 执行。
扫描这台电脑所有支持的编程 Harness，合并今年可读的会话，做一份完整的 C 版年报。
分批读对话，找出每段时间我在忙什么，同一件事怎么在不同助手之间接力，
还有哪些提问习惯变了。告诉我哪些来源只有提问，哪些记录没能读到。
生成一份可离线打开的 HTML，留在本机，不公开我的原话和报告。
```

想先看范围，可以先只说「扫描本机有哪些会话来源，先别读正文」。想回看往年，把「今年」换成具体年份。

### 一次扫描会找哪些会话？

| 本机 Harness 和编辑器 | 合并到年报里的内容 |
|---|---|
| Codex、Claude Code、OpenCode、DeepSeek Harness、WorkBuddy、QoderWork | 已用实际本地记录验证过部分格式。支持提问与可见回复。 |
| Qoder、CodeBuddy、MiniMax Code、Gemini CLI、Qwen Code、Kimi CLI、GitHub Copilot CLI、Pi、OpenClaw | 尝试读取各自保存的本地对话。通过兼容格式或虚构样本验证。 |
| Cursor、VS Code Copilot、Cline、Roo Code | 查找编辑器本地聊天库与任务文件。通过虚构样本验证。 |
| 豆包工作、千问工作台（QwenWork） | 一起扫描。实验性支持，已用虚构样本验证，格式不同可补充本人导出。 |

同一条时间线里保留来源名称，方便比较分工和查回原话。一个项目换了助手，只有对话里有交接证据才会把两段故事连起来。工作台和命令行工具也会保留各自的名称，例如千问工作台和 Qwen Code。

**能找到文件和能读到对话是两步。** 完整版会列出每个来源实际保留的用户输入、会话数和其中有可见回复的会话数。只有提问也能参与分析。已删除的历史、只存在云端的会话以及尚未兼容的格式可能缺失。脚本不会登录账号补抓。

[本地路径与验证范围](skills/ai-yearbook/references/local.md) · [编辑器](skills/ai-yearbook/references/editors.md) · [更多 CLI](skills/ai-yearbook/references/extra.md) · [补充导出文件](skills/ai-yearbook/references/work-clients.md) · [自建客户端与 API](docs/integrations.md)

<details>
<summary><strong>可选安装方式 · 只给负责生成年报的助手装一次</strong></summary>

下载 [ai-yearbook.zip](https://github.com/cq-dong/ai-yearbook/releases/latest/download/ai-yearbook.zip)，解压后直接让助手读取里面的 `ai-yearbook/SKILL.md`。也可以把整个文件夹放进常用助手的技能目录。

习惯命令行的话，以下示例把 Skill 装到 Codex 可发现的位置。

```sh
git clone --depth 1 https://github.com/cq-dong/ai-yearbook.git
cd ai-yearbook
python3 tools/install.py --target codex
```

`--target` 只决定文件复制到哪里。安装器提供四个目录快捷方式，也可用 `--into "/你的/skills目录"`。选一个即可。

- [Codex](https://developers.openai.com/codex/skills/) 用 `codex`，默认放在 `~/.agents/skills/`。
- [Claude Code](https://code.claude.com/docs/en/skills) 用 `claude`，默认放在 `~/.claude/skills/`。
- [OpenCode](https://opencode.ai/docs/skills/) 用 `opencode`，默认放在 `~/.config/opencode/skills/`。
- [DeepSeek Harness](https://deepseek-harness.github.io/deepseek-harness/reference/subsystems/skills) 用 `dsh`，默认放在 `~/.dsh/skills/`。

安装阶段不读历史，也不会覆盖已有目录。加 `--dry-run` 可先预览。Windows 可将 `python3` 换成 `py -3`。安装后在新会话里说「用 ai-yearbook 汇总本机各个编程助手的会话，做今年的回放」。

</details>

> [!IMPORTANT]
> Python 在本机采集和渲染。制作完整回放时，助手会阅读经过规则脱敏的对话。使用云模型时文本可能进入其服务，脱敏也会有遗漏。工作目录和完整 HTML 请留给自己，分享前检查海报。可以只用指定备份，或选择不调用模型的统计模式。[隐私说明](PRIVACY.md)

## 三月忙着画原型，七月怎么开始测录音了？

翻开「这一年在忙什么」，先看几段有来龙去脉的经历，再点月份回到当时的对话。同一个项目从设计走到试用、两个项目一起推进、搁了一阵又捡起来，都可以出现在同一本年报里。

在[屋顶影院演示](https://cq-dong.github.io/ai-yearbook/)里，试着点开「逐月回看」。五月聊的竟然是浇花。切到六月，才知道屋顶下雨时，怎么写通知才能让邻居少跑一趟。

完整 C 版会把每个月的例子和当时的提问对上。月历里的占比按用户输入计算，不能拿来当工时。没有记录的月份留白。只读到一个月时，不推断全年变化。[查看分析流程](skills/ai-yearbook/references/journey.md)

## 故事是怎么选出来的？

读到「再短点」，回放会往前翻一句。你在催哪件事？助手删掉什么以后，你又让它加了回来？

1. 一边整理每月在做的事，一边记下值得重放的来回。保留前因和后续，方便回到原话核实。
2. 暂时遮住助手的名字，看你做了什么决定。说你变了，要找到不同月份里可比的两次选择。说你有个习惯，要找出不同日子里它怎样重现。只发生过一次的事，也可以凭它改变的下一步入选。
3. 让内容决定动作。可以按键揭晓下一句、拖动对照两次要求、重放时间间隔、看接力传到哪个助手，或数数某句话出现了几次。
4. 每个故事都要留下入选理由和可回查的用户原话编号。这些编辑笔记只留在工作目录里。交稿前重读整本，核查缺少上下文的口头禅、重复结论、未命名项目、时差和结尾。涉及其他智能体时须先取得本人授权，单助手也可以自行复审。

所有故事操作都可以上滑跳过。适合用一张普通卡片讲完的事，不强加游戏。[阅读约定](skills/ai-yearbook/references/reading.md) · [互动与审稿](skills/ai-yearbook/references/editor.md)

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

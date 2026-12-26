# 交互回放设计参考

每幕给用户一个能操作的东西。单击空白、滑动、滚轮和方向键都能翻页，拨表盘或按住波形时由图表接管手势。顶部可打开目录，静音也能走完故事。减少动态效果时先看峰值，再决定要不要播放。

| 观察来源 | 用在生成流程中的原则 |
|---|---|
| [网易云音乐动效设计复盘](https://www.h5anli.com/articles/201903/sjddm.html)和[国内年报画面合集](https://www.uisdc.com/2025-wrap-up-gallery) | 用键帽、跨窗口对话、便签、录音带和文件夹把抽象的消息落到用户认得出的场景。 |
| [Spotify 工程团队的特别日挑选方法](https://engineering.atspotify.com/2026/3/inside-the-archive-2025-wrapped) | 先给出从数据里发现的候选日期和消息索引，再读内容。 |
| [Duolingo 的年度风格卡](https://blog.duolingo.com/year-in-review-behind-the-scenes/) | 普通用户也应该能拿到有意思的称号。用本人的记录支撑，不编造跨人群排名。 |
| [Yelp 设计复盘](https://www.jingguodesign.com/work/year-on-yelp) | 章节按证据增减，少量数据也应能完整开场和收尾。 |
| [Agents Wrapped 示例](https://laxnz.github.io/agents-wrapped/demo.html#first) | 让图形直接响应数据。按天和小时取真实值，避免用随机占位填满波形。 |

所有插画、脚本、配乐均随 Skill 提供。不要在年报里加载外部字体、埋点或第三方媒体。模板有预览、保存、关闭、重播、静音等控件。新增页面需要复查窄屏、横屏、无用量数据、减少动态效果和只用键盘的路径。

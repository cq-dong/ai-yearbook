# 贡献一个故事，或让另一个助手也能加入

最想看到三种贡献：一个能复现的客户端格式差异，一次看走眼的总结，一种确实只有这段对话才适合的互动。请用虚构记录重现，清除个人目录、会话 ID、账号信息和原始日志。

- 添加来源时，区分用户输入、助手回答、进度、工具输出、迁移副本和子会话。至少测试一次重复、空文本和时区转换。同步更新适配说明，标明合成测试和实机检查的边界。
- 新增 Skill 内文件时更新 `tools/skill-files.txt`。构建使用白名单。不要把别人的素材、真实年报或 API 凭证提交进来。
- 基础修改先跑单元测试与安装冒烟测试。修改模板时，在窄屏和桌面试一下翻页、查看原话、静音、重播、保存海报。修改公开演示时重新构建两份 Pages 页面。只允许用仓库中明确虚构的示例。
- 提交代码与文档即同意其按本项目 MIT 条款发布。新增美术和声音请事先说明来源和授权范围。

```sh
python3 -B -m unittest discover -s skills/ai-yearbook/tests
python3 -B tools/smoke.py
python3 -B tools/build_demo.py
python3 -B tools/build_gallery.py
python3 -B tools/package.py
```

`dist/ai-yearbook.zip` 是可直接用 Python 运行的 Skill 包，`dist/SHA256SUMS` 是对应校验文件。虚构样例位于 [examples/rooftop](examples/rooftop/)。公开演示构建使用固定样本校验值，修改虚构样本时请人工重新审阅。

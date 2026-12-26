"""Closed vocabulary only. No prompt excerpts, arbitrary labels, or machine identifiers in output."""
import re
from datetime import datetime, timezone
import math

LABELS = {
    '调试修复': r'报错|失败|崩溃|故障|闪退|卡住|异常|排查|修复|修一下|修好|不工作|没反应|连不上|超时|报红|怎么回事|出错|错误|\b(?:bug|debug|fix|error|traceback|crash|failed|timeout)\b',
    '测试审查': r'单测|测试|验收|审查|评审|审计|回归|验证|复核|校验|检查|\b(?:test|tests|pytest|review|audit|verify|validate)\b',
    '部署配置': r'部署|上线|发布|运维|安装|配置|代理|网络|打包|依赖|服务端|服务器|环境变量|\b(?:deploy|setup|install|release|docker|nginx|proxy|config)\b',
    '设计重构': r'重构|架构|设计|优化|性能|可视化|界面|美化|布局|排版|动效|交互|\b(?:design|refactor|optimize|layout|ui|ux)\b',
    '调研理解': r'调研|检索|搜索|查找|查一下|查一查|研究|对比|比较|分析|为什么|区别|讲解|解释|什么意思|原理|了解|如何|怎么|能不能|可不可以|有没有|\b(?:research|why|how|what|explain|compare|find|search|investigate)\b',
    '文档表达': r'论文|报告|答辩|简历|总结|文档|文案|翻译|润色|文章|演示|汇报|笔记|摘要|\b(?:readme|docs|slides|pptx?|summarize|translate|paper)\b',
    '开发实现': r'实现|开发|生成|创建|新增|加上|添加|接入|接上|迁移|更新|修改|改成|写一|做一|帮我做|帮我写|搭建|编写|构建|自动化|脚本|代码|功能|\b(?:implement|build|add|create|make|write|change|code|generate|update)\b',
    '简短跟进': r'^(?:继续.{0,6}|好的?|行|可以|开始|确认|同意|执行|收到|嗯+|是的?|再来|下一步|怎么样了|进度如何|然后呢|ok(?:ay)?|yes|go ahead|continue|next|proceed|go on)[！!。？?.\s]*$',
}
TERMS = {
    'Python': r'\bpython[23]?\b|\.py\b|\bpytest\b', 'SQL': r'\b(?:sqlite3?|mysql|sql|postgres(?:ql)?|duckdb)\b|数据库',
    'Web 前端': r'前端|网页|\b(?:html5?|css|react|javascript|typescript|vue|next\.js)\b',
    '移动开发': r'安卓|真机|手机端|移动端|\b(?:apk|android|ios|swift|kotlin|adb|flutter)\b',
    '版本协作': r'分支|仓库|合并请求|\b(?:git|github|gitlab|commit|pull request|merge|rebase|branch)\b',
    '服务与网络': r'服务器|部署|代理|网络|\b(?:vps|ssh|nginx|http|docker|kubernetes|linux|cloud)\b',
    '智能体': r'智能体|子代理|\b(?:agents?|mcp|skills?|codex|claude code|opencode)\b',
    '模型与推理': r'大模型|模型|推理|微调|训练|\b(?:llm|gpt|deepseek|gemini|claude|qwen|lora)\b',
    '数据分析': r'统计|量化|指标|数据集|回测|可视化|数据分析|\b(?:pandas|dataset|backtest|benchmark)\b',
    '设计与媒体': r'图片|音频|视频|动效|海报|动画|界面|交互设计|配色|字体|\b(?:ui|ux|figma|blender|video|image|audio)\b',
    '研究与写作': r'论文|报告|答辩|文档|文献|审稿|实验|投稿|\b(?:paper|latex|markdown|research|arxiv)\b',
    '自动化': r'自动化|定时|监控|巡检|自动执行|自动运行|\b(?:cron|automation|automate|workflow|pipeline|ci/cd)\b',
}
LABELS = {k: re.compile(v, re.I) for k, v in LABELS.items()}
TERMS = {k: re.compile(v, re.I) for k, v in TERMS.items()}
LIMITS = re.compile(
    r'不要|不得|禁止|不能|只读|仅限|必须|至少|至多|最多|不超过|只允许|只用|只做|保持|别改|不改|确保|限制|要求|\b(?:only|must|never|without|avoid|do not|don.t|at least|at most)\b', re.I)
CHECK = re.compile(
    r'验收|实测|单测|测试|核实|复核|证据|验证|校验|检查|对照|回归|跑通|跑一遍|\b(?:test(?:s|ing)?|verify|validation|validate|check|reproduce|pytest|assert|evidence)\b', re.I)
META = re.compile(
    r'^(?:# AGENTS\.md instructions|<(/?)(?:environment_context|turn_aborted|subagent_notification|task-notification|teammate-message|local-command|command-name|command-message|realtime_delegation|goal_round|send_user_message_question_reply|external_codex_apps|in-app-browser-context|cb_summary|system-reminder|system_instruction|tool_result|permissions instructions|ide_opened_file|session_context)|\[Request interrupted|This session is being continued|You are (?:an? )?(?:automated|subagent)|\[cron:|Automation:|<automation_context|<session-start-hook)', re.I)
WRAPPER = re.compile(
    r'<(system-reminder|ide_selection|ide_opened_file|environment_context|user_info|additional_data)(?:\s[^>]*)?>.*?</\1>', re.I | re.S)
QUERY = re.compile(r'<user_query\s*>(.*?)</user_query>', re.I | re.S)
AUTO = re.compile(
    r'^(?:Another Claude session sent a |[─-]{3,}\s*From:\s*ORCA_SESSION_ID|The conversation so far \(oldest|## Team Governance|The team instructions for this|\[Orca:|[A-Z0-9]+-(?:IN|OUT)-[a-f0-9_-]{6,}|## Current Task Board Summary|## New Messages\s*$|You are a memory|\[Automated |<scheduled-task|\[System Message\])', re.I)


def clean(text, src):
    if not isinstance(text, str):
        return ''
    s = text.strip()
    if s.startswith('## New Messages'):
        # Some team clients combine inbox notifications and a task-board snapshot.
        first = s.split('\n## ', 1)[0]
        s = '\n'.join(re.findall(
            r'(?ms)^- From `user`(?: \([^)\n]+\)| \[[^\]\n]+\])?:\s*(.*?)(?=\n- From `|\Z)', first)).strip()
    if s.startswith('# Files mentioned by the user:') and '## My request for Codex:' in s:
        s = s.split('## My request for Codex:', 1)[1].strip()
    if AUTO.match(s):
        return ''
    if src in ('WorkBuddy', 'CodeBuddy', 'Cursor') and '<user_query' in s:
        m = QUERY.search(s)
        if m:
            s = m[1]
    s = WRAPPER.sub(' ', s).strip()
    if s.startswith('# Context from my IDE') and '## My request for Codex:' in s:
        s = s.split('## My request for Codex:', 1)[1].strip()
    if not s or META.match(s):
        return ''
    return s


def features(s):
    # Restrict classification to prose. A pasted stack trace cannot dominate the median.
    part = s[:16000]
    part = re.sub(r'```[\s\S]*?(?:```|$)|https?://\S+', ' ', part)
    part = re.sub(r'(?m)^\s*(?:at [\w.$]+\(|File "|\{[" ]|\[\d{4}-\d\d-).*$', ' ', part)
    part = ' '.join(part.split())[:2000]
    intent = next((k for k, r in LABELS.items() if r.search(part)), '未分类')
    return intent, len(part), int(bool(LIMITS.search(part))), int(bool(CHECK.search(part))), [k for k, r in TERMS.items() if r.search(part)]


def when(value, zone):
    if isinstance(value, bool):
        raise ValueError()
    if isinstance(value, str) and not re.fullmatch(r'\d+(?:\.\d+)?', value.strip()):
        d = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if not d.tzinfo:
            raise ValueError('Missing offset')
        seconds = d.timestamp()
    else:
        seconds = float(value)
        if not math.isfinite(seconds):
            raise ValueError()
        if seconds >= 1e17:
            seconds /= 1e9
        elif seconds >= 1e14:
            seconds /= 1e6
        elif seconds >= 1e11:
            seconds /= 1e3
    return round(seconds*1000), datetime.fromtimestamp(seconds, timezone.utc).astimezone(zone)

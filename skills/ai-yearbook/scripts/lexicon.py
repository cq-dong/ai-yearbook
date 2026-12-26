"""Only public labels and counts leave this module. No arbitrary snippets in the clouds."""
import re
import statistics
from collections import Counter,defaultdict
from features import LIMITS,CHECK

LABELS = """原型 需求 方案 交互 页面 进度 布局 体验 按钮 字体 尺寸 设计 颜色 界面 动效 动画 录音 转写 音频 剪辑 视频 配乐 素材 图片 海报 截图 识别 语音 讲解 真机 手机 应用 前端 后端 网页 接口 文档 会议 教学 学生 课堂 试点 数学 题目 题库 课程 公式 知识点 笔记 作业 实验 模型 论文 数据集 数据库 报告 结果 分析 对比 证据 复核 校验 验收 检查 测试 调试 修复 更新 优化 实现 开发 回归 反馈 效果 记忆 助手 智能体 子智能体 并发 并行 脚本 工具 插件 终端 仓库 代码 目录 环境 配置 运行 训练 部署 发布 下载 服务器 网络 自动化 任务 调研 搜索 资料 规划 计划 整理 调整 生成 继续 进展 汇报 为什么 怎么样 处理 改成 对话 窗口 会话 功能 复现 版本 执行 备份 排查 权限 提示词 提醒 故事 文字 程序 声音 鸟叫 咳嗽 小朋友 答案 猜谜 词条 再听一次""".split()
LATIN='Python SQL JavaScript Rust React CSS HTML GitHub App API Agent MCP Skill Codex Claude DeepSeek Android iOS Linux Demo Docker UI'.split()
VOCAB={w.lower():w for w in LABELS+LATIN}
WORDS=re.compile('|'.join(sorted(LABELS,key=len,reverse=True))+r'|(?<![a-z0-9])(?:'+'|'.join(LATIN)+r')(?![a-z0-9])',re.I)
REGISTER={
    '提出疑问':re.compile(r'[？?]|为什么|怎么|如何|是不是|有没有|能否|能不能|可不可以|吗[啊呀呢吧]?[。！! ]*$',re.I),
    '征询建议':re.compile(r'你觉得|你认为|你怎么看|你推荐|有何建议|有什么建议|你建议|what do you think|would you recommend',re.I),
    '说明限制':LIMITS,
    '要求核验':CHECK,
    '交给 AI 决定':re.compile(r'你(?:自己|自行|来)(?:决定|判断|处理|安排|定)|你看着办|自行决定|按(?:照)?你(?:的)?推荐|you decide|your discretion',re.I),
    '追问进度':re.compile(r'怎么样了|做完了吗|做好了吗|处理完了|进展如何|进度如何|汇报一下|any updates?',re.I),
}


def clean_line(s):
    s=re.sub(r'[\x60]{3}[\s\S]*?(?:[\x60]{3}|$)|https?://\S+', ' ',s[:16000])
    return ' '.join(s.split())[:2000]


def terms(s):
    part=clean_line(s)
    return [sorted({VOCAB[m.group().lower()] for m in WORDS.finditer(part) if m.group().lower() in VOCAB}),
            [k for k,pat in REGISTER.items() if pat.search(part)]]


def compute(db,signals,wave):
    day=defaultdict(Counter)
    hours=[Counter() for i in range(24)]
    styles=defaultdict(Counter)
    lengths=defaultdict(list)
    for rid,d,h,n in db.execute('SELECT id,day,hour,chars FROM turns ORDER BY day,utc_ms,id'):
        labels,tones=signals.get(rid,([],[]))
        day[d].update(labels)
        hours[h].update(labels)
        styles[d].update(tones)
        lengths[d].append(n)
    def top(c):
        return sorted(c.items(),key=lambda x:(-x[1],x[0]))[:7]
    clouds=dict(days=[top(day[row['day']]) for row in wave],hours=list(map(top,hours)))
    dates=list(lengths)
    def period(ds):
        size=[v for d in ds for v in lengths[d]]
        scores=Counter()
        for d in ds:
            scores.update(styles[d])
        return dict(start=ds[0],end=ds[-1],n=len(size),median=statistics.median(size),
                    tones={k:scores[k] for k in REGISTER})
    width=max(1,len(dates)//3)
    style=[period(dates[:width]),period(dates[-width:])] if len(dates)>1 else []
    return clouds,style

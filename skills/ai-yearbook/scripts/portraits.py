"""Local portrait deck. Only fixed illustration IDs and public aggregate facts enter a poster."""
import base64
from collections import Counter,defaultdict
import yearbook

# id: title, ink colour, star colour, prop, caption
ROLES={
 'review':('首席试用员','#3445cf','#ffdc63','验收清单','再替下一位用它的人试一次。'),
 'scope':('问题观测员','#125b87','#ffcf64','望远镜','一个好问题，还能看见下一个。'),
 'repair':('故障修理师','#03645d','#ffdf72','扳手','把报错拆开，往里看一眼。'),
 'paint':('界面调色师','#ae3867','#fff07b','调色盘','差一点点，也值得再调一遍。'),
 'write':('文字打磨师','#86443d','#ffdc79','铅笔与稿纸','再换一个说法，像自己一点。'),
 'build':('原型搭建师','#17659a','#ceff85','积木与安全帽','先把想法拼成能用的样子。'),
 'read':('资料探路人','#5143a6','#ffc968','书与灯泡','翻过这一页，还有新的线索。'),
 'conduct':('搭子指挥家','#7237ab','#9ff5ee','指挥棒','换一个搭档，接着这一拍。'),
 'dawn':('晨间启动员','#aa481b','#fff597','闹钟与咖啡','晨光和第一批问题一起到。'),
 'garden':('灵感园丁','#25664a','#ffdf69','花洒与嫩芽','每天来一点，点子慢慢长大。'),
 'flight':('话题飞行员','#2556ba','#fff18f','纸飞机','新开一段对话，试飞一个念头。'),
 'pieces':('项目拼图师','#743c94','#ffc882','拼图','手上忙的事，慢慢拼成一幅图。'),
 'film':('影像导演','#873163','#ffe791','场记板','再来一条，这次从画面说起。'),
 'teach':('讲解设计师','#236859','#ffdb88','小黑板','走慢一步，看看哪里还没讲清。'),
 'lab':('实验探索者','#194e83','#b3f596','烧瓶','换个条件，看看结果还一样吗。'),
 'chat':('对话接力手','#b44249','#ffef87','对话气泡','一句接着一句，故事就有了下文。'),
 'enter':('灵感发起人','#3143df','#ffd051','回车键','故事从按下回车的那一刻开始。'),
 'rest':('午夜发报员','#29285e','#ffcb71','月亮与睡帽','天黑以后，想法还在亮着。'),
}
# Labels exist only in a closed local vocabulary. No text fragments are carried through.
MATCH={
 'review':('要求核验','核验类表达'), 'scope':('提出疑问','疑问表达'),
 'repair':('调试修复','排查或修复'), 'write':('文档表达','写作或文档'),
 'build':('开发实现','开发或实现'), 'read':('调研理解','调研或求解'),
 'paint':('界面 颜色 动效 字体 布局 海报 交互 UI','视觉或交互'),
 'film':('剪辑 视频 配乐 动画','视频或配乐'),
 'teach':('学生 教学 题库 讲解 课堂 课程 作业','教学或讲解'),
 'lab':('实验 数据集 训练','实验或训练')
}
def signals(db,terms):
    by=Counter();days=defaultdict(set)
    for rid,day,intent in db.execute('SELECT id,day,intent FROM turns'):
        topics,register=terms.get(rid,([],[]))
        markers={intent,*topics,*register}
        for role,(vocab,_) in MATCH.items():
            if markers.intersection(vocab.split()):
                by[role]+=1;days[role].add(day)
    return {key:[n,len(days[key])] for key,n in by.items()}

def choose(f,prefer=None,all_matches=False):
    """Rank supported observations, initially giving each facet of the year one slot."""
    count=f['total'];active=f['active'];ranked=[]
    def add(score,group,key,hint):
        ranked.append((score,group,key,hint))
    observations=f.get('portraitSignals',{})
    for key in MATCH:
        n,days=observations.get(key,(0,0))
        if n<3 or days<2:continue
        weight=min(1,n/count*5)*42+min(1,days/active)*32
        add(40+weight,'language' if key in ('scope','review') else 'focus',key,
            f'{n:,} 条输入含{MATCH[key][1]}' if key in ('scope','review') else f'{days:,} 天的对话涉及{MATCH[key][1]}')
    streak=int(f['best']['days'])
    if streak>=3:add(55+min(streak,35),'rhythm','garden',f'连续 {streak:,} 天，都有对话记录')
    if f['keys']:
        _,n,d,_=f['keys'][0]
        if n>=2 and d>=2:add(49+min(33,d),'phrase','chat',f'同一句短语，在 {d:,} 天里发了 {n:,} 次')
    tools=len(f['most_clients'][1])
    if tools>=2:add(50+min(35,8*tools),'together','conduct',f'同一天用过 {tools} 个 AI 客户端')
    projects=sum(1 for p in f['projects'] if p.get('days',0)>=2)
    if projects>=2:add(43+min(36,projects*2),'together','pieces',f'{projects} 个工作区各有多天记录')
    # Rank only a prominent time band. Never infer a user's sleep habits.
    h=f['hours'];high=max(h)
    if high>=3 and active>=2:
        if any(h[i]==high for i in (23,0,1,2,3,4)):
            add(81,'time','rest',f'深夜 23 时至次日 5 时前，发出 {sum(h[:5])+h[23]:,} 条')
        elif any(h[i]==high for i in range(5,11)):
            add(81,'time','dawn',f'清晨 5 时至 11 时前，发出 {sum(h[5:11]):,} 条')
    add(36 if f['sessions']>=3 else 9,'baseline','flight',f'在 {active:,} 天里留下 {f["sessions"]:,} 个会话')
    add(28,'baseline','enter',f'这段回放收进了 {count:,} 条输入')
    ranked.sort(key=lambda row:-row[0])
    if prefer is not None:
        if not isinstance(prefer,str) or not any(r[2]==prefer for r in ranked):
            raise ValueError('portrait 需要从这份快照的候选画像中选择。')
        ranked.sort(key=lambda row:row[2]!=prefer)
    picks=[];others=[];groups=set()
    for row in ranked:
        (others if row[1] in groups else picks).append(row)
        groups.add(row[1])
    # Backfill with the strongest remaining matches before neutral keepsakes.
    if len(picks)>2:
        bare=[r for r in picks if r[1]=='baseline' and r[2]!=prefer]
        picks=[r for r in picks if r not in bare]
        others=sorted(others+bare,key=lambda row:-row[0])
    return picks+others if all_matches else (picks+others)[:8]

def apply(data,f,prefer=None,title=None):
    # Legacy stories sometimes specified only a title.
    if title:
        named=next((key for key,role in ROLES.items() if role[0]==title),None)
        if named and prefer and prefer!=named:raise ValueError('称号和画像不匹配，请选用相应的 portrait。')
        if named:prefer=named
    chosen=choose(f,prefer)
    data['personas']=[];data['portraits']=[]
    seen=set()
    for i,(_,_,key,hint) in enumerate(chosen):
        name,base,accent,prop,caption=ROLES[key]
        name=title if title and i==0 else name
        if name in seen:continue
        seen.add(name)
        data['personas'].append([name,hint])
        data['portraits'].append(dict(id=key,base=base,accent=accent,prop=prop,line=caption))
    return data

def source(key):
    if key not in ROLES:raise ValueError('未知画像编号')
    loc='.' if key in ('enter','rest') else 'portraits'
    root=yearbook.ROOT/'assets'
    path=(root if loc=='.' else root/loc)/(key+'.webp')
    binary=path.read_bytes()
    if binary[:4]!=b'RIFF' or binary[8:12]!=b'WEBP':
        raise ValueError('请恢复随包的插图 '+key)
    return 'data:image/webp;base64,'+base64.b64encode(binary).decode('ascii')

def inline(data):
    out=dict(data)
    # Names and paths are resolved solely from the packaged allowlist.
    out['portraits']=[dict(v,src=source(v['id']) if v['id'] not in ('enter','rest') else '') for v in data.get('portraits',[])]
    return out

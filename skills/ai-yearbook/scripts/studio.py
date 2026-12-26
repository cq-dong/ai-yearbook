"""Private reading brief, evidence bindings and isolated, per-reader scenes."""
import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

ANCHORS = ('cover','words','streak','team','clock','projects','voice')
PASS = re.compile(r'交给|交接|转交|转给|接回|发给|传给|接手|移交|接着|接力|接过|接上|接到|送去|接续|交来|handoff|hand (?:over|off)|pass .{0,20}to|pick up from',re.I)
EDIT = re.compile(r'换回|还原|再短|上版|上一个|不对|还是|撤回|改成|改回|原来|最初|简短|重来|再试|先别|回到|上次|保留|instead|revert|undo',re.I)


def comparison(db,style,signals):
    """Same-client diagnostics for the same two activity periods used by the graph."""
    if len(style)!=2:
        return None
    by=defaultdict(lambda:[[],[]])
    for rid,day,source,n in db.execute('select id,day,source,chars from turns'):
        for j,w in enumerate(style):
            if w['start']<=day<=w['end']:
                by[source][j].append((n,signals.get(rid,([],[]))[1]))
    pairs=[]
    for name,segments in sorted(by.items()):
        periods=[]
        for seg in segments:
            hits=Counter(x for _,labels in seg for x in labels)
            periods.append(dict(n=len(seg),median=statistics.median(x[0] for x in seg) if seg else None,
                                tones={k:hits[k] for k in style[0]['tones']}))
        pairs.append(dict(source=name,periods=periods,comparable=min(map(len,segments))>=20))
    eligible=[x for x in pairs if x['comparable']]
    def changes(a,b):
        return {'median':b['median']-a['median'],**{k:b['tones'][k]/b['n']-a['tones'][k]/a['n'] for k in a['tones']}}
    delta=changes(*style)
    for x in eligible:
        local=changes(*x['periods'])
        x['reversals']=[k for k in delta if local[k]*delta[k]<0]
    return dict(clients=pairs,matched=len(eligible),threshold=20)


def clues(rows):
    """Suggest cuts without inferring a shared task from timestamps."""
    by=defaultdict(list)
    for r in rows:
        if r['text']:by[r['session']].append(r)
    returns=[];changes=[];bridges=[]
    for group in by.values():
        for j,r in enumerate(group):
            if j and EDIT.search(r['text']):
                changes.append([x['id'] for x in group[max(0,j-2):j+2]])
            if j and r['text']==group[0]['text'] and j>=2:
                returns.append([group[0]['id'], group[j-1]['id'],r['id']])
    recent={}
    for r in rows:
        project=r.get('project')
        if not r['text'] or project is None:continue
        p=recent.get(project)
        if p and r['source']!=p['source'] and PASS.search(p['text']+' '+r['text']):
            bridges.append([p['id'],r['id']])
        recent[project]=r
    def spaced(cuts):
        if len(cuts)<=8:return cuts
        return [cuts[i*(len(cuts)-1)//7] for i in range(8)]
    return dict(revision=spaced(changes),returning=spaced(returns),possible_transfer=spaced(bridges))


def brief(f,rows,files):
    b={k:f[k] for k in ('snapshot','year','zone','total','sessions','active','start','end','origin','partial','omitted','clients','best','keys','short_refs','moments','featured','style','comparison') if k in f}
    b['projects']=[p for p in f['projects'] if p['id'] in f['featured']]
    b['clues']=clues(rows)
    b['busy_hour']=f['hours'].index(max(f['hours']))
    b['peak_messages']=max(f['hours'])
    b['batches']=[]
    for path in files:
        group=[json.loads(l) for l in path.read_text(encoding='utf8').split('\n') if l]
        b['batches'].append(dict(file=path.name,count=len(group),readable=sum(bool(x['text']) for x in group)))
    return b


def check_read(review,groups):
    if not isinstance(review,list) or len(review)!=len(groups):
        raise ValueError(f'edition.read 应按批次顺序提供 {len(groups)} 个可读摘录编号，每批一个。')
    for i,(rid,group) in enumerate(zip(review,groups),1):
        valid={r['id'] for r in group if r['text']}
        if type(rid)!=int or rid not in (valid or {0}):
            raise ValueError(f'edition.read 第 {i} 项须来自 batch-{i:03d}.jsonl 的可读摘录。仅空批填 0。')


def editions(d,text):
    if not isinstance(d,dict) or set(d)-{'title','color','read'}:
        raise ValueError('edition 只接受 title、color、read。')
    title=text(d.get('title'),15,'edition.title',2)
    if max(map(len,title.splitlines()))>8:
        raise ValueError('edition.title 每行至多 8 字，建议 4 到 6 字。')
    color=d.get('color','#3845ce')
    if not isinstance(color,str) or not re.fullmatch('#[0-9a-fA-F]{6}',color):
        raise ValueError('edition.color 请用 #RRGGBB。')
    return dict(title=title,color=color)


def measures(f,data):
    return dict(total=f['total'],active=f['active'],sessions=f['sessions'],year=f['year'],
                streak=f['best']['days'],hour=f['hours'].index(max(f['hours'])),peak=max(f['hours']),
                **(dict(keyHits=data['keys'][0][1],keyDays=data['keys'][0][2]) if data['keys'] else {}))


def scene_refs(scene,lookup):
    if not isinstance(scene,dict) or not isinstance(scene.get('rows'),list) or not 1<=len(scene['rows'])<=5:
        raise ValueError('每幕需要 1 到 5 个有出处的片段。')
    ids=[r.get('id') if isinstance(r,dict) else None for r in scene['rows']]
    if not all(type(i)==int and i in lookup for i in ids):
        raise ValueError('引用编号必须是本次批次里的整数 id。')
    return [lookup[i] for i in ids]


def relation(scene,refs):
    value=scene.get('relation','sequence')
    if value not in ('sequence','session','relay'):
        raise ValueError('relation 只支持 sequence、session、relay。')
    if value=='session' and len({(r['source'],r['session']) for r in refs})!=1:
        raise ValueError('同一会话的引文要有相同的来源和会话编号。')
    if value=='relay':
        projects={r.get('project') for r in refs}
        if len({r['source'] for r in refs})<2 or len(projects)!=1 or None in projects:
            raise ValueError('接力必须来自同一已知工作区的不同客户端，仅时间相邻用 sequence。')
        if not any(PASS.search(str(item.get('quote',''))) for item in scene['rows']):
            raise ValueError('接力需要在引用中展示明确交接措辞。没有证据时用 sequence。')
    return value


def expand(v,metrics):
    if not isinstance(v,str):return v
    def replace(m):
        k=m[1]
        if k not in metrics:raise ValueError('找不到可代入的指标 '+k)
        return str(metrics[k])
    rest=re.sub(r'\{\{\w+\}\}','',v)
    if re.search(r'[0-9]',rest):
        raise ValueError('叙述里的数字请改用 {{total}}、{{keyHits}}、{{gap2}}、{{date1}} 等指标或改写。位置 '+v[:20])
    value=re.sub(r'\{\{(\w+)\}\}',replace,v)
    if '{{' in value or '}}' in value:raise ValueError('指标须写成 {{名称}}。')
    return value


def fields(f,refs,common):
    m=dict(common)
    for i,r in enumerate(refs,1):
        t=datetime.fromisoformat(r['time'])
        m[f'date{i}']=f'{t.month} 月 {t.day} 日'
        m[f'time{i}']=t.strftime('%H:%M')
        if i>1:
            timeline=f.get('timeline',{})
            a=timeline.get(str(refs[i-2]['id']))
            b=timeline.get(str(r['id']))
            if a is not None and b is not None and b>=a:
                m[f'gap{i}']=int((b-a+500)//1000)
    return m


class StageParser(HTMLParser):
    def __init__(self):
        super().__init__();self.controls=0
    def handle_starttag(self,tag,attrs):
        if tag in ('html','head','base','meta','iframe','link','form','object','embed','audio','video','source','a','img','image','foreignobject','scriptlet'):
            raise ValueError('自绘幕请只写离线片段，移除 '+tag)
        for key,value in attrs:
            if key in ('src','href','srcset','action','xlink:href','formaction','target','download','ping','poster'):
                raise ValueError('自绘幕不接受外部资源或跳转属性 '+key)
        if tag in ('button','input','select','details') or dict(attrs).get('role') in ('button','slider'):
            self.controls+=1


def load_stage(folder,name):
    if not folder or not isinstance(name,str) or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}\.html',name):
        raise ValueError('stage 需为同一工作目录下的英文文件名，例如 scene-1.html。')
    if not isinstance(folder,Path) and name=='field-guide.html':
        return (folder/name).read_text(encoding='utf-8')
    p=Path(folder)/name
    if p.is_symlink() or not p.is_file() or p.stat().st_size>48000:
        raise ValueError('无法读取自绘幕 '+name+'，检查文件位置、链接与 48 KB 上限。')
    raw=p.read_text(encoding='utf8')
    blocked=re.search(r'(?:https?|file|javascript|data|blob):|//[\w-]+\.[a-z]+/|@import|\b(?:parent|opener|postMessage|localStorage|sessionStorage|indexedDB|cookie|location|navigator|sendBeacon|fetch|WebSocket|XMLHttpRequest|EventSource|eval|import|Worker|SharedWorker)\s*(?:\.|\(|\[|=)|/Users/|[\w.+-]+@[\w.-]+\.[a-z]{2,}',raw,re.I)
    if blocked:
        line=raw.count('\n',0,blocked.start())+1
        raise ValueError(name+f' 第 {line} 行。只可使用本幕内容和内联代码，不使用网址、路径、存储、通信或导航。')
    parser=StageParser()
    parser.feed(raw);parser.close()
    if not parser.controls or not re.search(r'\bcuts\b',raw):
        raise ValueError(name+' 至少需要一个 button 或 input 等控件，并通过 cuts 使用本幕引用。')
    return raw


def finish(data,story,lookup,f,folder):
    if 'edition' not in story:return
    targets=set(['cover','streak','clock','team'])
    if data.get('voice'):targets.add('voice')
    if data.get('projects'):targets.add('projects')
    if data.get('keys'):targets.add('words')
    seen=set()
    for i,(sc,dest) in enumerate(zip(story['scenes'],data['scenes'])):
        after=sc.get('after',('words' if 'words' in targets else 'cover') if i==0 else ('team' if i==1 else 'clock'))
        if after not in targets:raise ValueError('插入位置不可用。当前可用 '+', '.join(sorted(targets)))
        dest['after']=after
        refs=scene_refs(sc,lookup)
        dest['relation']=relation(sc,refs)
        if sc.get('style')=='stage':
            src=load_stage(folder,sc.get('stage'))
            if src in seen:raise ValueError('不要给不同故事复制同一份自绘幕。')
            seen.add(src)
            dest['markup']=src
            dest['hint']=sc['hint']
            for n,(line,r) in enumerate(zip(dest['rows'],refs),1):
                line['source']=r['source']
                line['stamp']=r['time'][5:]
                line['gap']=fields(f,refs,{}).get('gap'+str(n))
    if not seen and 'annual' not in story:
        raise ValueError('v7 的 edition 至少需要一幕 style=stage 的独立创作。只有通用页面时删除 edition，交付时说明回退。')
    data['method']='AI 阅读可用摘录并设计专属场景。原话按选段核对，动作和旁白为本次创作。时差只表示两条引用的间隔。消息按来源留存情况计入。'
    if f.get('omitted'):data['method']+=f'有 {f["omitted"]:,} 条消息未提供正文摘录。'
    if f.get('sample'):data['method']='虚构示例，未扫描本机。'

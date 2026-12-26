"""V5 chapter payloads. Raw session keys and paths never enter a replay."""
import projects
import lexicon
import re


def collect(db,wave,signals,tokens):
    clouds,style=lexicon.compute(db,signals,wave)
    return dict(clouds=clouds,style=style,tokens=tokens,projects=projects.summarize(db))


def add(data,f):
    data['clouds']=f['clouds']
    data['tokens']=f['tokens']
    lead=f['clients'][0]
    name,count,sessions,active=lead
    tie=sum(1 for r in f['clients'] if r[1]==count)
    if len(f['clients'])==1:
        title='这一年，和你\n聊得最多的是'
        body=f'这份记录里只有一个来源。\n你们在 {active} 天里聊了 {count:,} 条。'
    elif tie>1:
        title=f'有 {tie} 位搭子\n并列第一'
        body=f'各收到 {count:,} 条消息。\n轻点名字，看看你们聊了多久。'
    else:
        title='你最常找的\nAI 搭子'
        body=f'每 100 条消息里，约有 {round(100*count/f["total"])} 条发给了它。\n你们在 {active} 天里开了 {sessions:,} 个会话。'
    data['team']=dict(by='年度 Harness · 按消息数',title=title,body=body)
    data['workspaces']=len(f['projects'])
    data['projects']=[]
    if f['projects']:
        # Keep all metric winners plus a few active directories.
        selected=[]
        for key in ('span','chars','days','n'):
            item=max(f['projects'],key=lambda x:x[key])
            if item not in selected:
                selected.append(item)
        for row in sorted(f['projects'],key=lambda x:(-x['chars'],-x['days'])):
            if len(selected)>=5:
                break
            if row not in selected:
                selected.append(row)
        for row in selected:
            public={k:v for k,v in row.items() if k not in ('examples','topics')}
            public.update(name=f"工作区 {row['id']:02d}",summary='常见话题有'+'、'.join(row['topics'])+'。' if row['topics'] else '这里只留下了这段对话的时间和字数。')
            data['projects'].append(public)
    data['style']=f['style']
    if f['style']:
        first,last=f['style']
        enough=min(first['n'],last['n'])>=20
        data['voice']=dict(by='你的说话方式',title='再读读你\n当时的口吻',
            body='把最早和最近的一段对话放在一起，\n看看你怎么提问，又怎么交代细节。' if enough else '两段记录都很短。\n这是两次取样，还看不出长期变化。')
    data['scopeDetails']='词云取自当日或该小时的用户消息，按常用词表匹配，每词每条最多计一次。Harness 偏好按用户消息数排序。'
    if f['projects']:
        data['scopeDetails']+='项目按记录中的工作目录或项目字段分组，可能包含临时目录。跨度包含首尾日期，活跃天数只算有消息的日子。'
    if f['style']:
        data['scopeDetails']+='口吻对照取最早和最近各三分之一的活跃日，向下取整、最少一天。各类表达按关键词计数，可重叠。'
    data['scopeDetails']+='字数为清理代码块、链接等后的字符数，每条最多 2,000 字。'


def edit(data,story,lookup,text,copy):
    if 'team' in story:
        raise ValueError('Harness 排行使用快照自动生成，请移除旧版 team 字段。')
    if 'voice' in story:
        v=story['voice']
        if not data['style'] or len(v.get('rows',[]))!=2:
            raise ValueError('口吻对照需有两个时段、各一条原话。')
        data['voice']=copy(v)
        excerpts=[]
        for era,item in zip(data['style'],v['rows']):
            row=lookup.get(item['id'])
            quote=text(item['quote'],38,'voice.quote')
            if not row or quote not in row['text'] or not era['start']<=row['time'][:10]<=era['end']:
                raise ValueError('口吻原话不在相应时段或无法核对。')
            excerpts.append([row['time'][5:10].replace('-','.'),quote])
        data['voice']['quotes']=excerpts
    listed={p['id']:p for p in data['projects']}
    for info in story.get('projects',[]):
        project=info['id']
        if type(project) is not int or project not in listed:
            raise ValueError('项目需使用 featured 中的编号。')
        name=text(info['name'],22,'projects.name')
        summary=text(info['summary'],52,'projects.summary')
        if re.search(r'[/\\\\@]|[0-9]{5,}',name+summary):
            raise ValueError('项目短名和描述请避免路径或个人标识。')
        refs=info.get('refs',[])
        if not refs or any(type(i) is not int or not lookup.get(i,{}).get('text') or lookup[i].get('project')!=project for i in refs):
            raise ValueError('项目描述需要该项目下可读的原文编号。')
        listed[project].update(name=name,summary=summary)
    for scene in story['scenes']:
        if 'project' in scene:
            if type(scene['project']) is not int or any(lookup.get(item['id'],{}).get('project')!=scene['project'] for item in scene['rows']):
                raise ValueError('项目故事引用了其他工作区的消息。')

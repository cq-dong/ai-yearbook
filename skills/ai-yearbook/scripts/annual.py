"""Edition C: comparisons derived from the current snapshot, per-packet reading notes, curated evidence."""
from collections import Counter,defaultdict
from datetime import date,timedelta
from statistics import median
import json,re
import dialogue,studio,journey,beats

def windows(users,f):
    from calendar import monthrange
    grouped=defaultdict(list)
    for r in users:
        grouped[int(r[4][5:7])].append(r)
    first=date.fromisoformat(f['start'])
    last=date.fromisoformat(f['end'])
    out=[]
    for m in sorted(grouped):
        if m+1 not in grouped or (m==first.month and first.day>1):
            continue
        until=min(monthrange(first.year,m)[1],monthrange(first.year,m+1)[1])
        if m+1==last.month:
            until=min(until,last.day-1)
        if until<7:
            continue
        sides=[]
        for cur in (m,m+1):
            rows=[r for r in grouped[cur] if int(r[4][8:10])<=until]
            if not rows:
                break
            by_area=defaultdict(list)
            for r in rows:
                if r[3]:
                    by_area[r[3]].append(r)
            sides.append(dict(month=cur,total=len(rows),workspaces=[
                dict(id=wid,N=len(seq),Days=len({r[4][:10] for r in seq}),
                     Share=round(100*len(seq)/len(rows),1)) for wid,seq in sorted(by_area.items())]))
        if len(sides)==2:
            out.append(dict(key='window'+str(m),until=until,sides=sides))
    return out


def portrait(f,tabs):
    u=sorted((r for r in tabs if r[5].startswith('U')),key=lambda r:r[1])
    if len(u)!=f['total']:raise ValueError('全文和统计快照用户数不匹配。')
    starts={}
    for r in u:starts.setdefault(r[0],r)
    values={'allInputs':len(u),'clientCount':len(f['clients']),'hour23':f['hours'][23],'hour00':f['hours'][0]}
    metrics={};guide={}
    def add(key,n,unit=''):
        if isinstance(n,float) and n.is_integer():n=int(n)
        values[key]=n;metrics[key]=unit
    for j,(name,count,sessions,days) in enumerate(f['clients'],1):
        add('tool'+str(j),name);add('toolN'+str(j),count,'条');add('toolS'+str(j),sessions,'次会话');add('toolD'+str(j),days,'天')
    for j,(word,n,days,_) in enumerate(f['keys'],1):
        prefix='key'+str(j)
        items=[r for r in u if r[-1]==word]
        add(prefix+'Hits',len(items),'次')
        add(prefix+'Open',sum(starts[r[0]]==r for r in items),'次')
        add(prefix+'Later',sum(starts[r[0]]!=r for r in items),'次')
        add(prefix+'Chats',len(set(r[0] for r in items)),'次会话')
        add(prefix+'Clients',len(set(r[2] for r in items)),'个客户端')
        for k,(client,*_) in enumerate(f['clients'],1):add(prefix+'Client'+str(k),sum(r[2]==client for r in items),'次')
    if len(f['style'])==2:
        first,last=f['style']
        def era(t):return 1 if t[:10]<=first['end'] else 3 if t[:10]>=last['start'] else 2
        for j in range(1,4):
            group=[r for r in u if era(r[4])==j]
            if not group:continue
            prefix='phase'+str(j)
            add(prefix+'From',group[0][4][5:10].replace('-','.'));add(prefix+'To',group[-1][4][5:10].replace('-','.'))
            add(prefix+'N',len(group),'条')
            for k,(client,*_) in enumerate(f['clients'],1):
                opening=[r for r in group if r[2]==client and starts[r[0]]==r]
                key=prefix+'Tool'+str(k)
                add(key+'N',len(opening),'次会话')
                if not opening:continue
                for p,(w,*_) in enumerate(f['keys'],1):add(key+'Key'+str(p),sum(t[-1]==w for t in opening),'次')
                lengths=f.get('openLengths',{})
                if all(t[5] in lengths for t in opening):
                    add(key+'Length',median(lengths[t[5]] for t in opening),'字')
        for client in (f.get('comparison') or {}).get('clients',[]):
            if not client['comparable']:continue
            ix=[v[0] for v in f['clients']].index(client['source'])+1
            for j,period in zip([1,3],client['periods']):
                add('phase'+str(j)+'Tool'+str(ix)+'Inputs',period['n'],'条')
                for label,n in period['tones'].items():
                    add('phase'+str(j)+'Tool'+str(ix)+label,round(100*n/period['n'],1),'%')
    # Last two calendar months, same number of complete days. No "work hours" inference.
    end=date.fromisoformat(f['end']);pm=end.replace(day=1)-timedelta(days=1)
    upper=min(end.day-1,pm.day)
    guide['months']=[]
    if upper>=7 and f['start']<=pm.replace(day=1).isoformat():
        for j,m in enumerate([pm,end],1):
            left=m.replace(day=1).isoformat();right=m.replace(day=upper).isoformat()
            group=[r for r in u if left<=r[4][:10]<=right]
            if not group:continue
            guide['months'].append([left,right])
            prefix='month'+str(j)
            add(prefix+'Name',str(m.month)+' 月');add('until',upper,'日')
            add(prefix+'N',len(group),'条')
            for p in f['projects']:
                subset=[r for r in group if r[3]==p['id']]
                key=prefix+'W'+str(p['id'])
                add(key+'N',len(subset),'条');add(key+'Other',len(group)-len(subset),'条')
                add(key+'Share',round(100*len(subset)/len(group),1),'%')
                add(key+'Days',len(set(t[4][:10] for t in subset)),'天')
    # Permit comparisons earlier in the year too. A shared day-of-month window
    # removes calendar length differences but cannot establish complete collection.
    guide['windows']=windows(u,f)
    for period in guide['windows']:
        for side in period['sides']:
            tag=period['key']+'M'+str(side['month'])
            add(tag+'N',side['total'],'条')
            for p in side['workspaces']:
                key=tag+'W'+str(p['id'])
                for field,unit in [('N','条'),('Days','天'),('Share','%')]:
                    add(key+field,p[field],unit)
        add(period['key']+'Until',period['until'],'日')
    guide['values']=values;guide['units']=metrics
    guide['sources']=[t[0] for t in f['clients']]
    guide['phrases']=[t[0] for t in f['keys']]
    guide['focus']=['开场与口头禅','同类提问怎么改变','工作重心与交付物','助手分工','交出去和自己保留的决定','一天的节奏','采纳或纠正 AI 的真实来回','验收标准','跨任务的坚持','变化、例外与告别']
    guide['candidates']=candidates(u,tabs)
    guide['reuse'],guide['echoes']=echoes(tabs)
    return guide

def candidates(u,tabs):
    out=defaultdict(list);history=defaultdict(list)
    groups={'revision':r'你误解|我说的是|我想要的是|我的意思|不是.{0,12}是|你理解错|并没有|怎么还是',
            'accept':r'就按你|就这么|那就按|按这个|对的就是|采纳|你说得对|先试试|按你推荐',
            'delegate':r'自己决定|交给你|你来定|你看着办|自己判断|我去睡|你负责',
            'verify':r'真机|验证|验收|实测|跑一遍|原始记录|截图|复现',
            'return':r'以后|每次|后续|下次|通用|复用|换一个|其他人|重新生成|不能只',
            'deliver':r'论文|程序|交付|演讲|讲稿|报告|总结|应用|代码|实验|产品|材料'}
    for r in sorted(tabs,key=lambda t:t[1]):
        sess,ms,src,pr,stamp,key,msg=r
        past=history[sess]
        if key.startswith('U'):
            prev=next((v for v in reversed(past) if v[5].startswith('A')),None)
            for name,expr in groups.items():
                if len(msg)<1600 and re.search(expr,msg):
                    out[name].append([stamp[:10],pr,key,prev[5] if prev else None])
        past.append(r)
    return out

def echoes(tabs):
    # Index only whole, distinctive sentences. A match remains a lead for editorial review.
    found={};pairs=[];repeats=[];blocks=defaultdict(list)
    for row in sorted(tabs,key=lambda r:r[1]):
        session,ms,src,work,stamp,key,body=row
        if key.startswith('P'):continue
        if key.startswith('U'):
            blocks[session].append([key,Counter(),{}])
        elif blocks[session]:
            trigger,counts,ids=blocks[session][-1]
            for tag in set(re.findall('不再重复|本轮没有|无法继续|本轮未|仍未完成|无需重复|等待确认|已完成验收|再次确认',body)):
                counts[tag]+=1;ids[tag]=[ids.get(tag,[key])[0],key]
        if not work:continue
        for sentence in set(re.split(r'[。！？!?;；\n]',body)):
            sentence=sentence.strip(' >*#“-')
            if len(sentence)<12 or len(sentence)>86 or '已脱敏' in sentence or '已隐去' in sentence:continue
            pair=(work,sentence)
            if key.startswith('A'):found[pair]=(key,src,session)
            elif pair in found:
                ref,old,prior=found[pair]
                if session!=prior:
                    pairs.append([ref,key,old!=src])
    for chains in blocks.values():
        for trigger,counts,ids in chains:
            for tag,n in counts.items():
                if n>=4:repeats.append([trigger,tag,n,*ids[tag]])
    return sorted(set(map(tuple,pairs))),sorted(repeats,key=lambda t:-t[2])

def register(folder,f,tabs,report):
    f['full']=report
    guide=portrait(f,tabs)
    draft = seed(f,report)
    route = journey.seed(tabs)
    if route:
        draft['annual']['journey'] = route
        items = draft['annual']['groups'][0]['items']
        items.insert(items.index('projects') if 'projects' in items else 1,'journey')
    dialogue.dump(folder/'work-months.json',json.dumps(journey.prepare(tabs),ensure_ascii=False,indent=1))
    dialogue.dump(folder/'annual.seed.json',json.dumps(draft,ensure_ascii=False,indent=2))
    dialogue.dump(folder/'comparison.json',json.dumps(periods(sorted((r for r in tabs if r[5][0]=='U'),key=lambda r:r[1])),ensure_ascii=False,indent=1))
    dialogue.dump(folder/'analysis.json',json.dumps(guide,ensure_ascii=False,indent=1))
    return route is not None

def check_chapter(c,f,tabs,book,story,text,check_copy):
    if not isinstance(c,dict) or c.get('archive')!=f['full']['archive']:raise ValueError('C 版须绑定本次完整阅读清单 archive。')
    ix={r[5]:r for r in tabs}
    guide=portrait(f,tabs)
    metrics={**guide['values'],**studio.measures(f,book)}
    deck={};available={'cover','streak','team','clock','finish'}
    for key in ('voice','words','projects'):
        if book.get(key):available.add(key)
    for i,sc in enumerate(book['scenes'],1):available.add('scene'+str(i))
    for item in c.get('pages',[]):
        key=item.get('id')
        if not isinstance(key,str) or key in available or not re.fullmatch('[a-z][a-z0-9_-]{0,28}',key):raise ValueError('扩展页编号重复或无效')
        refs=[];ids=[];stamps=[];style=item.get('style')
        if style not in ('pair','dialog','strip','bars','letter'):raise ValueError('未知 C 版页面类型')
        for quote in item.get('refs',[]):
            num=quote.get('id')
            if num not in ix or num in ids:raise ValueError('引用缺失或重复 '+str(num))
            sess,ms,src,proj,stamp,_,body=ix[num]
            line=text(quote.get('quote'),54,'对话引用')
            if line not in body or re.search('已隐去|已脱敏',line):raise ValueError('原文校验失败 '+num)
            role={'A':'AI','U':'你','P':'AI 进度'}[num[0]]
            refs.append(dict(who=role,quote=line,source=src,stamp=stamp[5:].replace('T',' '),side=num[0]))
            stamps.append(ms);ids.append(num)
        if not 1<=len(ids)<=5 or not any(i.startswith('U') for i in ids):raise ValueError('每页需要一至五条可核原话，包括用户发言。')
        if stamps!=sorted(stamps):raise ValueError('引用应按时间排列 '+key)
        if style=='dialog' and (len({ix[k][0] for k in ids})!=1 or not any(k[0]=='A' for k in ids)):
            raise ValueError('对话页需同一会话中双方原话。')
        if style in ('dialog','strip','pair') and len(ids)>3:raise ValueError('短卡至多三条。')
        if item.get('sameProject') and (not ix[ids[0]][3] or len({ix[k][3] for k in ids})!=1):raise ValueError('工作区不符。')
        local=dict(metrics)
        for i,(r,ms) in enumerate(zip(refs,stamps),1):
            local['date'+str(i)]=r['stamp'][:5].replace('-','.')
            if i>1:
                local['gap'+str(i)]=round((ms-stamps[i-2])/1000)
                local['minutes'+str(i)]=round((ms-stamps[i-2])/60000)
        local['spanSeconds']=round((stamps[-1]-stamps[0])/1000)
        local['spanMinutes']=round((stamps[-1]-stamps[0])/60000)
        if item.get('echo'):
            needle=text(item['echo'],22,'重复短句')
            if not ids[0].startswith('U') or style!='dialog' or len(needle)<3:raise ValueError('复读统计要从同一会话的用户要求开始。')
            answers=[]
            for r in sorted(tabs,key=lambda r:r[1]):
                if r[0]!=ix[ids[0]][0] or r[1]<=stamps[0]:continue
                if r[5].startswith('U'):break
                if r[5].startswith('A') and needle in r[-1]:answers.append(r[5])
            if len(answers)<2 or ids[1:]!=[answers[0],answers[-1]]:raise ValueError('复读引用需要首、末两条匹配的 AI 原话。')
            local['echoCount']=len(answers)
        def expand(s):return studio.expand(s,local)
        page=check_copy({k:expand(item.get(k)) for k in ('by','title','body')})
        page.update(id=key,style=style,refs=refs)
        if item.get('relay'):
            phrase=text(item['relay'],42,'接力语句')
            if (not item.get('sameProject') or len(phrase)<12 or len({ix[k][2] for k in ids})<2
                    or not ids[0].startswith('A') or not all(k.startswith('U') for k in ids[1:])
                    or any(phrase not in r['quote'] for r in refs) or len({ix[k][0] for k in ids})<2):
                raise ValueError('跨客户端复用需要同工作区、不同来源、助手在先、用户在后，并保留共同的连续原话。')
            page['relay']=phrase
        beats.check_time(page['title'],stamps)
        beats.attach(page,item,stamps,ids,ix,local)
        page['lines']=[]
        for row in item.get('lines',[]):
            label=text(expand(row.get('label')),16,'短标题')
            if style=='bars':
                stat=row.get('stat')
                q=metrics.get(stat)
                if type(q) not in (int,float) or q<0:raise ValueError('数据条需指定快照指标')
                detail=text(expand(row['detail']),24,'数据说明')
                page['lines'].append(dict(label=label,value=q,unit=guide['units'].get(stat,''),detail=detail))
            else:
                page['lines'].append(dict(label=label,detail=text(expand(row['detail']),38,'小结')))
        if style in ('letter','bars') and not 2<=len(page['lines'])<=3:raise ValueError('需要两到三项')
        if style=='bars' and len(set(x['unit'] for x in page['lines']))!=1:raise ValueError('同页仅比较同一单位')
        if item.get('detail'):page['detail']=text(expand(item['detail']),136,'附注',4)
        deck[key]=page;available.add(key)
    journey.insert(c,available,tabs,book,text,studio.expand,f.get('requireJourney',False))
    if 'journey' in c:journey.check_private(story,tabs)
    sections=[];order=[]
    for group in c['groups']:
        title=text(group.get('name'),16,'章名');items=group.get('items')
        if not isinstance(items,list) or not items:raise ValueError('章节不能为空')
        sections.append(dict(name=title,items=items))
        order.extend(items)
    if not order or order[0]!='cover' or order[-1]!='finish' or len(order)!=len(set(order)) or set(order)!=available:
        raise ValueError('顺序中每页只出现一次，封面首、海报尾。检查 '+str(available.symmetric_difference(order)))
    info=f['full'];size=info['messages']
    if not deck or not any(p['style'] in ('dialog','strip','pair','letter') for p in deck.values()):
        raise ValueError('C 版至少做一页有原话的独立观察。')
    book['annual']=dict(pages=list(deck.values()),groups=sections)
    journey.expand_groups(book)
    book['method']=('可读记录按会话顺序分成 %s 包。用户输入 %s 条，助手文字 %s 段，另有明确标为进度的发言 %s 段。'
        '其中 %s 个会话留有可配对的助手正文。用户侧统计不计助手消息。原文按段脱敏、选引，不含隐藏推理、工具输出和附件本体。'
        '阅读笔记可核对批次，无法证明理解无误。'%(
        len(info['parts']),format(size.get('U',0),','),format(size.get('A',0),','),format(size.get('P',0),','),info['paired']))
    book['scopeDetails']+=' 分期采用有记录的日期。开场取每个会话第一条可见输入。按工作区统计的消息占比不表示工时。输入可能含粘贴的任务书、语音转写或重复模板。助手的交付说法未逐件另验。'
    if f.get('sample'):book['method']='虚构示例。未扫描本机。'
    if info.get('errors'):book['scopeDetails']+=' 部分助手内容无法读取，数字限可解析部分。'

def open_lengths(db):
    got=set();out={}
    for k,s,n in db.execute('select id,session,chars from turns order by utc_ms,id'):
        if s not in got:out['U'+str(k)]=n;got.add(s)
    return out

def periods(users):
    """Comparable language samples. Do not rank people by length or count pasted text as new prose."""
    from lexicon import terms
    from features import features
    import collections
    classes=collections.defaultdict(dict)
    by_month=collections.defaultdict(Counter)
    counts=Counter()
    for row in users:
        line=re.sub(r'\s+',' ',row[6]).strip()
        if len(line)>=42:counts[line]+=1
    first=set()
    for r in users:
        sess,ms,source,proj,stamp,rid,msg=r
        opening=sess not in first
        first.add(sess)
        line=re.sub(r'\s+',' ',msg).strip()
        if (len(line)>650 or counts[line]>1 or re.match(r'(##?|[><{\[]|[-*] |Team:|You are |.*?Time sampled while)',line)
                or re.search('已隐去|已脱敏|\x60\x60\x60',line)):continue
        intent,n,_,_,_=features(msg)
        month=stamp[:7]
        by_month[month][intent]+=1
        key=(source,intent,'opening' if opening else 'followup')
        m=classes[key].setdefault(month,dict(n=0,sizes=[],expressions=Counter(),examples=[]))
        m['n']+=1;m['sizes'].append(n);m['expressions'].update(terms(msg)[1])
        if len(m['examples'])<3:m['examples'].append(rid)
    grouped=[]
    for key,records in classes.items():
        if len(records)<2:continue
        for m in records.values():m['median']=median(m.pop('sizes'))
        grouped.append(dict(client=key[0],intent=key[1],position=key[2],periods=records))
    return dict(filteredMonthlyInputs=by_month,likeForLike=grouped)

def seed(f,report):
    base=['cover']
    if f.get('keys'):base.append('words')
    if f.get('style'):base.append('voice')
    if f.get('featured'):base.append('projects')
    base+=['team','streak','clock','finish']
    return dict(snapshot=f['snapshot'],edition=dict(title='',color='#24389d',read=[]),
                annual=dict(archive=report['archive'],pages=[],groups=[dict(name='回放',items=base)]),scenes=[])

#!/usr/bin/env python3
"""Interactive replay. No model credentials. Only --prepare writes transcript excerpts."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import yearbook as y
import portraits
import chapters,lexicon,meter,studio,copy,dialogue,annual
from excerpts import redact, write_batches

ASSETS = y.ROOT / 'assets'
# Only count complete messages from this public vocabulary in the standalone edition.
# Non-listed expressions can still be introduced in the curated stories by exact quotation.
SAFE = set('继续 继续吧 好 好的 可以 确认 行 开始 再来 然后呢 下一步 ？ ? 怎么样了 你是谁 汇报一下 加油 谢谢 好呀 可以的 试试 全部处理 好吧 没问题 可以了 去吧 可以吗 继续执行 重新来 还有吗 进度如何 为什么 搞定了吗 OK ok yes go next continue proceed'.split())


def text(value, length, key, lines=1):
    if (not isinstance(value, str) or not value.strip() or len(value) > length
            or len(value.split('\n')) > lines or re.search(r'[\x00-\x09\x0b-\x1f<>]', value)
            or '已脱敏' in value or redact(value) != value):
        raise ValueError(f'{key} 需为已脱敏的非空短句，最多 {length} 字、{lines} 行')
    return value


def key_stats(rows):
    freqs, dates = Counter(), defaultdict(set)
    for row in rows:
        k = row['text']
        if k in SAFE:
            freqs[k] += 1
            dates[k].add(row['time'][:10])
    return [[key,n,len(dates[key]),''] for key,n in freqs.most_common(5) if n>=2]


def snapshot(db, keys, origin, partial=False,signals=None,tokens=None):
    data = y.report(db)
    s, run = data['summary'], data['run']
    if not s['n']:
        raise ValueError('没有可计入的用户消息，请检查年份、时区、输入格式和读取权限。')
    days = data['daily']
    clients = [[v[k] for k in ['source','n','sessions','days']] for v in data['clients']]
    hours = [0] * 24
    for row in data['rhythm']:
        hours[row['hour']] += row['n']
    best = data['streak'][0]
    wave = [x for x in days if best['start_day'] <= x['day'] <= best['end_day']] if best['days']>=3 else days
    group = defaultdict(list)
    for entry in data['tools']:
        group[entry['day']].append(entry['source'])
    multi = max(group,key=lambda d:len(group[d]))
    peak = max(days,key=lambda d:d['n'])
    first = db.execute('SELECT source FROM turns ORDER BY utc_ms,id LIMIT 1').fetchone()[0]
    panels=chapters.collect(db,wave,signals or {},tokens or {})
    panels['comparison']=studio.comparison(db,panels['style'],signals or {})
    changes = [[x['month'],x['median_chars'],x['n']] for x in data['change']]
    return dict(portraitSignals=portraits.signals(db,signals or {}),year=run['year'],sample=bool(run['sample']),zone=run['zone'],origin=origin,partial=partial,
                total=s['n'],active=s['days'],sessions=s['sessions'],start=s['first_day'],end=s['last_day'],
                clients=clients,hours=hours,keys=keys,days=[[v['day'][5:].replace('-','.'),v['n']] for v in wave],
                first=first,best=best,peak=peak,most_clients=[multi,group[multi]],months=changes,
                **panels)


def md(d):
    return f'{int(d[5:7])} 月 {int(d[8:10])} 日'


def build_book(f):
    n, active = f['total'], f['active']
    data = {k:f[k] for k in ('year','sample','total','active','clients','hours','keys','days')}
    hours, keys, clients = f['hours'], f['keys'], f['clients']
    h = hours.index(max(hours))
    streak = f['best']['days']
    main, cnt, sessions, days = clients[0]
    meet, guests = f['most_clients']
    peak = f['peak']
    by = len(guests)
    scope = (f"{f['origin']} · {f['start']} 至 {f['end']}（{f['zone']}）。{len(clients)} 个客户端，"
             f"{f['sessions']:,} 个会话，去重后有 {n:,} 条用户侧消息，分布在 {active} 天里。")
    if len(f['months'])>2:
        last=f['months'][-2:]
        scope+=f"{int(last[0][0][-2:])} 月和 {int(last[1][0][-2:])} 月合计占 {100*sum(x[2] for x in last)/n:.1f}%。"
    if f['partial']:
        scope+='部分文件读取不完整。'
    scope+='只统计成功读取的记录，空白时段不代表没有使用。'
    data.update(scope=scope,method='自动回放。常用语只统计整条匹配常见短句的消息。时钟按整点聚合，称号仅供娱乐。',
                teaser=f'在 {active} 个有记录的日子里，你发来了 {n:,} 条消息。',
                outro=f"{md(f['start'])}，这段回放从这里开始。\n下一句，留给你来写。", scenes=[])
    if keys:
        what, times, num_days, _ = keys[0]
        lead=f'你在 {num_days} 天里，单独发过这句话。' if num_days>1 else f'一天里，你单独发了 {times} 遍。'
        data['teaser'] = f'有 {times:,} 次，你发来了同一句话。'
        data['words']=dict(by='年度快捷键',title=f'「{what}」\n有了专属按键',
                           body=f'{lead}\n如果键盘能定制，\n空格旁边应该给它留个位置。')
    if streak>=3:
        data['streak']=dict(by=f"最早的记录在 {md(f['start'])}",title=f'连续 {streak} 天，\n我们每天都见面',
                            body=f"从 {md(f['best']['start_day'])} 到 {md(f['best']['end_day'])}，\n每天都能找到你的消息。\n这段日子，连波形都记得。")
    else:
        data['streak']=dict(by='有消息的日子',title=f"{md(peak['day'])}，\n收到了 {peak['n']:,} 条",
                            body=f"最早出现的是 {f['first']}。\n每道波纹，都对应一个有记录的日子。")
    desc='猫头鹰的来信' if h<5 or h>=23 else '清晨的第一束光' if h<10 else '白天的来信' if h<18 else '晚间频道'
    data['clock']=dict(by=desc,title=f'{h:02d} 点这一小时，\n信号最强',
                       body=f'把有消息的日子叠在一起，\n这个时段有 {hours[h]:,} 条消息。\n拨动时钟，看看另一个小时的你。')
    portraits.apply(data,f)
    chapters.add(data,f)
    c=f.get('comparison')
    if c:
        data['comparison']=c
        data['scopeDetails']+='对照仅描述所选记录。客户端、输入类型或任务变化也可能造成差异。相同客户端两端各至少 20 条才单列复核。'
    return data


def check_copy(src):
    return {k:text(src.get(k),n,k,lines) for k,n,lines in [('by',28,1),('title',23,2),('body',78,4)]}


def curate(f,rows,story,folder=None):
    data=build_book(f)
    lookup={r['id']:r for r in rows}
    if not isinstance(story,dict) or story.get('snapshot')!=f.get('snapshot'):
        raise ValueError('story.json 必须使用这份 facts.json 中的 snapshot。')
    v7='edition' in story
    cbook='annual' in story
    story=copy.deepcopy(story)
    if not isinstance(story.get('scenes'),list) or not (0 if cbook else 1)<=len(story['scenes'])<=(12 if cbook else 5 if v7 else 3):
        raise ValueError('需要 1 至 5 幕，旧版脚本至多 3 幕。')
    for key in story:
        if key not in ('poem','annual','projects','voice','key_ids','snapshot','edition','teaser','outro','encore','scenes','words','team','clock','streak','comments','epithet','portrait'):
            raise ValueError('未知字段 '+key)
    if 'key_ids' in story:
        ids=story['key_ids']
        if not isinstance(ids,list) or not 1<=len(ids)<=5:
            raise ValueError('key_ids 需为 1 至 5 个消息编号。')
        keys=[]
        counts=Counter(r['text'] for r in rows)
        for rid in ids:
            if type(rid) is not int or rid not in lookup:
                raise ValueError('key_ids 中有未知消息编号。')
            phrase=text(lookup[rid]['text'],6,'key_ids')
            if counts[phrase]<2 or phrase in [k[0] for k in keys]:
                raise ValueError('快捷键必须是出现至少两次的不同短句。')
            keys.append([phrase,counts[phrase],len({r['time'][:10] for r in rows if r['text']==phrase}),''])
        data=build_book(dict(f,keys=keys))
    if v7:
        data['edition']=studio.editions(story['edition'],text)
        metrics=studio.measures(f,data)
        for key in ('teaser','outro','encore'):
            if key in story:story[key]=studio.expand(story[key],metrics)
        for key in ('words','clock','streak','voice'):
            if key in story:
                for field in ('by','title','body'):
                    if field in story[key]:
                        story[key][field]=studio.expand(story[key][field],metrics)
        for sc in story['scenes']:
            refs=studio.scene_refs(sc,lookup)
            local=studio.fields(f,refs,metrics)
            if len(refs)!=len({r['id'] for r in refs}):
                raise ValueError('同一幕每个消息编号只选一次。')
            for field in ('by','title','body'):
                if field in sc:sc[field]=studio.expand(sc[field],local)
            if sc.get('style')=='stage':
                sc['hint']=text(sc.get('hint'),26,'hint')
            elif 'stage' in sc:
                raise ValueError('自绘幕需指定 style 为 stage。')
    for key,n,lines in [('teaser',32,1),('outro',68,3)]:
        if key in story:
            data[key]=text(story[key],n,key,lines)
    for k in ('words','team','clock','streak'):
        if k in story:
            if k not in data:
                raise ValueError('没有可用的常用语，请省略 words。')
            data[k]=check_copy(story[k])
    for key in data['keys']:
        if key[0] in story.get('comments',{}):
            key[3]=text(story['comments'][key[0]],38,'comments')
    if 'epithet' in story or 'portrait' in story:
        label=text(story['epithet'],8,'epithet') if 'epithet' in story else None
        portraits.apply(data,dict(f,keys=data['keys']),story.get('portrait'),label)
    if 'encore' in story:
        if not data['keys']:
            raise ValueError('最后一键需要有已核对的常用短句。')
        data['encore']=text(story['encore'],38,'encore')
    chapters.edit(data,story,lookup,text,check_copy)
    for scene in story['scenes']:
        dest=check_copy(scene)
        style=scene.get('style','letters')
        if (style not in ('chat','letters') and not (v7 and style=='stage')) or not 1<=len(scene['rows'])<=(5 if style=='stage' else 3):
            raise ValueError('请检查 style 和引用数。chat/letters 为 1 至 3 条。edition 的 stage 为 1 至 5 条。')
        dest.update(style=style,rows=[])
        prev=''
        windows={}
        previous_ms=None
        for item in scene['rows']:
            rid=item['id']
            if type(rid) is not int or rid not in lookup:
                raise ValueError('不存在的摘录编号')
            row=lookup[rid]
            q=text(item['quote'],10 if style=='chat' else 54,'quote')
            if q not in row['text'] or '…' in q and row['text'].endswith('…') or q.strip() in ('[',']'):
                raise ValueError(f'#{rid} 无法逐字核对。请从本次批次中选择连续原文。')
            if row['time']<prev:
                raise ValueError('同页引用需按时间升序。')
            prev=row['time']
            stamp=prev[5:19 if style=='chat' else 16].replace('-','.')
            line=dict(quote=q,time=stamp+'　'+row['source'])
            if style=='chat':
                session=(row['source'],row['session'])
                line['window']=windows.setdefault(session,len(windows)+1)
                ms=f.get('timeline',{}).get(str(rid))
                if previous_ms is not None and ms is not None and 1000<=ms-previous_ms<=300000:
                    line['delay']=int((ms-previous_ms+500)//1000)
                previous_ms=ms
            dest['rows'].append(line)
        data['scenes'].append(dest)
    data['method']='AI 根据用户侧消息的脱敏摘录编排，长消息可能截断。引文为节选，常用语按整条消息完全匹配计数。“我”代表不同 AI 搭子，称号仅供娱乐。'
    if data['sample']:
        data['method']='这是虚构的对话和示范脚本，仅供试用。未扫描电脑，没有使用任何真实用户的历史。'
    studio.finish(data,story,lookup,f,folder)
    return data


def render(data):
    def asset(path):
        return (ASSETS/path).read_text(encoding='utf8')
    html=asset('replay.html').replace('__YEAR__',str(int(data['year'])))
    components=any(p.get('action') for p in data.get('annual',{}).get('pages',[]))
    if components:
        html=html.replace('</style>',asset('beats.css')+'</style>',1)
    html=html.replace('__REPLAY_JS__',(asset('beats.js')+'\n' if components else '')+asset('replay.js'))
    for key,image in [('ENTER','enter.webp'),('REST','rest.webp')]:
        src='data:image/webp;base64,'+base64.b64encode((ASSETS/image).read_bytes()).decode('ascii')
        html=html.replace('__'+key+'_IMAGE__',src)
    html=html.replace('__BGM_DATA_URI__','data:audio/mpeg;base64,'+base64.b64encode((ASSETS/'signal.mp3').read_bytes()).decode())
    payload=json.dumps(portraits.inline(data),ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    return html.replace('__BOOK_DATA__',payload)


def save_file(path,content):
    if path.is_symlink() or path.exists():
        raise ValueError(f'输出已存在，请换一个新位置。{path.name}')
    with path.open('x',encoding='utf8') as f:
        path.chmod(0o600)
        f.write(content)


def digest(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=True).encode()).hexdigest()


def moments(rows):
    """Candidate cuts, never conclusions. Keep these references outside the public page."""
    readable=[r for r in rows if r['text']]
    days=defaultdict(list)
    for r in readable:
        days[r['time'][:10]].append(r)
    picks=[]
    used=set()
    def add(kind,group):
        ids=tuple(r['id'] for r in group)
        if ids and ids not in used:
            used.add(ids)
            picks.append(dict(kind=kind,refs=ids))
    if not readable:
        return picks
    add('最早和最近可读的片段',readable[:1]+readable[-1:] if len(readable)>1 else readable)
    for label,score in [('可读消息最多的一天',len),('工作区最多的一天',lambda day:len({r['project'] for r in day if r.get('project')})),
                        ('会话最多的一天',lambda day:len({r['session'] for r in day}))]:
        d=max(days.values(),key=score)
        if score(d)>1:
            add(label,list(dict((r['id'],r) for r in [d[0],d[len(d)//2],d[-1]]).values()))
    for day in days.values():
        day.sort(key=lambda r:r['time'])
    # Compare neighbors within a day. Quote only after a person or model has read the context.
    scenes=[]
    for day in days.values():
        for i,r in enumerate(day[:-1]):
            block=day[i:i+3]
            if block[1]['session']==r['session'] or len(r['text'])>16:
                continue
            delay=(datetime.fromisoformat(block[1]['time'])-datetime.fromisoformat(r['time'])).total_seconds()
            if 2<=delay<=300 and len(block[1]['text'])<=25:
                if len(block)>2 and (datetime.fromisoformat(block[2]['time'])-datetime.fromisoformat(r['time'])).total_seconds()>600:
                    block=block[:2]
                scenes.append((int(bool(re.search('收工|睡|结束|下班|明天|晚安|停|好了|bye|done',r['text'],re.I))),len({e['session'] for e in block}),block))
    seen=set()
    for _,_,cut in sorted(scenes,key=lambda v:(-v[0],-v[1])):
        day=cut[0]['time'][:10]
        if day in seen:
            continue
        seen.add(day)
        add('五分钟内换会话的短对话',cut)
        if len(seen)==5:
            break
    return picks


def prepare(folder,f,rows):
    if len(rows)!=f['total'] or len({r['id'] for r in rows})!=len(rows):
        raise ValueError('消息数量或去重编号不一致。')
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    batches=write_batches(folder,rows)
    short=defaultdict(list)
    for row in rows:
        value=row['text']
        if 1<=len(value)<=6 and not re.search(r'[\n\r<>\[\]…]|\d{4}',value):
            short[value].append(row)
    # Only pointers, counts and day totals go into facts. An agent must choose any literal text.
    candidates=sorted(([items[0]['id'],len(items),len({r['time'][:10] for r in items})]
                       for items in short.values() if len(items)>1),key=lambda item:-item[1])[:24]
    f['moments']=moments(rows)
    f['featured']=[p['id'] for p in build_book(f)['projects']]
    f.update(snapshot=digest(rows),batches=len(batches),omitted=sum(not r['text'] for r in rows),short_refs=candidates)
    save_file(folder/'facts.json',json.dumps(f,ensure_ascii=False,indent=2))
    guide=studio.brief(f,rows,batches)
    guide['portraitChoices']=[dict(id=key,title=portraits.ROLES[key][0],evidence=hint)
        for _,_,key,hint in portraits.choose(f,all_matches=True)]
    save_file(folder/'brief.json',json.dumps(guide,ensure_ascii=False,indent=2))
    plan=dict(snapshot=f['snapshot'],edition=dict(title='',color='#3244bb',read=[]),teaser='',scenes=[],outro='')
    save_file(folder/'story.seed.json',json.dumps(plan,ensure_ascii=False,indent=2))
    print(f"已生成 {len(batches)} 批，{len(rows)} 条，其中 {f['omitted']} 条省略正文。私有摘录目录 {folder}")


def compose(folder,story):
    f=json.loads((folder/'facts.json').read_bytes())
    rows=[];groups=[]
    for i in range(1,f['batches']+1):
        path=folder/f'batch-{i:03d}.jsonl'
        group=[json.loads(line) for line in path.read_text(encoding='utf8').split('\n') if line]
        groups.append(group)
        rows.extend(group)
    if f['snapshot']!=digest(rows):
        raise ValueError('摘录与 facts.json 不匹配，请从同一次采集重新编排。')
    plan=json.loads(story.read_bytes())
    if 'annual' in plan:
        if (folder/'continuous.json').is_file():
            manifest=json.loads((folder/'continuous.json').read_bytes())
            f['full']=manifest['full'];f['openLengths']=manifest['openLengths']
            f['requireJourney']=bool(manifest.get('requireJourney'))
        if not f.get('full') or 'edition' not in plan:raise ValueError('C 版需要 --full-read 和 edition。')
        tabs=dialogue.unpack(folder,f['full'],require=True)
        users=dialogue.all_users(tabs)
        if {r['id'] for r in users}!={r['id'] for r in rows}:raise ValueError('全文编号与快照不符')
        data=curate(f,users,plan,folder)
        annual.check_chapter(plan['annual'],f,tabs,data,plan,text,check_copy)
        if 'poem' in plan:
            poem=plan['poem']
            if not isinstance(poem,dict):raise ValueError('poem 应包含 title、lines、sources')
            verse=poem.get('lines')
            refs=poem.get('sources')
            ids={p['id'] for p in data['annual']['pages']}
            if not isinstance(verse,list) or not 4<=len(verse)<=10:
                raise ValueError('年度诗篇需 4 至 10 行')
            if not isinstance(refs,list) or not refs or not all(isinstance(k,str) and k in ids for k in refs):
                raise ValueError('诗篇 sources 需列出对应年度故事的 id')
            data['poem']=dict(title=text(poem.get('title'),12,'诗题'),
                              lines=[text(v,22,'诗行') for v in verse],sources=refs)
        return data
    if 'edition' in plan:
        studio.check_read(plan['edition'].get('read'),groups)
    return curate(f,rows,plan,folder)


def demo_stream(year, zone):
    fixture=json.loads((ASSETS/'fiction.json').read_bytes())
    for i,(time,client,message) in enumerate(fixture['events']):
        when=datetime.fromisoformat(f'{year}-{time}').replace(tzinfo=zone)
        yield y.local.event(client,'fiction',str(i),when.timestamp(),message,'forest')


def main(argv=None):
    parser=argparse.ArgumentParser(description='生成带配乐的离线 AI 年度回放，默认读取本人本机可识别的客户端。')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--scan',action='store_true',help='仅列出支持的本地文件数量')
    group.add_argument('--prepare',type=Path,help='向全新私有目录写出脱敏摘录供 AI 编排')
    group.add_argument('--compose',type=Path,help='从既有摘录与 --story 组装，不再扫描本机')
    group.add_argument('--check',type=Path,help='校验分镜和自绘幕，不写成品')
    parser.add_argument('--story',type=Path,help='由 AI 编写的 JSON 故事脚本')
    parser.add_argument('--out',type=Path,help='写入 replay.html 的目录')
    parser.add_argument('--demo',action='store_true',help='使用内置演示数据')
    parser.add_argument('--home',type=Path,action='append')
    parser.add_argument('--root',action='append',default=[])
    parser.add_argument('--no-local',action='store_true')
    parser.add_argument('--import',dest='exports',type=Path,action='append',default=[])
    parser.add_argument('--tz',default='local')
    parser.add_argument('--transcript',type=Path,action='append',help='本地 JSONL 双方消息，可重复，默认不扫描主目录')
    parser.add_argument('--with-local',action='store_true',help='明确将 --transcript 与本机或指定 --home 目录合并')
    parser.add_argument('--year',type=int)
    parser.add_argument('--full-read',action='store_true',help='仅配合 --prepare，另存私有脱敏双方可见文本，供 C 版逐包阅读')
    a=parser.parse_args(argv)
    if a.with_local and (not a.transcript or a.no_local):
        parser.error('--with-local 需要 --transcript，不能与 --no-local 同用。')
    if a.transcript and (a.demo or (a.home and not a.with_local) or a.root or a.exports or a.compose or a.check):
        parser.error('--transcript 默认独立使用，合并本地目录请加 --with-local。')
    if a.full_read and not a.prepare:parser.error('--full-read 只能配合 --prepare。')
    if a.check and a.out:parser.error('--check 无需 --out。')
    a.compose=a.compose or a.check
    if a.story and not a.compose:parser.error('--story 请配合 --compose 或 --check。')
    if a.compose and not a.story:a.story=a.compose/'story.json'
    if a.compose and (a.demo or a.home or a.root or a.exports or a.year is not None or a.tz!='local'):
        parser.error('编排只使用既有摘录，不能传入新数据源、年份或时区。')
    if a.demo and (a.home or a.root or a.exports or a.scan):
        parser.error('演示不能与真实输入或扫描混用。')
    if a.home and a.no_local:
        parser.error('不能同时指定 --home 和 --no-local。')
    if a.out and (a.prepare or a.scan):
        parser.error('扫描与准备阶段不使用 --out。')
    bad=set()
    if a.compose:
        if not a.story.is_file():raise ValueError('缺少 story.json，请在私有工作目录按 story.seed.json 编排。')
        data=compose(a.compose,a.story)
        if not a.check and (a.compose/'leads.json').exists():
            import editor
            editor.verify_review(a.compose,data)
        if a.check:
            custom=[s['by'] for s in data['scenes'] if s['style']=='stage']
            route=data.get('journey',{})
            print(json.dumps(dict(
                mode='C' if data.get('annual') else 'v7' if custom else 'classic',
                pages=sum(len(g['items']) for g in data.get('annual',{}).get('groups',[])),
                stages=custom,scenes=len(data['scenes']),matched_sources=(data.get('comparison') or {}).get('matched'),
                work_months=[m['month'] for m in route.get('months',[]) if m['items']],
                phases=len(route.get('phases',[])),journey_omitted=bool(data.get('journeyOmitted')),
                formal_checks='结构、分批索引、指标、引文。另需浏览器核对行为和语义。'),ensure_ascii=False))
            return 0
    else:
        if a.year is not None and not 1970<=a.year<=9998:
            parser.error('年份需在 1970–9998。')
        if sqlite3.sqlite_version_info<(3,25,0):
            parser.error('需要 SQLite 3.25+。')
        files,stats=y.discover(a)
        if a.scan:
            print(json.dumps(stats,ensure_ascii=False,indent=2))
            if not files:
                print('没有发现支持的文件，可使用 --root 或 --import 指定数据。',file=sys.stderr)
            return 0
        rows=[]
        signals={}
        eligible={}
        continuous=[];origins={}
        fence=int(datetime.now(timezone.utc).timestamp()*1000)
        def capture(i,session,source,dt,s,project,native,ms):
            if a.full_read:
                if (source,native) not in origins or ms<origins[source,native][0]:
                    origins[source,native]=(ms,session,project)
                continuous.append([session,ms,source,project,dt.isoformat()[:19],'U'+str(i),dialogue.mask(s)])
            signals[i]=lexicon.terms(s)
            eligible[source,native]=min(ms,eligible.get((source,native),ms))
            if a.prepare or a.demo or s in SAFE:
                rows.append(dict(id=i,session=session,project=project,source=source,time=dt.strftime('%Y-%m-%d %H:%M:%S'),
                                 text=redact(dialogue.mask(s) if a.full_read else s) if a.prepare else s))
        if a.demo:
            a.demo_stream=demo_stream
        a.capture=capture
        db,bad=y.build(a,files,stats)
        print(json.dumps(dict(overview=dict(db.execute('SELECT * FROM overview').fetchone()),audit=stats),ensure_ascii=False))
        rows.sort(key=lambda r:(r['time'],r['id']))
        origin='合成演示' if a.demo else ('本机与导出文件' if not a.no_local or a.root else '用户提供的导出文件') if a.exports else '本机记录'
        try:
            if a.transcript:origin='指定的本地 JSONL'
            if a.with_local:origin='指定的 JSONL 与'+('指定备份目录' if a.home else '本机记录')
            elif a.home or a.root:
                origin='指定备份或客户端目录' if not a.exports else '指定目录和导出文件'
                if a.root and not a.no_local and not a.home:origin='本机及指定来源'
            tokens=meter.totals(files,eligible,db.execute('SELECT year FROM run').fetchone()[0],y.tzarg(a.tz))
            f=snapshot(db,key_stats(rows),origin,bool(bad),signals,tokens)
            if a.full_read:
                f['openLengths']=annual.open_lengths(db)
            if a.prepare or a.demo:
                f['timeline']={str(i):ms for i,ms in db.execute('SELECT id,utc_ms FROM turns')}
        finally:
            db.close()
        if a.prepare:
            prepare(a.prepare,f,rows)
            if a.full_read:
                info,tabs=dialogue.recording(files,origins,y.tzarg(a.tz),f['year'],fence,continuous,a.prepare)
                require_journey=annual.register(a.prepare,f,tabs,info)
                save_file(a.prepare/'continuous.json',json.dumps(dict(openLengths=f['openLengths'],full=info,requireJourney=require_journey),ensure_ascii=False))
                print('C 版全文另存于 dialogue，与上方短摘录分开。分包',len(info['parts']),'覆盖',info['messages'],'配对会话',info['paired'],'读取异常',info['errors'])
                for source,line in sorted(info['coverage'].items()):
                    print(f"{source} · 用户输入 {line['user']} 条 · 有可见回复的会话 {line['paired']}/{line['sessions']}")
                if info['errors']:return 3
            return 3 if bad else 0
        if a.demo:
            f['snapshot']=digest(rows)
            sample=json.loads((ASSETS/'fiction.json').read_bytes())['story']
            sample['snapshot']=f['snapshot']
            sample['edition']=dict(title='林子里\n还有谁',color='#195651',read=[4])
            sample['scenes'][0].update(style='stage',stage='field-guide.html',hint='撤回那次删除，看看谁会冒出来。',after='cover',relation='session')
            data=curate(f,rows,sample,ASSETS)
        else:
            data=build_book(f)
    out=a.out or Path(f"ai-replay-{data['year']}"+('-demo' if data['sample'] else ''))
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    save_file(out/'replay.html',render(data))
    print(out/'replay.html')
    return 3 if bad else 0


def cli():
    try:
        return main()
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,sqlite3.Error,argparse.ArgumentTypeError) as exc:
        print('无法生成回放。',str(exc) if isinstance(exc,(ValueError,argparse.ArgumentTypeError)) else type(exc).__name__,file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(cli())

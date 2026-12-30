"""Private evidence discovery, competing pitches and review. Never invokes any model."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import dialogue


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    # Named files in an explicitly selected private work directory. No raw logs in stdout.
    with tempfile.NamedTemporaryFile('w', encoding='utf8', dir=path.parent, delete=False) as tmp:
        json.dump(value, tmp, ensure_ascii=False, indent=1)
    os.replace(tmp.name, path)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def contexts(rows):
    groups = defaultdict(list)
    for row in sorted(rows, key=lambda r:r[1]):
        groups[row[0]].append(row)
    return groups


def contrast(months):
    """Find cases where activity days and volume do not tell the same story."""
    leads = []
    for first, second in zip(months, months[1:]):
        if not first['n'] or not second['n']:
            continue
        before = {w['workspace']: w for w in first['workspaces']}
        for w in second['workspaces']:
            wid = w['workspace']
            if not wid or wid not in before:
                continue
            v = before[wid]
            if (v['days']-w['days'])*(v['share']-w['share']) < 0:
                leads.append(dict(workspace=wid, months=[first['month'], second['month']],
                                  days=[v['days'],w['days']], shares=[v['share'],w['share']],
                                  bases=[first['n'],second['n']]))
    return sorted(leads,key=lambda c:-abs(c['shares'][0]-c['shares'][1]))


def unexpected(rows, phrases):
    by_key = defaultdict(list)
    echoes = []
    for seq in contexts(rows).values():
        user = None
        repeated = defaultdict(list)
        for pos, row in enumerate(seq+[None]):
            if row is None or row[5].startswith('U'):
                # Count separate visible replies, never occurrences within a single answer.
                if user and repeated:
                    text, ids = max(repeated.items(),key=lambda kv:(len(kv[1]),len(kv[0]),kv[0]))
                    if len(ids)>=3:
                        echoes.append([user,text,len(ids),ids[0],ids[-1]])
                repeated.clear()
                if row is None:
                    break
                user = row[5]
                if row[6] in phrases and pos and seq[pos-1][5].startswith('A'):
                    prev = seq[pos-1]
                    nxt = seq[pos+1] if pos+1<len(seq) else None
                    ids = [prev[5], user]
                    if nxt and not nxt[5].startswith('U'):
                        ids.append(nxt[5])
                    by_key[row[6]].append((bool(re.search('[?？]',prev[6])),len(ids),row[2],ids))
            elif user and row[5].startswith('A'):
                for line in set(re.split(r'[。！？!?;；\n，,]',row[6])):
                    line=line.strip(' -*#。')
                    if 4<=len(line)<=34 and re.fullmatch(r'[\w\u4e00-\u9fff ]+',line) and not re.search(r'\d{5}',line):
                        repeated[line].append(row[5])
    examples={}
    for phrase, hits in by_key.items():
        hits.sort(key=lambda h:(h[0],h[1]),reverse=True)
        chosen=[]; sources=set()
        for _,_,source,ids in hits:
            if source not in sources:
                sources.add(source)
                chosen.append(ids)
        examples[phrase]=(chosen+[h[-1] for h in hits if h[-1] not in chosen])[:6]
    return examples, echoes


def collect(folder):
    # Always verify the original packet bodies and notes before offering any outline.
    idx = read(folder/'continuous.json')['full']
    tabs = dialogue.unpack(folder,idx,require=True)
    guide = read(folder/'analysis.json')
    import journey, annual
    months=journey.prepare(tabs)
    notes=[]; sparks=[]
    for entry in idx['parts']:
        n=entry['n']
        item=read(folder/'notes'/('%04d.json'%n))
        notes.append([n,item['ref'],item['note']])
        for beat in item.get('moments',[]):
            sparks.append(dict(packet=n,**beat))
    short=Counter(r[6] for r in tabs if r[5][0]=='U' and 1<=len(r[6])<=6 and '\n' not in r[6] and '隐去' not in r[6])
    extra_phrases=[k for k,v in short.most_common(16) if v>1 and k not in guide['phrases']]
    examples, repeats=unexpected(tabs,guide['phrases']+extra_phrases)
    repeats.extend(guide['echoes'])
    peaks={}
    for beat in sorted(repeats,key=lambda r:-r[2]):
        peaks.setdefault((beat[0],beat[1]),beat)
    user=[r for r in tabs if r[5][0]=='U']
    brief=read(folder/'facts.json')
    # Also supports re-editing older frozen C snapshots without changing their proofs.
    windows=annual.windows(user,brief)
    save(folder/'windows.json',windows)
    cards=[]
    for p in brief.get('featured',[]):
        wid=p['id'] if isinstance(p,dict) else p
        hits=sorted((r for r in user if r[3]==wid and len(r[6].strip())>5),key=lambda r:r[1])
        if hits:
            cards.append(dict(workspace=wid,ids=list(dict.fromkeys(r[5] for r in (hits[0],hits[len(hits)//2],hits[-1])))))
    recurring=[dict(id=next(r[5] for r in user if r[6]==k),hits=v)
               for k,v in short.most_common(16) if v>1 and k not in guide['phrases']]
    # Surface choices across time without treating every pair of messages as a dialogue.
    interruptions=[]
    for group in contexts(tabs).values():
        for left,reply,after in zip(group,group[1:],group[2:]):
            if (left[5][0]+reply[5][0]+after[5][0]=='AUA' and len(reply[6])<=48
                    and len(left[6])>7 and len(after[6])>7):
                interruptions.append([left[5],reply[5],after[5]])
    pool=dict(archive=idx['archive'], notesDigest=fingerprint([notes,sparks]), recurring=recurring,
              phraseTurns=examples,
              responses=interruptions[::max(1,len(interruptions)//24)][:24],
              repeated=list(peaks.values())[:12],
              handoffs=[x for x in guide['reuse'] if x[2]][:20],
              contraryTrends=contrast(months)[:12], projectLeads=cards,
              packetCount=len(notes), momentCount=len(sparks))
    save(folder/'work-notes.json',notes)
    save(folder/'moments.json',sparks)
    save(folder/'leads.json',pool)
    return pool


def show(folder, ids, radius):
    """Retrieve surrounding records within each session. No quotation crosses a session."""
    idx=read(folder/'continuous.json')['full']
    groups=contexts(dialogue.unpack(folder,idx))
    lookup={row[5]:(seq,i) for seq in groups.values() for i,row in enumerate(seq)}
    for rid in ids:
        if rid not in lookup:
            raise ValueError('找不到消息编号。')
        seq,i=lookup[rid]
        print('---',rid)
        for r in seq[max(0,i-radius):i+radius+1]:
            print(r[5],r[4],r[2],'S'+str(r[0]),'W'+str(r[3] or 0),r[6])


def verify_pitches(folder, tabs):
    pool=read(folder/'leads.json')
    pitches=read(folder/'pitches.json')
    valid={r[5] for r in tabs}
    names=set()
    if not isinstance(pitches,dict) or not isinstance(pitches.get('options'),list) or not pitches['options']:
        raise ValueError('请在 pitches.json 中写有证据的 options。')
    for item in pitches['options']:
        if not isinstance(item,dict) or not all(isinstance(item.get(k),str) and item[k].strip()
                  for k in ('angle','hook','risk')) or item['angle'] in names:
            raise ValueError('每个候选都要有不同的 angle、具体的 hook、反例或局限 risk。')
        ids=item.get('ids')
        if not isinstance(ids,list) or not ids or not all(isinstance(i,str) and i in valid for i in ids) or not any(i[0]=='U' for i in ids):
            raise ValueError('候选方案要有实际 U 编号，可补 A、P。')
        names.add(item['angle'])
    if not isinstance(pitches.get('pick'),str) or pitches['pick'] not in names or not isinstance(pitches.get('reason'),str) or not pitches['reason'].strip():
        raise ValueError('交代最终选取的角度和取舍。')
    if len(names)<3 and (not isinstance(pitches.get('limited'),str) or not pitches['limited'].strip()):
        raise ValueError('不足三种真实方向时用 limited 说明，不凑数。')
    return fingerprint([pool,pitches])


def spoiler(page):
    """Compare visible prose to initially hidden material. A match needs human review."""
    mode=page.get('action')
    if mode not in ('reveal','repeat','timeline','relay'):
        return False
    def plain(s):
        return re.sub(r'[\W_]+','',s.casefold())
    intro=plain(page['title'])+' '+plain(page['body'])
    first=plain(page['refs'][0]['quote'])
    if mode=='repeat' and re.search(r'(?<![0-9])'+str(page['count'])+r'(?![0-9])',intro):
        return True
    for ref in page['refs'][1:]:
        quote=plain(ref['quote'])
        # Ignore repeats of the visible setup, e.g. a copied handoff instruction.
        width=min(len(quote),5)
        if width<3:
            continue
        for i in range(len(quote)-width+1):
            fragment=quote[i:i+width]
            if fragment in intro and fragment not in first:
                return True
    return False


def feedback(book, plan, pool, tabs):
    annual=book['annual']
    records={r[5]:r for r in tabs}
    order=[v for group in annual['groups'] for v in group['items']]
    deck={p['id']:p for p in annual['pages']}
    exact={q['id'] for p in plan['annual']['pages'] for q in p['refs'] if q['id'].startswith('U')
           and q['quote']==records[q['id']][6]}
    exact.update('U'+str(r['id']) for scene in plan.get('scenes',[]) for r in scene.get('rows',[])
                 if r['quote']==records['U'+str(r['id'])][6])
    issues=[]
    def warn(code, hint):
        issues.append(dict(code=code, hint=hint))
    title=book['edition']['title'].replace('\n','')
    for word,*_ in book['keys']:
        if word in title and not any(records[n][6]==word for n in exact):
            warn('cover','片名点出了高频短句，但故事里没看到它作为整条输入。核对 phraseTurns 或更换片名。')
    if any(re.fullmatch(r'工作区 \d+',p['name']) for p in book['projects']):
        warn('unnamed','项目卡仍有默认编号。回查 projectLeads，不能安全命名的保留匿名描述。')
    actions=[p['action'] for p in deck.values() if p.get('action')]
    if not actions and not any(s['style']=='stage' for s in book['scenes']):
        warn('static','尚未选故事动作。有适合的场景可用 action；没有就保留静态。')
    if pool.get('repeated') and not any(p.get('echo') for p in plan['annual']['pages']):
        warn('repeat','有回复反复出现。核对是否有故事价值，排除模板和进度噪声。')
    if pool.get('contraryTrends') and not any(p['style']=='bars' and p.get('sameProject') for p in plan['annual']['pages']):
        warn('contrast','有目录的占比与活跃日反向。比较等长时段，避免把提问密度当工时。')
    if pool.get('phraseTurns') and not any(p['style']=='dialog' and p['refs'][0]['side']=='A' for p in deck.values()):
        warn('context','短句有上文。试试从 AI 的上句切入，再让用户的选择落下来。')
    if pool.get('handoffs') and not any(p.get('relay') for p in deck.values()):
        warn('handoff','查验跨助手候选是否真在交接，模板重复不能当作故事。')
    used=Counter(q['id'] for p in plan['annual']['pages'] for q in p['refs'])
    if any(n>=3 for n in used.values()):
        warn('overlap','有原话在三个或更多页面反复出现。检查每次回扣是否都增加新信息。')
    for page in deck.values():
        if spoiler(page):
            warn('spoiler',page['id']+' 的开场可能提前给出了后续引文或计数。试读未点击的页面，保留悬念。')
    if len(order)>3:
        for i,k in enumerate(order[:-2]):
            if k in deck and deck[k]['style']=='letter' and not k.startswith('period-') and any(
                    v in ('team','clock','streak','projects','voice','journey') for v in order[i+1:]):
                warn('ending',f'{k} 后面还有数据页。若它是结语，移到画像前。')
    for a,b in zip(order,order[1:]):
        if a in deck and b in deck and deck[a]['title']==deck[b]['title']:
            warn('duplicate',f'{a} 和 {b} 的标题相同，合并或换一个发现。')
    return dict(actions=actions,issues=issues,sequence=order)


def review_copy(book):
    """Review what a reader sees without disclosing discarded candidates or private notes."""
    deck={p['id']:p for p in book['annual']['pages']}
    pages=[]
    for group in book['annual']['groups']:
        for key in group['items']:
            page=deck.get(key,book.get(key,{}))
            if key.startswith('scene') and key[5:].isdigit() and key not in deck:
                page=book['scenes'][int(key[5:])-1]
            if key=='cover':
                page=dict(title=book['edition']['title'],teaser=book.get('teaser'),scope=book['scope'])
            if key=='finish':
                page=dict(outro=book['outro'],encore=book.get('encore'),persona=book['personas'][0])
            if key=='words':
                page=dict(page,keys=book['keys'])
            if key=='voice':
                page=dict(page,periods=book['style'])
            if key=='team':
                page=dict(page,clients=book['clients'])
            if key=='journey':
                # The shared title and overview have already appeared on the recap.
                # The actual calendar shows only the selected phase and its month.
                page=dict(phases=page['phases'],months=page['months'])
            if key=='projects':
                page=[{k:v for k,v in item.items() if k!='id'} for item in page]
            if isinstance(page,dict):
                page={k:v for k,v in page.items() if k not in ('markup','id','after')}
            pages.append(dict(page=len(pages)+1,chapter=group['name'],content=page))
    if book.get('poem'):
        pages.append(dict(page=len(pages)+1,chapter='年度诗篇',content=book['poem']))
    return pages


def check_selection(book, plan, pitches, tabs):
    """Private editorial evidence. Never serialize rationales into the public book."""
    cards = {p['id']: p for p in plan['annual']['pages']}
    selection = pitches.get('selection', {})
    if not isinstance(selection, dict) or set(selection) != set(cards):
        missing = sorted(set(cards) - set(selection)) if isinstance(selection, dict) else sorted(cards)
        raise ValueError('pitches.json 的 selection 必须逐一对应 annual.pages，删除多余项，缺少 '+', '.join(missing))
    users = {r[5]:r for r in tabs if r[5].startswith('U')}
    sources = {r[2] for r in tabs if r[2]}
    def compact(s):
        return re.sub(r'[\W_]+', '', s.casefold())
    def metadata(s):
        label = compact(s)
        for src in sources:
            name = compact(src)
            if not name or name not in label:
                continue
            rest = label.replace(name, '', 1)
            if not rest or re.fullmatch(r'[零〇一二三四五六七八九十百年月日季度第上下半年\d]+', rest):
                return True
        return False

    for group in book['annual']['groups']:
        if metadata(group['name']):
            raise ValueError('章节名只写了来源或日期，请改为用户在做的事。')
    rendered = {p['id']: p for p in book['annual']['pages']}
    seen = set()
    evidence = {}
    for key, page in cards.items():
        item = selection[key]
        if not isinstance(item, dict) or item.get('kind') not in ('变化','习惯','转折','例外','片段'):
            raise ValueError(key+' 请写 selection.kind，选变化、习惯、转折、例外或片段')
        for field in ('by','title'):
            if metadata(rendered[key][field]):
                raise ValueError(key+' 的 '+field+' 只有时间或来源，改写为具体行动或选择，来源已在引文中。')
        why = item.get('why')
        if not isinstance(why,str) or len(compact(why))<10 or compact(why) in seen:
            raise ValueError(key+' 需用自己的话解释用户做了什么、这页给全篇增加了什么，至少十字，不可重复。')
        seen.add(compact(why))
        ids = item.get('ids')
        quoted = {q['id'] for q in page['refs'] if q['id'].startswith('U')}
        if not isinstance(ids,list) or not all(isinstance(i,str) and i in users for i in ids) or not quoted.intersection(ids):
            raise ValueError(key+' 的 selection.ids 必须为真实用户编号列表，至少一个来自本页 U 引文。')
        months = sorted({users[i][4][:7] for i in ids})
        days = {users[i][4][:10] for i in ids}
        if item['kind']=='变化' and len(months)<2:
            raise ValueError(key+' 的跨月变化需要不同月份的用户证据。短期改主意可用转折。')
        if item['kind']=='习惯' and len(days)<2:
            raise ValueError(key+' 的习惯需不同日期的用户证据，不能由一次对话推断。')
        evidence[key] = dict(kind=item['kind'], months=months, days=len(days))
    if len({r[4][:7] for r in users.values()})>1 and not any(
            e['kind'] in ('变化','习惯') and len(e['months'])>1 for e in evidence.values()):
        reason = pitches.get('scopeLimit')
        if not isinstance(reason,str) or len(compact(reason))<10:
            raise ValueError('缺少有跨月依据的变化或习惯。先比较不同月份，无法比较时用 pitches.scopeLimit 说明原因，勿硬凑。')
    return evidence


def audit(folder):
    import replay
    plan=read(folder/'story.json')
    book=replay.compose(folder,folder/'story.json')
    if 'annual' not in book:
        raise ValueError('审稿仅适用于 C 版。')
    previous=read(folder/'leads.json')
    pool=collect(folder)
    if previous!=pool:
        raise ValueError('笔记或证据已更改，已重建线索，请复核选题后再审。')
    tabs=dialogue.unpack(folder,read(folder/'continuous.json')['full'],require=True)
    pitch=verify_pitches(folder,tabs)
    result=feedback(book,plan,pool,tabs)
    result['evidence']=check_selection(book,plan,read(folder/'pitches.json'),tabs)
    result['version']=fingerprint([book,pitch])
    save(folder/'editor-report.json',result)
    save(folder/'reader-copy.json',review_copy(book))
    return result


def approve(folder, reviewer, verdict):
    result=audit(folder)
    if not verdict or len(verdict.strip())<12 or '请替换为此次' in verdict:
        raise ValueError('请记录审稿发现和实际处理结果。')
    save(folder/'review.json',dict(version=result['version'],reviewer=reviewer,verdict=verdict))
    return result


def verify_review(folder,book):
    # Legacy snapshots and direct script users without editorial mode remain supported.
    if not (folder/'leads.json').is_file():
        return
    if not (folder/'review.json').is_file():
        raise ValueError('缺少编辑复核。先用 editor.py audit，完成审稿后再 signoff。')
    review=read(folder/'review.json')
    previous=read(folder/'leads.json')
    pool=collect(folder)
    tabs=dialogue.unpack(folder,read(folder/'continuous.json')['full'],require=True)
    check_selection(book,read(folder/'story.json'),read(folder/'pitches.json'),tabs)
    if (review.get('reviewer') not in ('independent','self') or not isinstance(review.get('verdict'),str)
            or len(review['verdict'].strip())<12 or previous!=pool
            or review.get('version')!=fingerprint([book,verify_pitches(folder,tabs)])):
        raise ValueError('书稿、笔记或选题已更改，请重新审稿。')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    cmds=ap.add_subparsers(dest='action',required=True)
    for k in ('collect','audit'):
        cmds.add_parser(k)
    q=cmds.add_parser('context')
    q.add_argument('ids',nargs='+')
    q.add_argument('--radius',type=int,choices=range(0,6),default=1)
    q=cmds.add_parser('signoff')
    q.add_argument('--by',choices=['independent','self'],required=True)
    q.add_argument('--note',required=True)
    a=ap.parse_args()
    if a.action=='context':
        return show(a.work,a.ids,a.radius)
    if a.action=='collect':
        result=collect(a.work)
        print('已汇总',result['packetCount'],'份阅读笔记，保留',result['momentCount'],'个场面候选。')
        return
    result=audit(a.work) if a.action=='audit' else approve(a.work,a.by,a.note)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError) as e:
        sys.exit(str(e) if isinstance(e,ValueError) else '请检查工作目录中的输入、选题与分镜文件。')

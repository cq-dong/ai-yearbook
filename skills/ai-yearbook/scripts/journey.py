"""Year-long editorial index and validation. Only selected, checked excerpts reach the replay."""
from collections import Counter, defaultdict
from itertools import groupby


def calendar(tabs):
    months = defaultdict(list)
    for row in tabs:
        if row[5].startswith('U'):
            months[int(row[4][5:7])].append(row)
    for bucket in months.values():
        bucket.sort(key=lambda r: (r[1], r[5]))
    return months


def totals(rows):
    return dict(n=len(rows), days=len({r[4][:10] for r in rows}),
                sessions=len({r[0] for r in rows}))


def prepare(tabs):
    """Private leads, not project names. Retain every workspace, even a quiet one."""
    months = calendar(tabs)
    result = []
    previous = {}
    last_seen = {}
    for m in range(1, 13):
        rows = months.get(m, [])
        areas = defaultdict(list)
        for row in rows:
            areas[row[3] or 0].append(row)
        entries = []
        for wid, group in areas.items():
            weeks = []
            for week, chunk in groupby(group, lambda r: (int(r[4][8:10])-1)//7+1):
                subset = list(chunk)
                longest = max(subset, key=lambda r: min(len(r[6].strip()), 240))
                leads = list(dict.fromkeys(r[5] for r in (subset[0], longest, subset[-1])))
                weeks.append(dict(week=week, n=len(subset), leads=leads))
            entry = dict(workspace=wid, **totals(group), weeks=weeks,
                         share=round(100*len(group)/len(rows), 1),
                         first=group[0][4][:10], last=group[-1][4][:10],
                         sources=dict(Counter(r[2] for r in group)))
            if wid:
                entry['lastSeenMonth'] = last_seen.get(wid)
                last_seen[wid] = m
                if previous:
                    old = previous.get(wid, {})
                    entry['delta'] = dict(days=entry['days']-old.get('days',0),
                                          sessions=entry['sessions']-old.get('sessions',0),
                                          points=round(entry['share']-old.get('share',0),1))
            entries.append(entry)
        entries.sort(key=lambda e: (-e['n'], -e['days'], e['workspace']))
        # Different leaders by volume and by days are useful counterexamples.
        known = [item for item in entries if item['workspace']]
        def leaders(field):
            high = max((e[field] for e in known), default=0)
            return [e['workspace'] for e in known if e[field] == high]
        prior = sorted(set(previous)-set(areas)-{0}) if rows else []
        result.append(dict(month=m, **totals(rows), workspaces=entries,
                           leaders={key:leaders(key) for key in ('n','days','sessions')},
                           absentSincePrevious=prior,
                           unknown=len(areas.get(0,[]))))
        previous = {e['workspace']: e for e in entries}
    return result


def seed(tabs):
    observed = sorted(calendar(tabs))
    if len(observed) < 2:
        return None
    return dict(title='', body='', phases=[],
                months=[dict(month=m, items=[]) for m in observed])


def require(condition, reason):
    if not condition:
        raise ValueError('年度轨迹：'+reason)


def fields(obj, allowed):
    require(isinstance(obj, dict) and set(obj) <= set(allowed.split()), '请检查字段 '+allowed)


def build(plan, tabs, text, expand):
    """Recompute from the committed dialogue, never trust editable counts in the index."""
    fields(plan, 'title body phases months')
    months = calendar(tabs)
    ix = {r[5]: r for r in tabs if r[5].startswith('U')}
    authored = plan.get('months')
    require(isinstance(authored, list) and all(isinstance(m, dict) and type(m.get('month')) is int for m in authored)
            and [m['month'] for m in authored] == sorted(months), '按顺序覆盖每个有用户输入的月份一次。')
    highlights = {}
    frames = [dict(month=m, **totals(months.get(m, [])), items=[]) for m in range(1,13)]
    for entry in authored:
        fields(entry, 'month items skip')
        m = entry['month']
        frame = frames[m-1]
        items = entry.get('items', [])
        if entry.get('skip') in ('private','unclear'):
            require(items == [], '略过的月份不能含故事。')
            frame['skip'] = entry['skip']
            continue
        require(isinstance(items, list) and 1 <= len(items) <= 3 and 'skip' not in entry,
                f'{m} 月需写一至三件具体工作，隐私或证据不足请标记 skip。')
        used = set()
        names = set()
        for item in items:
            fields(item, 'name action scope refs')
            name = text(item.get('name'), 14, '工作短名')
            require(name not in names, '同月同一主题请合并。')
            names.add(name)
            refs = item.get('refs')
            require(isinstance(refs, list) and 1 <= len(refs) <= 5, '每件事都要有当月用户引文。')
            selected = []
            quotes = []
            for ref in refs:
                fields(ref, 'id quote')
                rid = ref.get('id')
                require(isinstance(rid, str) and rid in ix, '只能用本批用户输入 U 编号。')
                r = ix[rid]
                quote = text(ref.get('quote'), 54, '轨迹引文')
                require(int(r[4][5:7]) == m and quote in r[6] and '已隐去' not in quote,
                        f'{m} 月引文与月份或正文不匹配：{rid}')
                require(not selected or selected[-1][1] <= r[1], '同一项的引文请按时间排序。')
                selected.append(r)
                quotes.append(dict(who='你', side='U', quote=quote, source=r[2], stamp=r[4][5:].replace('T',' ')))
            require(len({r[5] for r in selected}) == len(selected), '不要重复引用同一条输入。')
            scope = item.get('scope', 'moment')
            require(scope in ('workspace','session','moment'), '范围应为 workspace、session 或 moment。')
            if scope == 'moment':
                group = selected
            else:
                col = 3 if scope == 'workspace' else 0
                keys = {r[col] for r in selected}
                require(all(keys), '未识别的目录不能作为同一个项目合计。')
                group = [r for r in months[m] if r[col] in keys]
            ids = {r[5] for r in group}
            require(not used.intersection(ids), '同月工作范围重叠，混合目录请用独立会话或仅引文。')
            used.update(ids)
            action = text(expand(item.get('action'), {}), 42, '当月具体动作')
            record = dict(name=name, action=action, scope=scope, refs=quotes)
            if scope != 'moment':
                record.update(totals(group), share=round(100*len(group)/len(months[m]), 1))
            frame['items'].append(record)
        highlights[m] = frame
    phases = plan.get('phases', [])
    require(isinstance(phases, list), 'phases 应为数组。')
    covered = []
    spans = []
    for phase in phases:
        fields(phase, 'start end focus change')
        a,b = phase.get('start'),phase.get('end')
        require(type(a) is int and type(b) is int and 1 <= a <= b <= 12, '阶段月份范围无效。')
        span = list(range(a,b+1))
        require(all(n in highlights for n in span), '阶段不能跨过无记录或略过的月份。')
        covered.extend(span)
        focus = text(phase.get('focus'), 12, '阶段主题')
        change = text(expand(phase.get('change'), {}), 38, '阶段变化')
        period = f'{a} 月' if a == b else f'{a}–{b} 月'
        spans.append(dict(period=period, focus=focus, change=change, start=a, end=b))
        for n in span:
            highlights[n]['phase'] = len(spans)-1
    require(covered == list(highlights), '阶段要按时间顺序覆盖所有写了故事的月份，不重叠。')
    if not spans:
        return None
    return dict(title=text(expand(plan.get('title'), {}),23,'轨迹标题',2),
                body=text(expand(plan.get('body'), {}),72,'变化概述',3),
                months=frames, phases=spans)


def check_private(plan, tabs):
    """Block references to skipped months. Authored paraphrases still need editorial review."""
    private = {m['month'] for m in plan['annual']['journey']['months'] if m.get('skip') == 'private'}
    if not private:
        return
    hidden = {r[5] for r in tabs if int(r[4][5:7]) in private}
    used = set()
    for page in plan['annual']['pages']:
        used.update(q['id'] for q in page['refs'])
    for item in [*plan.get('scenes', []), plan.get('voice', {})]:
        used.update('U'+str(q['id']) for q in item.get('rows', []))
    for project in plan.get('projects', []):
        used.update('U'+str(n) for n in project.get('refs', []))
    used.update('U'+str(n) for n in plan.get('key_ids', []))
    require(not used.intersection(hidden), '其他页面引用了标记为 private 的月份。请改选引文。')


def insert(c, index, tabs, book, text, expand, required):
    """Expand a single journal slot into a recap and a browsable calendar."""
    if 'journey' not in c:
        require(not required, '缺少 journey。请从本批 annual.seed.json 补回全年分析。')
        return
    require('journey' not in index and all(not k.startswith('period-') for k in index),
            'journey 和 period- 是保留页名。')
    result = build(c['journey'], tabs, text, expand)
    index.add('journey')
    if not result:
        book['journeyOmitted'] = True
        return
    book['journey'] = result


def expand_groups(book):
    groups = book['annual']['groups']
    if book.get('journeyOmitted'):
        for g in groups:
            g['items'] = [key for key in g['items'] if key != 'journey']
        groups[:] = [g for g in groups if g['items']]
        return
    route = book.get('journey')
    if not route:
        return
    slots = []
    # Balance recap pages so a fourth phase does not become a lonely row.
    spans = route['phases']
    while spans:
        take = 2 if len(spans) == 4 else 3
        batch, spans = spans[:take], spans[take:]
        rid = 'period-'+str(len(slots)+1)
        slots.append(rid)
        refs = []
        lines = []
        for phase in batch:
            lines.append(dict(label=phase['period']+' · '+phase['focus'], detail=phase['change']))
            for m in sorted({phase['start'],phase['end']}):
                refs.extend(item['refs'][0] for item in route['months'][m-1]['items'])
        refs.sort(key=lambda q:q['stamp'])
        continued = f"{batch[0]['start']} 月到 {batch[-1]['end']} 月"
        book['annual']['pages'].append(dict(id=rid, by='这一年在忙什么 · '+str(len(slots)),
           title=route['title'] if len(slots)==1 else continued+'，\n你又在忙什么？',
           body=route['body'] if len(slots)==1 else '翻到下一段，看看当时你和 AI 一起做了哪些事。',
           style='letter', refs=refs, lines=lines,
           detail='每段列出起止月份的例子。下一节的月历可查看逐月引文。记录空白不代表没有使用。'))
    for g in groups:
        g['items'] = [k for key in g['items'] for k in (slots+['journey'] if key=='journey' else [key])]

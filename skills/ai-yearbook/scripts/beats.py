"""Check the interaction against source roles and timestamps before rendering."""
import re

DIGITS='零一二三四五六七八九'
RELATIVE=re.compile(r'(?<![百千万])([零一二三四五六七八九十两半]+)(秒钟?|分钟|小时)(以内|之内|内|不到)')


def bounded(value):
    if value=='半':
        return .5
    value=value.replace('两','二')
    if len(value)==1 and value in DIGITS:
        return DIGITS.index(value)
    if re.fullmatch('[一二三四五六七八九]?十[一二三四五六七八九]?',value):
        a,b=value.split('十')
        return (DIGITS.index(a) if a else 1)*10+(DIGITS.index(b) if b else 0)
    return None


def check_time(title,stamps):
    if len(stamps)<2:
        return
    for amount,unit,limit in RELATIVE.findall(title.replace('\n','')):
        n=bounded(amount)
        if n is None:
            continue
        seconds=n*{'秒':1,'秒钟':1,'分钟':60,'小时':3600}[unit]
        if stamps[-1]-stamps[0]>seconds*1000:
            raise ValueError('标题时限与本页首末引文不符。写清比较对象，改用 {{spanSeconds}} 或相邻 {{gap2}}，也可去掉时限。')


def attach(page,item,stamps,ids,ix,metrics):
    action=item.get('action')
    if not action:
        return
    if action not in ('reveal','timeline','compare','relay','repeat'):
        raise ValueError('未知故事动作。')
    if item['style'] not in ('strip','dialog','pair') or not 2<=len(ids)<=3:
        raise ValueError('故事动作需配合两或三条引文的短卡。')
    if action=='compare' and len(ids)!=2:
        raise ValueError('compare 只接受两条引文。')
    if action=='timeline' and stamps[0]>=stamps[-1]:
        raise ValueError('时间回放需要不同时间的引文。')
    if action=='relay' and not page.get('relay'):
        raise ValueError('交接动作需要通过 relay 共同引文校验。')
    if action=='repeat' and (not item.get('echo') or not all(item['echo'] in r['quote'] for r in page['refs'][1:])):
        raise ValueError('复读动作需有 echo，首末助手引文都需包含该短语。')
    if action=='repeat':
        page['count']=metrics['echoCount']
    if action=='relay' and ix[ids[-1]][2]==ix[ids[0]][2]:
        raise ValueError('接力的终点与起点应来自不同助手。')
    page['action']=action
    page['elapsedMs']=[t-stamps[0] for t in stamps]
    page['sameSession']=len({ix[k][0] for k in ids})==1

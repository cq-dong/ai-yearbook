"""Selected per-response usage records only. Never sum running counters."""
from collections import Counter,defaultdict
from features import when
import local
import json

SUPPORTED=(local.CODEX,local.CLAUDE,local.DSH)


def amount(source,usage):
    if not isinstance(usage,dict):
        return None
    if source==local.DSH:
        fields=['totalTokens']
    elif source==local.CODEX:
        fields=['total_tokens']
    else:
        fields=['input_tokens','output_tokens']
        fields+=[k for k in ('cache_creation_input_tokens','cache_read_input_tokens') if k in usage]
    if any(type(usage.get(k)) is not int or usage[k]<0 for k in fields):
        return None
    return sum(usage[k] for k in fields) or None


def entries(source,path):
    sid=''
    if source==local.DSH:
        sid=path.parent.name if path.name.startswith('session.') else path.stem
    if source==local.CODEX:
        sid=path.name.split('.jsonl')[0]
    with local.stream(path) as f:
        for raw in f:
            if not any(v in raw[:1000] for v in (b'"session_meta"',b'"session"',b'"token_usage_record"',b'"assistant/message"',b'"assistant"')):
                continue
            try:
                a=json.loads(raw)
            except (ValueError,RecursionError):
                continue
            if not isinstance(a,dict):
                continue
            kind=a.get('type')
            if source==local.CODEX:
                d=a.get('payload')
                if not isinstance(d,dict):
                    continue
                if kind=='session_meta':
                    sid=d.get('id') or d.get('session_id') or sid
                    continue
                if kind!='token_usage_record' or any(d.get(k) and d[k]!=sid for k in ('session_id','thread_id')):
                    continue
                yield sid,d.get('response_id'),a.get('timestamp'),d.get('usage')
            elif source==local.CLAUDE:
                d=a.get('message')
                if kind=='assistant' and isinstance(d,dict) and not a.get('isSidechain'):
                    yield a.get('sessionId') or path.name.split('.jsonl')[0],d.get('id'),a.get('timestamp'),d.get('usage')
            elif source==local.DSH:
                if kind=='session':
                    sid=a.get('id') or sid
                d=a.get('data')
                if kind=='assistant/message' and isinstance(d,dict) and isinstance(d.get('message'),dict):
                    yield sid,d['message'].get('id'),a.get('time') or a.get('timestamp'),d.get('usage')


def totals(files,eligible,year,zone,cutoff=None):
    # eligible[(source, native session ID)] = first matching user timestamp in ms
    seen=defaultdict(dict)
    dup,skips=Counter(),Counter()
    active=defaultdict(set)
    for source,path,mod in files:
        if source not in SUPPORTED or mod is not local:
            continue
        try:
            for sid,mid,time,usage in entries(source,path):
                key=source,str(sid)
                if key not in eligible:
                    continue
                try:
                    stamp,dt=when(time,zone)
                except (ValueError,TypeError,OverflowError,OSError):
                    continue
                if dt.year!=year or (cutoff is not None and stamp>cutoff) or stamp<eligible[key]:
                    continue
                count=amount(source,usage)
                if not count or not isinstance(mid,str) or not mid:
                    skips[source]+=1
                    continue
                # Multiple content blocks can carry a copy of the same usage.
                # DSH message IDs can be session-local.
                identity=(str(sid),mid) if source==local.DSH else mid
                if identity in seen[source]:
                    dup[source]+=1
                seen[source][identity]=max(count,seen[source].get(identity,0))
                active[source].add(str(sid))
        except (OSError,EOFError,ValueError,ModuleNotFoundError):
            skips[source]+=1
    return {src:dict(total=sum(records.values()),sessions=len(active[src]),responses=len(records),
                     duplicates=dup[src],skipped=skips[src]) for src,records in seen.items() if records}

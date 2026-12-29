"""Local bridge for custom chat clients. No API key, endpoint, request headers or tool data."""
import json,hashlib
from pathlib import Path
from features import when
from cloud import CLIENT_ALIASES, _canonical_source
from datetime import timezone

NAME='API 客户端'
ALLOWED={'Codex','Claude Code','DeepSeek Harness','OpenCode','ChatGPT','Claude','DeepSeek','Gemini',NAME,*CLIENT_ALIASES}

def rows(path, scoped=False):
    """Accept explicit, timestamped plain-text turns. Fail closed instead of scanning another source."""
    # Exporters may restart anonymous IDs at s1 in each file. Never pair across files.
    prefix='import:'+hashlib.sha256(str(Path(path).resolve()).encode('utf-8','surrogatepass')).hexdigest()+':' if scoped else ''
    with Path(path).open(encoding='utf-8-sig') as fp:
        for n,line in enumerate(fp,1):
            if not line.strip():continue
            try:
                o=json.loads(line)
                if not isinstance(o,dict):raise ValueError()
                role=o['role']
                if role not in ('user','assistant'):continue
                sid=o['session_id'];body=o['content'];source=o.get('source',NAME)
                if not all(isinstance(x,str) and x.strip() for x in (sid,body,source)):raise ValueError()
                source=_canonical_source(source)
                if source not in ALLOWED:source=NAME
                when(o['timestamp'],timezone.utc)
                project=o.get('project','')
                if not isinstance(project,str):raise ValueError()
                yield dict(source=source,session=prefix+sid,mid=str(o.get('id') or ''),ts=o['timestamp'],role=role,text=body,project=project)
            except (ValueError,TypeError,KeyError,OverflowError,RecursionError,OSError) as exc:
                raise ValueError(f'JSONL 第 {n} 行不符合要求，请检查 session_id、role、timestamp 和 content。') from exc

def events(source,path,stats):
    for row in rows(path,scoped=True):
        if row['role']=='user':yield row

def replies(path, scoped=False):
    for row in rows(path,scoped=scoped):
        if row['role']=='assistant':
            yield row['source'],row['session'],row['ts'],row['text'],'answer'

"""Local bridge for custom chat clients. No API key, endpoint, request headers or tool data."""
import json
from pathlib import Path
from features import when
from datetime import timezone

NAME='API 客户端'
ALLOWED={'Codex','Claude Code','DeepSeek Harness','OpenCode','ChatGPT','Claude','DeepSeek','Gemini',NAME}

def rows(path):
    """Accept explicit, timestamped plain-text turns. Fail closed instead of scanning another source."""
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
                if source not in ALLOWED:source=NAME
                when(o['timestamp'],timezone.utc)
                project=o.get('project','')
                if not isinstance(project,str):raise ValueError()
                yield dict(source=source,session=sid,mid=str(o.get('id') or ''),ts=o['timestamp'],role=role,text=body,project=project)
            except (ValueError,TypeError,KeyError,OverflowError,RecursionError,OSError) as exc:
                raise ValueError(f'JSONL 第 {n} 行不符合要求，请检查 session_id、role、timestamp 和 content。') from exc

def events(source,path,stats):
    for row in rows(path):
        if row['role']=='user':yield row

def replies(path):
    for row in rows(path):
        if row['role']=='assistant':
            yield row['source'],row['session'],row['ts'],row['text'],'answer'

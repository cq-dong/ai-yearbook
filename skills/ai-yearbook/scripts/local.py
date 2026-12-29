"""Read the conversation files in place. Only user-authored text leaves each adapter."""
import collections
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess

CODEX = 'Codex'
DSH = 'DeepSeek Harness'
CLAUDE = 'Claude Code'
MINI = 'MiniMax Code'
GEMINI = 'Gemini CLI'
OPEN = 'OpenCode'
WB = ('WorkBuddy', 'CodeBuddy')
CL = (CLAUDE, 'QoderWork', 'Qoder')
PATTERNS = {
    CODEX: ('sessions/**/rollout-*.jsonl*', 'archived_sessions/**/rollout-*.jsonl*'),
    DSH: ('sessions/**/session*.jsonl*', 'profiles/*/sessions/**/session*.jsonl*'),
    CLAUDE: ('projects/*/*.jsonl*',), 'QoderWork': ('projects/*/*.jsonl*',),
    'Qoder': ('projects/*/*.jsonl*',), 'WorkBuddy': ('projects/*/*.jsonl*',),
    'CodeBuddy': ('projects/*/*.jsonl*',),
    MINI: ('v2/sessions/**/messages.jsonl*',),
    GEMINI: ('tmp/*/chats/session-*.json', 'tmp/*/chats/session-*.jsonl'),
    OPEN: ('opencode.db', 'storage/message/*/*.json'),
}


def paths(source, root):
    if root.is_file():
        yield source, root
        return
    for pattern in PATTERNS[source]:
        for p in root.glob(pattern):
            if p.name.endswith(('.json', '.jsonl', '.jsonl.zst', '.jsonl.zstd', '.db')) and p.is_file():
                yield source, p


def discover(home):
    roots = [(CODEX, '.codex', 'CODEX_HOME'), (CLAUDE, '.claude', 'CLAUDE_CONFIG_DIR'),
             (DSH, '.dsh', 'DSH_HOME'), (OPEN, '.local/share/opencode', ''),
             (GEMINI, '.gemini', ''), (MINI, '.minimax', 'MINIMAX_DATA_DIR'),
             ('WorkBuddy', '.workbuddy', ''), ('CodeBuddy', '.codebuddy', ''),
             ('QoderWork', '.qoderwork', ''), ('Qoder', '.qoder', '')]
    for src, folder, env in roots:
        yield from paths(src, home/folder)
        if home == Path.home() and env and os.getenv(env):
            yield from paths(src, Path(os.environ[env]).expanduser())
    if home == Path.home():
        if os.getenv('OPENCODE_DB'):
            yield from paths(OPEN, Path(os.environ['OPENCODE_DB']).expanduser())
        if os.getenv('XDG_DATA_HOME'):
            yield from paths(OPEN, Path(os.environ['XDG_DATA_HOME'])/'opencode')


@contextlib.contextmanager
def stream(p):
    if p.suffix not in ('.zst', '.zstd'):
        with p.open('rb') as f:
            yield f
        return
    try:
        from compression import zstd
        zopen = zstd.open
    except ImportError:
        try:
            from zstandard import open as zopen
        except ImportError:
            zopen = None
    if zopen:
        with zopen(p, 'rb') as f:
            yield f
    elif shutil.which('zstd'):
        # Open paths with Python's Unicode-aware file API. Some Windows zstd CLIs
        # cannot open a non-ASCII profile name passed through argv.
        cmd = [shutil.which('zstd'), '-qdc']
        with p.open('rb') as source:
            proc = subprocess.Popen(cmd, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            yield proc.stdout
            if proc.wait() != 0:
                raise OSError("zstd stream")
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
            proc.wait()
    else:
        raise ModuleNotFoundError('zstandard')


def records(p, stats, match=None):
    with stream(p) as f:
        for raw in f:
            if not raw.strip():
                continue
            head = raw[:640]
            if match and not match.search(head) and len(raw) > 640 and b'"type"' in head:
                continue
            try:
                obj = json.loads(raw)
                if not isinstance(obj, dict):
                    raise ValueError()
            except (ValueError, RecursionError):
                stats['bad_json'] += 1
                continue
            yield obj


def txt(blocks):
    if isinstance(blocks, str):
        return blocks
    if not isinstance(blocks, list):
        return ''
    return '\n'.join(b if isinstance(b, str) else b['text'] for b in blocks
                     if isinstance(b, str) or (isinstance(b, dict) and b.get('type', 'text') in
                                               ('text', 'input_text', 'Text') and isinstance(b.get('text'), str) and not b.get('synthetic') and not b.get('ignored')))


def event(source, sid, mid, ts, text, project=''):
    return dict(source=source, session=sid, mid=mid, ts=ts, text=text, role='user', project=project)


def codex(p, stats):
    sid = p.name.split('.jsonl')[0]
    cwd = ''
    choices = collections.defaultdict(list)
    # Prefer committed UI events. Old releases wrote event_msg.user_message, then response_item only.
    scan = re.compile(rb'"(session_meta|user_message|UserMessage|userMessage|user|turn_aborted)"')
    for a in records(p, stats, scan):
        d = a.get('payload')
        if not isinstance(d, dict):
            continue
        kind = a.get('type')
        ts = a.get('timestamp')
        if kind == 'session_meta':
            src = d.get('source')
            if (isinstance(src, dict) and 'subagent' in src) or src == 'subagent' or d.get('thread_source') in ('subagent', 'guardian_review', 'agent_created_thread'):
                stats['child_files'] += 1
                return
            if src == 'exec' or d.get('thread_source') in ('automation', 'scheduled'):
                stats['batch_files'] += 1
                return
            sid = d.get('id') or d.get('session_id') or sid
            cwd = d.get('cwd', '')
        elif kind == 'event_msg':
            item = d.get('item') or {}
            if d.get('type') == 'item_completed' and isinstance(item, dict) and item.get('type') in ('UserMessage', 'userMessage'):
                if d.get('thread_id') and d['thread_id'] != sid:
                    stats['inherited'] += 1
                    continue
                choices[0].append(event(CODEX, sid, item.get('id'), d.get(
                    'started_at_ms') or ts, txt(item.get('content')), cwd))
            elif d.get('type') == 'user_message':
                choices[1].append(event(CODEX, sid, d.get('id'), ts, txt(d.get('message')), cwd))
        elif kind == 'response_item' and d.get('role') == 'user' and d.get('type') == 'message':
            choices[2].append(event(CODEX, sid, d.get('id'), ts, txt(d.get('content')), cwd))
    if choices:
        yield from choices[min(choices)]


def deepseek(p, stats):
    sid = p.parent.name if p.name.startswith('session.') else p.stem
    cwd = ''
    for a in records(p, stats, re.compile(rb'"(session|user/message|user)"')):
        k = a.get('type')
        if k == 'session':
            if a.get('delegationDepth') or a.get('parentSessionId'):
                stats['child_files'] += 1
                return
            sid = a.get('id') or sid
            cwd = a.get('cwd', '')
        elif k in ('user/message', 'user'):
            d = a.get('data') or a.get('message') or a
            if not isinstance(d, dict):
                continue
            src = d.get('source') or {}
            if isinstance(src, dict):
                src = src.get('kind')
            if src and src not in ('user', 'human'):
                stats['internal'] += 1
                continue
            yield event(DSH, sid, d.get('id'), a.get('time') or a.get('timestamp'), txt(d.get('content')), cwd)


def chats(src, p, stats):
    scan = re.compile(rb'"(user|message_id)"') if src != MINI else None
    for a in records(p, stats, scan):
        d = a.get('message') or a
        if not isinstance(d, dict) or d.get('role', a.get('type')) != 'user':
            continue
        if src in CL and a.get('type') != 'user':
            continue
        if a.get('isSidechain') or a.get('isMeta') or a.get('isCompactSummary') or a.get('toolUseResult') or (a.get('origin') if isinstance(a.get('origin'), dict) else {}).get('kind') in ('agent', 'system', 'task'):
            stats['internal'] += 1
            continue
        if src in WB and (a.get('type') != 'message' or (a.get('providerData') or {}).get('startsNewUserRequest') is False):
            stats['internal'] += 1
            continue
        s = txt(d.get('content'))
        if not s:
            stats['nontext_or_tool'] += 1
            continue
        sid = a.get('sessionId') or p.name.split('.jsonl')[0]
        if src == MINI:
            sid = p.parent.name
            loc = d.get('canonicalTextRange') or {}
            if isinstance(d.get('genuineUserQueryText'), str):
                s = d['genuineUserQueryText']
            elif loc:
                try:
                    start, end = int(loc['startOffset']), int(loc['endOffset'])
                    if not 0 <= start <= end:
                        raise ValueError()
                    s = s.encode('utf-16-le')[2*start:2*end].decode('utf-16-le')
                except (KeyError, TypeError, ValueError):
                    stats['bad_range'] += 1
                    continue
        yield event(src, sid, a.get('uuid') or a.get('message_id') or a.get('id'), d.get('timestamp') or a.get('timestamp'), s, a.get('cwd', ''))


def gemini_messages(p, stats):
    if p.suffix == '.json':
        d = json.loads(p.read_bytes())
        rows = d.get('messages', []) if isinstance(d, dict) else d
        sid = d.get('sessionId') if isinstance(d, dict) else None
    else:
        rows = records(p, stats)
        sid = None
    for a in rows:
        if not isinstance(a, dict):
            continue
        sid = a.get('sessionId') or sid
        yield sid or p.stem, a


def gemini(p, stats):
    for sid, a in gemini_messages(p, stats):
        if a.get('type') == 'user':
            yield event(GEMINI, sid, a.get('id'), a.get('timestamp'), txt(a.get('content')), p.parent.parent.name)


def opencode(p, stats):
    if p.suffix == '.json':
        d = json.loads(p.read_bytes())
        if d.get('role') != 'user':
            return
        mid = d.get('id') or p.stem
        if not re.fullmatch(r'[\w-]+', mid):
            return
        parts = [json.loads(f.read_bytes()) for f in sorted((p.parents[2]/'part'/mid).glob('*.json'))]
        yield event(OPEN, d.get('sessionID') or p.parent.name, mid, d.get('time', {}).get('created'), txt(parts))
        return
    with contextlib.closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro', uri=True, timeout=3)) as c:
        c.execute('PRAGMA query_only=ON')
        tables = {t[0] for t in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        known = False
        for new in (True, False):
            m, s, part = ('session_message', 'session_v2', 'session_part') if new else (
                'message', 'session', 'part')
            if m not in tables:
                continue
            known = True
            cols = {r[1] for r in c.execute('PRAGMA table_info('+s+')')} if s in tables else set()
            cwd = 's.directory' if 'directory' in cols else "''"
            join = f'LEFT JOIN {s} s ON s.id=m.session_id' if 'id' in cols else ''
            parent = 'AND s.parent_id IS NULL' if 'parent_id' in cols else ''
            role = "m.type='user'" if new else "json_valid(m.data) AND json_extract(m.data,'$.role')='user'"
            query = f'SELECT m.session_id,m.id,m.time_created,m.data,{cwd} FROM {m} m {join} WHERE {role} {parent}'
            for sid, mid, ts, raw, proj in c.execute(query):
                try:
                    data = json.loads(raw)
                    if data.get('synthetic'):
                        continue
                    body = txt(data.get('text') or data.get('content'))
                    if not body and part in tables:
                        order = 'ordinal' if new else 'id'
                        body = txt([json.loads(r[0]) for r in c.execute(
                            f'SELECT data FROM {part} WHERE message_id=? ORDER BY {order}', (mid,))])
                    yield event(OPEN, sid, mid, ts, body, proj)
                except (ValueError, AttributeError):
                    stats['bad_json'] += 1
        if not known:
            stats['unknown_schema'] += 1


def events(source, path, stats):
    if source == CODEX:
        yield from codex(path, stats)
    elif source == DSH:
        yield from deepseek(path, stats)
    elif source == OPEN:
        yield from opencode(path, stats)
    elif source == GEMINI:
        yield from gemini(path, stats)
    else:
        yield from chats(source, path, stats)

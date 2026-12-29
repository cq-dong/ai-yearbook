#!/usr/bin/env python3
"""Build AI Yearbook from private local conversations. No network requests."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from collections import Counter, defaultdict
import tempfile
import sqlite3
import secrets
import re
import random
from pathlib import Path
import zipfile
import json
import hashlib
import argparse
import sys
sys.dont_write_bytecode = True
import extra
import editors
import local
from features import clean, features, when

# zipimport exposes the archive without extracting scripts or touching the user's HOME.
ROOT = (zipfile.Path(__loader__.archive)/'ai-yearbook' if hasattr(__loader__, 'archive')
        else Path(__file__).resolve().parents[1])
NAMES = {k: k for k in list(local.PATTERNS)+['ChatGPT', 'Microsoft Copilot', 'Perplexity', 'Claude', 'DeepSeek', 'Windsurf', 'Workspace', 'Cursor',
                                             'Cline', 'Roo Code', 'Kimi CLI', 'Qwen Code', 'OpenClaw', 'Pi', 'Gemini', 'GitHub Copilot CLI', 'VS Code Copilot', '通用导入', '云端导出', '演示', 'API 客户端']}
NAMES.update({'cursor': 'Cursor', 'vscode-copilot': 'VS Code Copilot', 'cline': 'Cline', 'roo-code': 'Roo Code', 'kimi-cli': 'Kimi CLI', 'github-copilot-cli': 'GitHub Copilot CLI',
             'pi': 'Pi', 'openclaw': 'OpenClaw', 'claude.ai': 'Claude', 'deepseek-chat': 'DeepSeek', 'claude-code': 'Claude Code', 'gemini-cli': 'Gemini CLI', 'minimax': 'MiniMax Code', 'dsh': 'DeepSeek Harness'})
NAMES.update(extra.DIALOGUE_NAMES)
NAMES = {k.lower(): v for k, v in NAMES.items()}


def trusted(name):
    return NAMES.get(str(name).strip().lower(), '通用导入')


def tzarg(val):
    if val == 'local':
        return None
    if val == 'UTC':
        return timezone.utc
    if re.fullmatch('[+-](0[0-9]|1[0-4]):[0-5][0-9]', val):
        return timezone((1 if val[0] == '+' else -1)*timedelta(hours=int(val[1:3]), minutes=int(val[4:])))
    try:
        return ZoneInfo(val)
    except (ValueError, ZoneInfoNotFoundError):
        raise argparse.ArgumentTypeError('时区不可用，请改用 local、UTC、+08:00 或安装 tzdata。')


def imported(candidates):
    # Codex migrations can timestamp an entire old conversation at the import instant.
    roots = set()
    for src, p, _ in candidates:
        if src == local.CODEX:
            for f in p.parents:
                if f.name in ('sessions', 'archived_sessions'):
                    roots.add(f.parent)
                    break
    ids = set()
    for root in roots:
        try:
            x = json.loads((root/'external_agent_session_imports.json').read_bytes())
            ids.update(r['imported_thread_id']
                       for r in x['records'] if isinstance(r, dict) and r.get('imported_thread_id'))
        except (OSError, ValueError, TypeError, KeyError):
            pass
    return ids


def discover(args):
    files = []
    seen = set()
    stats = defaultdict(Counter)

    def add(src, p, reader):
        key = p.resolve()
        if key not in seen:
            files.append((src, p, reader))
            seen.add(key)
    if getattr(args,'transcript',None):
        import transcript
        paths=args.transcript if isinstance(args.transcript,list) else [args.transcript]
        for path in paths:
            source_path=path.expanduser()
            if not source_path.is_file():raise ValueError('请指定可读的 JSONL 文件。')
            add(transcript.NAME,source_path,transcript)
        if not getattr(args,'with_local',False):
            stats[transcript.NAME]['found_files']=len(files)
            return files,stats
    if not args.no_local and not args.demo:
        for home in (args.home or [Path.home()]):
            for mod in [local, editors, extra]:
                for src, p in mod.discover(home.expanduser().resolve()):
                    add(src, p, mod)
    for raw in args.root:
        name, _, path = raw.partition('=')
        name = trusted(name)
        if name not in local.PATTERNS or not path:
            raise SystemExit('请按 --root "Codex=/目录/.codex" 指定客户端目录。')
        found = list(local.paths(name, Path(path).expanduser()))
        if not found:
            raise SystemExit('自定义目录中未找到符合格式的会话文件。')
        for src, p in found:
            add(src, p, local)
    if args.exports:
        import cloud
        for p in args.exports:
            p = p.expanduser()
            if not p.is_file():
                raise SystemExit('导入文件不存在，请指定 JSON、JSONL 或 ZIP 文件。')
            add('云端导出', p, cloud)
    for src, p, mod in files:
        stats[trusted(src)]['found_files'] += 1
        if p.suffix in ('.zst', '.zstd'):
            stats[trusted(src)]['compressed_files'] += 1
    return files, stats


class Store:
    def __init__(self, c, year, zone):
        self.db = c
        self.year = year
        self.zone = zone
        self.capture = None
        self.ids = {}
        self.projects = {}
        self.keys = {}
        self.exact = {}
        self.salt = secrets.token_bytes(16)

    def add(self, row, audit, unreliable=False):
        if row.get('role') != 'user':
            return
        src = trusted(row.get('source'))
        s = clean(row.get('text'), src)
        if not s:
            audit['wrapper_or_empty'] += 1
            return
        if unreliable:
            audit['migration_time'] += 1
            return
        try:
            ms, dt = when(row.get('ts'), self.zone)
        except (ValueError, TypeError, OverflowError, OSError):
            audit['invalid_time'] += 1
            return
        if dt.year != self.year:
            audit['outside_year'] += 1
            return
        if not row.get('session'):
            audit['missing_session'] += 1
            return
        key = src, str(row['session'])
        sess = self.ids.setdefault(key, len(self.ids)+1)
        project = str(row.get('project') or '').strip()
        project = self.projects.setdefault(project, len(self.projects)+1) if project else None
        mid = str(row.get('mid') or '')
        fp = hashlib.blake2b(s.encode('utf-8', 'replace'), key=self.salt, digest_size=16).digest()
        k = (sess, mid) if mid else (sess, ms, fp)
        dupe = self.keys.get(k)
        # Only exact same time AND text across threads. Never fold repeated short replies on their own.
        cross = self.exact.get((ms, fp))
        if not dupe and cross and cross[0] != sess and (cross[1] == src or len(s) >= 16):
            dupe = cross[2]
        intent, n, limits, check, tags = features(s)
        cur = self.db.execute('INSERT INTO events VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?)',
                              (src, sess, project, ms, dt.date().isoformat(), dt.hour, intent, n, limits, check, dupe))
        rid = cur.lastrowid
        self.keys[k] = dupe or rid
        if dupe:
            audit['duplicates'] += 1
        else:
            self.exact[(ms, fp)] = (sess, src, rid)
            audit['kept'] += 1
            if self.capture is not None:
                self.capture(rid, sess, src, dt, s, project, key[1], ms)
            self.db.executemany('INSERT INTO tags VALUES(?,?)', [(rid, t) for t in tags])


def simulate(year, zone):
    rng = random.Random(407)
    day = datetime(year, 1, 1)
    texts = ['解释一下 Python 中协程和线程的区别', '怎么用 SQL 查询数据库中的数据', '帮我调研手机端的界面设计', '写一个网页组件，保持布局不变', '帮我接入智能体和自动化脚本',
             '部署服务端 API 并配置 nginx', '修复 Android 端崩溃，必须先复现', '优化设计稿，保持原有配色', '补充单元测试并验证 Git 分支', '整理实验报告，要求至少给出两组对照', '继续']
    while day.year == year:
        if rng.random() < (.34+.028*day.month):
            for j in range(rng.randint(1, 4)):
                src = rng.choice(['Codex', 'Claude Code', 'Gemini CLI'] +
                                 (['OpenCode', 'DeepSeek Harness', 'Codex'] if day.month > 5 else []))
                t = day.replace(hour=rng.choice(
                    [8, 10, 14, 15, 16, 20, 20, 21, 22]), minute=rng.randint(0, 30), tzinfo=zone)
                for n in range(rng.randint(1, 3+day.month//3)):
                    ix = rng.choice(range(0 if day.month <= 5 else 2, 7 if day.month <= 5 else 11))
                    yield local.event(src, str(day.date())+'-'+str(j), str(n), t.timestamp(), texts[ix], 'demo'+str(j))
                    t += timedelta(minutes=rng.randint(2, 14))
        day += timedelta(days=1)


def build(args, files, stats):
    c = sqlite3.connect(':memory:')
    try:
        return _populate(c, args, files, stats)
    except BaseException:
        c.close()
        raise


def _populate(c, args, files, stats):
    c.row_factory = sqlite3.Row
    c.executescript((ROOT/'sql/schema.sql').read_text(encoding='utf8'))
    zone = tzarg(args.tz)
    now = datetime.now(timezone.utc).astimezone(zone)
    year = args.year or now.year
    c.execute('INSERT INTO run VALUES(?,?,?,?)', (year, args.tz, now.date().isoformat(), int(args.demo)))
    store = Store(c, year, zone)
    store.capture = getattr(args, 'capture', None)
    bad = set()
    if args.demo:
        for row in getattr(args, 'demo_stream', simulate)(year, zone):
            store.add(row, stats['演示'])
    migrated = imported(files)
    for src, p, mod in sorted(files, key=lambda f: (f[0], str(f[1]))):
        name = trusted(src)
        audit = stats[name]
        try:
            source_stream = mod.events(p, audit) if src == '云端导出' else mod.events(src, p, audit)
            cutoff = None
            if src == local.CODEX and migrated and any(v in p.name for v in migrated):
                with local.stream(p) as f:
                    header = json.loads(f.readline())
                    meta = header['payload']
                    if meta.get('id') in migrated:
                        cutoff = when(meta.get('timestamp') or header.get('timestamp'), zone)[0]+60000
            for row in source_stream:
                suspect = False
                if cutoff is not None:
                    try:
                        suspect = abs(when(row['ts'], zone)[0]-(cutoff-60000)) < 60000
                    except (KeyError, ValueError, TypeError, OverflowError, OSError):
                        pass
                store.add(row, audit, suspect)
        except ValueError as exc:
            if src=='API 客户端':raise
            audit['error_ValueError'] += 1
            bad.add(name)
        except ModuleNotFoundError:
            audit['missing_zstd'] += 1
            bad.add(name)
        except Exception as ex:
            # Do not print exceptions containing personal file paths or data fragments.
            audit['error_'+type(ex).__name__] += 1
            bad.add(name)
    for name, stat in stats.items():
        if any(v and (k in ('read_error', 'permission_error', 'sqlite_error', 'unsupported_schema', 'encrypted', 'missing_file', 'unreadable_files', 'zip_limit', 'file_limit', 'unknown_schema', 'limit', 'bad_zip', 'zip_error', 'missing', 'unsupported_format') or k.startswith('error_')) for k, v in stat.items()):
            bad.add(name)
        c.executemany('INSERT INTO audit VALUES(?,?,?)', [(name, k, v) for k, v in stat.items() if v])
    c.commit()
    return c, bad


def report(c):
    def rows(sql): return [dict(r) for r in c.execute('SELECT * FROM '+sql)]
    data = {'run': rows('run')[0], 'summary': rows('overview')[0]}
    for k, query in dict(clients='clients ORDER BY n DESC,source', daily='daily ORDER BY day',
                         activity='activity ORDER BY day,hour,intent', streak='streaks ORDER BY days DESC,start_day LIMIT 1',
                         chain='(SELECT source,start_day,end_day,n,minutes FROM chains ORDER BY n DESC,start_day,session,grp LIMIT 1)',
                         topics='topics ORDER BY months DESC,n DESC,topic',
                         byday='day_topics ORDER BY day,n DESC,topic', tools='day_clients ORDER BY day,n DESC,source', timeline='timeline ORDER BY month,n DESC,source,intent',
                         change='question_change ORDER BY month', rhythm='rhythm ORDER BY weekday,hour', audit='audit ORDER BY adapter,reason').items():
        data[k] = rows(query)
    data['activity'] = [list(x.values()) for x in data['activity']]
    return data


def render(data):
    template = (ROOT/'assets/report.html').read_text(encoding='utf8')
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace(
        '<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return template.replace('__YEARBOOK_DATA__', payload).replace('__YEAR__', str(data['run']['year']))


def main(argv=None):
    ap = argparse.ArgumentParser(description='从本机可读的对话记录生成离线 AI 编程年报，默认当前年。')
    ap.add_argument('--year', type=int)
    ap.add_argument('--tz', default='local', help='local / UTC / +08:00 / Asia/Shanghai')
    ap.add_argument('--out', type=Path, help='输出目录，默认 ai-yearbook-年份')
    ap.add_argument('--scan', action='store_true', help='只检查已知文件位置与数量')
    ap.add_argument('--home', type=Path, action='append', help='替代当前用户主目录，可多次指定')
    ap.add_argument('--root', action='append', default=[], help='额外的客户端数据目录，如 Codex=/backup/.codex')
    ap.add_argument('--no-local', action='store_true', help='关闭默认本机发现')
    ap.add_argument('--import', dest='exports', action='append',
                    type=Path, default=[], help='授权的对话导出文件，可重复')
    ap.add_argument('--demo', action='store_true', help='仅用内置合成数据')
    ap.add_argument('--force', action='store_true', help='更新已有年报文件')
    ap.add_argument('--html-only', action='store_true', help='不保存 SQLite 和统计 JSON')
    args = ap.parse_args(argv)
    if args.year is not None and not 1970 <= args.year <= 9998:
        ap.error('年份需在 1970–9998。')
    if args.no_local and args.home:
        ap.error('--no-local 和 --home 不能一起使用。')
    if args.demo and (args.root or args.exports or args.home or args.scan):
        ap.error('演示不能与真实输入或扫描混用。')
    try:
        zone = tzarg(args.tz)
    except argparse.ArgumentTypeError as e:
        ap.error(str(e))
    if sqlite3.sqlite_version_info < (3, 25, 0):
        ap.error('请使用内置 SQLite 3.25 及以上版本的 Python。')
    if not args.year:
        args.year = datetime.now(timezone.utc).astimezone(zone).year
    out = args.out or Path('ai-yearbook-'+str(args.year)+('-demo' if args.demo else ''))
    files, stats = discover(args)
    if args.scan:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        if not files:
            print('没有发现支持的记录。可通过 --root 或 --import 指定数据。')
        return 0
    targets = ['report.html']+([] if args.html_only else ['yearbook.sqlite', 'summary.json'])
    if any((out/f).exists() for f in targets) and not args.force:
        ap.error('输出文件已存在，请更换输出目录，或确认后添加 --force。')
    protected_paths = {p.resolve() for _, p, _ in files}
    if any((out/f).resolve() in protected_paths for f in targets):
        ap.error('输出与输入文件重名。')
    c, bad = build(args, files, stats)
    data = report(c)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as td:
        temp = Path(td)
        (temp/'report.html').write_text(render(data), encoding='utf8')
        if not args.html_only:
            (temp/'summary.json').write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf8')
            db = sqlite3.connect(temp/'yearbook.sqlite')
            c.backup(db)
            db.close()
        for f in targets:
            (temp/f).chmod(0o600)
            (temp/f).replace(out/f)
    c.close()
    print(json.dumps(dict(overview=data['summary'], audit=stats), ensure_ascii=False, indent=2))
    print(out/'report.html')
    if any(s['missing_zstd'] for s in stats.values()):
        print('部分压缩记录未读。建议 Python 3.14+，也可使用 zstd 命令或 zstandard 包。', file=sys.stderr)
    if bad:
        print('以下来源有文件未完整读取，详见 audit：'+', '.join(sorted(bad)), file=sys.stderr)
    if not data['summary']['n']:
        print('该年没有可计入的消息，请检查年份、时区、导出格式与读取权限。', file=sys.stderr)
        return 2
    return 3 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

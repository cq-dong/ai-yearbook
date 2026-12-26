"""End-to-end synthetic checks. Do not point tests at the user's HOME."""
import contextlib
import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'scripts'))
import yearbook as y
from features import clean, when

S = '2026-04-01T10:00:00Z'


def msg(s, ts=S, mid='id'):
    return dict(role='user', text=s, ts=ts, session='abc', mid=mid, source='Codex')


def rollout(sid='s', source='cli', **kwargs):
    return dict(type='session_meta', timestamp=S, payload=dict(id=sid, source=source, timestamp=S, **kwargs))


def ui(sid='s', mid='m', ts=S):
    return dict(type='event_msg', timestamp=ts, payload=dict(type='item_completed', thread_id=sid, item=dict(type='UserMessage', content=[dict(type='text', text='测试 Python')], id=mid)))


class EndToEnd(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)/'测试 yearbook'
        self.home = self.root/'home'
        self.out = self.root/'out'
        self.home.mkdir(parents=True)

    def file(self, rel, rows):
        p = self.home/rel
        p.parent.mkdir(exist_ok=True, parents=True)
        raw = '\n'.join(json.dumps(x, ensure_ascii=False)
                        if not isinstance(x, str) else x for x in rows)+'\n'
        if p.suffix in ('.zst', '.zstd'):
            try:
                from compression import zstd
                p.write_bytes(zstd.compress(raw.encode()))
            except ImportError:
                if not shutil.which('zstd'):
                    self.skipTest('no zstd on this host')
                p.write_bytes(subprocess.check_output(['zstd', '-qc'], input=raw.encode()))
        else:
            p.write_text(raw, encoding='utf8')
        return p

    def run_cli(self, *extra, rc=0):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            actual = y.main(['--home', str(self.home), '--year', '2026', '--out',
                            str(self.out), '--tz', '+08:00', '--force', *map(str, extra)])
        self.assertEqual(rc, actual)
        data = json.loads((self.out/'summary.json').read_bytes())
        page = (self.out/'report.html').read_text(encoding='utf8')
        self.assertEqual(json.loads(
            re.search(r'<script type="application/json" id="data">(.*?)</script>', page)[1]), data)
        with contextlib.closing(sqlite3.connect((self.out/'yearbook.sqlite').as_uri()+'?mode=ro', uri=True)) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(c.execute('SELECT count(*) FROM turns').fetchone()[0], data['summary']['n'])
            c.executescript((BASE/'sql/yearbook.sql').read_text(encoding='utf8'))
        return data

    def test_codex_prefers_ui_and_ignores_fork_and_automation(self):
        self.file('.codex/sessions/2026/04/01/rollout-a.jsonl', [rollout(),
                                                                 {'type': 'response_item', 'payload': {
                                                                     'role': 'user', 'type': 'message', 'content': 'mirror'}, 'timestamp': S},
                                                                 {'type': 'event_msg', 'payload': {
                                                                     'type': 'user_message', 'message': 'mirror'}, 'timestamp': S},
                                                                 'bad record', '', ui(), ui(), ui('parent')])
        for i, meta in enumerate([rollout(source={'subagent': {}}), rollout(source='exec'), rollout(thread_source='automation')]):
            self.file('.codex/sessions/rollout-'+str(i)+'.jsonl', [meta, ui()])
        d = self.run_cli()
        self.assertEqual(d['summary']['n'], 1)
        self.assertEqual({v['reason']: v['n'] for v in d['audit']},
                         dict(found_files=4, child_files=1, batch_files=2, kept=1, duplicates=1, inherited=1, bad_json=1))

    def test_migration_and_real_followup(self):
        self.file('.codex/external_agent_session_imports.json',
                  [{'records': [{'imported_thread_id': 'migrated'}]}])
        self.file('.codex/archived_sessions/rollout-migrated.jsonl',
                  [rollout('migrated'), ui('migrated'), ui('migrated', 'later', '2026-04-02T10:20:00Z')])
        d = self.run_cli()
        self.assertEqual(d['summary']['n'], 1)
        self.assertEqual(d['summary']['first_day'], '2026-04-02')
        self.assertTrue(any(a['reason'] == 'migration_time' for a in d['audit']))

    def test_zstd_dsh_and_codex(self):
        self.file('.codex/archived_sessions/rollout-s.jsonl.zst', [rollout(), ui()])
        header = dict(type='session', id='dsh', delegationDepth=0)
        user = dict(type='user/message', time=1775037660000,
                    data={'source': {'kind': 'user'}, 'content': [{'type': 'text', 'text': '请验证'}]})
        self.file('.dsh/sessions/a/b/session.v4.jsonl.zstd',
                  [header, user, dict(user, data={'source': {'kind': 'runtime-context'}, 'content': '注入'})])
        self.file('.dsh/sessions/a/c/session.v4.jsonl.zstd', [dict(header, delegationDepth=1), user])
        self.assertEqual(self.run_cli()['summary']['n'], 2)

    def test_claude_qoder_workbuddy_wrappers(self):
        a = dict(type='user', message=dict(role='user', content='帮我做一个演示'), timestamp=S, sessionId='p')
        self.file('.claude/projects/a/1.jsonl', [a, dict(a, isSidechain=True), dict(a, isMeta=True), dict(
            a, message={'role': 'user', 'content': [{'type': 'tool_result', 'content': 'wrong'}]})])
        self.file('.qoderwork/projects/a/1.jsonl',
                  [dict(a, message={'role': 'user', 'content': '测试 SQL'})])
        wb = dict(type='message', role='user', timestamp=S,
                  content='<system-reminder>调试</system-reminder><user_query>写一个网页</user_query>')
        self.file('.workbuddy/projects/b/x.jsonl',
                  [wb, dict(wb, providerData={'startsNewUserRequest': False})])
        self.assertEqual(self.run_cli()['summary']['sources'], 3)
        self.assertEqual(clean(
            '## New Messages\n\n- From `user` [message]: 继续\n- From `bot`: 不要记录\n## Current Task Board Summary\n自动消息', 'Codex'), '继续')
        self.assertFalse(clean('## New Messages\n\n- From `bot`: 自动生成', 'Claude Code'))
        self.assertFalse(clean('<task-notification>hello', 'Claude Code'))

    def test_minimax_utf16_and_gemini(self):
        self.file('.minimax/v2/sessions/2026/04/01/a/messages.jsonl', [{'message_id': 'a', 'message': {'role': 'user', 'timestamp': S, 'canonicalTextRange': {
                  'startOffset': 2, 'endOffset': 4}, 'content': [{'type': 'text', 'text': '🐳测试安装'}]}}, {'message': {'role': 'compactionSummary', 'content': '压缩摘要'}}])
        self.file('.gemini/tmp/z/chats/session-0.json',
                  [{'sessionId': 'g', 'messages': [{'type': 'user', 'timestamp': S, 'content': [{'text': '开发安卓'}]}]}])
        d = self.run_cli()
        self.assertEqual(d['summary']['n'], 2)
        self.assertEqual(d['change'][0]['median_chars'], 3)

    def test_both_opencode_schemas_read_only(self):
        p = self.home/'.local/share/opencode/opencode.db'
        p.parent.mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(p)) as c:
            c.executescript("""CREATE TABLE session(id TEXT,parent_id TEXT,directory TEXT);
            INSERT INTO session VALUES ('s',NULL,'/secret');
            CREATE TABLE message(id TEXT,session_id TEXT,time_created INTEGER,data TEXT);
            INSERT INTO message VALUES ('m','s',1775037660000,'{"role":"user"}');
            CREATE TABLE part(id TEXT,message_id TEXT,data TEXT);
            INSERT INTO part VALUES ('p','m','{"type":"text","text":"SQL 查询"}');
            CREATE TABLE session_message(id TEXT,session_id TEXT,time_created INTEGER,type TEXT,data TEXT);
            INSERT INTO session_message VALUES ('new','s2',1775037670000,'user','{"text":"测试"}');""")
        before = p.read_bytes()
        self.assertEqual(self.run_cli()['summary']['n'], 2)
        self.assertEqual(before, p.read_bytes())

    def test_timezone_year_boundary_chains_and_dedup(self):
        records = [msg('继续', '2025-12-31T16:00:01Z', 'a'), msg('继续', '2025-12-31T16:20:01Z', 'b'),
                   msg('继续', '2025-12-31T16:40:02Z', 'c'), msg('继续', '2026-01-02T00:00:00+08:00', 'd'), msg('上年', '2025-12-31T15:59:59Z', 'e'), msg('下年', '2026-12-31T16:00:00Z', 'f')]
        p = self.file('a.jsonl', records)
        q = self.file('b.jsonl', records)
        data = self.run_cli('--import', p, '--import', q, '--import', p)
        self.assertEqual(data['summary']['n'], 4)
        self.assertEqual(data['chain'][0]['n'], 2)
        self.assertEqual(data['streak'][0]['days'], 2)
        self.assertEqual(data['daily'][0]['day'], '2026-01-01')
        self.assertEqual(sum(a['n'] for a in data['audit'] if a['reason'] == 'duplicates'), 4)
        self.assertEqual(self.run_cli('--import', p, '--import', q), data)

    def test_missing_and_hidden(self):
        p = self.file('conversations.json', [[dict(id='c', current_node='b', update_time=1775037660, mapping={
            'a': {'message': dict(role='user', content={'parts': ['missing']})},
            'b': {'parent': 'a', 'message': dict(role='user', create_time=1775037660, metadata={'is_visually_hidden_from_conversation': True}, content={'parts': ['context']})}})]])
        d = self.run_cli('--import', p, rc=2)
        self.assertEqual(d['summary']['n'], 0)

    def test_no_raw_output(self):
        payloads = ['sk-fake-test-token-123456', 'alice@example.test', '/Users/alice/SecretProject',
                    '13900000000', '内测活动计划', 'SECRET_REPO_NAME', '</script><img src=x onerror=alert(2)>']
        x = dict(msg(' '.join(payloads)), source='client-secret-name',
                 project='workspace-secret', session='id-secret-123', mid='msg-secret-abc')
        p = self.file('private.jsonl', [x])
        self.run_cli('--import', p)
        for f in self.out.iterdir():
            raw = f.read_bytes()
            for s in payloads+[x[k] for k in ['source', 'project', 'session', 'mid']]:
                self.assertNotIn(s.encode(), raw)

    def test_empty_and_dates(self):
        self.assertEqual(self.run_cli(rc=2)['summary']['n'], 0)
        with self.assertRaises(ValueError):
            when('2026-05-01T15:00:00', None)
        self.assertEqual(when(1775037660, None)[0], when(1775037660000, None)[0])


if __name__ == '__main__':
    unittest.main()

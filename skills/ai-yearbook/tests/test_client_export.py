import collections
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import client_export
import cloud
import local
import replay
import transcript

TS = '2025-01-01T08:00:00+08:00'
MS = 1735689600000


class ClientExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / 'private-input.json'
        self.out = self.root / 'private-output.jsonl'

    def invoke(self, client, fail=False):
        log = io.StringIO()
        args = ['--client', client, '--input', str(self.src), '--out', str(self.out)]
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log), \
                patch.object(local, 'discover', side_effect=AssertionError('unexpected scan')):
            if fail:
                with self.assertRaises(SystemExit):
                    client_export.main(args)
            else:
                self.assertEqual(client_export.main(args), 0)
        self.assertNotIn('private', log.getvalue())
        if not fail:
            return json.loads(log.getvalue())

    def save(self, data):
        self.src.write_text(json.dumps(data), encoding='utf-8-sig')

    def test_sessions_pairs_private_output(self):
        self.save({'data': {'conversations': [
            {'id': 'private', 'messages': [
                {'prompt': '看花', 'response': '去花园', 'createTime': str(MS)},
                {'question': '看树', 'answer': '去公园', 'questionTime': TS, 'answerTime': MS+1}]},
            {'messages': [{'query': '联系 private@example.org', 'reply': '好的', 'ts': MS//1000}]},
            {'messages': [{'input': '出发', 'output': '收到', 'created_at': TS}]}]}})
        stats = self.invoke('doubao-work')
        self.assertEqual(stats, dict(source='豆包工作', sessions=3, user=4, assistant=4, invalid_time=0))
        rows = list(transcript.rows(self.out))
        self.assertEqual([r['session'] for r in rows], ['s1']*4 + ['s2']*2 + ['s3']*2)
        self.assertEqual([r['ts'] for r in rows[:4]], [MS, MS, MS, MS+1])
        self.assertNotIn('private', self.out.read_text(encoding='utf8'))
        if os.name == 'posix':
            self.assertEqual(self.out.stat().st_mode & 0o077, 0)

    def test_workbuddy_nested_and_hidden(self):
        self.src = self.src.with_suffix('.jsonl')
        rows = [dict(type='message', sessionId='private', timestamp=TS, message=dict(
            role='user', content='private<user_query>看花</user_query>')),
            dict(type='message', sessionId='private', timestamp=TS, message=dict(
                role='assistant', content=[dict(type='text', text='去花园'),
                    dict(type='tool_result', text='private'), dict(type='thinking', text='private'),
                    dict(type='image', text='private'), dict(type='text', role='system', text='private')]))]
        rows += [dict(timestamp=TS, **item) for item in [
            dict(role='system', question='private'), dict(role='tool', content='private'),
            dict(role='developer', text='private'), dict(role='other', answer='private'),
            dict(role='assistant', type='tool_call', text='private'),
            dict(role='assistant', tool_calls=[1], content='private'),
            dict(type='system', message=dict(role='user', content='private')),
            dict(role='user', providerData=dict(startsNewUserRequest=False), text='private'),
            dict(role='assistant', text='private', phase='commentary'),
            dict(role='assistant', text='private', final=False),
            dict(role='assistant', text='private', recipient='tool'),
            dict(role='assistant', text='private', metadata={'hidden': True}),
            dict(role='user', text='private', isMeta=True)]]
        self.src.write_text('\n'.join(map(json.dumps, rows)), encoding='utf-8')
        self.invoke('workbuddy')
        self.assertEqual([r['text'] for r in transcript.rows(self.out)], ['看花', '去花园'])
        self.assertEqual(list(transcript.replies(self.out)), [('WorkBuddy', 's1', MS, '去花园', 'answer')])

    def test_no_container_time_or_machine_timezone(self):
        self.save(dict(timestamp=TS, messages=[dict(role='user', text='测试', timestamp=t)
                    for t in (None, True, '2025-01-01T08:00:00', 'bad', 0, MS*1000, MS*1000000)]))
        stats = self.invoke('qwen-workbench')
        self.assertEqual(stats['invalid_time'], 5)
        self.assertEqual([r['ts'] for r in transcript.rows(self.out)], [MS, MS])

    def test_no_partial_output_or_overwrite(self):
        self.src = self.src.with_suffix('.jsonl')
        self.src.write_text(json.dumps(dict(question='private', time=TS))+'\n{private', encoding='utf8')
        self.invoke('千问工作台', True)
        self.assertFalse(self.out.exists())
        self.save(dict(question='private'))
        self.invoke('豆包工作', True)
        self.assertFalse(self.out.exists())
        self.out.write_text('keep', encoding='utf8')
        self.invoke('WorkBuddy', True)
        self.assertEqual(self.out.read_text(encoding='utf8'), 'keep')

    def test_labels_and_full_read(self):
        for alias, label in [('qwen-code', 'Qwen Code'), ('qwen', '千问工作台'),
                             ('doubao', '豆包工作'), ('workbuddy', 'WorkBuddy')]:
            self.assertEqual(cloud._infer_source_from_name(alias+'.json'), label)
            self.save(dict(source=alias, role='user', session_id='s', content='看花', timestamp=TS))
            self.assertEqual(next(cloud.events(self.src, collections.Counter()))['source'], label)
            self.assertEqual(next(transcript.rows(self.src))['source'], label)
        self.save([dict(question='看花', answer='一起去花园', timestamp=TS)])
        self.invoke('千问工作台')
        work = self.root / 'work'
        with contextlib.redirect_stdout(io.StringIO()), patch.object(local, 'discover', side_effect=AssertionError):
            replay.main(['--transcript', str(self.out), '--year', '2025', '--tz', 'UTC',
                         '--prepare', str(work), '--full-read'])
        body = (work / 'dialogue/messages.jsonl').read_text(encoding='utf8')
        self.assertIn('千问工作台', body)
        self.assertIn('一起去花园', body)

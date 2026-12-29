import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import replay,transcript,local

class Transcript(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.path=self.root/'example.jsonl'
        self.chat=[dict(session_id='s',timestamp=f'2025-03-10T01:00:0{i}Z',role=role,content=text)
                   for i,(role,text) in enumerate([('system','no internal data'),('user','从花园出发'),('assistant','去公园吗'),('tool','hidden tool output'),('user','还是去山上')])]
    def save(self):
        self.path.write_text(''.join(json.dumps(row)+'\n' for row in self.chat),encoding='utf-8')
    def run_it(self):
        work=self.root/'work'
        with patch.object(local,'discover',side_effect=AssertionError('Unexpected local scan')),contextlib.redirect_stdout(io.StringIO()):
            result=replay.main(['--transcript',str(self.path),'--year','2025','--tz','UTC','--prepare',str(work),'--full-read'])
        self.assertEqual(result,0)
        return (work/'dialogue/messages.jsonl').read_text(encoding='utf8')
    def test_custom_assistant(self):
        self.save();body=self.run_it()
        self.assertIn('去公园吗',body);self.assertIn(transcript.NAME,body)
        self.assertNotIn('no internal data',body);self.assertNotIn('hidden tool output',body)
        self.assertEqual(len(body.splitlines()),3)
    def test_unrecognized_source_label_is_private(self):
        for row in self.chat:row.update(source='unreleased-private-client')
        self.save();self.assertNotIn('unreleased-private-client',self.run_it())
    def test_malformed_input_not_dumped(self):
        self.path.write_text('private and truncated',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'第 1 行') as e:self.run_it()
        self.assertNotIn('private',str(e.exception))
    def test_identity_includes_source(self):
        self.chat[2]['source']='Claude Code'
        self.save()
        self.assertNotIn('去公园吗',self.run_it())
    def test_no_unintended_mix(self):
        self.save()
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
            replay.main(['--transcript',str(self.path),'--home',str(self.root),'--scan'])

    def test_repeated_exports_and_optional_home(self):
        self.save()
        second=self.root/'second.jsonl'
        second.write_text(json.dumps(dict(self.chat[1],content='小船出发'))+'\n',encoding='utf8')
        args=['--transcript',str(self.path),'--transcript',str(second),'--transcript',str(second),'--year','2025','--full-read','--prepare']
        with contextlib.redirect_stdout(io.StringIO()):
            with patch.object(local,'discover',side_effect=AssertionError('Unexpected local scan')):
                replay.main(args+[str(self.root/'private')])
            records=[json.loads(s) for s in (self.root/'private/dialogue/messages.jsonl').read_text(encoding='utf8').splitlines()]
            self.assertEqual(len(records),4)
            self.assertEqual(len({r[0] for r in records}),2)
            with patch.object(local,'discover',return_value=[]) as scan:
                replay.main(args+[str(self.root/'both'),'--with-local','--home',str(self.root)])
                scan.assert_called_once_with(self.root.resolve())

    def test_three_work_exports_with_qwen_code(self):
        import client_export
        code=self.root/'.qwen/projects/garden/chats/garden.jsonl'
        code.parent.mkdir(parents=True)
        code.write_text(''.join(json.dumps(dict(type=who,sessionId='s1',timestamp=1735689600+i,
            message=dict(role='model' if i else 'user',parts=[dict(text=msg)])))+'\n'
            for i,(who,msg) in enumerate([('user','画一朵花'),('assistant','已经画好花瓣')])) ,encoding='utf8')
        work=self.root/'private'
        args=['--home',str(self.root),'--with-local','--full-read','--year','2025','--tz','UTC','--prepare',str(work)]
        with contextlib.redirect_stdout(io.StringIO()):
            for n,client in enumerate(('workbuddy','doubao-work','qwen-workbench')):
                src=self.root/(client+'.json')
                dest=src.with_suffix('.jsonl')
                src.write_text(json.dumps(dict(messages=[dict(role=role,content=msg+client,timestamp=1735689700+10*n+i)
                    for i,(role,msg) in enumerate([('user','窗台上种什么'),('assistant','可以种薄荷')])])),encoding='utf8')
                client_export.main(['--input',str(src),'--client',client,'--out',str(dest)])
                args+=['--transcript',str(dest)]
            self.assertEqual(replay.main(args),0)
        rows=[json.loads(s) for s in (work/'dialogue/messages.jsonl').read_text(encoding='utf8').splitlines()]
        self.assertEqual(len(rows),8)
        self.assertEqual({r[2] for r in rows},{'WorkBuddy','豆包工作','千问工作台','Qwen Code'})
        self.assertEqual(len({r[0] for r in rows}),4)
        for source in {r[2] for r in rows}:
            self.assertEqual([r[5][0] for r in rows if r[2]==source],['U','A'])

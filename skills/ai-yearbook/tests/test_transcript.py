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

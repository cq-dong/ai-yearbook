"""End-to-end replay tests. Synthetic exports only."""
from pathlib import Path
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'scripts'))
import replay


class Replay(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/'sample.json'
        self.work=self.root/'private'
        self.out=self.root/'out'
        self.script=self.root/'story.json'
        self.args=['--no-local','--year','2025','--import',str(self.source),'--tz','+08:00']
        self.seed(['想听雨声','把雨声调小','再放一遍','再放一遍','我的月薪是六万','收到完整的选集后只挑最后三首'])

    def seed(self,phrases):
        items=[dict(role='user',timestamp=f'2025-06-{i:02d}T15:12:30Z',content=t)
               for i,t in enumerate(phrases,1)]
        items.append(dict(role='assistant',timestamp='2025-06-02T22:00:00Z',content='不应引用我的回答'))
        self.source.write_text(json.dumps(dict(id='mock',messages=items)),encoding='utf8')

    def cli(self,*args):
        with contextlib.redirect_stdout(io.StringIO()):
            return replay.main(list(map(str,args)))

    def prep(self):
        self.assertEqual(0,self.cli(*self.args,'--prepare',self.work))
        self.f=json.loads((self.work/'facts.json').read_bytes())
        self.data=dict(snapshot=self.f['snapshot'],key_ids=[3],scenes=[
            dict(by='初夏',title='听谁的',body='三个小愿望',style='chat',
                 rows=[dict(id=1,quote='想听雨声'),dict(id=2,quote='把雨声调小')])])

    def compose(self):
        self.script.write_text(json.dumps(self.data),encoding='utf8')
        return self.cli('--compose',self.work,'--story',self.script,'--out',self.out)

    def payload(self):
        html=(self.out/'replay.html').read_text(encoding='utf8')
        self.assertIn('data:audio/mpeg;base64,',html)
        self.assertNotIn('__ROVER__',html)
        return json.loads(re.search(r'const bookData=(.*?);\n',html)[1])

    def test_compose_offline_only_selected_quotes(self):
        self.prep()
        self.assertEqual(self.f['total'],6)
        self.assertEqual(self.f['hours'][23],6)
        self.assertEqual(self.f['omitted'],1)
        self.assertEqual(self.f['short_refs'],[[3,2,2]])
        self.assertNotIn('月薪',(self.work/'batch-001.jsonl').read_text(encoding='utf8'))
        self.source.unlink()
        self.assertEqual(self.compose(),0)
        data=self.payload()
        self.assertEqual(data['year'],2025)
        self.assertEqual(data['keys'][0][:3],['再放一遍',2,2])
        self.assertIn('想听雨声',str(data))
        self.assertNotIn('选集',str(data))
        self.assertNotIn('我的回答',str(data))
        self.assertNotIn('snapshot',data)
        with self.assertRaises(ValueError):
            self.compose()

    def test_fail_closed_on_fabrication_and_wrong_snapshot(self):
        self.prep()
        self.data['scenes'][0]['rows'][0]['quote']='不存在的原文'
        with self.assertRaises(ValueError):
            self.compose()
        self.data['scenes'][0]['rows'][0]['quote']='想听雨声'
        self.data['snapshot']='wrong'
        with self.assertRaises(ValueError):
            self.compose()
        self.data['snapshot']=self.f['snapshot']
        p=self.work/'batch-001.jsonl'
        p.write_text(p.read_text(encoding='utf8').replace('雨声','风声'),encoding='utf8')
        with self.assertRaises(ValueError):
            self.compose()
        self.assertFalse((self.out/'replay.html').exists())

    def test_sparse_shorthand_and_private_fallback(self):
        self.seed(['一条不可复述的用户消息'])
        self.assertEqual(0,self.cli(*self.args,'--out',self.out))
        data=self.payload()
        self.assertNotIn('words',data)
        self.assertEqual(data['total'],1)
        self.assertEqual(data['scenes'],[])
        self.assertNotIn('不可复述',str(data))
        self.assertEqual([p.name for p in self.out.iterdir()],['replay.html'])

    def test_no_silent_demo_or_scan_output(self):
        self.assertEqual(0,self.cli(*self.args,'--scan'))
        self.assertFalse(self.work.exists())
        with self.assertRaises(ValueError):
            self.cli('--no-local','--out',self.out)
        self.assertFalse(self.out.exists())

    def test_hide_keys_on_invalid_input(self):
        self.prep()
        for key in [[1],[3,4],[10000],[],['3']]:
            self.data['key_ids']=key
            with self.assertRaises(ValueError):
                self.compose()

    def test_script_payload_is_escaped(self):
        html=replay.render({'year':2025,'message':'</script><img src=x>'})
        self.assertNotIn('</script><img',html)
        self.assertNotIn('__BOOK_DATA__',html)

import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import timezone
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'scripts'))
import lexicon,local,meter,replay


class TestChapters(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.work=self.root/'private'
        self.script=self.root/'story.json'
        self.base=['--year','2025','--tz','UTC','--home',str(self.root/'home')]

    def fixture(self):
        paths=[]
        for i,message in enumerate(['测试测试，检查一下','为什么要画图？','只读，帮我验收']):
            path=self.root/'home'/'.codex'/'sessions'/f'rollout-{i}.jsonl'
            path.parent.mkdir(parents=True,exist_ok=True)
            stamp=f'2025-03-0{i+1}T10:11:30Z'
            records=[dict(type='session_meta',timestamp=stamp,payload=dict(id=str(i),cwd='/private/secret/'+str(i%2))),
                     dict(type='event_msg',timestamp=stamp,payload=dict(type='user_message',message=message)),
                     dict(type='token_usage_record',timestamp=stamp,payload=dict(thread_id=str(i),response_id=f'r{i}',usage=dict(total_tokens=200+i),thread_token_usage=dict(total_tokens=9999999)))]
            records.append(records[-1])
            path.write_text(''.join(json.dumps(v)+'\n' for v in records))
            paths.append(path)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(replay.main(self.base+['--prepare',str(self.work)]),0)
        self.f=json.loads((self.work/'facts.json').read_bytes())
        self.rows=[json.loads(r) for r in (self.work/'batch-001.jsonl').read_text(encoding='utf8').splitlines()]
        self.story={'snapshot':self.f['snapshot'],'scenes':[dict(by='故事',title='词语',body='只看原话',rows=[dict(id=1,quote='检查一下')],project=1)],
                    'voice':dict(by='第一天和最后一天',title='怎么说',body='三天',rows=[dict(id=1,quote='测试测试'),dict(id=3,quote='只读')]),
                    'projects':[dict(id=1,name='产品测试',summary='多次提醒验收。',refs=[1,3])]}

    def compose(self):
        self.script.write_text(json.dumps(self.story))
        return replay.compose(self.work,self.script)

    def test_complete_v5(self):
        self.fixture()
        data=self.compose()
        self.assertEqual(data['tokens']['Codex']['total'],603)
        self.assertEqual(data['tokens']['Codex']['responses'],3)
        self.assertEqual(data['tokens']['Codex']['duplicates'],3)
        self.assertEqual(data['projects'][0]['name'],'产品测试')
        self.assertEqual(data['projects'][0]['days'],2)
        self.assertEqual(data['projects'][0]['span'],3)
        self.assertNotIn('/private/secret',str(data)+str(self.f)+str(self.rows))
        self.assertNotIn('examples',str(data))
        self.assertEqual(data['style'][1]['tones']['要求核验'],1)
        self.assertEqual(data['voice']['quotes'][0],['03.01','测试测试'])
        self.assertEqual(dict(data['clouds']['hours'][10])['测试'],1)
        self.assertEqual(data['clouds']['hours'][11],[])
        self.assertEqual(len(data['clouds']['days']),3)

    def test_other_directory_rejected(self):
        self.fixture()
        self.story['projects'][0]['refs']=[2]
        with self.assertRaises(ValueError):
            self.compose()
        self.story.pop('projects')
        self.story['scenes'][0]['project']=2
        with self.assertRaises(ValueError):
            self.compose()

    def test_misattributed_quote_rejected(self):
        self.fixture()
        self.story['voice']['rows'].reverse()
        with self.assertRaises(ValueError):
            self.compose()

    def test_labels_only(self):
        words,_=lexicon.terms('无关名字SomeoneWithPrivateData https://example.net/验收 视频视频，视频。')
        self.assertEqual(words,['视频'])

    def test_deepseek_and_claude_meter(self):
        def write(src,items):
            f=self.root/(src+'.jsonl')
            f.write_text(''.join(json.dumps(t)+'\n' for t in items))
            return src,f,local
        stamp='2025-02-01T10:00:00Z'
        def claude(n):
            return dict(type='assistant',sessionId='s',timestamp=stamp,message=dict(id='a',usage=dict(input_tokens=5,cache_creation_input_tokens=2,cache_read_input_tokens=3,output_tokens=n)))
        def deep(ts):
            return dict(type='assistant/message',time=ts,data={'message':dict(id='msg'),'usage':dict(totalTokens=123,inputTokens=20,cacheReadTokens=98,outputTokens=5)})
        files=[write(local.CLAUDE,[claude(3),claude(9),dict(claude(98),isSidechain=True)]),
               write(local.DSH,[dict(type='session',id='z'),deep(stamp),deep(stamp),deep('2024-01-01T00:00:00Z')])]
        valid={(local.CLAUDE,'s'):0,(local.DSH,'z'):0}
        data=meter.totals(files,valid,2025,timezone.utc)
        self.assertEqual(data[local.CLAUDE]['total'],19)
        self.assertEqual(data[local.DSH]['total'],123)
        self.assertEqual(meter.totals(files,{},2025,timezone.utc),{})
        self.assertIsNone(meter.amount(local.CODEX,{'input_tokens':57}))
        self.assertIsNone(meter.amount(local.DSH,{'totalTokens':-1}))

    def test_demo_never_reuses_private_material(self):
        self.fixture()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(replay.main(['--demo','--out',str(self.root)]),0)
        page=(self.root/'replay.html').read_text(encoding='utf8')
        self.assertNotIn('/private/secret',page)
        self.assertIn('"tokens":{}',page)
        self.assertIn('"sample":true',page)

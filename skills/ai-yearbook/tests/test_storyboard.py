"""Verify highlight selection, rounded intervals and private/public boundaries."""
import io
import contextlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'scripts'))
import replay


class Storyboard(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work=Path(tmp.name)/'work'
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(replay.main(['--demo','--year','2025','--prepare',str(self.work)]),0)
        self.f=json.loads((self.work/'facts.json').read_bytes())
        self.rows=[json.loads(s) for s in (self.work/'batch-001.jsonl').read_text(encoding='utf8').splitlines()]
        self.story=json.loads((BASE/'assets/fiction.json').read_bytes())['story']
        self.story['snapshot']=self.f['snapshot']

    def test_safe_indexes(self):
        self.assertTrue(self.f['moments'])
        for x in self.f['moments']:
            self.assertEqual(set(x),{'kind','refs'})
            self.assertTrue(all(type(i) is int for i in x['refs']))
        self.assertEqual(replay.moments([]),[])
        self.assertEqual(replay.moments([dict(text='')]),[])

    def test_switch(self):
        rows=[dict(text='明天见',session=11,project=5,id=7,time='2025-12-23 14:20:30'),
              dict(text='再加一行',session=4,project=6,id=9,time='2025-12-23 14:21:00'),
              dict(text='好',session=4,project=6,id=10,time='2025-12-23 15:30:00')]
        a=replay.moments(rows)
        self.assertEqual([x['refs'] for x in a if '换会话' in x['kind']],[(7,9)])
        rows[1]['session']=11
        self.assertFalse(any('换会话' in x['kind'] for x in replay.moments(rows)))

    def test_rounded_time_and_anonymous_windows(self):
        a,b=self.rows[:2]
        b['session']=1551
        self.f['timeline'][str(b['id'])]=self.f['timeline'][str(a['id'])]+15751
        self.story['scenes']=[dict(by='当时',title='开个窗口',body='试一下',style='chat',rows=[
             dict(id=a['id'],quote=a['text'][:4]),dict(id=b['id'],quote=b['text'][:4])])]
        data=replay.curate(self.f,self.rows,self.story)
        lines=data['scenes'][0]['rows']
        self.assertEqual([r['window'] for r in lines],[1,2])
        self.assertEqual(lines[1]['delay'],16)
        self.assertNotIn('session',lines[1])
        self.f['timeline'][str(b['id'])]+=3600000
        self.assertNotIn('delay',replay.curate(self.f,self.rows,self.story)['scenes'][0]['rows'][1])

    def test_no_private_arrays_in_page(self):
        data=replay.curate(self.f,self.rows,self.story)
        self.assertIn('encore',data)
        for key in ['timeline','moments','snapshot','batches','short_refs']:
            self.assertNotIn(key,data)
        html=replay.render(data)
        self.assertEqual(html.count('data:image/webp;base64,'),2+sum(x['id'] not in ('enter','rest') for x in data['portraits']))
        self.assertNotIn('__REST_IMAGE__',html)
        self.assertIn('muteStart',html)
        self.assertIn('id="toc"',html)

    def test_encore_requires_checked_key(self):
        del self.story['key_ids']
        self.story.pop('words',None)
        self.f['keys']=[]
        with self.assertRaisesRegex(ValueError,'最后一键'):
            replay.curate(self.f,self.rows,self.story)

    def test_encore_optional(self):
        del self.story['encore']
        self.assertNotIn('encore',replay.curate(self.f,self.rows,self.story))
        self.story['encore']='好'*39
        with self.assertRaises(ValueError):
            replay.curate(self.f,self.rows,self.story)

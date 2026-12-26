"""Offline cases. No real logs, names or exports."""
from pathlib import Path
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import replay
import studio


class CustomEdition(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.work=self.base/'私有工作目录'
        self.out=self.base/'年报交付'
        with contextlib.redirect_stdout(io.StringIO()):
            replay.main(['--demo','--prepare',str(self.work),'--year','2025'])
        self.plan=json.loads((self.work/'story.seed.json').read_text())
        self.plan['edition'].update(title='谁躲在\n树枝后面',read=[4])
        self.plan.update(teaser='在 {{active}} 天里',outro='再见')
        self.scene=dict(by='初夏',title='相隔 {{gap2}} 秒',body='哪一声？',style='stage',stage='bird.html',hint='按一下',after='cover',relation='session',
            rows=[dict(id=4,quote='咳嗽声删掉'),dict(id=5,quote='算了，留着吧')])
        self.plan['scenes']=[self.scene]
        self.stage=self.work/'bird.html'
        self.stage.write_text('<button id="peek">看谜底</button><script>peek.onclick=()=>peek.textContent=cuts[0].quote</script>')
        self.script=self.work/'story.json'

    def compose(self):
        self.script.write_text(json.dumps(self.plan,ensure_ascii=False))
        return replay.compose(self.work,self.script)

    def test_live(self):
        d=self.compose()
        self.assertEqual(d['scenes'][0]['rows'][1]['gap'],60)
        self.assertEqual(d['scenes'][0]['title'],'相隔 60 秒')
        self.assertEqual(d['teaser'],'在 5 天里')
        self.assertIn('button',d['scenes'][0]['markup'])
        self.assertNotIn('read',d['edition'])
        self.assertNotIn('clues',d)
        self.assertNotIn('timeline',d)
        self.assertNotIn('snapshot',d)
        self.assertNotIn('</script><img',replay.render(d))
        self.assertIn("setAttribute('sandbox','allow-scripts')",replay.render(d))

    def test_cli_check_does_not_export(self):
        self.compose()
        s=io.StringIO()
        with contextlib.redirect_stdout(s):
            self.assertEqual(replay.main(['--check',str(self.work)]),0)
            self.assertFalse(self.out.exists())
            self.assertEqual(json.loads(s.getvalue())['mode'],'v7')
            self.assertEqual(replay.main(['--compose',str(self.work),'--out',str(self.out)]),0)
        self.assertTrue((self.out/'replay.html').is_file())

    def test_seed_and_review(self):
        compact=json.loads((self.work/'brief.json').read_text())
        self.assertNotIn('timeline',compact)
        self.assertTrue(compact['batches'][0]['readable'])
        for bad in [[],[False],[22],[0],[4,4]]:
            self.plan['edition']['read']=bad
            with self.assertRaisesRegex(ValueError,'edition.read'):self.compose()
        gs=[[dict(id=25,text='')],[dict(id=6,text='有内容')]]
        studio.check_read([0,6],gs)
        with self.assertRaises(ValueError):studio.check_read([6,0],gs)

    def test_counts(self):
        for wrong in ['用了 31 天','{{unknown_key}}','{{gap3}}','{{keyHits}}']:
            self.scene['title']=wrong
            with self.assertRaises(ValueError):self.compose()

    def test_mismatch(self):
        self.scene['rows'][1]['quote']='没说过的事'
        with self.assertRaisesRegex(ValueError,'逐字核对'):self.compose()

    def test_provenance(self):
        self.scene['relation']='relay'
        with self.assertRaisesRegex(ValueError,'接力'):self.compose()
        refs=[dict(session=1,source='Codex',project=7),dict(session=2,source='Second',project=7)]
        with self.assertRaisesRegex(ValueError,'接力'):studio.relation(self.scene,refs)
        self.scene['rows'][0]['quote']='交给下一位'
        self.assertEqual(studio.relation(self.scene,refs),'relay')
        refs[-1]['project']=8
        with self.assertRaises(ValueError):studio.relation(self.scene,refs)
        self.scene['relation']='session'
        with self.assertRaises(ValueError):studio.relation(self.scene,refs)

    def test_bad_asset(self):
        for p in ['../outside.html','./bird.html','missing.html','body.js']:
            self.scene['stage']=p
            with self.assertRaises(ValueError):self.compose()

    def test_no_external_dependencies(self):
        for snippet in ['just text','<button>no citation</button>','<iframe></iframe>','<button>cuts</button><img src="icon.svg">','<button>cuts</button><a href="other.html">go</a>']:
            self.stage.write_text(snippet)
            with self.assertRaises(ValueError):self.compose()

    def test_no_silent_fallback(self):
        self.scene['style']='letters'
        del self.scene['stage']
        with self.assertRaisesRegex(ValueError,'独立创作'):self.compose()

    def test_no_anchor(self):
        self.scene['after']='words'
        with self.assertRaisesRegex(ValueError,'插入位置'):self.compose()

    def test_duplicate_script(self):
        self.plan['scenes'].append(self.scene)
        with self.assertRaisesRegex(ValueError,'同一份'):self.compose()

    def test_mixed_sources_comparison(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('create table turns(id integer,day text,source text,chars integer)')
        s=[dict(start='a',end='a',n=20,median=5,tones={'test':2}),dict(start='z',end='z',n=20,median=8,tones={'test':10})]
        signals={}
        for i in range(40):
            first=i<20
            db.execute('insert into turns values(?,?,?,?)',(i,'a' if first else 'z','first' if first else 'other',5 if first else 8))
            signals[i]=[[],['test'] if i<12 else []]
        self.assertEqual(studio.comparison(db,s,signals)['matched'],0)
        db.execute("update turns set source='both'")
        result=studio.comparison(db,s,signals)
        self.assertEqual(result['matched'],1)
        self.assertEqual(result['clients'][0]['reversals'],['test'])

    def test_bundled_demo_is_v7(self):
        with contextlib.redirect_stdout(io.StringIO()):
            replay.main(['--demo','--year','2024','--out',str(self.out)])
        html=(self.out/'replay.html').read_text()
        self.assertIn('"style":"stage"',html)
        self.assertNotIn('story.seed.json',html)

import io,sys,json,tempfile,unittest,contextlib,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import dialogue,annual,replay,local

class Continuous(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.w=Path(tmp.name)
        self.base=self.w/'data'
        self.records=[
            [1,10,'Codex',3,'2024-05-08T14:00:00','U1','把水果挞做好。'],
            [1,20,'Codex',3,'2024-05-08T14:00:10','A1','这次先烤馅饼，凉透以后再放上新鲜草莓。'],
            [2,30,'Claude Code',3,'2024-05-09T08:00:00','U2','这次先烤馅饼，凉透以后再放上新鲜草莓。']]
    def test_fulltext_does_not_drop_tail(self):
        self.records[-1][-1]='中'*72000+'收尾'
        idx=dialogue.packets(self.w,self.records,{})
        self.assertGreater(len(idx['parts']),1)
        self.assertIn('收尾',dialogue.part(self.w,idx['parts'][-1]))
        self.assertEqual(dialogue.unpack(self.w,idx),self.records)
    def test_guard(self):
        for literal in ('ABCxxx900Q','test05@x.example','/home/test/keyfile','secret-123456'):
            self.assertNotIn(literal,dialogue.mask('开头\n密码是 '+literal+'\n结束'))
        self.assertNotIn('DEMO9876q',dialogue.mask('登录信息\nDEMO9876q'))
        self.assertTrue(dialogue.mask('长句'*8000+'最后').endswith('最后'))
    def test_visibility(self):
        self.assertEqual(dialogue.visible([{'type':'reasoning','text':'never'},{'type':'text','text':'answer'},{'type':'tool_result','text':'none'}]),'answer')
    def test_pairs(self):
        idx=dialogue.packets(self.w,self.records,{})
        self.assertEqual(idx['paired'],1)
        self.assertEqual(idx['messages'],{'A':1,'U':2})
    def test_tamper(self):
        idx=dialogue.packets(self.w,self.records,{})
        (self.w/'dialogue/messages.jsonl').write_text('[]')
        with self.assertRaises(ValueError):dialogue.unpack(self.w,idx)
    def test_tamper_note(self):
        idx=dialogue.packets(self.w,self.records,{})
        (self.w/'notes').mkdir()
        (self.w/'notes/0001.json').write_text(json.dumps({'n':1,'sha':idx['parts'][0]['sha'],'ref':'U99','note':'未匹配本批次的原话编号，应阻止合成。'}))
        self.assertEqual(dialogue.outstanding(self.w,idx),[1])
    def test_reuse(self):
        self.assertIn(('A1','U2',True),annual.echoes(self.records)[0])
        self.records[-1][3]=6
        self.assertEqual(annual.echoes(self.records)[0],[])
    def test_branch_filters(self):
        path=self.w/'sample.jsonl'
        events=[dict(type='session_meta',payload={'id':'session'}),dict(type='event_msg',payload=dict(type='agent_message',message='copy')),
                dict(type='response_item',payload=dict(type='message',role='assistant',content=[dict(type='output_text',text='hello')]))]
        path.write_text('\n'.join(map(json.dumps,events)))
        self.assertEqual(list(dialogue.assistants(local.CODEX,path,{},collections.Counter())),[])
        self.assertEqual([r[2] for r in dialogue.assistants(local.CODEX,path,{(local.CODEX,'session'):1},collections.Counter())],['hello'])
    def create(self):
        home=self.w/'home';dr=home/'.codex/sessions';dr.mkdir(parents=True)
        seq=[{'type':'session_meta','payload':{'id':'s','cwd':'garden'}}]
        for i,(role,word) in enumerate([('user','想种一盆薄荷'),('assistant','可以摆在窗边试试'),('user','好，我挪一下')]):
            seq.append(dict(type='response_item',timestamp='2025-02-01T01:00:0%dZ'%i,payload=dict(type='message',role=role,content=[dict(type='output_text' if i==1 else 'input_text',text=word)])))
        (dr/'rollout-garden.jsonl').write_text('\n'.join(map(json.dumps,seq)))
        with contextlib.redirect_stdout(io.StringIO()):
            replay.main(['--home',str(home),'--year','2025','--tz','UTC','--full-read','--prepare',str(self.base)])
        plan=json.loads((self.base/'annual.seed.json').read_text())
        plan['edition']['title']='窗台\n发芽了'
        plan['annual']['pages']=[dict(id='pot',style='dialog',by='窗台',title='移动一小步',body='你说好，先试试看。',refs=[dict(id='A1',quote='可以摆在窗边试试'),dict(id='U2',quote='好，我挪一下')])]
        plan['annual']['groups'][0]['items'].insert(1,'pot')
        return plan
    def compose(self,plan,note=True):
        out=self.base/'story.json';out.write_text(json.dumps(plan))
        if note:
            idx=json.loads((self.base/'dialogue/index.json').read_text())
            (self.base/'notes/0001.json').write_text(json.dumps(dict(n=1,sha=idx['parts'][0]['sha'],ref='U1',note='试验植株位置，当事人愿意采取建议，成效未知。')))
        return replay.compose(self.base,out)
    def test_end_to_end(self):
        book=self.compose(self.create())
        self.assertEqual(book['annual']['pages'][0]['refs'][0]['who'],'AI')
        page=replay.render(book)
        for key in ['成效未知','messages.jsonl','"archive":','"openLengths":']:self.assertNotIn(key,page)
    def test_gaps(self):
        plan=self.create()
        with self.assertRaises(ValueError):self.compose(plan,False)
    def test_wrong_speaker(self):
        plan=self.create();plan['annual']['pages'][0]['refs'][0]['id']='U1'
        with self.assertRaises(ValueError):self.compose(plan)
    def test_bogus_extra_page(self):
        plan=self.create();plan['annual']['groups'][0]['items'].insert(1,'absent')
        with self.assertRaises(ValueError):self.compose(plan)
    def test_nonexistent_number(self):
        plan=self.create();plan['annual']['pages'][0]['body']='种了999盆'
        with self.assertRaises(ValueError):self.compose(plan)
    def test_relay_cannot_be_single_speaker(self):
        plan=self.create();plan['annual']['pages'][0].update(relay='没有证据证明这是一次任务交接',sameProject=True)
        with self.assertRaises(ValueError):self.compose(plan)

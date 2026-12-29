"""Entirely fictional windows. No user history, client installs or model calls."""
import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import journey, replay, studio

def row(i,m,d,w,s,body='改地图',role='U'):
    return [s,m*10000+d*100+i,'Codex',w,f'2025-{m:02}-{d:02}T09:00:00',role+str(i),body]

def item(r,name='地图',scope='workspace'):
    return dict(name=name,action='你在修改入口路线。',scope=scope,refs=[dict(id=r[5],quote=r[6])])

def phase(a,b):
    return dict(start=a,end=b,focus='地图',change='从画路线到去现场试。')

class Journey(unittest.TestCase):
    def setUp(self):
        self.rows=[row(1,3,1,1,10),row(2,3,2,1,11),row(3,3,2,2,12,'录音'),
                   row(4,3,2,None,13),row(5,3,2,1,11,'系统声称上线','A'),
                   row(6,4,1,1,11),row(7,7,1,2,15,'剪录音')]
        self.j=journey.seed(self.rows)
        self.j.update(title='你在忙什么',body='从修地图，到剪录音。',phases=[phase(3,4),phase(7,7)])
        for m,r in zip(self.j['months'],[self.rows[0],self.rows[5],self.rows[6]]):
            m['items']=[item(r,'录音' if r[3]==2 else '地图')]
    def run_plan(self):
        return journey.build(self.j,self.rows,replay.text,studio.expand)
    def test_calendar_uses_turn_month_not_session_start(self):
        m=journey.prepare(self.rows)
        self.assertEqual(len(m),12)
        self.assertEqual((m[2]['n'],m[2]['unknown'],m[3]['n']),(4,1,1))
        self.assertEqual(m[3]['workspaces'][0]['delta'],dict(days=-1,sessions=-1,points=50))
        self.assertEqual(m[3]['absentSincePrevious'],[2])
        self.assertEqual(m[6]['workspaces'][0]['lastSeenMonth'],3)
        self.assertNotIn('delta',m[6]['workspaces'][0])
        self.assertNotIn('改地图',json.dumps(m,ensure_ascii=False))
        self.assertNotIn('A5',json.dumps(m))
    def test_volume_is_not_continuity(self):
        m=journey.prepare(self.rows+[row(i,3,2,2,12) for i in range(10,15)])[2]
        self.assertEqual(m['leaders']['days'],[1])
        self.assertEqual(m['leaders']['n'],[2])
    def test_parallel_and_unknown(self):
        self.j['months'][0]['items'] += [item(self.rows[2],'录音'),item(self.rows[3],'随手记','moment')]
        route=self.run_plan()
        a,b,c=route['months'][2]['items']
        self.assertEqual((a['n'],a['share'],b['share']),(2,50,25))
        self.assertNotIn('share',c)
        self.assertEqual(route['months'][3]['items'][0]['n'],1)
        self.assertEqual(route['months'][4]['n'],0)
        self.assertNotIn('U1',json.dumps(route))
    def test_shared_folder_split_by_session(self):
        self.j['months'][0]['items']=[item(self.rows[0],'地图','session'),item(self.rows[1],'语音','session')]
        self.assertEqual([r['n'] for r in self.run_plan()['months'][2]['items']],[1,1])
    def test_no_double_count(self):
        self.j['months'][0]['items'].append(item(self.rows[1],'另一件事','session'))
        with self.assertRaises(ValueError):self.run_plan()
    def test_no_spurious_transition(self):
        self.assertIsNone(journey.seed(self.rows[:5]))
        self.j['phases']=[phase(3,7)]
        with self.assertRaises(ValueError):self.run_plan()
    def test_invalid_evidence(self):
        a=self.j['months'][0]['items'][0]
        for r in (self.rows[3],self.rows[4],self.rows[5]):
            self.j['months'][0]['items'][0]=item(r)
            with self.assertRaises(ValueError):self.run_plan()
        a['refs'][0]['quote']='并不存在'
        self.j['months'][0]['items'][0]=a
        with self.assertRaises(ValueError):self.run_plan()
    def test_skip_does_not_publish_private_content(self):
        self.j['months'][-1]=dict(month=7,items=[],skip='private')
        self.j['phases'].pop()
        self.j['body']='先画地图，再去现场。'
        self.assertNotIn('剪录音',json.dumps(self.run_plan(),ensure_ascii=False))
        script=dict(annual=dict(journey=self.j,pages=[dict(refs=[dict(id='U7')])]))
        with self.assertRaises(ValueError):journey.check_private(script,self.rows)
    def test_no_missing_or_repeated_period(self):
        for periods in ([phase(3,3),phase(7,7)],[phase(3,4),phase(4,4),phase(7,7)]):
            self.j['phases']=periods
            with self.assertRaises(ValueError):self.run_plan()
    def test_new_snapshot_requires_route_old_snapshots_compatible(self):
        journey.insert({},set(),self.rows,{},replay.text,studio.expand,False)
        with self.assertRaises(ValueError):journey.insert({},set(),self.rows,{},replay.text,studio.expand,True)

    def test_changed_focus_complete_cli(self):
        # March–May on maps with a parallel recording in May. No June input.
        # July picks up the recorder. A session crosses a month boundary.
        rows=[
            ('03-12','maps','a','先画出果园的入口'),
            ('04-06','maps','a','给入口加无障碍路线'),
            ('05-16','maps','c','带着地图到现场试导航'),
            ('05-20','audio','b','试一下采访录音'),
            ('07-12','audio','b','把采访剪成一期电台节目')]
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            private=Path(tmp)/'private'
            src=Path(tmp)/'demo.jsonl'
            src.write_text(''.join(json.dumps(dict(session_id=s,project=w,role='user',content=txt,
                timestamp='2025-'+date+'T10:00:00Z'))+'\n' for date,w,s,txt in rows),encoding='utf8')
            replay.main(['--transcript',str(src),'--year','2025','--tz','UTC','--full-read','--prepare',str(private)])
            matrix=json.loads((private/'work-months.json').read_bytes())
            self.assertEqual([m['n'] for m in matrix],[0,0,1,1,2,0,1,0,0,0,0,0])
            script=json.loads((private/'annual.seed.json').read_bytes())
            script['edition']['title']='地图和声音'
            c=script['annual']
            c['pages']=[dict(id='echo',style='pair',by='回声',title='走过的那条路',body='后来，你还留下了声音。',
                refs=[dict(id='U1',quote=rows[0][-1]),dict(id='U5',quote=rows[-1][-1])])]
            c['groups'][0]['items'].insert(1,'echo')
            journey_plan=c['journey']
            journey_plan.update(title='用地图走路，\n用声音记路。',body='春天先画地图，也试了录音。夏天开始剪节目。',
                phases=[dict(start=3,end=5,focus='果园地图',change='从纸上画入口到现场走路线。'),
                        dict(start=7,end=7,focus='果园电台',change='想把上次的采访做成节目。')])
            for n,(day,workspace,session,body) in enumerate(rows,1):
                month=next(m for m in journey_plan['months'] if m['month']==int(day[:2]))
                month['items'].append(dict(name='地图' if workspace=='maps' else '电台',action=body,scope='workspace',
                                           refs=[dict(id='U'+str(n),quote=body)]))
            meta=json.loads((private/'dialogue/index.json').read_bytes())['parts'][0]
            (private/'notes/0001.json').write_text(json.dumps(dict(n=1,sha=meta['sha'],ref='U1',
                note='果园入口从制图到导航，五月录音，七月想动手剪节目。')))
            story=private/'story.json'
            story.write_text(json.dumps(script))
            # A modified private guide must not affect displayed metrics.
            (private/'work-months.json').write_text('[]')
            book=replay.compose(private,story)
            self.assertEqual(book['journey']['months'][4]['items'][0]['share'],50)
            self.assertEqual(len(book['journey']['phases']),2)
            self.assertEqual(replay.main(['--check',str(private)]),0)
            out=Path(tmp)/'out'
            self.assertEqual(replay.main(['--compose',str(private),'--out',str(out)]),0)
            html=(out/'replay.html').read_text(encoding='utf8')
            self.assertNotIn('work-months.json',html)
            self.assertNotIn('lastSeenMonth',html)
            c.pop('journey')
            c['groups'][0]['items'].remove('journey')
            story.write_text(json.dumps(script))
            with self.assertRaisesRegex(ValueError,'缺少 journey'):
                replay.compose(private,story)

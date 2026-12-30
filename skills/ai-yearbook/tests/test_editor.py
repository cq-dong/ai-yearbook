"""Independent, fictional replay examples with and without assistant responses."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import annual, beats, dialogue, editor, replay


def record(n, role, value, sid='a', source='Codex'):
    return dict(session_id=sid,source=source,timestamp=1741000000+n,
                project='play',role=role,content=value)


def build_fixture(root, only_user=False):
    phrase='把窗边的猫换成雨滴，保留那颗星星'
    samples=[record(0,'user','我想画一张路灯下的小卡片'),
             record(11,'assistant','路灯开着还是关掉？'),
             record(43,'user','关掉'),
             record(45,'assistant','猫的眼睛还在发光。'),
             record(50,'user','换成雨滴吧。'),
             record(53,'assistant','准备好了吗？'),
             record(54,'user','关掉'),
             record(60,'assistant','要不要给小鸟留个座位？'),
             record(66,'assistant','要不要给小鸟留个座位？'),
             record(73,'assistant','要不要给小鸟留个座位？'),
             record(75,'user','帮我写句话给下一位画师'),
             record(78,'assistant',phrase),
             record(86,'user',phrase,'b','WorkBuddy')]
    if only_user:
        samples=[r for r in samples if r['role']=='user']
    src=root/'fiction.jsonl'
    src.write_text(''.join(json.dumps(o)+'\n' for o in samples))
    w=root/'book'
    with contextlib.redirect_stdout(io.StringIO()):
        replay.main(['--transcript',str(src),'--prepare',str(w),'--year','2025','--tz','UTC','--full-read'])
    meta=editor.read(w/'dialogue/index.json')['parts'][0]
    note=dict(n=1,sha=meta['sha'],ref='U1',note='画一张雨夜的卡片，给另一位画师留下交接要求。',
              moments=[dict(ids=['U1','U2'] if only_user else ['A1','U2'],why='路灯被关掉，画面被改变。')])
    editor.save(w/'notes/0001.json',note)
    pool=editor.collect(w)
    story=editor.read(w/'annual.seed.json')
    story['edition']['title']='谁关掉了灯'
    rows=dialogue.unpack(w,editor.read(w/'dialogue/index.json'))
    ix={r[5]:r[6] for r in rows}
    def page(action,style,ids,**extra):
        return dict(id='card-'+action,style=style,action=action,by='窗外的画',title='谁关了路灯？',
                    body='一张小卡片上的小决定。',refs=[dict(id=n,quote=ix[n]) for n in ids],**extra)
    pages=[page('compare','pair',['U1','U3']),page('timeline','strip',['U1','U2','U3'])]
    if not only_user:
        pages.extend([page('reveal','dialog',['A1','U2','A2']),
                      page('repeat','dialog',['U4','A4','A6'],echo='要不要给小鸟留个座位'),
                      page('relay','strip',['A7','U6'],sameProject=True,relay=phrase)])
    story['annual']['pages']=pages
    story['annual']['groups'][0]['items'][1:1]=[p['id'] for p in pages]
    story['projects']=[dict(id=1,name='小卡片',summary='雨夜画师收到一份新的委托。',refs=[1])]
    editor.save(w/'story.json',story)
    pitches=dict(options=[dict(angle='一盏灯',hook='关灯后，还有什么亮着？',ids=['U1'],risk='没有看到最后成图。')],
                 pick='一盏灯',reason='一系列关于一张卡片的决定。',limited='仅有一组短对话。')
    pitches['selection']={p['id']:dict(kind='片段',ids=[q['id'] for q in p['refs'] if q['id'].startswith('U')],
        why='用这次对灯光的选择解释委托中的变化'+p['id']) for p in pages}
    editor.save(w/'pitches.json',pitches)
    return w,pool,rows


class EditorialTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_interactions_and_review(self):
        w,pool,rows=build_fixture(self.root)
        self.assertEqual(pool['momentCount'],1)
        self.assertEqual(pool['repeated'][0][2],3)
        self.assertEqual(pool['projectLeads'][0]['workspace'],1)
        result=editor.audit(w)
        view=editor.read(w/'reader-copy.json')
        self.assertEqual(len(view),len(result['sequence']))
        self.assertNotIn('markup',json.dumps(view))
        self.assertNotIn('notesDigest',json.dumps(view))
        self.assertNotIn('路灯被关掉，画面被改变。',str(view))
        self.assertEqual(set(result['actions']),{'reveal','compare','timeline','repeat','relay'})
        data=replay.compose(w,w/'story.json')
        self.assertEqual(data['annual']['pages'][3]['count'],3)
        self.assertEqual(data['annual']['pages'][1]['elapsedMs'],[0,43000,50000])
        with self.assertRaises(ValueError):editor.verify_review(w,data)
        editor.approve(w,'self','逐页核对原话和交接时间，已去掉对成图效果的臆测。')
        editor.verify_review(w,data)
        with contextlib.redirect_stdout(io.StringIO()):
            replay.main(['--compose',str(w),'--out',str(self.root/'out')])
        html=(self.root/'out/replay.html').read_text(encoding='utf8')
        self.assertIn('function buildBeat(',html)
        self.assertNotIn('notesDigest',html)
        self.assertNotIn('pitches.json',html)
        data['teaser']='一份不同的草稿'
        with self.assertRaises(ValueError):editor.verify_review(w,data)

    def test_private_story_evidence(self):
        w,_,rows=build_fixture(self.root)
        book=replay.compose(w,w/'story.json')
        plan=editor.read(w/'story.json')
        pitches=editor.read(w/'pitches.json')
        page=book['annual']['pages'][0]
        sel=pitches['selection'][page['id']]
        def check():
            return editor.check_selection(book,plan,pitches,rows)
        original=page['by']
        for label in ['三月 · WorkBuddy','Codex','2025 年 3 月 / Codex']:
            page['by']=label
            with self.assertRaisesRegex(ValueError,'来源'):check()
        page['by']='你让 Codex 换了画法'
        check()
        page['by']=original
        for bad in [['U6'],['A2'],['U99999'],[],None]:
            sel['ids']=bad
            with self.assertRaisesRegex(ValueError,'编号'):check()
        sel['ids']=['U1','U3']
        for kind in ['习惯','变化']:
            sel['kind']=kind
            with self.assertRaisesRegex(ValueError,'不同'):check()
        later=[list(r) for r in rows]
        for r in later:
            if r[5]=='U3':r[4]='2025-06-09T12:00:00'
        proof=editor.check_selection(book,plan,pitches,later)
        self.assertEqual(proof[page['id']]['months'],['2025-03','2025-06'])
        sel['kind']='片段'
        with self.assertRaisesRegex(ValueError,'scopeLimit'):
            editor.check_selection(book,plan,pitches,later)
        pitches['scopeLimit']='只有两个无关的独立任务，没有可比的要求'
        editor.check_selection(book,plan,pitches,later)
        del pitches['selection'][page['id']]
        with self.assertRaisesRegex(ValueError,'selection'):check()

    def test_rationale_is_private_and_signed(self):
        w,_,_=build_fixture(self.root)
        editor.approve(w,'self','回查了原始对话中的问题和选择。')
        book=replay.compose(w,w/'story.json')
        pitch=editor.read(w/'pitches.json')
        item=next(iter(pitch['selection'].values()))
        for doc in [book,editor.read(w/'reader-copy.json')]:
            self.assertNotIn(item['why'],str(doc))
        item['why']='补充了从修改路灯到交接给另一位画师的细节'
        editor.save(w/'pitches.json',pitch)
        with self.assertRaisesRegex(ValueError,'重新审稿'):editor.verify_review(w,book)

    def test_one_month_no_assistant(self):
        w,pool,rows=build_fixture(self.root,True)
        self.assertFalse(pool['repeated'] or pool['handoffs'] or pool['phraseTurns'])
        self.assertNotIn('journey',replay.compose(w,w/'story.json'))
        self.assertEqual(editor.audit(w)['actions'],['compare','timeline'])
        (w/'notes/0001.json').unlink()
        with self.assertRaises(ValueError):editor.collect(w)

    def test_evidence_scope(self):
        w,pool,rows=build_fixture(self.root)
        s=editor.read(w/'story.json')
        for k,v in [('action','relay'),('action','repeat'),('action','strange'),('title','半分钟内做完')]:
            doc=json.loads(json.dumps(s))
            doc['annual']['pages'][0][k]=v
            editor.save(w/'story.json',doc)
            with self.assertRaises(ValueError):replay.compose(w,w/'story.json')
        self.assertRaises(ValueError,beats.check_time,'两分钟内换完',[0,134000])
        beats.check_time('三分钟内换完',[0,134000])
        self.assertFalse(dialogue.valid_moments([dict(ids=['A8'],why='无证据引用')],'[U8 hello]'))

    def test_cross_packet_not_cross_session(self):
        w,pool,rows=build_fixture(self.root)
        keys,echoes=editor.unexpected(rows,['关掉'])
        self.assertEqual(keys['关掉'][0],['A1','U2','A2'])
        self.assertEqual(len(keys['关掉']),2)
        regroup=[r if r[5]!='U2' else [99,*r[1:]] for r in rows]
        self.assertEqual(len(editor.unexpected(regroup,['关掉'])[0]['关掉']),1)
        self.assertEqual(3,echoes[0][2])

    def test_missing_options_and_tamper(self):
        w,pool,rows=build_fixture(self.root)
        p=editor.read(w/'pitches.json')
        p.pop('limited')
        editor.save(w/'pitches.json',p)
        with self.assertRaises(ValueError):editor.audit(w)
        p['limited']='数据稀少'
        p['options'][0]['ids']=['U12345']
        editor.save(w/'pitches.json',p)
        with self.assertRaises(ValueError):editor.audit(w)
        note=editor.read(w/'notes/0001.json')
        note['moments'][0]['ids']=['U9988']
        editor.save(w/'notes/0001.json',note)
        with self.assertRaises(ValueError):editor.collect(w)

    def test_calendar_windows_and_counterexample(self):
        def r(m,d,w):return [1,0,'Tool',w,f'2024-{m:02}-{d:02}T22:10:00','U1','anything']
        rows=[r(1,18,1),r(2,1,1),r(2,29,1),r(2,5,None),r(3,1,1),r(3,30,1),r(5,4,1)]
        windows=annual.windows(rows,dict(start='2024-01-18',end='2024-05-04'))
        self.assertEqual(len(windows),1)
        self.assertEqual((windows[0]['key'],windows[0]['until']),('window2',29))
        self.assertEqual(windows[0]['sides'][0]['workspaces'][0]['Share'],66.7)
        self.assertEqual(windows[0]['sides'][1]['total'],1)
        import journey
        self.assertFalse(editor.contrast(journey.prepare([r(1,2,1),r(3,2,1)])))
        rows=[r(1,1,1),r(1,1,1),r(2,1,1),r(2,2,1),r(2,3,None)]
        self.assertEqual(editor.contrast(journey.prepare(rows))[0]['days'],[1,2])

    def test_editor_sees_only_visible_calendar_text_and_hidden_turns(self):
        page=dict(action='reveal',title='留下哪个？',body='你选了银色的小窗。',
                  refs=[dict(quote=q) for q in ['要试什么颜色','我想要银色的小窗，再加点海蓝','做两版供你看。']])
        self.assertTrue(editor.spoiler(page))
        page['body']='要试什么颜色？'
        self.assertFalse(editor.spoiler(page))
        page.update(action='repeat',count=13,body='它说了 13 次。')
        self.assertTrue(editor.spoiler(page))
        page['body']='它说了 213 次。'
        self.assertFalse(editor.spoiler(page))
        doc=dict(annual=dict(pages=[],groups=[dict(name='月历',items=['journey'])]),
                 journey=dict(title='上页标题',body='上页文字',months=[dict(month=4)],phases=[]))
        copy=editor.review_copy(doc)[0]['content']
        self.assertEqual(copy,dict(months=[dict(month=4)],phases=[]))

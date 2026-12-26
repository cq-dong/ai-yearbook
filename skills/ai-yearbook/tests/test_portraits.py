import hashlib,json,sys,unittest,sqlite3,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import portraits

class Portraits(unittest.TestCase):
    def setUp(self):
        self.f=dict(total=42,active=6,sessions=5,keys=[],projects=[],most_clients=['day',['a']],hours=[0]*13+[42]+[0]*10,best=dict(days=1))
    def picks(self,preferred=None):return [v[2] for v in portraits.choose(self.f,preferred)]
    def test_all_images_shipped(self):
        self.assertEqual(len(portraits.ROLES),18)
        images={hashlib.sha256(portraits.source(key).encode()).hexdigest() for key in portraits.ROLES}
        self.assertEqual(len(images),18)
    def test_sparse(self):
        self.f.update(total=1,sessions=1,active=1)
        self.assertEqual(set(self.picks()),{'enter','flight'})
    def test_early_and_late(self):
        for hour,model in [(5,'dawn'),(10,'dawn'),(23,'rest'),(4,'rest')]:
            self.f['hours']=[42 if n==hour else 0 for n in range(24)]
            self.assertIn(model,self.picks())
    def test_no_invention(self):
        self.f['portraitSignals']=dict(lab=[5,1],paint=[2,2],write=[3,2])
        self.assertIn('write',self.picks())
        self.assertNotIn('paint',self.picks())
        self.assertNotIn('lab',self.picks())
    def test_manual_primary(self):
        self.f.update(portraitSignals={k:[6,4] for k in portraits.MATCH},best=dict(days=6))
        data=portraits.apply({},self.f,'teach')
        ids=[v['id'] for v in data['portraits']]
        self.assertEqual(ids[0],'teach')
        self.assertEqual(len(set(ids)),8)
        self.assertEqual(data,portraits.apply({},self.f,'teach'))
    def test_distinct_signals(self):
        self.f['portraitSignals']={'paint':[10,5],'write':[3,2]}
        a=self.picks()
        self.f['portraitSignals']={'write':[10,5],'paint':[3,2]}
        self.assertNotEqual(a[0],self.picks()[0])
    def test_no_private_content(self):
        self.f['keys']=[['FAKE_PRIVATE_QUERY',7,4,'']]
        data=portraits.apply({},self.f)
        self.assertNotIn('FAKE_PRIVATE_QUERY',json.dumps(data))
        self.assertIn('chat',self.picks())
    def test_allowlist(self):
        for bad in ['../../logo','http://invalid',[],17,'lab']:
            with self.assertRaises(ValueError):self.picks(bad)
        with self.assertRaises(ValueError):portraits.source('../enter')
    def test_manual_title_cannot_mismatch(self):
        with self.assertRaises(ValueError):portraits.apply({},self.f,'flight',portraits.ROLES['rest'][0])
    def test_closed_counts(self):
        conn=sqlite3.connect(':memory:');self.addCleanup(conn.close)
        conn.execute('create table turns(id,day,intent)')
        conn.executemany('insert into turns values(?,?,?)',[(1,'day','开发实现'),(2,'day','未分类')])
        value=portraits.signals(conn,{1:(['海报','交互','用户自己的话'],['要求核验']),2:(['海报'],[])})
        self.assertEqual(value,{'paint':[2,1],'build':[1,1],'review':[1,1]})
    def test_embed_only_selected(self):
        self.f['portraitSignals']={'lab':[6,4]}
        data=portraits.apply({},self.f,'lab')
        saved=copy.deepcopy(data)
        baked=portraits.inline(data)
        self.assertEqual(saved,data)
        self.assertEqual(baked['portraits'][0]['src'],portraits.source('lab'))
        self.assertNotIn(portraits.source('paint'),json.dumps(baked))

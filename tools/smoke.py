"""Cross-platform release smoke tests on fictional histories only."""
from pathlib import Path
import subprocess, sys, tempfile, zipfile, os, json, hashlib, re
from package import ROOT, SKILL, build, files
def run(*args,env=None,ok=True):
    p=subprocess.run([sys.executable,'-B',*args],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if (p.returncode==0)!=ok:raise RuntimeError(p.stdout.decode('utf8','replace')[-600:])
def check():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);z=build(root)
        with zipfile.ZipFile(z) as f:
            assert f.testzip() is None
            assert len([n for n in f.namelist() if n.endswith('.webp')])==18
            assert len(set(f.namelist()))==len(f.namelist())
            for n in f.namelist():
                assert n=='__main__.py' or n.startswith('ai-yearbook/')
                assert not n.endswith(('.jsonl','.db','.zip','.sqlite','.log','.env'))
            assert not any(b'\x00' in f.read(n) for n in f.namelist() if n.endswith(('.py','.md')))
        assert set(files())=={p for p in SKILL.rglob('*') if p.is_file() and p.name!='.DS_Store' and '__pycache__' not in p.parts}
        for filename in ('LICENSE','MEDIA-LICENSE.md'):assert (SKILL/filename).read_bytes()==(ROOT/filename).read_bytes()
        env=dict(os.environ,HOME=str(root),USERPROFILE=str(root),PYTHONUTF8='1',DSH_HOME=str(root/'.dsh'),
                 XDG_CONFIG_HOME=str(root/'.config'),CLAUDE_CONFIG_DIR=str(root/'.claude'))
        for flavor,folder in [('codex','.agents'),('claude','.claude'),('opencode','.config/opencode'),('dsh','.dsh')]:
            parent=root/folder/'skills'
            target=parent/'ai-yearbook'
            command=['tools/install.py','--target',flavor]
            run(*command,'--dry-run',env=env);assert not target.exists()
            run(*command,env=env);assert (target/'SKILL.md').is_file()
            run(*command,env=env,ok=False)
            run(target/'scripts/replay.py','--demo','--year','2025','--out',root/flavor,env=env)
            assert (root/flavor/'replay.html').is_file()
        run(z,'--demo','--year','2025','--out',root/'zip',env=env)
        data=(root/'zip/replay.html').read_text(encoding='utf8')
        assert 'data:image/webp;base64,' in data and 'data:audio/mpeg;base64,' in data
        demo=root/'demo.html'
        run('tools/build_demo.py','--out',demo,env=env)
        text=demo.read_text(encoding='utf8')
        book=json.JSONDecoder().raw_decode(text.split('const bookData=',1)[1])[0]
        assert book['sample'] and book['total']==48
        assert sum(len(g['items']) for g in book['annual']['groups'])==20
        assert {p['action'] for p in book['annual']['pages'] if p.get('action')}=={'timeline','reveal'}
        assert 'reader-copy.json' not in text and 'notesDigest' not in text
        assert len(book['journey']['phases'])==5 and len(book['journey']['months'])==12
        assert not book['journey']['months'][1]['items']
        assert book['journey']['months'][4]['items'][0]['name']=='浇花提醒'
        assert book['annual']['pages'][0]['refs'][1]['who']=='AI'
        assert all(t not in text for t in (str(root),'DO_NOT_PRINT','/Users/'))
        assert all(t not in text for t in ('<script src=','src="https:','<iframe src="http'))
        # A clean checkout must include both playable public examples and the README assets.
        gallery=(ROOT/'docs/portraits/index.html').read_text(encoding='utf8')
        assert gallery.count('data:image/webp;base64,')==18 and '__ATLAS__' not in gallery
        assert (ROOT/'docs/index.html').is_file()
        for uri in re.findall(r'<img src="([^"]+)"',(ROOT/'README.md').read_text(encoding='utf8')):
            if not uri.startswith('https://'):assert (ROOT/uri).is_file(),uri
        print('OK: four install targets, safe re-install, ZIP, fictional dialogue demo')
if __name__=='__main__':check()

"""Build a deterministic, installable and Python-runnable ZIP using only the standard library."""
from pathlib import Path
import hashlib,zipfile,argparse

ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/'skills'/'ai-yearbook'
ENTRY="""import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent/'ai-yearbook'/'scripts'))
from replay import cli
sys.exit(cli())
"""

def files():
    manifest=ROOT/'tools'/'skill-files.txt'
    for name in manifest.read_text(encoding='utf-8').splitlines():
        p=SKILL/name
        if not name or p.is_symlink() or p.resolve()!=p or SKILL not in p.parents or not p.is_file():
            raise ValueError(f'Invalid distribution entry {name!r}')
        yield p

def build(out):
    out.mkdir(parents=True,exist_ok=True)
    dest=out/'ai-yearbook.zip'
    def add(name,content):
        info=zipfile.ZipInfo(name,(2026,1,1,0,0,0))
        info.create_system=3
        info.external_attr=0o100644<<16
        z.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(dest,'w') as z:
        add('__main__.py',ENTRY.encode())
        for p in files():add('ai-yearbook/'+p.relative_to(SKILL).as_posix(),p.read_bytes())
    digest=hashlib.sha256(dest.read_bytes()).hexdigest()
    (out/'SHA256SUMS').write_text(f'{digest}  {dest.name}\n',encoding='ascii')
    print(digest,dest)
    return dest

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,default=ROOT/'dist')
    build(cli.parse_args().out)

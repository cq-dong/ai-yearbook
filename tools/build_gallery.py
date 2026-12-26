"""Bundle the Skill's offline gallery into the public preview, with a link to the repo."""
import json,sys
from pathlib import Path
from package import ROOT,SKILL
sys.path.insert(0,str(SKILL/'scripts'))
import portraits
s=(SKILL/'assets/portraits/index.html').read_text(encoding='utf-8')
a=s.index('const catalog=')+len('const catalog=')
cards,n=json.JSONDecoder().raw_decode(s[a:])
for c in cards:c[-1]=portraits.source(c[0])
assert len(cards)==len(portraits.ROLES)==18
s=s[:a]+json.dumps(cards,ensure_ascii=False,separators=(',',':'))+s[a+n:]
s=s.replace("q('.save').href=src;", "q('.save').href='https://github.com/cq-dong/ai-yearbook';")
s=s.replace('打开透明原图','查看项目').replace('解压 Skill 后可以离线打开，无需生图服务。','插画随 Skill 提供，单独分发权保留。')
dest=ROOT/'docs/portraits/index.html'
dest.parent.mkdir(exist_ok=True,parents=True)
with dest.open('w',encoding='utf-8',newline='\n') as file:file.write(s)

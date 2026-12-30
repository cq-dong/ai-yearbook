"""Rebuild the fictional rooftop story. Never searches the user's home."""
import os, hashlib, json, tempfile, sys, shutil, argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'skills/ai-yearbook/scripts'))
import replay,editor
FIX=ROOT/'examples/rooftop'
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,default=ROOT/'docs/index.html')
    args=cli.parse_args()
    src=FIX/'conversations.jsonl'
    if hashlib.sha256(src.read_bytes().replace(b'\r\n',b'\n')).hexdigest()!='7e5f1f172324a48964bddc968b21d5a74e81ad7f701d976fa1c61393fafcad0e':
        sys.exit('Changed fixture. Public demo only accepts the reviewed, fictional transcript.')
    with tempfile.TemporaryDirectory() as tmp:
        w=Path(tmp)/'draft'
        ret=replay.main(['--year','2025','--tz','Asia/Shanghai','--transcript',str(src),'--prepare',str(w),'--full-read'])
        if ret:sys.exit(ret)
        manifest=json.loads((w/'continuous.json').read_bytes())['full']
        assert manifest['messages']=={'U':48,'A':8} and len(manifest['parts'])==1 and manifest['sessions']==12
        plan=json.loads((FIX/'story.json').read_bytes())
        facts=json.loads((w/'facts.json').read_bytes())
        facts.update(sample=True,origin='虚构演示，未扫描本机')
        (w/'facts.json').write_text(json.dumps(facts),encoding='utf-8')
        plan['snapshot']=facts['snapshot'];plan['annual']['archive']=manifest['archive']
        (w/'story.json').write_text(json.dumps(plan),encoding='utf-8')
        # This note describes only the 56 fictional lines reviewed in this example.
        (w/'notes/0001.json').write_text(json.dumps(dict(n=1,sha=manifest['parts'][0]['sha'],ref='U40',
            note='U39 把入口缩成单字，A6 追问后 U40 改回上楼。U19 不愿缩小字号，U24 留下楼上见。')),encoding='utf-8')
        for n in ['wind.html','ticket.html']:
            shutil.copyfile(FIX/n,w/n)
        # Exercise the general editorial checks with this fixed public-only fixture.
        editor.collect(w)
        editor.save(w/'pitches.json',dict(options=[
            dict(angle='改口',hook='报名按钮只剩一个字会怎样？',risk='这只是一次试写。',ids=['U39','U40']),
            dict(angle='习惯',hook='删字时有什么不能碰？',risk='海报与邀请函条件不同。',ids=['U19']),
            dict(angle='来宾',hook='给猫留不留座？',risk='没有证据说猫真的来了。',ids=['U43','U44'])],
            selection={
                'turn':dict(kind='转折',ids=['U39','U40'],why='用户为让邻居认清入口把省掉的字加了回来，回应开场。'),
                'plant':dict(kind='例外',ids=['U45','U48'],why='浇花的需求最后交给纸笔，补充对简化交互的另一种选择。'),
                'phone':dict(kind='变化',ids=['U34','U18','U19'],why='从要求缩短句子到优先照顾手机读者，交代取舍如何变化。'),
                'three':dict(kind='片段',ids=['U40','U44','U24'],why='把方向、招呼和给猫的邀请并置，收束哪些东西舍不得删。')},
            pick='改口',reason='从删字到捡字，观众可以亲手来一遍。'))
        editor.approve(w,'self','虚构样例逐项核对了入口改字、来宾和邀请函三组引文。')
        book=replay.compose(w,w/'story.json')
        editor.verify_review(w,book)
        book['method']='演示使用虚构的 48 条用户消息与 8 段助手回复。你看到的是为这个故事编排的互动。未扫描访客设备。'
        html=replay.render(book)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open('w',encoding='utf8',newline='\n') as dest:dest.write(html)
        print(args.out)
if __name__=='__main__':main()

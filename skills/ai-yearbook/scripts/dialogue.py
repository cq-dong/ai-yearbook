"""Opt-in private, continuous reading stream. No model, shell, network or raw transcript export."""
import collections, hashlib, json, re, sqlite3
from contextlib import closing
from pathlib import Path
import local, excerpts, transcript, extra, editors, yearbook
from features import when

# Prefer withholding an entire sensitive line, even when it mixes prose and inline credentials.
RISK=re.compile(r'登录(?:账户|用户名|账号|名|密码|信息|方式)|个人资料|准考证|身份证|学号|证件号码|真实姓名|姓名[：:是为]|银行卡|开户行|护照号|手机号码?|联系方式|邮箱(?:是|为|[:：])|密码|口令|私钥|秘钥|密钥|验证码|授权码|访问凭据|账号[\s：:=是为]|(?:api[ _-]?key|secret|access[ _-]?key|passw(?:or)?d|bearer|private[ _-]?key|authorization|credentials?|refresh.token|access.token|client.secret|token[：:=]|cookies?|\.env\b|sshpass|ssh-rsa|-----BEGIN|\blogin\b|\busername\b)|[a-z0-9._%+-]+@[a-z0-9.-]+[.][a-z]{2,}',re.I)
MIXED=re.compile(r'(?<![A-Za-z0-9])(?=[A-Za-z0-9_!@#$%^&*/+?.=~-]{8,}(?![A-Za-z0-9]))(?=[A-Za-z0-9_!@#$%^&*/+?.=~-]*[a-zA-Z])(?=[A-Za-z0-9_!@#$%^&*/+?.=~-]*[0-9])[A-Za-z0-9_!@#$%^&*/+?.=~-]{8,}')
def guard(s):
    lines=s.split('\n')
    hits={i for i,v in enumerate(lines) if RISK.search(v)}
    for i in list(hits):
        for j in (i-1,i+1):
            if 0<=j<len(lines) and len(lines[j])<100 and re.search(r'[\w@.+=/-]{5,}',lines[j],re.ASCII):
                hits.add(j)
    return '\n'.join('[敏感行已隐去]' if i in hits else MIXED.sub('[标识已隐去]',v) for i,v in enumerate(lines))

def mask(value):
    """No prefix/length excerpting. Withhold secret literals and attachments, keep both sides' prose."""
    s=re.sub(r'(?is)-----BEGIN [^-\n]*PRIVATE KEY-----.*?(?:-----END [^-\n]*PRIVATE KEY-----|$)','[私钥已隐去]',value)
    s=guard(s)
    s=re.sub(r'(?is)<(?:oai-mem-citation|system-reminder|environment_context|memory_context|local-command-stdout)\b[^>]*>.*?</(?:oai-mem-citation|system-reminder|environment_context|memory_context|local-command-stdout)>',' ',s)
    s=re.sub(r'(?i)(?:data:[\w+./-]+;base64,)?[a-z0-9+/=_-]{90,}','[长串已隐去]',s)
    s=re.sub(r'(?i)(?:https?|ftp|ssh)://[^\s，。；！？<>）)\]]+','[链接已脱敏]',s)
    s=re.sub(r'(?i)(?:\b(?:secret|password|passwd|secretkey|accesskey|api[_-]?key|authorization|cookie|token|bearer|passphrase)\b|密钥|秘钥|私钥|密码|口令|验证码|授权码|身份证号|微信号|学号)[\s"\x27]*[：=:\s是为]+[^\n，。；]{1,120}','[凭据已脱敏]',s)
    s=re.sub(r'(?i)\b(?:ghp_|sk-|sk_|eyJ|AKIA|AIza|gho_|xox[baprs]-)[a-z0-9_.=/+-]{6,}|\b[\w.-]+@[\w.-]+\.[A-Za-z]{2,}|\b[0-9a-f]{8}-[0-9a-f-]{24,}|\b[0-9a-f]{20,}|\d{7,}', '[已脱敏]',s)
    s=re.sub(r'(?i)(?:/Users/|/home/|/private/|/mnt/|[A-Za-z]:\\|~/)[^\s，。；、）)\]]+','[路径已脱敏]',s)
    s=re.sub(r'(?i)\b[\w.-]+\.(?:com|net|org|edu|cn|io|dev|ai|internal)\b[^\s，。；、）)\]]*','[域名已脱敏]',s)
    s=re.sub(r'[\x00-\x08\x0b-\x1f\u202a-\u202e\u2066-\u2069]',' ',s)
    for pat,rep in excerpts._REPLACEMENTS:
        s=pat.sub(rep,s)
    return s.strip() or '[正文已脱敏]'

def visible(block):
    if isinstance(block,str):return block
    if not isinstance(block,list):return ''
    return '\n'.join(c['text'] for c in block if isinstance(c,dict) and c.get('type') in ('text','output_text','Text') and isinstance(c.get('text'),str) and not (c.get('synthetic') or c.get('ignored')))

def opencode(p):
    if p.suffix=='.json':
        d=json.loads(p.read_bytes())
        if d.get('role')!='assistant':return
        mid=d.get('id') or p.stem
        if not re.fullmatch(r'[\w-]+',mid):return
        parts=[json.loads(f.read_bytes()) for f in sorted((p.parents[2]/'part'/mid).glob('*.json')) if not f.is_symlink()]
        yield d.get('sessionID') or p.parent.name,d.get('time',{}).get('created'),visible(parts),'answer'
        return
    with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        tabs={r[0] for r in c.execute("select name from sqlite_master where type='table'")}
        for m,part,o,cond in [('message','part','id',"json_valid(data) AND json_extract(data,'$.role')='assistant'"),('session_message','session_part','ordinal',"type='assistant'")]:
            if m not in tabs:continue
            for sid,mid,t,raw in c.execute(f'select session_id,id,time_created,data from {m} where {cond}'):
                pieces=[json.loads(r[0]) for r in c.execute(f'select data from {part} where message_id=? order by {o}',(mid,))] if part in tabs else []
                d=json.loads(raw)
                yield sid,t,visible(pieces) or visible(d.get('content') or d.get('text')),'answer'

SUPPORTED=set(local.PATTERNS)
def assistants(src,p,allowed,errors):
    if src==local.GEMINI:
        for session,msg in local.gemini_messages(p,errors):
            if msg.get('type') not in ('gemini','assistant','model') or not extra.visible_message(msg):
                continue
            # Only the visible content field. Ignore thoughts, tool calls and metadata.
            body=extra.message_text(msg.get('content'))
            if body:yield session,msg.get('timestamp'),body,'answer'
        return
    if src==local.OPEN:
        yield from opencode(p)
        return
    sid=p.name.split('.jsonl')[0]
    if src==local.DSH:sid=p.parent.name if p.name.startswith('session.') else p.stem
    if src==local.MINI:sid=p.parent.name
    pattern=re.compile(rb'"(session_meta|session|assistant/message|assistant|response_item|message)"')
    fallback=[];got=False
    for a in local.records(p,errors,pattern if src!=local.CODEX else None):
        k=a.get('type');ts=a.get('timestamp')
        if src==local.CODEX:
            d=a.get('payload')
            if not isinstance(d,dict):continue
            if k=='session_meta':
                sid=d.get('id') or d.get('session_id') or sid
                if (src,sid) not in allowed:return
            if k=='event_msg' and d.get('type')=='agent_message' and isinstance(d.get('message'),str):
                fallback.append((sid,ts,d['message'],'answer'))
            if k!='response_item' or d.get('type')!='message' or d.get('role')!='assistant':continue
            v=visible(d.get('content'))
            if v:got=True;yield sid,ts,v,'progress' if d.get('phase')=='commentary' else 'answer'
        elif src==local.DSH:
            if k=='session':
                sid=a.get('id') or sid
                if (src,sid) not in allowed:return
            if k!='assistant/message':continue
            d=(a.get('data') or {}).get('message') or {}
            if isinstance(d,dict) and d.get('role')=='assistant':
                yield sid,a.get('time') or ts,visible(d.get('content')),'answer'
        else:
            if a.get('isSidechain') or a.get('isMeta') or a.get('isCompactSummary') or a.get('toolUseResult'):continue
            if src in local.CL and k!='assistant':continue
            if src in local.WB and k!='message':continue
            d=a.get('message') or a
            if isinstance(d,dict) and d.get('role',k)=='assistant':
                yield a.get('sessionId') or sid,d.get('timestamp') or ts,visible(d.get('content')),'answer'
    if not got:yield from fallback

def normalized_replies(adapter, src, path, errors):
    # The first pass already audits all rows. Only read failures belong in
    # C edition errors, which otherwise turn a successful prepare into exit 3.
    audit=collections.Counter()
    name=yearbook.trusted(src)
    for row in adapter.events(src,path,audit):
        if row['role']=='assistant':
            yield yearbook.trusted(row['source']),row['session'],row['ts'],row['text'],'answer',row['mid']
    for reason in ('unreadable_files','file_limit','malformed','read_error','permission_error',
                   'sqlite_error','malformed_json','malformed_jsonl','malformed_update'):
        if audit[reason]:errors[name+'_'+reason]+=audit[reason]

def read_stream(files,active,zone,year,until,onreply):
    errors=collections.Counter()
    seen=set()
    seen_ids=set()
    for s,p,m in files:
        try:
            if m in (extra,editors):
                stream=normalized_replies(m,s,p,errors)
            elif m is transcript:
                stream=((*r,'') for r in transcript.replies(p,scoped=True))
            elif m is local and s in SUPPORTED:
                stream=((s,*r,'') for r in assistants(s,p,active,errors))
            else:
                continue
            for source,native,ts,body,kind,mid in stream:
                key=(source,str(native))
                if not body or not body.strip() or key not in active:continue
                try:ms,dt=when(ts,zone)
                except (TypeError,ValueError,OSError,OverflowError):
                    errors['no_time']+=1;continue
                first,session,project=active[key]
                if dt.year!=year or ms<first or ms>until:continue
                identity=(session,ms,hashlib.sha256(body.encode('utf8','replace')).digest())
                if identity in seen or (mid and (session,mid) in seen_ids):continue
                if mid:seen_ids.add((session,mid))
                seen.add(identity)
                onreply(session,project,source,ms,dt,kind,body)
        except (OSError,ValueError,sqlite3.Error,AttributeError,TypeError,KeyError,EOFError,ModuleNotFoundError) as err:
            errors[s+'_'+type(err).__name__]+=1
    return dict(errors)

def checksum(body):
    return hashlib.sha256(body.encode()).hexdigest()

def dump(file,body):
    with file.open('x',encoding='utf8') as out:
        file.chmod(0o600);out.write(body)

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))

def packets(folder,tabs,errors,limit=36500):
    """Session order, all visible text, no sampling. Numbered continuations never replace the tail."""
    base=folder/'dialogue'
    base.mkdir(mode=0o700)
    sessions=collections.defaultdict(list)
    totals=collections.Counter()
    for r in tabs:
        sessions[r[0]].append(r)
        totals[r[5][0]]+=1
    order=sorted(sessions,key=lambda sid:(min(e[1] for e in sessions[sid]),sid))
    rows=[];stack=[];length=0;keys=[];index=[]
    def end():
        nonlocal stack,length,keys
        if not stack:return
        n=len(index)+1
        body=''.join(stack)
        h=checksum(body)
        dump(base/('%04d.txt'%n),body+'\n[END %04d %s]\n'%(n,h[:10]))
        index.append(dict(n=n,sha=h,first=keys[0],last=keys[-1],count=len(keys),chars=len(body)))
        stack=[];length=0;keys=[]
    for sid in order:
        stream=sorted(sessions[sid],key=lambda e:e[1])
        if length>limit*.72 and sum(len(r[-1]) for r in stream)+length>limit:end()
        for r in stream:
            sess,ms,tool,proj,stamp,rid,body=r
            rows.append(encode(r)+'\n')
            prefix=f'[{rid} {stamp[5:].replace("T"," ")} S{sess} W{proj or 0} {tool}] '
            val=body.replace('\r',' ').replace('\n',' ↵ ')+'\n'
            while val:
                if length+len(prefix)+len(val)>limit and (len(val)<limit-len(prefix) or length>limit*.72):end()
                room=limit-length-len(prefix)
                if room<=0:end();continue
                chunk,val=val[:room],val[room:]
                line=prefix+chunk+('\n' if val else '')
                stack.append(line);length+=len(line);keys.append(rid)
                if val:
                    prefix=f'[{rid} S{sess} 续] '
                    end()
    end()
    dump(base/'messages.jsonl',''.join(rows))
    stats=dict(messages=dict(totals),sessions=len(order),paired=sum(1 for group in sessions.values() if any(x[5][0]=='A' for x in group)),errors=errors,archive=checksum(''.join(rows)),parts=index)
    coverage=collections.defaultdict(collections.Counter)
    for group in sessions.values():
        summary=coverage[group[0][2]]
        roles=collections.Counter(r[5][0] for r in group)
        summary.update(sessions=1,paired=int(roles['A']>0),user=roles['U'],
                       answers=roles['A'],progress=roles['P'])
    stats['coverage']=dict(coverage)
    dump(base/'index.json',encode(stats))
    return stats

def all_users(tabs):
    return [dict(id=int(rid[1:]),session=s,source=src,time=t.replace('T',' '),text=b,project=w)
            for s,ms,src,w,t,rid,b in tabs if rid.startswith('U')]

def unpack(folder,report,require=False):
    base=folder/'dialogue'
    idx=json.loads((base/'index.json').read_bytes())
    body=(base/'messages.jsonl').read_text(encoding='utf8')
    if checksum(body)!=idx['archive'] or report['archive']!=idx['archive'] or report['parts']!=idx['parts']:
        raise ValueError('全文与本次索引不一致。')
    if require:
        missing=outstanding(folder,idx)
        if missing:raise ValueError('阅读笔记未齐，还差 %s 包。前几包为 %s。'%(len(missing),missing[:8]))
    return [json.loads(line) for line in body.split('\n') if line]

def part(folder,meta):
    txt=(folder/'dialogue'/('%04d.txt'%meta['n'])).read_text(encoding='utf8')
    tail='\n[END %04d %s]\n'%(meta['n'],meta['sha'][:10])
    if not txt.endswith(tail) or checksum(txt[:-len(tail)])!=meta['sha']:
        raise ValueError('分包已修改，请回到同一份快照。')
    return txt

def valid_moments(moments, body):
    # Only store local evidence pointers. Context may include assistant-only chunks.
    if not isinstance(moments,list):
        return False
    for moment in moments:
        if not isinstance(moment,dict) or set(moment)!={'ids','why'}:
            return False
        ids=moment['ids']
        if not isinstance(ids,list) or not 1<=len(ids)<=5 or not all(
                isinstance(i,str) and re.fullmatch(r'[UAP][0-9]+',i) and '['+i+' ' in body for i in ids):
            return False
        if len(set(ids))!=len(ids) or not isinstance(moment['why'],str) or not 4<=len(moment['why'].strip())<=180:
            return False
    return True


def outstanding(folder,idx):
    missing=[]
    for entry in idx['parts']:
        n=entry['n']
        p=folder/'notes'/('%04d.json'%n)
        body=part(folder,entry)
        if not p.is_file():
            missing.append(n)
            continue
        d=json.loads(p.read_bytes())
        if (d.get('n')!=n or d.get('sha')!=entry['sha'] or not re.fullmatch('[UAP][0-9]+',str(d.get('ref','')))
             or '['+str(d['ref'])+' ' not in body or not isinstance(d.get('note'),str) or len(d['note'].strip())<12 or not valid_moments(d.get('moments',[]),body)):
            missing.append(n)
    return missing

def recording(files,active,zone,year,until,users,folder):
    records=list(users)
    def receive(sess,proj,tool,ms,dt,kind,body):
        token=('A' if kind=='answer' else 'P')+str(len(records)-len(users)+1)
        records.append([sess,ms,tool,proj,dt.isoformat()[:19],token,mask(body)])
    errors=read_stream(files,active,zone,year,until,receive)
    data=packets(folder,records,errors)
    (folder/'notes').mkdir(mode=0o700)
    return data,records

if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description='仅对自己的私有全文工作目录使用')
    cli.add_argument('work',type=Path)
    cli.add_argument('action',choices=['status','read','note'])
    cli.add_argument('values',nargs='*')
    cli.add_argument('--moment',nargs=2,action='append',default=[],metavar=('IDS','WHY'),help='可重复。用逗号分隔本包编号，再写场面为何值得保留。')
    a=cli.parse_args()
    if a.moment and a.action!='note':cli.error('--moment 只能用于 note。')
    info=json.loads((a.work/'dialogue/index.json').read_bytes())
    if a.action=='status':
        miss=outstanding(a.work,info)
        print(encode(dict(packets=len(info['parts']),missing=miss,errors=info['errors'],roles=info['messages'])))
    else:
        if not a.values or not a.values[0].isdigit() or not 1<=int(a.values[0])<=len(info['parts']):cli.error('请提供有效包号')
        n=int(a.values[0]);meta=info['parts'][n-1];body=part(a.work,meta)
        if a.action=='read':
            if len(a.values)==1:print(body)
            elif len(a.values)==3:print(body[int(a.values[1]):int(a.values[2])])
            else:cli.error('read 包号 [开始字符 结束字符]')
        else:
            if len(a.values)!=4:cli.error('note 包号 尾码 U编号或A编号 "阅读笔记"')
            _,code,ref,note=a.values
            if (meta['sha'][:10]!=code or not re.fullmatch(r'[UAP]\d+',ref)
                or '['+ref+' ' not in body or len(note.strip())<12):cli.error('尾码、该包的编号或笔记长度不符合要求。')
            moments=[dict(ids=ids.split(','),why=why) for ids,why in a.moment]
            if not valid_moments(moments,body):cli.error('每个场面限本包一至五个不同的 U、A 或 P 编号，以及四至一百八十字观察。')
            dump(a.work/'notes'/('%04d.json'%n),encode(dict(n=n,sha=meta['sha'],ref=ref,note=note,moments=moments)))

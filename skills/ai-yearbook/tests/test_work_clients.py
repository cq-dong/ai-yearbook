"""Fictional local fixtures only. No installed clients or account data required."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dialogue
import extra
import replay
import yearbook


class WorkClients(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "fiction"
        self.out = self.home.parent / "book"

    def write(self, name, records):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        body = json.dumps(records) if path.suffix == ".json" else "\n".join(map(json.dumps, records))
        path.write_text(body, encoding="utf8")
        return path

    def prepare(self):
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            code = replay.main(["--home", str(self.home), "--year", "2025", "--tz", "UTC",
                                "--full-read", "--prepare", str(self.out)])
        self.assertEqual(code, 0, log.getvalue())
        index = json.loads((self.out / "dialogue/index.json").read_bytes())
        return index, dialogue.unpack(self.out, index), json.loads(log.getvalue().splitlines()[0])["audit"]

    def test_qwen_both_sides_and_mirrors(self):
        def row(role, sec, text, **kw):
            return dict(type=role, timestamp=1735689600 + sec, sessionId="garden",
                        message=dict(role="model" if role == "assistant" else role,
                                     parts=[dict(text="隐含", thought=True), dict(text=text),
                                            dict(functionCall={"name": "ignored"})]), **kw)
        records = [
            row("assistant", 0, "过早"),
            row("user", 1, "背景", uuid="u", systemPayload=dict(displayText="窗台上种什么")),
            row("user", 2, "通知", subtype="notification"),
            row("user", 2, "工具", systemPayload=dict(displayText="伪装")) | {"message": {"role": "tool"}},
            row("assistant", 3, "正在查询", phase="commentary"),
            row("assistant", 4, "薄荷\n密码是 fictional", uuid="a"),
            row("assistant", 5, "副本", uuid="a"),
            row("assistant", 6, "别的会话") | {"sessionId": "other"},
            row("assistant", 31536000, "跨年"),
        ]
        for folder in ("projects", "tmp"):
            self.write(".qwen/" + folder + "/pot/chats/garden.jsonl", records)
        idx, rows, audit = self.prepare()
        self.assertEqual(idx["messages"], {"U": 1, "A": 1})
        self.assertEqual(idx["paired"], 1)
        self.assertEqual([r[2] for r in rows], ["Qwen Code"] * 2)
        self.assertEqual(rows[0][-1], "窗台上种什么")
        self.assertEqual(rows[1][-1], "薄荷\n[敏感行已隐去]")
        self.assertEqual(audit["Qwen Code"]["duplicates"], 1)

    def test_work_paths_roles_and_audit(self):
        records = [
            dict(role="user", timestamp=1735689600, id=1, content="帮我种薄荷"),
            dict(role="assistant", timestamp=1735689601, id=2, content=[
                dict(type="thinking", text="隐藏"), dict(type="text", text="需要光照"),
                dict(type="tool_result", text="工具")]),
            dict(role="system", timestamp=1735689602, content="系统"),
            dict(role="tool", timestamp=1735689603, content="输出"),
            dict(role="assistant", timestamp=1735689604, content="过程", tool_calls=[{}]),
            dict(role="assistant", timestamp=1735689605, content="过程", final=False),
            dict(role="user", content="没有时间"),
            dict(role="user", timestamp="yesterday", content="无效时间"),
        ]
        self.write("Doubao/chats/2025-01-01/pot/messages.json", dict(messages=records))
        self.write(".doubao/chats/20250101/pot/chat.jsonl", records)
        self.write(".doubao/agent_mode/workspace/.sessions/pot/trajectory.jsonl", records)
        self.write(".qwenwork/chats/pot.jsonl", [
            dict(type="user", timestamp=1735689600, message=dict(role="user", parts=[dict(text="需要浇水吗")])),
            dict(type="assistant", timestamp=1735689602, message=dict(role="model", parts=[dict(text="看土壤")])),
        ])
        self.write(".qwenworkcn/projects/windowsill/chats/flowers.json", [
            dict(role="user", created_at="2025-01-03T00:00:00Z", content="种什么花"),
            dict(role="assistant", created_at="2025-01-03T00:01:00Z", content="可以种月季"),
        ])
        idx, rows, audit = self.prepare()
        self.assertEqual(idx["paired"], 3)
        self.assertEqual(idx["messages"], {"U": 3, "A": 3})
        self.assertEqual({(r[2], r[-1]) for r in rows}, {
            ("豆包工作", "帮我种薄荷"), ("豆包工作", "需要光照"),
            ("千问工作台", "需要浇水吗"), ("千问工作台", "看土壤"),
            ("千问工作台", "种什么花"), ("千问工作台", "可以种月季")})
        for key, count in (("found_files", 3), ("duplicates", 2), ("kept", 1),
                           ("skipped_no_timestamp", 3), ("invalid_time", 3)):
            self.assertEqual(audit["豆包工作"][key], count)
        self.assertEqual(yearbook.trusted("千问工作台"), "千问工作台")

    def test_same_title_does_not_join_unrelated_sessions(self):
        self.write("Doubao/chats/2025-01-01/pot/messages.jsonl", [
            dict(role="user", timestamp=1735689600, content="窗边种薄荷"),
            dict(role="assistant", timestamp=1735689601, content="可以"),
            dict(role="assistant", timestamp=1735689602, content="可以"),
            dict(role="system", message=dict(role="user", content="冲突"), timestamp=1735689603),
        ])
        self.write("Doubao/chats/2025-01-02/pot/messages.jsonl", [
            dict(role="assistant", timestamp=1735776000, content="不应配对"),
        ])
        idx, rows, _ = self.prepare()
        self.assertEqual(idx["messages"], {"U": 1, "A": 2})
        self.assertEqual([r[-1] for r in rows], ["窗边种薄荷", "可以", "可以"])

    def test_bounded_discovery(self):
        for rel in ("Doubao/chats/2025-02-30/a/messages.jsonl", ".doubao/chats/misc/a/chat.json",
                    ".doubao/chats/20250101/a/attachments/messages.jsonl",
                    ".doubao/chats/20250101/a/config.json", ".doubao/agent_mode/workspace/.sessions/a/output.jsonl",
                    ".qwenwork/cache/chats/history.jsonl", ".qwenworkcn/chats/index.json"):
            self.write(rel, [])
        real = self.write("elsewhere/messages.jsonl", [])
        self.assertEqual(list(extra.discover(self.home)), [])
        try:
            (self.home / ".doubao/chats/20250101/link").symlink_to(real.parent, target_is_directory=True)
            (self.home / ".qwenworkcn/chats/copy.jsonl").symlink_to(real)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertEqual(list(extra.discover(self.home)), [])

    def test_trajectory_is_not_a_recursive_text_search(self):
        path = self.write(".doubao/agent_mode/workspace/.sessions/id/trajectory.jsonl", [
            dict(type="tool_result", message=dict(role="user", content="输出"), timestamp=1735689600),
            dict(type="message", message=dict(role="user", content="种花", timestamp=1735689600)),
            dict(type="message", message=dict(role="assistant", content="种月季"), timestamp=1735689601),
            dict(type="message", message=dict(role="assistant", content="内部", synthetic=True), timestamp=1735689601),
            dict(timestamp=1735689602, payload=dict(role="user", content="无关")),
        ])
        with path.open("a", encoding="utf8") as out:
            out.write("\n{bad\n")
        stats = Counter()
        rows = list(extra.events("豆包工作", path, stats))
        self.assertEqual([(r["session"], r["text"]) for r in rows], [("id", "种花"), ("id", "种月季")])
        self.assertEqual(stats["malformed"], 1)
        self.assertEqual(stats["events"], 2)


class SingleRun(unittest.TestCase):
    def test_default_scan_and_full_read_from_one_home(self):
        from unittest.mock import patch
        import os
        with tempfile.TemporaryDirectory() as td:
            home=Path(td).resolve()/'home'
            out=home.parent/'report'
            def save(path,rows):
                p=home/path
                p.parent.mkdir(parents=True,exist_ok=True)
                payload=json.dumps(rows) if p.suffix=='.json' else '\n'.join(map(json.dumps,rows))
                p.write_text(payload,encoding='utf8')
            names=[]
            def pair(label):
                names.append(label)
                return [dict(role=role,content=label+line,timestamp=1735800000+len(names)*20+i)
                        for i,(role,line) in enumerate([('user','给窗口换色'),('assistant','试试绿色')])]
            for label,folder in [('Claude Code','.claude'),('QoderWork','.qoderwork')]:
                save(folder+'/projects/desk/s.jsonl',[dict(type=r['role'],sessionId='s',timestamp=r['timestamp'],message=r)
                                                       for r in pair(label)])
            save('.workbuddy/projects/desk/s.jsonl',[dict(type='message',**r) for r in pair('WorkBuddy')])
            g=pair('Gemini CLI')
            save('.gemini/tmp/desk/chats/session-a.json',dict(sessionId='s',messages=[
                dict(g[0],type='user'),dict(type='gemini',timestamp=g[1]['timestamp'],
                thoughts=['never show'],content=[dict(text='never show',thought=True),dict(text=g[1]['content'])])]))
            for label,folder in [('Pi','.pi/agent/sessions'),('OpenClaw','.openclaw/agents/desk/sessions')]:
                save(folder+'/s.jsonl',[dict(type='message',timestamp=r['timestamp'],message=r) for r in pair(label)])
            save('.kimi/sessions/s/wire.jsonl',[dict(timestamp=r['timestamp'],message=dict(type=kind,payload={key:r['content']}))
                 for r,kind,key in zip(pair('Kimi CLI'),('TurnBegin','TextPart'),('user_input','text'))])
            save('.copilot/session-state/s/events.jsonl',[dict(type=r['role']+'.message',timestamp=r['timestamp'],
                 data=dict(content=r['content'])) for r in pair('GitHub Copilot CLI')])
            for label,folder in [('Cline','saoudrizwan.claude-dev'),('Roo Code','rooveterinaryinc.roo-cline')]:
                save('.config/Code/User/globalStorage/'+folder+'/tasks/s/api_conversation_history.json',
                     [dict(r,ts=r['timestamp']*1000) for r in pair(label)])
            save('.qwenworkcn/chats/s.json',pair('千问工作台'))
            save('.doubao/chats/20250102/s/chat.jsonl',pair('豆包工作'))
            save('.qwen/projects/desk/chats/s.jsonl',[dict(type=r['role'],timestamp=r['timestamp'],sessionId='s',
                 message=dict(role=r['role'],parts=[dict(text=r['content'])])) for r in pair('Qwen Code')])
            u,a=pair('Codex')
            save('.codex/sessions/rollout-s.jsonl',[dict(type='session_meta',payload=dict(id='s'))]+[
                 dict(type='response_item',timestamp=r['timestamp'],payload=dict(type='message',role=r['role'],
                      content=[dict(type=kind,text=r['content'])])) for r,kind in [(u,'input_text'),(a,'output_text')]])
            u,a=pair('DeepSeek Harness')
            save('.dsh/sessions/s/session.v4.jsonl',[dict(type='session',id='s',delegationDepth=0),
                 dict(type='user/message',time=u['timestamp'],data=dict(content=u['content'])),
                 dict(type='assistant/message',time=a['timestamp'],data=dict(message=a))])
            u,a=pair('OpenCode')
            for r,k in [(u,'ask'),(a,'answer')]:
                save('.local/share/opencode/storage/message/s/'+k+'.json',dict(role=r['role'],sessionID='s',id=k,time=dict(created=r['timestamp']*1000)))
                save('.local/share/opencode/storage/part/'+k+'/a.json',dict(type='text',text=r['content']))
            log=io.StringIO()
            with patch.object(Path,'home',return_value=home),patch.dict(os.environ,{},clear=True),contextlib.redirect_stdout(log):
                self.assertEqual(replay.main(['--year','2025','--tz','UTC','--prepare',str(out),'--full-read']),0,log.getvalue())
            idx=json.loads((out/'dialogue/index.json').read_bytes())
            self.assertEqual(set(idx['coverage']),set(names))
            for name,counts in idx['coverage'].items():
                self.assertEqual(counts,dict(sessions=1,paired=1,user=1,answers=1,progress=0),name)
            rows=dialogue.unpack(out,idx)
            self.assertEqual(len({r[0] for r in rows}),len(names))
            self.assertEqual(len(rows),2*len(names))
            self.assertNotIn('never show',str(rows))
            self.assertNotIn('试试绿色',log.getvalue())


if __name__ == "__main__":
    unittest.main()

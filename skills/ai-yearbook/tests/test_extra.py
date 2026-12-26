from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import extra  # noqa: E402




def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for row in rows:
        if isinstance(row, str) and row.startswith("RAW:"):
            lines.append(row[4:])
        else:
            lines.append(json.dumps(row, ensure_ascii=False))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class ExtraAdapterTests(unittest.TestCase):
    def test_discover_synthetic_home(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            expected = set()

            kimi = home / ".kimi" / "sessions" / "workhash" / "k1" / "wire.jsonl"
            write_jsonl(kimi, [{"type": "metadata", "protocol_version": "1.4"}])
            write_jsonl(kimi.with_name("context.jsonl"), [{"role": "user"}])
            expected.add(("kimi-cli", kimi))

            qwen_new = home / ".qwen" / "projects" / "proj" / "chats" / "q1.jsonl"
            qwen_old = home / ".qwen" / "tmp" / "oldhash" / "chats" / "q2.jsonl"
            write_jsonl(qwen_new, [])
            write_jsonl(qwen_old, [])
            write_jsonl(home / ".qwen" / "tmp" / "other" / "x.jsonl", [])
            expected.update({("qwen-code", qwen_new), ("qwen-code", qwen_old)})

            copilot = home / ".copilot" / "session-state" / "c1" / "events.jsonl"
            write_jsonl(copilot, [{"type": "session.start"}])
            write_jsonl(copilot.with_name("not-events.jsonl"), [])
            expected.add(("github-copilot-cli", copilot))

            pi = home / ".pi" / "agent" / "sessions" / "--repo--" / "2025_p1.jsonl"
            write_jsonl(pi, [{"type": "session"}])
            expected.add(("pi", pi))

            openclaw = home / ".openclaw" / "agents" / "main" / "sessions" / "o1.jsonl"
            write_jsonl(openclaw, [{"type": "session"}])
            write_jsonl(home / ".openclaw" / "agents" / "main" / "sessions.json", [])
            expected.add(("openclaw", openclaw))

            self.assertEqual(set(extra.discover(home)), expected)

    def test_kimi_wire_filters_tools_and_keeps_numeric_timestamps(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / ".kimi" / "sessions" / "h" / "k1" / "wire.jsonl"
            write_jsonl(
                path,
                [
                    {"type": "metadata", "protocol_version": "1.4"},
                    {
                        "timestamp": 1733234401.0,
                        "message": {
                            "type": "TurnBegin",
                            "payload": {
                                "user_input": [
                                    {"type": "text", "text": "你好"},
                                    {"type": "image_url", "image_url": "ignored"},
                                    {"type": "text", "text": "请继续"},
                                ]
                            },
                        },
                    },
                    {
                        "timestamp": 1733234402.5,
                        "message": {
                            "type": "TextPart",
                            "payload": {"type": "text", "text": "第一段回答"},
                        },
                    },
                    {
                        "timestamp": 1733234403.0,
                        "message": {
                            "type": "ToolCall",
                            "payload": {"name": "bash"},
                        },
                    },
                    {
                        "timestamp": 1733234404.0,
                        "message": {
                            "type": "TextPart",
                            "payload": {"type": "thinking", "text": "不应输出"},
                        },
                    },
                    {
                        "timestamp": 1733234405.0,
                        "message": {"type": "TurnEnd", "payload": {}},
                    },
                ],
            )
            stats: Counter = Counter()
            rows = list(extra.events("kimi", path, stats))

            self.assertEqual([row["role"] for row in rows], ["user", "assistant"])
            self.assertEqual(rows[0]["text"], "你好\n请继续")
            self.assertEqual(rows[0]["ts"], 1733234401.0)
            self.assertEqual(rows[0]["session"], "k1")
            self.assertEqual(rows[1]["text"], "第一段回答")
            self.assertEqual(stats["events"], 2)
            self.assertGreaterEqual(stats["ignored_non_message"], 2)

    def test_qwen_uses_display_text_and_filters_internal_records(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / ".qwen" / "projects" / "repo" / "chats" / "q1.jsonl"
            write_jsonl(
                path,
                [
                    {
                        "uuid": "u1",
                        "sessionId": "s1",
                        "type": "user",
                        "timestamp": "2025-01-02T03:04:05.000Z",
                        "cwd": "/example/repo",
                        "message": {
                            "role": "user",
                            "parts": [{"text": "injected context\nreal question"}],
                        },
                        "systemPayload": {"displayText": "real question"},
                    },
                    {
                        "uuid": "a1",
                        "sessionId": "s1",
                        "type": "assistant",
                        "timestamp": "2025-01-02T03:04:06.000Z",
                        "cwd": "/example/repo",
                        "message": {
                            "role": "model",
                            "parts": [
                                {"text": "hidden", "thought": True},
                                {"text": "visible answer"},
                                {"functionCall": {"name": "read"}},
                            ],
                        },
                    },
                    {
                        "uuid": "s-system",
                        "sessionId": "s1",
                        "type": "system",
                        "timestamp": "2025-01-02T03:04:07.000Z",
                    },
                    {
                        "uuid": "t1",
                        "sessionId": "s1",
                        "type": "tool_result",
                        "timestamp": "2025-01-02T03:04:08.000Z",
                    },
                    {
                        "uuid": "n1",
                        "sessionId": "s1",
                        "type": "user",
                        "subtype": "notification",
                        "timestamp": "2025-01-02T03:04:09.000Z",
                        "message": {"role": "user", "parts": [{"text": "automation"}]},
                    },
                    "RAW:{broken json",
                ],
            )
            stats: Counter = Counter()
            rows = list(extra.events("qwen-code", path, stats))

            self.assertEqual([row["role"] for row in rows], ["user", "assistant"])
            self.assertEqual(rows[0]["text"], "real question")
            self.assertEqual(rows[1]["text"], "visible answer")
            self.assertEqual(rows[0]["project"], "/example/repo")
            self.assertEqual(rows[0]["mid"], "u1")
            self.assertEqual(stats["malformed"], 1)
            self.assertEqual(stats["events"], 2)

    def test_copilot_reads_documented_event_types_and_project(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = (
                Path(temp)
                / ".copilot"
                / "session-state"
                / "copilot-session"
                / "events.jsonl"
            )
            write_jsonl(
                path,
                [
                    {
                        "type": "session.start",
                        "data": {"context": {"cwd": "/example/project"}},
                        "timestamp": "2025-02-01T00:00:00Z",
                    },
                    {
                        "type": "user.message",
                        "id": "e1",
                        "timestamp": "2025-02-01T00:00:01Z",
                        "data": {
                            "content": "fix this",
                            "transformedContent": "ignored wrapper",
                            "source": "user",
                        },
                    },
                    {
                        "type": "assistant.message",
                        "id": "e2",
                        "timestamp": "2025-02-01T00:00:02Z",
                        "data": {"content": "done", "toolRequests": []},
                    },
                    {
                        "type": "assistant.message",
                        "id": "e3",
                        "timestamp": "2025-02-01T00:00:03Z",
                        "data": {"content": "", "toolRequests": [{"name": "bash"}]},
                    },
                    {
                        "type": "tool.execution_start",
                        "id": "e4",
                        "timestamp": "2025-02-01T00:00:04Z",
                        "data": {"toolName": "bash"},
                    },
                ],
            )
            stats: Counter = Counter()
            rows = list(extra.events("copilot-cli", path, stats))

            self.assertEqual([row["role"] for row in rows], ["user", "assistant"])
            self.assertEqual(rows[0]["text"], "fix this")
            self.assertEqual(rows[0]["project"], "/example/project")
            self.assertEqual(rows[0]["session"], "copilot-session")
            self.assertEqual(rows[1]["text"], "done")
            self.assertEqual(stats["events"], 2)

    def test_pi_and_openclaw_share_tree_message_shape_but_filter_roles(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            pi = home / ".pi" / "agent" / "sessions" / "--repo--" / "2025_p1.jsonl"
            pi_rows = [
                {
                    "type": "session",
                    "version": 3,
                    "id": "pi-session",
                    "timestamp": "2025-03-01T10:00:00Z",
                    "cwd": "/example/pi",
                },
                {
                    "type": "message",
                    "id": "p-u1",
                    "parentId": None,
                    "timestamp": "2025-03-01T10:00:01Z",
                    "message": {
                        "role": "user",
                        "content": "pi question",
                        "timestamp": 1740823201000,
                    },
                },
                {
                    "type": "message",
                    "id": "p-a1",
                    "parentId": "p-u1",
                    "timestamp": "2025-03-01T10:00:02Z",
                    "message": {
                        "role": "assistant",
                        "content": [
                            {"type": "thinking", "text": "private"},
                            {"type": "text", "text": "pi answer"},
                            {"type": "toolCall", "name": "read"},
                        ],
                        "timestamp": 1740823202000,
                    },
                },
                {
                    "type": "message",
                    "id": "p-t1",
                    "parentId": "p-a1",
                    "timestamp": "2025-03-01T10:00:03Z",
                    "message": {
                        "role": "toolResult",
                        "content": [{"type": "text", "text": "tool result"}],
                    },
                },
            ]
            write_jsonl(pi, pi_rows)

            openclaw = (
                home
                / ".openclaw"
                / "agents"
                / "main"
                / "sessions"
                / "oc1.jsonl"
            )
            openclaw_rows = [
                {
                    "type": "session",
                    "version": 3,
                    "id": "claw-session",
                    "timestamp": "2025-03-01T11:00:00Z",
                    "cwd": "/example/claw",
                },
                {
                    "type": "message",
                    "id": "o-u1",
                    "parentId": None,
                    "timestamp": "2025-03-01T11:00:01Z",
                    "message": {"role": "user", "content": "claw question"},
                },
                {
                    "type": "message",
                    "id": "o-a1",
                    "parentId": "o-u1",
                    "timestamp": "2025-03-01T11:00:02Z",
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "text", "text": "claw answer"}],
                    },
                },
                {
                    "type": "message",
                    "id": "o-system",
                    "parentId": "o-a1",
                    "timestamp": "2025-03-01T11:00:03Z",
                    "message": {"role": "system", "content": "ignored"},
                },
                {
                    "type": "message",
                    "id": "o-no-time",
                    "parentId": "o-system",
                    "message": {"role": "assistant", "content": "skipped"},
                },
            ]
            write_jsonl(openclaw, openclaw_rows)

            pi_stats: Counter = Counter()
            pi_events = list(extra.events("pi", pi, pi_stats))
            self.assertEqual([row["role"] for row in pi_events], ["user", "assistant"])
            self.assertEqual(pi_events[0]["session"], "pi-session")
            self.assertEqual(pi_events[0]["project"], "/example/pi")
            self.assertEqual(pi_events[0]["mid"], "p-u1")
            self.assertEqual(pi_events[1]["text"], "pi answer")

            oc_stats: Counter = Counter()
            oc_events = list(extra.events("openclaw", openclaw, oc_stats))
            self.assertEqual([row["role"] for row in oc_events], ["user", "assistant"])
            self.assertEqual(oc_events[0]["session"], "claw-session")
            self.assertEqual(oc_events[0]["project"], "/example/claw")
            self.assertEqual(oc_events[1]["text"], "claw answer")
            self.assertEqual(oc_stats["skipped_no_timestamp"], 1)

    def test_missing_and_unknown_sources_are_safe(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            self.assertEqual(list(extra.discover(home)), [])
            stats: Counter = Counter()
            rows = list(extra.events("unknown", home / "missing.jsonl", stats))
            self.assertEqual(rows, [])
            self.assertEqual(stats["unsupported_sources"], 1)


if __name__ == "__main__":
    unittest.main()

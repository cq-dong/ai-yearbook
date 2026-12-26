import collections
import csv
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile


sys.dont_write_bytecode = True
SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import cloud  # noqa: E402


class CloudEventsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="test-cloud-")
        self.tmp = pathlib.Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write_json(self, name, value):
        path = self.tmp / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def write_jsonl(self, name, rows):
        path = self.tmp / name
        path.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
            encoding="utf-8",
        )
        return path

    def write_zip(self, name, members, compression=zipfile.ZIP_DEFLATED):
        path = self.tmp / name
        with zipfile.ZipFile(path, "w", compression=compression) as archive:
            for member_name, content in members.items():
                if isinstance(content, (dict, list)):
                    payload = json.dumps(content, ensure_ascii=False).encode("utf-8")
                elif isinstance(content, str):
                    payload = content.encode("utf-8")
                else:
                    payload = content
                archive.writestr(member_name, payload)
        return path

    def assert_event_shape(self, event):
        self.assertEqual(
            set(event),
            {"source", "session", "mid", "ts", "role", "text", "project"},
        )
        self.assertIsInstance(event["source"], str)
        self.assertIsInstance(event["session"], str)
        self.assertIsInstance(event["mid"], str)
        self.assertIn(event["role"], ("user", "assistant"))
        self.assertIsInstance(event["text"], str)
        self.assertIsInstance(event["project"], str)

    def test_chatgpt_mapping_uses_current_node_and_filters_internal(self):
        conversation = {
            "id": "conv-1",
            "title": "Branch test",
            "project_name": "Yearbook",
            "create_time": 1700000000,
            "update_time": 1700000100,
            "current_node": "active",
            "mapping": {
                "root": {
                    "id": "root",
                    "parent": None,
                    "children": ["sys"],
                    "message": None,
                },
                "sys": {
                    "id": "sys",
                    "parent": "root",
                    "children": ["u1"],
                    "message": {
                        "id": "sys",
                        "author": {"role": "system"},
                        "create_time": 1700000001,
                        "content": {"content_type": "text", "parts": ["hidden system"]},
                    },
                },
                "u1": {
                    "id": "u1",
                    "parent": "sys",
                    "children": ["dead", "tool"],
                    "message": {
                        "id": "u1",
                        "author": {"role": "user"},
                        "create_time": 1700000002,
                        "content": {"content_type": "text", "parts": ["Question"]},
                    },
                },
                "dead": {
                    "id": "dead",
                    "parent": "u1",
                    "children": [],
                    "message": {
                        "id": "dead",
                        "author": {"role": "assistant"},
                        "create_time": 1700000003,
                        "content": {
                            "content_type": "text",
                            "parts": ["abandoned branch"],
                        },
                    },
                },
                "tool": {
                    "id": "tool",
                    "parent": "u1",
                    "children": ["thought"],
                    "message": {
                        "id": "tool",
                        "author": {"role": "assistant"},
                        "recipient": "python",
                        "create_time": 1700000004,
                        "content": {"content_type": "code", "text": "print('tool')"},
                    },
                },
                "thought": {
                    "id": "thought",
                    "parent": "tool",
                    "children": ["active"],
                    "message": {
                        "id": "thought",
                        "author": {"role": "assistant"},
                        "create_time": 1700000005,
                        "content": {
                            "content_type": "thoughts",
                            "parts": ["private chain of thought"],
                        },
                    },
                },
                "active": {
                    "id": "active",
                    "parent": "thought",
                    "children": [],
                    "message": {
                        "id": "active",
                        "author": {"role": "assistant"},
                        "create_time": 1700000006,
                        "content": {"content_type": "text", "parts": ["Visible answer"]},
                    },
                },
            },
        }
        path = self.write_json("chatgpt_conversations.json", [conversation])
        stats = collections.Counter()
        result = list(cloud.events(path, stats))

        self.assertEqual([item["role"] for item in result], ["user", "assistant"])
        self.assertEqual([item["text"] for item in result], ["Question", "Visible answer"])
        self.assertEqual([item["mid"] for item in result], ["u1", "active"])
        self.assertEqual(result[0]["source"], "ChatGPT")
        self.assertEqual(result[0]["session"], "conv-1")
        self.assertEqual(result[0]["project"], "Yearbook")
        self.assertEqual(result[0]["ts"], 1700000002)
        self.assertEqual(stats["system"], 1)
        self.assertEqual(stats["tool"], 1)
        self.assertEqual(stats["reasoning"], 1)
        self.assertNotIn("private chain of thought", " ".join(e["text"] for e in result))
        self.assertNotIn("abandoned branch", " ".join(e["text"] for e in result))
        for event in result:
            self.assert_event_shape(event)

    def test_zip_numbered_conversations_are_read_without_extraction(self):
        active = {
            "id": "zip-conv",
            "title": "ZIP",
            "create_time": 1700100000,
            "current_node": "u",
            "mapping": {
                "u": {
                    "id": "u",
                    "parent": None,
                    "children": [],
                    "message": {
                        "id": "u",
                        "author": {"role": "user"},
                        "create_time": 1700100001,
                        "content": {"content_type": "text", "parts": ["ZIP question"]},
                    },
                }
            },
        }
        archive = self.write_zip(
            "chatgpt_export.zip",
            {
                "export/conversations-001.json": [active],
                "export/user.json": {"email": "not-real@example.invalid"},
                "export/files/ignored.txt": "not parsed",
            },
        )
        before = set(self.tmp.iterdir())
        stats = collections.Counter()
        result = list(cloud.events(archive, stats))

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text"], "ZIP question")
        self.assertEqual(result[0]["source"], "ChatGPT")
        self.assertEqual(stats, collections.Counter())
        self.assertEqual(set(self.tmp.iterdir()), before)
        self.assertFalse((self.tmp / "export").exists())

    def test_claude_chat_messages_filter_thinking_tools_and_system(self):
        conversation = {
            "uuid": "claude-conv",
            "name": "Claude test",
            "project_id": "project-9",
            "created_at": "2025-02-01T10:00:00Z",
            "chat_messages": [
                {
                    "uuid": "h1",
                    "sender": "human",
                    "created_at": "2025-02-01T10:00:01Z",
                    "content": [
                        {"type": "thinking", "thinking": "private human thought"},
                        {"type": "text", "text": "Claude question"},
                    ],
                },
                {
                    "uuid": "a1",
                    "sender": "assistant",
                    "created_at": "2025-02-01T10:00:02Z",
                    "content": [
                        {"type": "thinking", "thinking": "private assistant thought"},
                        {"type": "text", "text": "Claude answer"},
                        {"type": "tool_use", "id": "t1", "name": "search"},
                    ],
                },
                {
                    "uuid": "a2",
                    "sender": "assistant",
                    "created_at": "2025-02-01T10:00:03Z",
                    "content": [
                        {"type": "thinking", "thinking": "only private reasoning"}
                    ],
                    "text": "must not fall back to this field",
                },
                {
                    "uuid": "s1",
                    "sender": "system",
                    "created_at": "2025-02-01T10:00:04Z",
                    "content": [{"type": "text", "text": "hidden system"}],
                },
                {
                    "uuid": "t1",
                    "sender": "tool",
                    "created_at": "2025-02-01T10:00:05Z",
                    "content": [{"type": "text", "text": "tool payload"}],
                },
            ],
        }
        path = self.write_json("claude_conversations.json", [conversation])
        stats = collections.Counter()
        result = list(cloud.events(path, stats))

        self.assertEqual([e["text"] for e in result], ["Claude question", "Claude answer"])
        self.assertEqual([e["mid"] for e in result], ["h1", "a1"])
        self.assertTrue(all(e["source"] == "Claude" for e in result))
        self.assertTrue(all(e["project"] == "project-9" for e in result))
        self.assertEqual(stats["reasoning"], 3)
        self.assertEqual(stats["system"], 1)
        self.assertEqual(stats["tool"], 2)

    def test_deepseek_v3_zip_selects_current_branch_and_drops_cot(self):
        session_file = {
            "id": "ds-session",
            "title": "DeepSeek v3",
            "pinned": False,
            "inserted_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:09Z",
            "current_message_id": 7,
            "messages": [
                {
                    "id": 1,
                    "parent_id": None,
                    "role": "USER",
                    "status": "FINISHED",
                    "inserted_at": "2026-01-01T00:00:01Z",
                    "fragments": [{"type": "REQUEST", "content": "DeepSeek question"}],
                },
                {
                    "id": 2,
                    "parent_id": 1,
                    "role": "ASSISTANT",
                    "status": "FINISHED",
                    "inserted_at": "2026-01-01T00:00:02Z",
                    "fragments": [
                        {"type": "THINK", "content": "dead branch thought"},
                        {"type": "RESPONSE", "content": "dead branch answer"},
                    ],
                },
                {
                    "id": 4,
                    "parent_id": 1,
                    "role": "ASSISTANT",
                    "status": "FINISHED",
                    "inserted_at": "2026-01-01T00:00:04Z",
                    "fragments": [
                        {"type": "THINK", "content": "private active thought"},
                        {"type": "RESPONSE", "content": "chosen answer"},
                    ],
                },
                {
                    "id": 6,
                    "parent_id": 4,
                    "role": "ASSISTANT",
                    "status": "FINISHED",
                    "inserted_at": "2026-01-01T00:00:06Z",
                    "fragments": [{"type": "THINK", "content": "only thought"}],
                },
                {
                    "id": 7,
                    "parent_id": 6,
                    "role": "ASSISTANT",
                    "status": "FINISHED",
                    "inserted_at": "2026-01-01T00:00:07Z",
                    "fragments": [
                        {"type": "TOOL_SEARCH", "queries": ["hidden"], "results": []}
                    ],
                },
            ],
        }
        archive = self.write_zip(
            "deepseek_export.zip",
            {
                "manifest.json": {"export_format_version": 3},
                "chat_session_index.json": [{"id": "ds-session"}],
                "chat_sessions/ds-session.json": session_file,
                "chat_sessions/ds-session_files/img_pixel.png": b"not-an-image",
            },
        )
        stats = collections.Counter()
        result = list(cloud.events(archive, stats))

        self.assertEqual([e["text"] for e in result], ["DeepSeek question", "chosen answer"])
        self.assertEqual([e["mid"] for e in result], ["1", "4"])
        self.assertEqual([e["role"] for e in result], ["user", "assistant"])
        self.assertEqual(result[0]["session"], "ds-session")
        self.assertTrue(all(e["source"] == "DeepSeek" for e in result))
        self.assertEqual(result[0]["ts"], "2026-01-01T00:00:01Z")
        self.assertEqual(stats["reasoning"], 2)
        self.assertEqual(stats["tool"], 1)
        self.assertNotIn("private active thought", " ".join(e["text"] for e in result))
        self.assertNotIn("dead branch answer", " ".join(e["text"] for e in result))

    def test_deepseek_classic_mapping_ignores_reasoning_content(self):
        conversation = {
            "id": "classic-ds",
            "title": "Classic",
            "create_time": 1763424000,
            "current_node": "active",
            "mapping": {
                "u": {
                    "id": "u",
                    "parent": None,
                    "children": ["dead", "active"],
                    "message": {
                        "id": "u",
                        "author": {"role": "user"},
                        "create_time": 1763424001,
                        "content": {"parts": ["classic question"]},
                    },
                },
                "dead": {
                    "id": "dead",
                    "parent": "u",
                    "children": [],
                    "message": {
                        "id": "dead",
                        "author": {"role": "assistant"},
                        "create_time": 1763424002,
                        "reasoning_content": "dead chain of thought",
                        "content": {"parts": ["dead answer"]},
                    },
                },
                "active": {
                    "id": "active",
                    "parent": "u",
                    "children": [],
                    "message": {
                        "id": "active",
                        "author": {"role": "assistant"},
                        "create_time": 1763424003,
                        "reasoning_content": "secret reasoning",
                        "content": {"parts": ["classic answer"]},
                    },
                },
            },
        }
        path = self.write_json("deepseek_conversations.json", [conversation])
        stats = collections.Counter()
        result = list(cloud.events(path, stats))

        self.assertEqual([e["text"] for e in result], ["classic question", "classic answer"])
        self.assertTrue(all(e["source"] == "DeepSeek" for e in result))
        self.assertNotIn("secret reasoning", " ".join(e["text"] for e in result))

    def test_generic_jsonl_filters_and_stable_generated_ids(self):
        rows = [
            {"source": "ChatGPT", "session": "s1", "role": "system", "text": "hidden"},
            {"source": "ChatGPT", "session": "s1", "role": "tool", "text": "tool"},
            {
                "source": "ChatGPT",
                "session": "s1",
                "role": "assistant",
                "content": {"type": "thinking", "thinking": "private"},
            },
            {"source": "ChatGPT", "session": "s1", "role": "user", "text": "   "},
            {
                "source": "ChatGPT",
                "session": "s1",
                "role": "assistant",
                "text": "real answer",
                "ts": 1700000000000,
                "project": "P",
            },
            {
                "source": "ChatGPT",
                "role": "user",
                "text": "id-less question",
                "project": "P",
                "ts": "2025-05-01T00:00:00Z",
            },
            {"source": "ChatGPT", "role": "user", "text": "missing timestamp"},
        ]
        path = self.write_jsonl("mixed_export.jsonl", rows)
        stats1 = collections.Counter()
        first = list(cloud.events(path, stats1))
        stats2 = collections.Counter()
        second = list(cloud.events(path, stats2))

        self.assertEqual(first, second)
        self.assertEqual([e["text"] for e in first], ["real answer", "id-less question"])
        self.assertEqual(first[0]["ts"], 1700000000000)
        self.assertTrue(first[0]["mid"])
        self.assertTrue(first[1]["session"])
        self.assertTrue(first[1]["mid"])
        self.assertTrue(all(e["source"] == "ChatGPT" for e in first))
        self.assertTrue(all(e["project"] == "P" for e in first))
        self.assertEqual(stats1["system"], 1)
        self.assertEqual(stats1["tool"], 1)
        self.assertEqual(stats1["reasoning"], 1)
        self.assertEqual(stats1["empty"], 1)
        self.assertEqual(stats1["missing_ts"], 1)

    def test_generic_json_wrapper_splits_prompt_and_response(self):
        document = {
            "source": "Perplexity",
            "project": "Research",
            "conversations": [
                {
                    "id": "thread-1",
                    "messages": [
                        {
                            "prompt": "What changed?",
                            "response": "A concise answer.",
                            "timestamp": "2025-03-01T00:00:00Z",
                        }
                    ],
                }
            ],
        }
        path = self.write_json("generic_export.json", document)
        stats = collections.Counter()
        result = list(cloud.events(path, stats))

        self.assertEqual([e["role"] for e in result], ["user", "assistant"])
        self.assertEqual([e["text"] for e in result], ["What changed?", "A concise answer."])
        self.assertEqual(result[0]["session"], "thread-1")
        self.assertEqual(result[0]["source"], "Perplexity")
        self.assertEqual(result[0]["project"], "Research")
        self.assertEqual(result[0]["ts"], "2025-03-01T00:00:00Z")
        self.assertEqual(stats["not_chat"], 0)

    def test_copilot_style_csv_is_best_effort(self):
        path = self.tmp / "copilot_export.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "Timestamp",
                    "Conversation ID",
                    "Prompt",
                    "Response",
                    "Project",
                ],
            )
            writer.writeheader()
            writer.writerow(
                {
                    "Timestamp": "2025-04-01T12:00:00Z",
                    "Conversation ID": "copilot-thread",
                    "Prompt": "CSV question",
                    "Response": "CSV answer",
                    "Project": "Work",
                }
            )
        stats = collections.Counter()
        result = list(cloud.events(path, stats))

        self.assertEqual([e["text"] for e in result], ["CSV question", "CSV answer"])
        self.assertEqual([e["role"] for e in result], ["user", "assistant"])
        self.assertTrue(all(e["source"] == "Microsoft Copilot" for e in result))
        self.assertTrue(all(e["session"] == "copilot-thread" for e in result))
        self.assertTrue(all(e["project"] == "Work" for e in result))
        self.assertEqual(stats["not_chat"], 0)

    def test_zip_bomb_ratio_is_rejected_before_reading(self):
        archive = self.write_zip(
            "bomb.zip",
            {"conversations.json": b"0" * (4 * 1024 * 1024)},
        )
        stats = collections.Counter()
        result = list(cloud.events(archive, stats))

        self.assertEqual(result, [])
        self.assertEqual(stats["zip_limit"], 1)
        self.assertFalse((self.tmp / "conversations.json").exists())

    def test_corrupt_zip_and_bad_jsonl_count_reasons(self):
        broken = self.tmp / "broken.zip"
        broken.write_bytes(b"not a zip")
        bad_jsonl = self.tmp / "bad.jsonl"
        bad_jsonl.write_text(
            '{"role":"user","text":"ok","ts":1700000000}\n{broken\n',
            encoding="utf-8",
        )

        zip_stats = collections.Counter()
        self.assertEqual(list(cloud.events(broken, zip_stats)), [])
        self.assertEqual(zip_stats["bad_zip"], 1)

        jsonl_stats = collections.Counter()
        result = list(cloud.events(bad_jsonl, jsonl_stats))
        self.assertEqual([e["text"] for e in result], ["ok"])
        self.assertEqual(jsonl_stats["malformed"], 1)


if __name__ == "__main__":
    unittest.main()

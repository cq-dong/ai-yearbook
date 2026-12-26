import collections
import json
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock


SCRIPTS_DIRECTORY = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIRECTORY))

import editors


class EditorAdaptersTest(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.home = pathlib.Path(self.temporary_directory.name)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write_text(self, file_path, content):
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return file_path

    def write_json(self, file_path, payload):
        return self.write_text(
            file_path, json.dumps(payload, ensure_ascii=False)
        )

    def create_cursor_database(self, database_path, rows):
        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database_path)
        try:
            connection.execute(
                "CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value TEXT)"
            )
            connection.executemany(
                "INSERT INTO cursorDiskKV (key, value) VALUES (?, ?)", rows
            )
            connection.commit()
        finally:
            connection.close()
        return database_path

    def test_discover_finds_known_layouts_and_prefers_jsonl(self):
        cursor_database = self.home / "Library" / "Application Support"
        cursor_database = (
            cursor_database
            / "Cursor"
            / "User"
            / "globalStorage"
            / "state.vscdb"
        )
        self.write_text(cursor_database, "")
        self.write_text(
            cursor_database.parent / "auth.json", "not-auth-data"
        )

        workspace_directory = (
            self.home
            / ".config"
            / "Code"
            / "User"
            / "workspaceStorage"
            / "workspace-one"
        )
        sessions_directory = workspace_directory / "chatSessions"
        jsonl_session = self.write_text(
            sessions_directory / "session-one.jsonl", "{}\n"
        )
        self.write_text(sessions_directory / "session-one.json", "{}")
        json_session = self.write_text(
            sessions_directory / "session-two.json", "{}"
        )

        cline_task_directory = (
            self.home
            / "AppData"
            / "Roaming"
            / "Code"
            / "User"
            / "globalStorage"
            / "saoudrizwan.claude-dev"
            / "tasks"
            / "task-windows"
        )
        cline_history = self.write_json(
            cline_task_directory / "api_conversation_history.json", []
        )
        self.write_json(cline_task_directory / "ui_messages.json", [])

        roo_task_directory = (
            self.home
            / ".config"
            / "Code"
            / "User"
            / "globalStorage"
            / "rooveterinaryinc.roo-cline"
            / "tasks"
            / "task-roo"
        )
        roo_ui_messages = self.write_json(
            roo_task_directory / "ui_messages.json", []
        )

        windsurf_database = self.write_text(
            self.home
            / ".config"
            / "Windsurf"
            / "User"
            / "globalStorage"
            / "state.vscdb",
            "",
        )

        discovered = list(editors.discover(self.home))
        discovered_pairs = set(discovered)

        self.assertIn((editors.SOURCE_CURSOR, cursor_database), discovered_pairs)
        self.assertIn((editors.SOURCE_COPILOT, jsonl_session), discovered_pairs)
        self.assertIn((editors.SOURCE_COPILOT, json_session), discovered_pairs)
        self.assertIn((editors.SOURCE_CLINE, cline_history), discovered_pairs)
        self.assertIn(
            (editors.SOURCE_ROO, roo_ui_messages), discovered_pairs
        )
        self.assertNotIn(
            (
                editors.SOURCE_COPILOT,
                sessions_directory / "session-one.json",
            ),
            discovered_pairs,
        )
        self.assertNotIn(
            (editors.SOURCE_CURSOR, cursor_database.parent / "auth.json"),
            discovered_pairs,
        )
        self.assertFalse(
            any(path == windsurf_database for _, path in discovered)
        )
        self.assertEqual(len(discovered), 5)

    def test_cursor_events_are_read_only_filtered_and_preserve_time(self):
        cursor_root = self.home / ".config" / "Cursor" / "User"
        database_path = cursor_root / "globalStorage" / "state.vscdb"
        workspace_directory = (
            cursor_root / "workspaceStorage" / "workspace-hash"
        )
        self.write_json(
            workspace_directory / "workspace.json",
            {"folder": "file:///fake/project"},
        )

        composer = {
            "composerId": "composer-one",
            "_v": 3,
            "createdAt": 1735689600000,
            "workspaceIdentifier": {"id": "workspace-hash"},
            "fullConversationHeadersOnly": [
                {
                    "bubbleId": "user-one",
                    "type": 1,
                    "grouping": {"isRenderable": True},
                    "createdAt": "2025-01-01T00:00:00Z",
                },
                {
                    "bubbleId": "assistant-one",
                    "type": 2,
                    "grouping": {"isRenderable": True},
                },
                {
                    "bubbleId": "hidden-one",
                    "type": 2,
                    "grouping": {"isRenderable": False},
                },
                {
                    "bubbleId": "tool-one",
                    "type": 2,
                    "grouping": {"isRenderable": True},
                },
                {
                    "bubbleId": "thinking-one",
                    "type": 2,
                    "grouping": {"isRenderable": True},
                },
                {
                    "bubbleId": "undated-user",
                    "type": 1,
                    "grouping": {"isRenderable": True},
                },
            ],
        }
        rows = [
            ("composerData:composer-one", json.dumps(composer)),
            (
                "bubbleId:composer-one:user-one",
                json.dumps(
                    {
                        "bubbleId": "user-one",
                        "type": 1,
                        "text": "  Hello editor  ",
                    }
                ),
            ),
            (
                "bubbleId:composer-one:assistant-one",
                json.dumps(
                    {
                        "bubbleId": "assistant-one",
                        "type": 2,
                        "text": "Visible reply",
                        "timingInfo": {
                            "clientStartTime": 1250.0,
                            "clientEndTime": 1735689605000.0,
                        },
                    }
                ),
            ),
            (
                "bubbleId:composer-one:hidden-one",
                json.dumps(
                    {
                        "bubbleId": "hidden-one",
                        "type": 2,
                        "text": "Not rendered",
                    }
                ),
            ),
            (
                "bubbleId:composer-one:tool-one",
                json.dumps(
                    {
                        "bubbleId": "tool-one",
                        "type": 2,
                        "capabilityType": 15,
                        "text": "terminal command",
                    }
                ),
            ),
            (
                "bubbleId:composer-one:thinking-one",
                json.dumps(
                    {
                        "bubbleId": "thinking-one",
                        "type": 2,
                        "text": "",
                        "thinking": {"text": "private reasoning"},
                    }
                ),
            ),
            (
                "bubbleId:composer-one:undated-user",
                json.dumps(
                    {
                        "bubbleId": "undated-user",
                        "type": 1,
                        "text": "No stored time",
                    }
                ),
            ),
            ("authToken", "{invalid-auth-data"),
            ("checkpoint:one", "{invalid-checkpoint-data"),
        ]
        self.create_cursor_database(database_path, rows)

        original_connect = sqlite3.connect
        captured_uris = []

        def record_connect(database_uri, *args, **kwargs):
            captured_uris.append(database_uri)
            return original_connect(database_uri, *args, **kwargs)

        stats = collections.Counter()
        with mock.patch.object(
            editors.sqlite3, "connect", side_effect=record_connect
        ):
            output = list(
                editors.events(editors.SOURCE_CURSOR, database_path, stats)
            )

        self.assertTrue(captured_uris)
        self.assertTrue(captured_uris[0].endswith("?mode=ro"))
        self.assertEqual(len(output), 3)
        self.assertEqual(output[0]["role"], "user")
        self.assertEqual(output[0]["text"], "Hello editor")
        self.assertEqual(output[0]["ts"], "2025-01-01T00:00:00Z")
        self.assertEqual(output[0]["mid"], "user-one")
        self.assertEqual(output[0]["project"], "/fake/project")
        self.assertEqual(output[1]["role"], "assistant")
        self.assertEqual(output[1]["text"], "Visible reply")
        self.assertEqual(output[1]["ts"], 1735689603750)
        self.assertEqual(output[2]["text"], "No stored time")
        self.assertEqual(output[2]["ts"], "")
        self.assertEqual(stats["non_renderable"], 1)
        self.assertEqual(stats["tool_content"], 1)
        self.assertEqual(stats["reasoning_content"], 1)
        self.assertEqual(stats["malformed_json"], 0)

    def test_copilot_jsonl_applies_incremental_updates_and_filters(self):
        workspace_directory = (
            self.home
            / ".config"
            / "Code"
            / "User"
            / "workspaceStorage"
            / "workspace-copilot"
        )
        self.write_json(
            workspace_directory / "workspace.json",
            {"folder": "file:///Users/fake/project"},
        )
        session_file = workspace_directory / "chatSessions" / "session.jsonl"
        snapshot = {
            "sessionId": "copilot-session",
            "name": "old name",
            "requests": [
                {
                    "requestId": "request-one",
                    "timestamp": 1700000000000,
                    "message": {"text": "First prompt"},
                    "response": [
                        {"value": "Hello "},
                        {"kind": "thinking", "value": "private thought"},
                        {"kind": "toolInvocationSerialized", "value": "tool"},
                        {"value": "world"},
                        {"value": "```"},
                    ],
                }
            ],
        }
        second_request = {
            "requestId": "request-two",
            "timestamp": 1700000001000,
            "message": {
                "parts": [{"type": "text", "value": "Second prompt"}]
            },
            "response": [{"value": "Final answer"}],
        }
        lines = [
            json.dumps({"kind": 0, "v": snapshot}),
            json.dumps({"kind": 2, "k": ["requests"], "v": second_request}),
            json.dumps({"kind": 1, "k": ["name"], "v": "new name"}),
            json.dumps({"kind": 99, "v": {}}),
        ]
        self.write_text(session_file, "\n".join(lines) + "\n")

        stats = collections.Counter()
        output = list(
            editors.events(editors.SOURCE_COPILOT, session_file, stats)
        )

        self.assertEqual(len(output), 4)
        self.assertEqual(
            [item["text"] for item in output],
            [
                "First prompt",
                "Hello world",
                "Second prompt",
                "Final answer",
            ],
        )
        self.assertEqual(
            [item["role"] for item in output],
            ["user", "assistant", "user", "assistant"],
        )
        self.assertEqual(output[0]["ts"], 1700000000000)
        self.assertEqual(output[1]["ts"], "")
        self.assertEqual(output[2]["ts"], 1700000001000)
        self.assertEqual(output[3]["ts"], "")
        self.assertEqual(output[0]["project"], "/Users/fake/project")
        self.assertEqual(output[0]["mid"], "")
        self.assertEqual(stats["reasoning_content"], 1)
        self.assertEqual(stats["tool_content"], 1)
        self.assertEqual(stats["bare_fence"], 1)
        self.assertEqual(stats["unknown_record"], 1)
        self.assertEqual(stats["malformed_update"], 0)

    def test_copilot_old_json_format_is_read(self):
        workspace_directory = (
            self.home
            / ".config"
            / "Code - Insiders"
            / "User"
            / "workspaceStorage"
            / "old-workspace"
        )
        self.write_json(
            workspace_directory / "workspace.json",
            {"workspace": "file:///fake/multi.code-workspace"},
        )
        session_file = workspace_directory / "chatSessions" / "legacy.json"
        self.write_json(
            session_file,
            {
                "sessionId": "legacy-session",
                "requests": [
                    {
                        "timestamp": 1700000100000,
                        "message": {"text": "Legacy prompt"},
                        "response": [{"value": "Legacy answer"}],
                    }
                ],
            },
        )
        stats = collections.Counter()
        output = list(
            editors.events(editors.SOURCE_COPILOT, session_file, stats)
        )
        self.assertEqual([item["text"] for item in output], [
            "Legacy prompt",
            "Legacy answer",
        ])
        self.assertEqual(output[0]["project"], "/fake/multi.code-workspace")
        self.assertEqual(stats, collections.Counter())

    def test_cline_and_roo_api_history_exclude_non_dialogue(self):
        extension_cases = [
            ("saoudrizwan.claude-dev", editors.SOURCE_CLINE, "metadata"),
            ("rooveterinaryinc.roo-cline", editors.SOURCE_ROO, "history"),
        ]
        api_messages = [
            {
                "role": "user",
                "content": "  Start task  ",
                "ts": 1700000200000,
                "id": "message-user",
            },
            {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "thinking": "hidden reasoning"},
                    {"type": "text", "text": "Visible answer"},
                    {
                        "type": "tool_use",
                        "id": "tool-one",
                        "name": "bash",
                        "input": {"command": "rm something"},
                    },
                ],
                "ts": 1700000201000,
                "id": "message-assistant",
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "tool-one",
                        "content": "tool output",
                    }
                ],
            },
            {
                "role": "assistant",
                "type": "reasoning",
                "reasoning_content": "hidden only",
                "content": [],
            },
            {"role": "system", "content": "system prompt"},
            {
                "role": "user",
                "content": "condensed duplicate",
                "isSummary": True,
            },
            {"role": "assistant", "content": "Undated visible reply"},
        ]

        for extension_id, source, project_source in extension_cases:
            with self.subTest(source=source):
                global_storage = (
                    self.home
                    / ".config"
                    / "Code"
                    / "User"
                    / "globalStorage"
                    / extension_id
                )
                task_directory = global_storage / "tasks" / "task-one"
                history_file = self.write_json(
                    task_directory / "api_conversation_history.json",
                    api_messages,
                )
                if project_source == "metadata":
                    self.write_json(
                        task_directory / "task_metadata.json",
                        {"workspace": "/fake/project"},
                    )
                else:
                    self.write_json(
                        global_storage / "state" / "taskHistory.json",
                        [{"id": "task-one", "workspace": "/fake/roo"}],
                    )

                stats = collections.Counter()
                output = list(
                    editors.events(source, history_file, stats)
                )

                expected_project = (
                    "/fake/project"
                    if project_source == "metadata"
                    else "/fake/roo"
                )
                self.assertEqual(len(output), 3)
                self.assertEqual(
                    [item["text"] for item in output],
                    [
                        "Start task",
                        "Visible answer",
                        "Undated visible reply",
                    ],
                )
                self.assertEqual(
                    [item["role"] for item in output],
                    ["user", "assistant", "assistant"],
                )
                self.assertEqual(output[0]["session"], "task-one")
                self.assertEqual(output[0]["mid"], "message-user")
                self.assertEqual(output[0]["ts"], 1700000200000)
                self.assertEqual(output[0]["project"], expected_project)
                self.assertEqual(output[2]["ts"], "")
                self.assertEqual(stats["reasoning_content"], 2)
                self.assertEqual(stats["tool_content"], 2)
                self.assertEqual(stats["system_role"], 1)
                self.assertEqual(stats["context_marker"], 1)
                self.assertEqual(stats["empty_text"], 0)

    def test_cline_ui_messages_fallback_keeps_only_visible_dialogue(self):
        global_storage = (
            self.home
            / ".config"
            / "Code"
            / "User"
            / "globalStorage"
            / "saoudrizwan.claude-dev"
        )
        task_directory = global_storage / "tasks" / "task-ui"
        self.write_json(
            task_directory / "task_metadata.json",
            {"workspace": "/fake/ui-project"},
        )
        ui_messages = [
            {"ts": 11, "type": "say", "say": "text", "text": "Initial prompt"},
            {
                "ts": 12,
                "type": "say",
                "say": "reasoning",
                "text": "Reasoning text",
            },
            {
                "ts": 13,
                "type": "say",
                "say": "text",
                "text": "Visible response",
            },
            {"ts": 14, "type": "ask", "ask": "tool", "text": "Run command"},
            {
                "ts": 15,
                "type": "say",
                "say": "user_feedback",
                "text": "Follow up",
            },
            {
                "ts": 16,
                "type": "ask",
                "ask": "followup",
                "text": "Clarify?",
            },
            {
                "ts": 17,
                "type": "say",
                "say": "completion_result",
                "text": "Finished",
            },
            {
                "ts": 18,
                "type": "say",
                "say": "api_req_started",
                "text": "{}",
            },
        ]
        ui_file = self.write_json(
            task_directory / "ui_messages.json", ui_messages
        )
        stats = collections.Counter()
        output = list(
            editors.events(editors.SOURCE_CLINE, ui_file, stats)
        )

        self.assertEqual(
            [item["text"] for item in output],
            [
                "Initial prompt",
                "Visible response",
                "Follow up",
                "Clarify?",
                "Finished",
            ],
        )
        self.assertEqual(
            [item["role"] for item in output],
            ["user", "assistant", "user", "assistant", "assistant"],
        )
        self.assertEqual(output[0]["project"], "/fake/ui-project")
        self.assertEqual(output[0]["ts"], 11)
        self.assertEqual(stats["reasoning_content"], 1)
        self.assertEqual(stats["tool_content"], 2)

    def test_malformed_and_unsupported_inputs_report_skip_codes(self):
        malformed_copilot = self.write_text(
            self.home / "bad-session.jsonl", "{broken\n"
        )
        stats = collections.Counter()
        output = list(
            editors.events(
                editors.SOURCE_COPILOT, malformed_copilot, stats
            )
        )
        self.assertEqual(output, [])
        self.assertEqual(stats["malformed_jsonl"], 1)

        malformed_cline = self.write_text(
            self.home / "api_conversation_history.json", "[broken"
        )
        stats = collections.Counter()
        output = list(
            editors.events(editors.SOURCE_CLINE, malformed_cline, stats)
        )
        self.assertEqual(output, [])
        self.assertEqual(stats["malformed_json"], 1)

        missing_path = self.home / "does-not-exist.json"
        stats = collections.Counter()
        output = list(
            editors.events(editors.SOURCE_COPILOT, missing_path, stats)
        )
        self.assertEqual(output, [])
        self.assertEqual(stats["missing_file"], 1)

        stats = collections.Counter()
        output = list(
            editors.events("windsurf", missing_path, stats)
        )
        self.assertEqual(output, [])
        self.assertEqual(stats["unsupported_source"], 1)

    def test_cursor_malformed_chat_row_is_counted(self):
        database_path = (
            self.home
            / ".config"
            / "Cursor"
            / "User"
            / "globalStorage"
            / "state.vscdb"
        )
        self.create_cursor_database(
            database_path,
            [
                ("composerData:broken", "{not-json"),
                ("bubbleId:broken:message", "{also-not-json"),
                ("authToken", "{must-not-be-read"),
            ],
        )
        stats = collections.Counter()
        output = list(
            editors.events(editors.SOURCE_CURSOR, database_path, stats)
        )
        self.assertEqual(output, [])
        self.assertEqual(stats["malformed_json"], 2)


if __name__ == "__main__":
    unittest.main()

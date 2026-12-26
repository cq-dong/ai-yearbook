"""Read local editor chat transcripts without touching authentication state.

Public API:
    discover(home) -> iterator of (source, path)
    events(source, path, stats) -> iterator of normalized dialogue events

Only Python 3.9+ standard-library modules are used.
"""

from __future__ import annotations

import collections
import datetime
import json
import os
import pathlib
import sqlite3
import urllib.parse
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple, Union


SOURCE_CURSOR = "cursor"
SOURCE_COPILOT = "vscode-copilot"
SOURCE_CLINE = "cline"
SOURCE_ROO = "roo-code"

SUPPORTED_SOURCES = (
    SOURCE_CURSOR,
    SOURCE_COPILOT,
    SOURCE_CLINE,
    SOURCE_ROO,
)

SKIP_CODES = (
    "unsupported_source",
    "unsupported_schema",
    "missing_file",
    "symlink_skipped",
    "permission_error",
    "read_error",
    "metadata_error",
    "malformed_json",
    "malformed_jsonl",
    "malformed_update",
    "unknown_record",
    "sqlite_error",
    "invalid_item",
    "missing_bubble",
    "non_renderable",
    "unknown_role",
    "tool_content",
    "reasoning_content",
    "non_text_part",
    "system_role",
    "context_marker",
    "not_dialogue",
    "bare_fence",
    "empty_text",
)

_PARSE_FAILED = object()
_EPOCH_2000_MS = 946684800000
_VSCODE_DISTRIBUTIONS = (
    "Code",
    "Code - Insiders",
    "VSCodium",
    "VSCodium - Insiders",
)
_EDITOR_DISTRIBUTIONS = ("Cursor",) + _VSCODE_DISTRIBUTIONS
_EXTENSION_STORES = (
    ("saoudrizwan.claude-dev", SOURCE_CLINE),
    ("rooveterinaryinc.roo-cline", SOURCE_ROO),
)


def _is_regular_file(file_path: pathlib.Path) -> bool:
    try:
        return not file_path.is_symlink() and file_path.is_file()
    except OSError:
        return False


def _is_real_directory(directory: pathlib.Path) -> bool:
    try:
        return not directory.is_symlink() and directory.is_dir()
    except OSError:
        return False


def _path_key(file_path: pathlib.Path) -> str:
    return os.path.normcase(os.path.abspath(str(file_path)))


def _editor_distribution_roots(home: pathlib.Path) -> Dict[str, List[pathlib.Path]]:
    bases = (
        home / "Library" / "Application Support",
        home / ".config",
        home / "AppData" / "Roaming",
    )
    roots_by_name: Dict[str, List[pathlib.Path]] = {
        distribution: [] for distribution in _EDITOR_DISTRIBUTIONS
    }
    for base in bases:
        for distribution in _EDITOR_DISTRIBUTIONS:
            roots_by_name[distribution].append(base / distribution)
    return roots_by_name


def discover(home: pathlib.Path) -> Iterator[Tuple[str, pathlib.Path]]:
    """Yield supported local chat stores beneath a user's home directory."""

    home = pathlib.Path(home)
    roots_by_name = _editor_distribution_roots(home)
    candidates: List[Tuple[str, pathlib.Path]] = []

    for cursor_root in roots_by_name["Cursor"]:
        database_path = cursor_root / "User" / "globalStorage" / "state.vscdb"
        if _is_regular_file(database_path):
            candidates.append((SOURCE_CURSOR, database_path))

    for distribution in _VSCODE_DISTRIBUTIONS:
        for editor_root in roots_by_name[distribution]:
            workspace_storage = editor_root / "User" / "workspaceStorage"
            if not _is_real_directory(workspace_storage):
                continue
            try:
                workspace_directories = sorted(workspace_storage.iterdir())
            except OSError:
                continue
            for workspace_directory in workspace_directories:
                if not _is_real_directory(workspace_directory):
                    continue
                sessions_directory = workspace_directory / "chatSessions"
                if not _is_real_directory(sessions_directory):
                    continue
                try:
                    session_files = sorted(sessions_directory.iterdir())
                except OSError:
                    continue
                jsonl_stems = {
                    session_file.stem
                    for session_file in session_files
                    if session_file.suffix == ".jsonl"
                    and _is_regular_file(session_file)
                }
                for session_file in session_files:
                    if not _is_regular_file(session_file):
                        continue
                    if session_file.suffix == ".jsonl":
                        candidates.append((SOURCE_COPILOT, session_file))
                    elif (
                        session_file.suffix == ".json"
                        and session_file.stem not in jsonl_stems
                    ):
                        candidates.append((SOURCE_COPILOT, session_file))

    for distribution in _EDITOR_DISTRIBUTIONS:
        for editor_root in roots_by_name[distribution]:
            for extension_id, source in _EXTENSION_STORES:
                tasks_directory = (
                    editor_root
                    / "User"
                    / "globalStorage"
                    / extension_id
                    / "tasks"
                )
                if not _is_real_directory(tasks_directory):
                    continue
                try:
                    task_directories = sorted(tasks_directory.iterdir())
                except OSError:
                    continue
                for task_directory in task_directories:
                    if not _is_real_directory(task_directory):
                        continue
                    selected_path: Optional[pathlib.Path] = None
                    for filename in (
                        "api_conversation_history.json",
                        "claude_messages.json",
                        "ui_messages.json",
                    ):
                        candidate_path = task_directory / filename
                        if _is_regular_file(candidate_path):
                            selected_path = candidate_path
                            break
                    if selected_path is not None:
                        candidates.append((source, selected_path))

    seen = set()
    ordered = sorted(candidates, key=lambda item: (item[0], str(item[1])))
    for source, candidate_path in ordered:
        key = (source, _path_key(candidate_path))
        if key in seen:
            continue
        seen.add(key)
        yield source, candidate_path


def _record_skip(stats: collections.Counter, code: str, amount: int = 1) -> None:
    stats[code] += amount


def _normalize_timestamp(value: Any) -> Optional[Union[int, float, str]]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if value <= 0 or value != value:
            return None
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
        try:
            datetime.datetime.fromisoformat(candidate)
        except ValueError:
            return None
        return text
    return None


def _positive_number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0 or value != value:
        return None
    return float(value)


def _cursor_bubble_timestamp(
    bubble: Dict[str, Any], header: Optional[Dict[str, Any]]
) -> Union[int, float, str]:
    for field_name in ("createdAt", "timestamp"):
        normalized = _normalize_timestamp(bubble.get(field_name))
        if normalized is not None:
            return normalized

    timing_info = bubble.get("timingInfo")
    if isinstance(timing_info, dict):
        start_time = _positive_number(timing_info.get("clientStartTime"))
        if start_time is not None:
            if start_time >= _EPOCH_2000_MS:
                normalized = _normalize_timestamp(start_time)
                if normalized is not None:
                    return normalized
            else:
                for field_name in (
                    "clientRpcSendTime",
                    "clientSettleTime",
                    "clientEndTime",
                ):
                    absolute_end = _positive_number(timing_info.get(field_name))
                    if absolute_end is not None and absolute_end >= _EPOCH_2000_MS:
                        derived = absolute_end - start_time
                        normalized = _normalize_timestamp(derived)
                        if normalized is not None:
                            return normalized

    if isinstance(header, dict):
        for field_name in ("createdAt", "timestamp"):
            normalized = _normalize_timestamp(header.get(field_name))
            if normalized is not None:
                return normalized
    return ""


def _make_event(
    source: str,
    session: str,
    mid: str,
    timestamp: Union[int, float, str, None],
    role: str,
    text: str,
    project: str,
) -> Optional[Dict[str, Any]]:
    cleaned_text = text.strip()
    if not cleaned_text:
        return None
    return {
        "source": source,
        "session": session,
        "mid": mid,
        "ts": "" if timestamp is None else timestamp,
        "role": role,
        "text": cleaned_text,
        "project": project or "",
    }


def _load_json_file(
    file_path: pathlib.Path,
    stats: collections.Counter,
    invalid_code: str,
) -> Any:
    try:
        with file_path.open("r", encoding="utf-8-sig") as handle:
            return json.load(handle)
    except (json.JSONDecodeError, UnicodeDecodeError):
        _record_skip(stats, invalid_code)
        return _PARSE_FAILED
    except PermissionError:
        _record_skip(stats, "permission_error")
        return _PARSE_FAILED
    except OSError:
        _record_skip(stats, "read_error")
        return _PARSE_FAILED


def _decode_json_value(
    raw_value: Any, stats: collections.Counter
) -> Any:
    if isinstance(raw_value, bytes):
        try:
            raw_text = raw_value.decode("utf-8")
        except UnicodeDecodeError:
            _record_skip(stats, "malformed_json")
            return _PARSE_FAILED
    elif isinstance(raw_value, str):
        raw_text = raw_value
    else:
        _record_skip(stats, "malformed_json")
        return _PARSE_FAILED
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        _record_skip(stats, "malformed_json")
        return _PARSE_FAILED


def _uri_to_project(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    raw_value = value.strip()
    if not raw_value:
        return ""
    parsed = urllib.parse.urlsplit(raw_value)
    if parsed.scheme == "file":
        decoded_path = urllib.parse.unquote(parsed.path)
        if parsed.netloc and parsed.netloc not in ("", "localhost"):
            decoded_path = "//" + parsed.netloc + decoded_path
        if (
            len(decoded_path) > 2
            and decoded_path[0] == "/"
            and decoded_path[2] == ":"
        ):
            decoded_path = decoded_path[1:]
        return decoded_path
    if parsed.scheme:
        return urllib.parse.unquote(raw_value)
    if os.path.isabs(raw_value):
        return raw_value
    if (
        len(raw_value) > 2
        and raw_value[1] == ":"
        and raw_value[2] in ("\\", "/")
    ):
        return raw_value
    return ""


def _project_from_workspace_file(
    workspace_file: pathlib.Path, stats: collections.Counter
) -> str:
    if not _is_regular_file(workspace_file):
        return ""
    payload = _load_json_file(workspace_file, stats, "metadata_error")
    if not isinstance(payload, dict):
        return ""
    return _uri_to_project(payload.get("folder")) or _uri_to_project(
        payload.get("workspace")
    )


def _cursor_workspace_projects(
    database_path: pathlib.Path, stats: collections.Counter
) -> Dict[str, str]:
    workspace_storage = database_path.parent.parent / "workspaceStorage"
    projects: Dict[str, str] = {}
    if not _is_real_directory(workspace_storage):
        return projects
    try:
        workspace_directories = sorted(workspace_storage.iterdir())
    except OSError:
        return projects
    for workspace_directory in workspace_directories:
        if not _is_real_directory(workspace_directory):
            continue
        project = _project_from_workspace_file(
            workspace_directory / "workspace.json", stats
        )
        if project:
            projects[workspace_directory.name] = project
    return projects


def _open_sqlite_read_only(database_path: pathlib.Path) -> sqlite3.Connection:
    absolute_path = pathlib.Path(os.path.abspath(str(database_path)))
    uri = absolute_path.as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=2.0)
    connection.execute("PRAGMA query_only = ON")
    return connection


def _cursor_has_tool_payload(bubble: Dict[str, Any]) -> bool:
    if bubble.get("capabilityType") == 15:
        return True
    tool_payload = bubble.get("toolFormerData")
    if isinstance(tool_payload, dict):
        return bool(tool_payload)
    if isinstance(tool_payload, str):
        return bool(tool_payload.strip())
    return False


def _cursor_has_reasoning(bubble: Dict[str, Any]) -> bool:
    thinking = bubble.get("thinking")
    if isinstance(thinking, str):
        return bool(thinking.strip())
    if isinstance(thinking, dict):
        return bool(str(thinking.get("text") or "").strip())
    return False


def _cursor_bubble_event(
    bubble: Dict[str, Any],
    header: Optional[Dict[str, Any]],
    composer_id: str,
    project: str,
    stats: collections.Counter,
) -> Optional[Dict[str, Any]]:
    if _cursor_has_tool_payload(bubble):
        _record_skip(stats, "tool_content")
        return None

    message_type = bubble.get("type")
    if message_type is None and isinstance(header, dict):
        message_type = header.get("type")
    if message_type == 1:
        role = "user"
    elif message_type == 2:
        role = "assistant"
    else:
        _record_skip(stats, "unknown_role")
        return None

    raw_text = bubble.get("text")
    if not isinstance(raw_text, str) or not raw_text.strip():
        if _cursor_has_reasoning(bubble):
            _record_skip(stats, "reasoning_content")
        else:
            _record_skip(stats, "empty_text")
        return None

    raw_bubble_id = bubble.get("bubbleId")
    if raw_bubble_id is None and isinstance(header, dict):
        raw_bubble_id = header.get("bubbleId")
    bubble_id = "" if raw_bubble_id is None else str(raw_bubble_id)
    timestamp = _cursor_bubble_timestamp(bubble, header)
    return _make_event(
        SOURCE_CURSOR,
        composer_id,
        bubble_id,
        timestamp,
        role,
        raw_text,
        project,
    )


def _cursor_events(
    database_path: pathlib.Path, stats: collections.Counter
) -> Iterator[Dict[str, Any]]:
    try:
        connection = _open_sqlite_read_only(database_path)
    except sqlite3.Error:
        _record_skip(stats, "sqlite_error")
        return

    try:
        rows = connection.execute(
            "SELECT key, value FROM cursorDiskKV "
            "WHERE key LIKE 'composerData:%' OR key LIKE 'bubbleId:%'"
        ).fetchall()
    except sqlite3.Error:
        _record_skip(stats, "sqlite_error")
        rows = []
    finally:
        connection.close()

    composers: List[Tuple[str, str, Dict[str, Any]]] = []
    bubbles: Dict[Tuple[str, str], Dict[str, Any]] = {}

    for raw_key, raw_value in rows:
        key = (
            raw_key.decode("utf-8", errors="replace")
            if isinstance(raw_key, bytes)
            else str(raw_key)
        )
        payload = _decode_json_value(raw_value, stats)
        if payload is _PARSE_FAILED:
            continue
        if not isinstance(payload, dict):
            _record_skip(stats, "unsupported_schema")
            continue

        if key.startswith("composerData:"):
            key_composer_id = key[len("composerData:") :]
            composer_id_value = payload.get("composerId")
            composer_id = (
                str(composer_id_value)
                if composer_id_value is not None and str(composer_id_value)
                else key_composer_id
            )
            composers.append((composer_id, key_composer_id, payload))
        elif key.startswith("bubbleId:"):
            key_parts = key.split(":", 2)
            if len(key_parts) != 3 or not key_parts[1] or not key_parts[2]:
                _record_skip(stats, "invalid_item")
                continue
            bubbles[(key_parts[1], key_parts[2])] = payload

    workspace_projects = _cursor_workspace_projects(database_path, stats)

    for composer_id, key_composer_id, composer in composers:
        session_id = composer_id or key_composer_id
        if not session_id:
            _record_skip(stats, "invalid_item")
            continue

        project = ""
        workspace_identifier = composer.get("workspaceIdentifier")
        if isinstance(workspace_identifier, dict):
            uri_value = workspace_identifier.get("uri")
            if isinstance(uri_value, dict):
                project = _uri_to_project(uri_value.get("fsPath"))
            if not project:
                workspace_id = workspace_identifier.get("id")
                if isinstance(workspace_id, str):
                    project = workspace_projects.get(workspace_id, "")

        embedded_bubbles: Dict[str, Dict[str, Any]] = {}
        conversation = composer.get("conversation")
        if isinstance(conversation, list):
            for conversation_item in conversation:
                if not isinstance(conversation_item, dict):
                    _record_skip(stats, "invalid_item")
                    continue
                bubble_id_value = conversation_item.get("bubbleId")
                if bubble_id_value is not None:
                    embedded_bubbles[str(bubble_id_value)] = conversation_item

        headers = composer.get("fullConversationHeadersOnly")
        if isinstance(headers, list) and headers:
            for header in headers:
                if not isinstance(header, dict):
                    _record_skip(stats, "invalid_item")
                    continue
                grouping = header.get("grouping")
                renderable = (
                    grouping.get("isRenderable")
                    if isinstance(grouping, dict)
                    else None
                )
                if renderable is not True:
                    _record_skip(stats, "non_renderable")
                    continue
                bubble_id_value = header.get("bubbleId")
                bubble_id = (
                    "" if bubble_id_value is None else str(bubble_id_value)
                )
                bubble = bubbles.get((key_composer_id, bubble_id))
                if bubble is None:
                    bubble = bubbles.get((session_id, bubble_id))
                if bubble is None:
                    bubble = embedded_bubbles.get(bubble_id)
                if bubble is None:
                    _record_skip(stats, "missing_bubble")
                    continue
                event = _cursor_bubble_event(
                    bubble, header, session_id, project, stats
                )
                if event is not None:
                    yield event
        elif isinstance(conversation, list) and conversation:
            for conversation_item in conversation:
                if not isinstance(conversation_item, dict):
                    _record_skip(stats, "invalid_item")
                    continue
                bubble_id_value = conversation_item.get("bubbleId")
                bubble_id = (
                    "" if bubble_id_value is None else str(bubble_id_value)
                )
                bubble = bubbles.get((key_composer_id, bubble_id))
                if bubble is None:
                    bubble = bubbles.get((session_id, bubble_id))
                if bubble is None:
                    bubble = conversation_item
                event = _cursor_bubble_event(
                    bubble, conversation_item, session_id, project, stats
                )
                if event is not None:
                    yield event


def _replace_nested_value(
    root: Any, path_segments: Sequence[Any], value: Any
) -> bool:
    if not path_segments:
        return False
    parent = root
    for segment in path_segments[:-1]:
        if isinstance(parent, dict):
            if segment not in parent:
                return False
            parent = parent[segment]
        elif isinstance(parent, list):
            try:
                index = int(segment)
            except (TypeError, ValueError):
                return False
            if index < 0 or index >= len(parent):
                return False
            parent = parent[index]
        else:
            return False
    final_segment = path_segments[-1]
    if isinstance(parent, dict):
        parent[final_segment] = value
        return True
    if isinstance(parent, list):
        try:
            final_index = int(final_segment)
        except (TypeError, ValueError):
            return False
        if final_index < 0 or final_index >= len(parent):
            return False
        parent[final_index] = value
        return True
    return False


def _append_nested_value(
    root: Any, path_segments: Sequence[Any], value: Any
) -> bool:
    target = root
    for segment in path_segments:
        if isinstance(target, dict):
            if segment not in target:
                return False
            target = target[segment]
        elif isinstance(target, list):
            try:
                index = int(segment)
            except (TypeError, ValueError):
                return False
            if index < 0 or index >= len(target):
                return False
            target = target[index]
        else:
            return False
    if not isinstance(target, list):
        return False
    target.append(value)
    return True


def _load_copilot_session(
    session_file: pathlib.Path, stats: collections.Counter
) -> Any:
    if session_file.suffix == ".json":
        return _load_json_file(session_file, stats, "malformed_json")

    try:
        handle = session_file.open("r", encoding="utf-8-sig")
    except PermissionError:
        _record_skip(stats, "permission_error")
        return _PARSE_FAILED
    except OSError:
        _record_skip(stats, "read_error")
        return _PARSE_FAILED

    snapshot: Any = _PARSE_FAILED
    is_first_record = True
    with handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                _record_skip(stats, "malformed_jsonl")
                if is_first_record:
                    return _PARSE_FAILED
                continue
            if not isinstance(record, dict):
                _record_skip(stats, "malformed_jsonl")
                if is_first_record:
                    return _PARSE_FAILED
                continue

            record_kind = record.get("kind")
            if is_first_record:
                is_first_record = False
                if (
                    isinstance(record_kind, bool)
                    or record_kind != 0
                    or not isinstance(record.get("v"), dict)
                ):
                    _record_skip(stats, "malformed_jsonl")
                    return _PARSE_FAILED
                snapshot = record.get("v")
                continue

            if isinstance(record_kind, bool):
                _record_skip(stats, "unknown_record")
                continue
            if record_kind == 1:
                path_segments = record.get("k")
                if isinstance(path_segments, list) and _replace_nested_value(
                    snapshot, path_segments, record.get("v")
                ):
                    continue
                _record_skip(stats, "malformed_update")
            elif record_kind == 2:
                path_segments = record.get("k")
                if isinstance(path_segments, list) and _append_nested_value(
                    snapshot, path_segments, record.get("v")
                ):
                    continue
                _record_skip(stats, "malformed_update")
            else:
                _record_skip(stats, "unknown_record")

    if is_first_record:
        _record_skip(stats, "malformed_jsonl")
        return _PARSE_FAILED
    return snapshot


def _copilot_user_text(message: Any) -> str:
    if isinstance(message, str):
        return message.strip()
    if not isinstance(message, dict):
        return ""

    direct_text = message.get("text")
    if isinstance(direct_text, str) and direct_text.strip():
        return direct_text.strip()

    parts = message.get("parts")
    if isinstance(parts, list):
        pieces: List[str] = []
        for part in parts:
            if isinstance(part, str):
                if part.strip():
                    pieces.append(part)
                continue
            if not isinstance(part, dict):
                continue
            part_type = part.get("type")
            if part_type not in (None, "text", "input_text", "markdown"):
                continue
            part_value = part.get("value")
            if not isinstance(part_value, str):
                part_value = part.get("text")
            if isinstance(part_value, str) and part_value.strip():
                pieces.append(part_value)
        if pieces:
            return "".join(pieces).strip()

    value = message.get("value")
    if isinstance(value, str) and isinstance(message.get("kind"), type(None)):
        return value.strip()
    return ""


def _copilot_assistant_text(
    response: Any, stats: collections.Counter
) -> str:
    if isinstance(response, str):
        cleaned = response.strip()
        if not cleaned:
            _record_skip(stats, "empty_text")
        return cleaned

    response_items = response if isinstance(response, list) else [response]
    pieces: List[str] = []
    had_skipped_item = False

    for item in response_items:
        if isinstance(item, str):
            pieces.append(item)
            continue
        if not isinstance(item, dict):
            _record_skip(stats, "invalid_item")
            had_skipped_item = True
            continue
        record_kind = item.get("kind")
        if record_kind in (None, "markdown", "text"):
            fragment = item.get("value")
            if not isinstance(fragment, str):
                fragment = item.get("text")
            if not isinstance(fragment, str):
                _record_skip(stats, "non_text_part")
                had_skipped_item = True
                continue
            if fragment.strip() == "```":
                _record_skip(stats, "bare_fence")
                had_skipped_item = True
                continue
            pieces.append(fragment)
            continue

        kind_text = str(record_kind).lower()
        if "thinking" in kind_text or "reasoning" in kind_text:
            _record_skip(stats, "reasoning_content")
        elif "tool" in kind_text or "command" in kind_text:
            _record_skip(stats, "tool_content")
        elif record_kind in (
            "undoStop",
            "progressMessage",
            "autoModeResolution",
            "mcpServersStarting",
        ):
            _record_skip(stats, "not_dialogue")
        else:
            _record_skip(stats, "non_text_part")
        had_skipped_item = True

    text = "".join(pieces).strip()
    if not text and not had_skipped_item:
        _record_skip(stats, "empty_text")
    return text


def _copilot_events(
    session_file: pathlib.Path, stats: collections.Counter
) -> Iterator[Dict[str, Any]]:
    if session_file.suffix not in (".json", ".jsonl"):
        _record_skip(stats, "unsupported_schema")
        return
    payload = _load_copilot_session(session_file, stats)
    if payload is _PARSE_FAILED:
        return
    if not isinstance(payload, dict):
        _record_skip(stats, "unsupported_schema")
        return

    requests = payload.get("requests")
    if not isinstance(requests, list):
        _record_skip(stats, "unsupported_schema")
        return

    session_value = payload.get("sessionId")
    session_id = (
        str(session_value)
        if session_value is not None and str(session_value)
        else session_file.stem
    )
    workspace_directory = session_file.parent.parent
    project = _project_from_workspace_file(
        workspace_directory / "workspace.json", stats
    )

    for request in requests:
        if not isinstance(request, dict):
            _record_skip(stats, "invalid_item")
            continue
        request_timestamp = _normalize_timestamp(request.get("timestamp"))
        user_text = _copilot_user_text(request.get("message"))
        if user_text:
            user_event = _make_event(
                SOURCE_COPILOT,
                session_id,
                "",
                request_timestamp,
                "user",
                user_text,
                project,
            )
            if user_event is not None:
                yield user_event
        else:
            _record_skip(stats, "empty_text")

        assistant_text = _copilot_assistant_text(
            request.get("response", []), stats
        )
        if assistant_text:
            assistant_event = _make_event(
                SOURCE_COPILOT,
                session_id,
                "",
                "",
                "assistant",
                assistant_text,
                project,
            )
            if assistant_event is not None:
                yield assistant_event


def _task_project(
    conversation_file: pathlib.Path, stats: collections.Counter
) -> str:
    task_directory = conversation_file.parent
    metadata_path = task_directory / "task_metadata.json"
    if _is_regular_file(metadata_path):
        metadata = _load_json_file(metadata_path, stats, "metadata_error")
        if isinstance(metadata, dict):
            workspace = metadata.get("workspace")
            if isinstance(workspace, str) and workspace.strip():
                return workspace.strip()

    global_storage = task_directory.parent.parent
    history_path = global_storage / "state" / "taskHistory.json"
    if not _is_regular_file(history_path):
        return ""
    history = _load_json_file(history_path, stats, "metadata_error")
    history_items: List[Any] = []
    if isinstance(history, list):
        history_items = history
    elif isinstance(history, dict):
        for key in ("history", "taskHistory", "items"):
            candidate_items = history.get(key)
            if isinstance(candidate_items, list):
                history_items = candidate_items
                break
    task_id = task_directory.name
    for history_item in history_items:
        if not isinstance(history_item, dict):
            continue
        if str(history_item.get("id") or "") != task_id:
            continue
        workspace = history_item.get("workspace")
        if isinstance(workspace, str) and workspace.strip():
            return workspace.strip()
    return ""


def _extract_api_content(
    content: Any, stats: collections.Counter
) -> Tuple[str, bool]:
    if isinstance(content, str):
        return content.strip(), False
    if not isinstance(content, list):
        return "", False

    text_pieces: List[str] = []
    had_skipped_item = False
    for block in content:
        if isinstance(block, str):
            if block.strip():
                text_pieces.append(block)
            continue
        if not isinstance(block, dict):
            _record_skip(stats, "invalid_item")
            had_skipped_item = True
            continue

        block_type = block.get("type")
        if block_type in ("text", "input_text", "output_text") or (
            block_type is None
            and isinstance(block.get("text"), str)
            and not block.get("thinking")
            and not block.get("reasoning")
            and not block.get("tool_use_id")
        ):
            block_text = block.get("text")
            if isinstance(block_text, str) and block_text.strip():
                text_pieces.append(block_text)
            else:
                _record_skip(stats, "empty_text")
                had_skipped_item = True
            continue

        block_type_text = str(block_type or "").lower()
        if "thinking" in block_type_text or "reasoning" in block_type_text:
            _record_skip(stats, "reasoning_content")
        elif (
            "tool" in block_type_text
            or "function" in block_type_text
            or "command" in block_type_text
        ):
            _record_skip(stats, "tool_content")
        else:
            _record_skip(stats, "non_text_part")
        had_skipped_item = True
    return "\n\n".join(text_pieces).strip(), had_skipped_item


def _api_history_events(
    source: str,
    conversation_file: pathlib.Path,
    session_id: str,
    project: str,
    stats: collections.Counter,
) -> Iterator[Dict[str, Any]]:
    payload = _load_json_file(conversation_file, stats, "malformed_json")
    if payload is _PARSE_FAILED:
        return
    if not isinstance(payload, list):
        _record_skip(stats, "unsupported_schema")
        return

    for message in payload:
        if not isinstance(message, dict):
            _record_skip(stats, "invalid_item")
            continue
        role_value = message.get("role")
        role = role_value.lower() if isinstance(role_value, str) else ""
        if role == "system":
            _record_skip(stats, "system_role")
            continue
        if role not in ("user", "assistant"):
            _record_skip(stats, "unknown_role")
            continue
        if (
            message.get("isSummary") is True
            or message.get("isTruncationMarker") is True
            or message.get("condenseParent")
            or message.get("truncationParent")
        ):
            _record_skip(stats, "context_marker")
            continue

        has_reasoning_payload = (
            message.get("type") == "reasoning"
            or bool(message.get("reasoning_content"))
            or bool(message.get("reasoning_details"))
            or bool(message.get("encrypted_content"))
        )
        if has_reasoning_payload:
            _record_skip(stats, "reasoning_content")
        if message.get("type") == "reasoning" and not message.get("content"):
            continue

        text, had_skipped_item = _extract_api_content(
            message.get("content"), stats
        )
        if not text:
            if not has_reasoning_payload and not had_skipped_item:
                _record_skip(stats, "empty_text")
            continue

        raw_id = message.get("id")
        message_id = (
            str(raw_id)
            if raw_id is not None and str(raw_id)
            else ""
        )
        timestamp = _normalize_timestamp(message.get("ts"))
        event = _make_event(
            source,
            session_id,
            message_id,
            timestamp,
            role,
            text,
            project,
        )
        if event is not None:
            yield event


def _ui_message_events(
    source: str,
    message_file: pathlib.Path,
    session_id: str,
    project: str,
    stats: collections.Counter,
) -> Iterator[Dict[str, Any]]:
    payload = _load_json_file(message_file, stats, "malformed_json")
    if payload is _PARSE_FAILED:
        return
    if not isinstance(payload, list):
        _record_skip(stats, "unsupported_schema")
        return

    tool_asks = {"command", "command_output", "tool", "use_mcp_server"}
    tool_says = {
        "command_output",
        "tool",
        "mcp_server_request_started",
        "mcp_server_response",
    }

    for item_index, item in enumerate(payload):
        if not isinstance(item, dict):
            _record_skip(stats, "invalid_item")
            continue
        record_type = item.get("type")
        say_type = item.get("say")
        ask_type = item.get("ask")

        if say_type == "reasoning" or item.get("reasoning"):
            _record_skip(stats, "reasoning_content")
        if say_type == "reasoning":
            continue
        if (
            ask_type in tool_asks
            or say_type in tool_says
            or say_type == "api_req_started"
            or (
                isinstance(ask_type, str)
                and ask_type.startswith("api_req_")
            )
        ):
            _record_skip(stats, "tool_content")
            continue

        role = ""
        if record_type == "say" and say_type == "user_feedback":
            role = "user"
        elif item_index == 0 and record_type == "say" and say_type in (
            "text",
            "user_feedback",
        ):
            role = "user"
        elif record_type == "say" and say_type in (
            "text",
            "completion_result",
        ):
            role = "assistant"
        elif record_type == "ask" and ask_type in (
            "followup",
            "completion_result",
        ):
            role = "assistant"
        else:
            _record_skip(stats, "not_dialogue")
            continue

        raw_text = item.get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            _record_skip(stats, "empty_text")
            continue
        raw_id = item.get("id")
        message_id = (
            str(raw_id)
            if raw_id is not None and str(raw_id)
            else ""
        )
        timestamp = _normalize_timestamp(item.get("ts"))
        event = _make_event(
            source,
            session_id,
            message_id,
            timestamp,
            role,
            raw_text,
            project,
        )
        if event is not None:
            yield event


def _task_events(
    source: str,
    conversation_file: pathlib.Path,
    stats: collections.Counter,
) -> Iterator[Dict[str, Any]]:
    if conversation_file.name not in (
        "api_conversation_history.json",
        "claude_messages.json",
        "ui_messages.json",
    ):
        _record_skip(stats, "unsupported_schema")
        return
    task_directory = conversation_file.parent
    session_id = task_directory.name or conversation_file.stem
    project = _task_project(conversation_file, stats)
    if conversation_file.name == "ui_messages.json":
        yield from _ui_message_events(
            source, conversation_file, session_id, project, stats
        )
    else:
        yield from _api_history_events(
            source, conversation_file, session_id, project, stats
        )


def events(
    source: str,
    path: pathlib.Path,
    stats: collections.Counter,
) -> Iterator[Dict[str, Any]]:
    """Yield normalized user/assistant dialogue from one discovered chat file."""

    file_path = pathlib.Path(path)
    if source not in SUPPORTED_SOURCES:
        _record_skip(stats, "unsupported_source")
        return
    if file_path.is_symlink():
        _record_skip(stats, "symlink_skipped")
        return
    if not file_path.is_file():
        _record_skip(stats, "missing_file")
        return

    if source == SOURCE_CURSOR:
        yield from _cursor_events(file_path, stats)
    elif source == SOURCE_COPILOT:
        yield from _copilot_events(file_path, stats)
    elif source in (SOURCE_CLINE, SOURCE_ROO):
        yield from _task_events(source, file_path, stats)

from __future__ import annotations

import json
import re
from datetime import date, timezone
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from features import when


SOURCE_KIMI = "kimi-cli"
SOURCE_QWEN = "qwen-code"
SOURCE_DOUBAO = "豆包工作"
SOURCE_QWEN_WORK = "千问工作台"
# The capture pass keys native session IDs by the trusted display name.
DIALOGUE_NAMES = {
    SOURCE_QWEN: "Qwen Code",
    SOURCE_DOUBAO: SOURCE_DOUBAO,
    SOURCE_QWEN_WORK: SOURCE_QWEN_WORK,
}
SOURCE_COPILOT = "github-copilot-cli"
SOURCE_PI = "pi"
SOURCE_OPENCLAW = "openclaw"

_SOURCE_ALIASES = {
    "kimi": SOURCE_KIMI,
    "kimi-cli": SOURCE_KIMI,
    "qwen": SOURCE_QWEN,
    "qwen-code": SOURCE_QWEN,
    "copilot": SOURCE_COPILOT,
    "copilot-cli": SOURCE_COPILOT,
    "github-copilot-cli": SOURCE_COPILOT,
    "pi": SOURCE_PI,
    "pi-coding-agent": SOURCE_PI,
    "openclaw": SOURCE_OPENCLAW,
    "open-claw": SOURCE_OPENCLAW,
}

_QWEN_NON_USER_SUBTYPES = {
    "agent_bootstrap",
    "agent_launch_prompt",
    "agent_mention",
    "agent_message",
    "agent_retry",
    "agent_session_ready",
    "background_notification_delivery",
    "background_task_completed",
    "cron",
    "goal_control",
    "goal_runtime",
    "input_rejected",
    "notification",
    "slash_command",
}


def _canonical_source(source: str) -> str:
    key = source.strip().lower().replace("_", "-").replace(" ", "-")
    return _SOURCE_ALIASES.get(key, key)


def _sorted_files(base: Path, pattern: str) -> List[Path]:
    if not base.is_dir():
        return []
    try:
        return sorted(path for path in base.rglob(pattern) if path.is_file())
    except OSError:
        return []


_CHAT_STEMS = ("chat", "messages", "conversation", "session", "history", "transcript", "trajectory")


def _children(folder: Path) -> List[Path]:
    """One level only. Never descend through a client, session or file symlink."""
    try:
        return sorted(p for p in folder.iterdir() if not p.is_symlink())
    except OSError:
        return []


def _directories(root: Path, *parts: str) -> Iterator[Path]:
    if root.is_symlink() or not root.is_dir():
        return
    if not parts:
        yield root
        return
    children = _children(root) if parts[0] == "*" else [root / parts[0]]
    for child in children:
        yield from _directories(child, *parts[1:])


def _dated(name: str) -> bool:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{8}", name):
        return False
    digits = name.replace("-", "")
    try:
        date(int(digits[:4]), int(digits[4:6]), int(digits[6:]))
        return True
    except ValueError:
        return False


def _chat_files(chats: Path, dated_only: bool) -> Iterator[Path]:
    for item in _children(chats):
        if not dated_only and item.is_file() and item.suffix in (".jsonl", ".json"):
            if item.stem not in ("index", "metadata", "settings", "config"):
                yield item
        if not item.is_dir():
            continue
        if _dated(item.name):
            sessions = _directories(item, "*")
        elif not dated_only:
            sessions = [item]
        else:
            continue
        for session in sessions:
            for path in _children(session):
                if (path.suffix in (".json", ".jsonl") and path.is_file()
                        and (path.stem in _CHAT_STEMS or path.stem == session.name)):
                    yield path


def _work_files(home: Path) -> Iterator[Tuple[str, Path]]:
    for client in ("Doubao", ".doubao"):
        for chats in _directories(home, client, "chats"):
            for path in _chat_files(chats, dated_only=True):
                yield SOURCE_DOUBAO, path
    for folder in _directories(home, ".doubao", "agent_mode", "workspace", ".sessions", "*"):
        path = folder / "trajectory.jsonl"
        if not path.is_symlink() and path.is_file():
            yield SOURCE_DOUBAO, path
    for client in (".qwenwork", ".qwenworkcn"):
        for parts in (("chats",), ("projects", "*", "chats"), ("tmp", "*", "chats")):
            for chats in _directories(home, client, *parts):
                for path in _chat_files(chats, dated_only=False):
                    yield SOURCE_QWEN_WORK, path


def discover(home: Path) -> Iterator[Tuple[str, Path]]:
    """Yield supported local record files without reading their contents."""
    home = Path(home)

    for path in _sorted_files(home / ".kimi" / "sessions", "wire.jsonl"):
        yield SOURCE_KIMI, path

    qwen_paths: List[Path] = []
    for base_name in ("projects", "tmp"):
        for path in _sorted_files(home / ".qwen" / base_name, "*.jsonl"):
            if path.parent.name == "chats":
                qwen_paths.append(path)
    for path in sorted(set(qwen_paths)):
        yield SOURCE_QWEN, path

    yield from _work_files(home)

    copilot_base = home / ".copilot" / "session-state"
    if copilot_base.is_dir():
        try:
            copilot_paths = sorted(
                session_dir / "events.jsonl"
                for session_dir in copilot_base.iterdir()
                if session_dir.is_dir() and (session_dir / "events.jsonl").is_file()
            )
        except OSError:
            copilot_paths = []
        for path in copilot_paths:
            yield SOURCE_COPILOT, path

    for path in _sorted_files(home / ".pi" / "agent" / "sessions", "*.jsonl"):
        yield SOURCE_PI, path

    for path in _sorted_files(home / ".openclaw" / "agents", "*.jsonl"):
        try:
            relative = path.relative_to(home / ".openclaw" / "agents")
        except ValueError:
            continue
        if len(relative.parts) == 3 and relative.parts[1] == "sessions":
            yield SOURCE_OPENCLAW, path


def _iter_json_object_lines(path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    try:
        handle = path.open("r", encoding="utf-8", errors="replace")
    except OSError:
        stats["unreadable_files"] += 1
        return

    stats["files"] += 1
    with handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            try:
                value = json.loads(line)
            except (TypeError, ValueError, RecursionError):
                stats["malformed"] += 1
                continue
            if not isinstance(value, dict):
                stats["malformed"] += 1
                continue
            yield value


def _is_valid_timestamp(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value >= 0
    return False


def _pick_timestamp(*values: Any) -> Optional[Any]:
    for value in values:
        if _is_valid_timestamp(value):
            return value.strip() if isinstance(value, str) else value
    return None


def _clean_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _part_text(part: Any) -> str:
    if isinstance(part, str):
        return part
    if not isinstance(part, dict):
        return ""
    if part.get("thought") is True:
        return ""
    part_type = part.get("type")
    if isinstance(part_type, str) and part_type.lower() not in {
        "text",
        "input_text",
        "output_text",
    }:
        return ""
    text = part.get("text")
    return text if isinstance(text, str) else ""


def _content_text(value: Any) -> str:
    if isinstance(value, str):
        return _clean_text(value)
    if isinstance(value, dict):
        if value.get("thought") is True:
            return ""
        declared_type = value.get("type")
        if isinstance(declared_type, str) and declared_type.lower() not in {
            "text",
            "input_text",
            "output_text",
        }:
            return ""
        direct = _part_text(value)
        if direct:
            return _clean_text(direct)
        for key in ("content", "parts", "text"):
            nested = value.get(key)
            if nested is not None:
                text = _content_text(nested)
                if text:
                    return text
        return ""
    if isinstance(value, (list, tuple)):
        pieces: List[str] = []
        for item in value:
            if isinstance(item, str):
                piece = item
            else:
                piece = _part_text(item)
            if piece:
                pieces.append(piece)
        return _clean_text("\n".join(pieces))
    return ""


def _make_event(
    source: str,
    session: Any,
    mid: Any,
    timestamp: Any,
    role: str,
    text: str,
    project: Any = "",
) -> Optional[Dict[str, Any]]:
    if role not in ("user", "assistant") or not text or not _is_valid_timestamp(timestamp):
        return None
    return {
        "source": source,
        "session": session if isinstance(session, str) and session else "",
        "mid": mid if isinstance(mid, str) else "",
        "ts": timestamp.strip() if isinstance(timestamp, str) else timestamp,
        "role": role,
        "text": text,
        "project": project if isinstance(project, str) else "",
    }


def _record_event(
    output: Optional[Dict[str, Any]], stats: Counter
) -> Optional[Dict[str, Any]]:
    if output is not None:
        stats["events"] += 1
    return output


def _events_kimi(path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    session = path.parent.name
    for record in _iter_json_object_lines(path, stats):
        message = record.get("message")
        if not isinstance(message, dict):
            stats["skipped_unsupported"] += 1
            continue
        event_type = message.get("type")
        payload = message.get("payload")
        if not isinstance(payload, dict):
            stats["skipped_unsupported"] += 1
            continue
        timestamp = _pick_timestamp(record.get("timestamp"))
        if timestamp is None:
            stats["skipped_no_timestamp"] += 1
            continue

        if event_type in ("TurnBegin", "SteerInput"):
            text = _content_text(payload.get("user_input"))
            event = _make_event(SOURCE_KIMI, session, "", timestamp, "user", text)
        elif event_type == "TextPart":
            part = dict(payload)
            if not isinstance(part.get("type"), str):
                part["type"] = "text"
            if not visible_message(part):
                continue
            text = _content_text(part)
            event = _make_event(SOURCE_KIMI, session, "", timestamp, "assistant", text)
        else:
            stats["ignored_non_message"] += 1
            continue

        recorded = _record_event(event, stats)
        if recorded is not None:
            yield recorded
        else:
            stats["skipped_empty_or_filtered"] += 1


def _is_qwen_user_record(record: Dict[str, Any]) -> bool:
    if record.get("type") != "user":
        return False
    provenance = record.get("provenance")
    if provenance not in (None, "", "real_user"):
        return False
    subtype = record.get("subtype")
    return not (isinstance(subtype, str) and subtype in _QWEN_NON_USER_SUBTYPES)


def visible_message(obj: Dict[str, Any]) -> bool:
    return (not any(obj.get(k) for k in (
        "thought", "thinking", "synthetic", "ignored", "isMeta", "isSidechain",
        "isCompactSummary", "toolUseResult", "tool_calls", "toolCalls", "tool_call_id",
        "functionCall", "functionResponse", "function_call", "isPartial", "partial",
        "isStreaming", "isSystem", "internal", "hidden", "isThinking", "isTool",
        "toolCall", "toolResult", "tool_use", "tool_result", "isDelta", "delta"))
        and obj.get("finishReason") in (None, "STOP", "stop", "end_turn", "completed")
        and obj.get("stop_reason") in (None, "stop", "end_turn", "completed")
        and obj.get("phase") in (None, "final", "final_answer", "answer")
        and obj.get("isFinal", True) is True and obj.get("final", True) is True
        and obj.get("finish_reason") in (None, "stop", "end_turn", "completed")
        and obj.get("status") in (None, "done", "completed", "success", "finished", "final"))


def message_text(content: Any) -> str:
    parts = content if isinstance(content, list) else [content]
    return _content_text([part for part in parts if isinstance(part, str) or (
        isinstance(part, dict) and visible_message(part)
        and part.get("type") in (None, "text", "input_text", "output_text")
        and "role" not in part)])


def _events_qwen(path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    fallback_session = path.stem
    for record in _iter_json_object_lines(path, stats):
        timestamp = _pick_timestamp(record.get("timestamp"))
        if timestamp is None:
            stats["skipped_no_timestamp"] += 1
            continue

        record_type = record.get("type")
        message = record.get("message")
        if (not visible_message(record)
                or (isinstance(message, dict) and (
                    not visible_message(message) or message.get("type") not in (None, "message", record_type)
                    or (record_type == "user" and message.get("role") not in (None, "user"))))
                or record.get("role") not in (None, record_type, "model" if record_type == "assistant" else "user")
                or (record_type == "assistant" and record.get("subtype") not in (None, "", "final", "answer"))):
            stats["ignored_non_message"] += 1
            continue
        if _is_qwen_user_record(record):
            role = "user"
            payload = record.get("systemPayload")
            text = ""
            if isinstance(payload, dict) and isinstance(payload.get("displayText"), str):
                text = _clean_text(payload.get("displayText"))
            if not text:
                if isinstance(message, dict):
                    text = message_text(message.get("parts"))
        elif record_type == "assistant":
            role = "assistant"
            if isinstance(message, dict) and message.get("role") in ("model", "assistant"):
                text = message_text(message.get("parts"))
            else:
                text = ""
        else:
            stats["ignored_non_message"] += 1
            continue

        session = record.get("sessionId")
        if not isinstance(session, str) or not session:
            session = fallback_session
        event = _make_event(
            SOURCE_QWEN,
            session,
            record.get("uuid"),
            timestamp,
            role,
            text,
            record.get("cwd"),
        )
        recorded = _record_event(event, stats)
        if recorded is not None:
            yield recorded
        else:
            stats["skipped_empty_or_filtered"] += 1


def _work_records(path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    """Only flat JSONL messages, a JSON array, or a JSON messages envelope."""
    if path.suffix == ".jsonl":
        yield from _iter_json_object_lines(path, stats)
        return
    try:
        with path.open("rb") as handle:
            stats["files"] += 1
            raw = handle.read(16 * 1024 * 1024 + 1)
            if len(raw) > 16 * 1024 * 1024:
                stats["file_limit"] += 1
                return
            doc = json.loads(raw)
    except OSError:
        stats["unreadable_files"] += 1
        return
    except (ValueError, RecursionError):
        stats["malformed"] += 1
        return
    rows = doc.get("messages") if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        stats["skipped_unsupported"] += 1
        return
    for row in rows:
        if not isinstance(row, dict):
            stats["malformed"] += 1
            continue
        if isinstance(doc, dict) and not _session_id(row):
            row = dict(row, sessionId=_session_id(doc))
        yield row


def _identifier(obj: Dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if type(value) is int:
            return str(value)
    return ""


def _session_id(obj: Dict[str, Any]) -> str:
    return _identifier(obj, "sessionId", "session_id", "conversationId", "conversation_id", "chatId", "chat_id")


def _events_work(source: str, path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    # Never infer a date from folder names, file metadata, or a session header.
    # A folder title can recur on different dates or in unrelated projects.
    # Keep those sessions separate unless the client supplies a native ID.
    fallback = str(path.with_suffix("") if path.parent.name == "chats" else path.parent)
    if path.parent.parent.name == ".sessions":
        fallback = path.parent.name
    for row in _work_records(path, stats):
        msg = row.get("message", row)
        if not isinstance(msg, dict):
            stats["skipped_unsupported"] += 1
            continue
        role = msg.get("role", row.get("role", row.get("type")))
        if role == "model" and source == SOURCE_QWEN_WORK:
            role = "assistant"
        if (role not in ("user", "assistant")
                or row.get("type") not in (None, "message", role)
                or row.get("role", role) not in (role, msg.get("role"))
                or (_session_id(row) and _session_id(msg) and _session_id(row) != _session_id(msg))
                or any(not visible_message(obj)
                       or obj.get("subtype") not in (None, "", "final", "answer", "text")
                       or obj.get("provenance") not in (None, "", "real_user" if role == "user" else "model")
                       for obj in (row, msg))
                or msg.get("type") not in (None, "message", "text", role)):
            stats["ignored_non_message"] += 1
            continue
        stamp = _pick_timestamp(*(obj.get(k) for obj in (msg, row)
                                  for k in ("timestamp", "createdAt", "created_at", "time", "ts")))
        if stamp is None:
            stats["skipped_no_timestamp"] += 1
            continue
        try:
            when(stamp, timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError):
            stats["invalid_time"] += 1
            continue
        text = message_text(msg.get("content", msg.get("parts", msg.get("text"))))
        payload = row.get("systemPayload")
        if source == SOURCE_QWEN_WORK and role == "user" and isinstance(payload, dict):
            text = _clean_text(payload.get("displayText")) or text
        sid = _session_id(row) or _session_id(msg) or fallback
        mid = _identifier(msg, "uuid", "messageId", "message_id", "id") or _identifier(
            row, "uuid", "messageId", "message_id", "id")
        event = _make_event(source, sid, mid, stamp, role, text, row.get("cwd"))
        if event is None:
            stats["skipped_empty_or_filtered"] += 1
            continue
        stats["events"] += 1
        yield event


def _events_copilot(path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    session = path.parent.name
    project = ""
    for record in _iter_json_object_lines(path, stats):
        event_type = record.get("type")
        data = record.get("data")
        if not isinstance(data, dict):
            data = {}

        if event_type == "session.start":
            context = data.get("context")
            if isinstance(context, dict) and isinstance(context.get("cwd"), str):
                project = context["cwd"]
            stats["ignored_non_message"] += 1
            continue

        if event_type == "user.message":
            source = data.get("source")
            if source not in (None, "", "user"):
                stats["skipped_empty_or_filtered"] += 1
                continue
            role = "user"
            text = _clean_text(data.get("content"))
        elif event_type == "assistant.message":
            if not visible_message(data):
                continue
            role = "assistant"
            text = _clean_text(data.get("content"))
        else:
            stats["ignored_non_message"] += 1
            continue

        timestamp = _pick_timestamp(record.get("timestamp"))
        if timestamp is None:
            stats["skipped_no_timestamp"] += 1
            continue
        event = _make_event(
            SOURCE_COPILOT,
            session,
            record.get("id"),
            timestamp,
            role,
            text,
            project,
        )
        recorded = _record_event(event, stats)
        if recorded is not None:
            yield recorded
        else:
            stats["skipped_empty_or_filtered"] += 1


def _events_tree_session(
    source: str, path: Path, stats: Counter
) -> Iterator[Dict[str, Any]]:
    session = ""
    project = ""
    for record in _iter_json_object_lines(path, stats):
        record_type = record.get("type")
        if record_type == "session":
            header_session = record.get("id")
            if isinstance(header_session, str) and header_session:
                session = header_session
            cwd = record.get("cwd")
            if isinstance(cwd, str):
                project = cwd
            stats["ignored_non_message"] += 1
            continue

        if record_type != "message":
            stats["ignored_non_message"] += 1
            continue

        message = record.get("message")
        if not isinstance(message, dict):
            stats["skipped_unsupported"] += 1
            continue
        role = message.get("role")
        if role not in ("user", "assistant"):
            stats["ignored_non_message"] += 1
            continue

        timestamp = _pick_timestamp(record.get("timestamp"), message.get("timestamp"))
        if timestamp is None:
            stats["skipped_no_timestamp"] += 1
            continue
        if role == "assistant":
            if not visible_message(message):
                continue
            text = message_text(message.get("content"))
        else:
            text = _content_text(message.get("content"))
        event = _make_event(
            source,
            session or path.stem,
            record.get("id"),
            timestamp,
            role,
            text,
            project,
        )
        recorded = _record_event(event, stats)
        if recorded is not None:
            yield recorded
        else:
            stats["skipped_empty_or_filtered"] += 1


def events(
    source: str, path: Path, stats: Counter
) -> Iterator[Dict[str, Any]]:
    """Yield normalized user/assistant messages from one public-format record file."""
    canonical = _canonical_source(source)
    record_path = Path(path)
    if canonical in (SOURCE_DOUBAO, SOURCE_QWEN_WORK):
        yield from _events_work(canonical, record_path, stats)
        return
    parsers = {
        SOURCE_KIMI: _events_kimi,
        SOURCE_QWEN: _events_qwen,
        SOURCE_COPILOT: _events_copilot,
        SOURCE_PI: lambda item, counter: _events_tree_session(
            SOURCE_PI, item, counter
        ),
        SOURCE_OPENCLAW: lambda item, counter: _events_tree_session(
            SOURCE_OPENCLAW, item, counter
        ),
    }
    parser = parsers.get(canonical)
    if parser is None:
        stats["unsupported_sources"] += 1
        return
    for event in parser(record_path, stats):
        yield event

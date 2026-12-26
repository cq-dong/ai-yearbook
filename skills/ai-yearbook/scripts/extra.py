from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple


SOURCE_KIMI = "kimi-cli"
SOURCE_QWEN = "qwen-code"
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
            except (TypeError, ValueError):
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


def _events_qwen(path: Path, stats: Counter) -> Iterator[Dict[str, Any]]:
    fallback_session = path.stem
    for record in _iter_json_object_lines(path, stats):
        timestamp = _pick_timestamp(record.get("timestamp"))
        if timestamp is None:
            stats["skipped_no_timestamp"] += 1
            continue

        record_type = record.get("type")
        if _is_qwen_user_record(record):
            role = "user"
            payload = record.get("systemPayload")
            text = ""
            if isinstance(payload, dict) and isinstance(payload.get("displayText"), str):
                text = _clean_text(payload.get("displayText"))
            if not text:
                message = record.get("message")
                if isinstance(message, dict) and message.get("role") in ("user", None):
                    text = _content_text(message.get("parts"))
        elif record_type == "assistant":
            role = "assistant"
            message = record.get("message")
            if isinstance(message, dict) and message.get("role") in ("model", "assistant"):
                text = _content_text(message.get("parts"))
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

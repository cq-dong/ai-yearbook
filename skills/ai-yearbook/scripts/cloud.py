"""Offline readers for exported cloud-assistant conversations.

The public entry point is ``events(path, stats)``. It yields normalized message
dictionaries and never sends data over the network. ZIP archives are inspected
in memory and are never extracted to disk.
"""

from __future__ import annotations

import collections
import csv
import hashlib
import io
import json
import math
import pathlib
import re
import zipfile
import zlib
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple


Event = Dict[str, Any]

# Guard rails for local files and ZIP archives. Candidates are checked before
# any decompression, and reads are bounded again while streaming.
MAX_ZIP_ENTRIES = 20_000
MAX_ZIP_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
MAX_ZIP_ENTRY_BYTES = 256 * 1024 * 1024
MAX_FILE_BYTES = 512 * 1024 * 1024
MAX_COMPRESSION_RATIO = 500
MAX_RATIO_CHECK_BYTES = 1024 * 1024


class _LimitError(Exception):
    pass


# Match the coding client before shorter Qwen filename hints.
CLIENT_ALIASES = {
    "Qwen Code": ("qwen code", "qwen-code", "qwen_code", "qwencode"),
    "豆包工作": ("豆包工作", "豆包", "doubao-work", "doubao_work", "doubao work", "doubaowork", "doubao"),
    "千问工作台": ("千问工作台", "千问", "通义千问", "qwen-workbench", "qwen_workbench", "qwen workbench", "qwenworkbench",
                 "qwen-work", "qwen_work", "qwenwork", "qwenworkcn", "qwen", "qianwen"),
    "WorkBuddy": ("workbuddy", "work-buddy", "work_buddy", "work buddy"),
}
_CLIENT_NAMES = {alias: name for name, aliases in CLIENT_ALIASES.items() for alias in aliases}

_SOURCE_ALIASES = {
    **_CLIENT_NAMES,
    "chatgpt": "ChatGPT",
    "openai": "ChatGPT",
    "openai chatgpt": "ChatGPT",
    "claude": "Claude",
    "anthropic": "Claude",
    "deepseek": "DeepSeek",
    "dseek": "DeepSeek",
    "gemini": "Gemini",
    "google gemini": "Gemini",
    "copilot": "Microsoft Copilot",
    "microsoft copilot": "Microsoft Copilot",
    "bing chat": "Microsoft Copilot",
    "perplexity": "Perplexity",
    "jsonl": "Generic JSONL",
    "json": "Generic JSON",
    "csv": "Generic CSV",
}

_PRODUCT_HINTS = (
    *_CLIENT_NAMES.items(),
    ("deepseek", "DeepSeek"),
    ("anthropic", "Claude"),
    ("claude", "Claude"),
    ("chatgpt", "ChatGPT"),
    ("openai", "ChatGPT"),
    ("gemini", "Gemini"),
    ("perplexity", "Perplexity"),
    ("copilot", "Microsoft Copilot"),
)

_REASON_TYPES = {
    "analysis",
    "chain_of_thought",
    "cot",
    "reasoning",
    "reasoning_recap",
    "redacted_thinking",
    "thinking",
    "thoughts",
}

_TOOL_TYPES = {
    "computer_call",
    "computer_call_output",
    "execution_output",
    "file_search_call",
    "function_call",
    "function_result",
    "image_generation_call",
    "tether_browsing_display",
    "tool_call",
    "tool_calls",
    "tool_result",
    "tool_use",
    "web_search_call",
}

_CONTEXT_TYPES = {
    "context",
    "developer",
    "instructions",
    "memory",
    "model_editable_context",
    "system",
    "user_editable_context",
}

_ATTACHMENT_TYPES = {
    "asset_pointer",
    "audio",
    "file",
    "image",
    "image_asset_pointer",
    "input_image",
    "video",
}

_REASON_KEYS = (
    "analysis",
    "chain_of_thought",
    "cot",
    "reasoning",
    "reasoning_content",
    "reasoning_recap",
    "thinking",
    "thoughts",
)

_TOOL_KEYS = (
    "function_call",
    "tool_call",
    "tool_calls",
    "tool_call_id",
    "tool_result",
    "tool_results",
)

_SESSION_KEYS = (
    "session_id",
    "sessionId",
    "conversation_id",
    "conversationId",
    "thread_id",
    "threadId",
    "chat_id",
    "chatId",
    "session",
)

_MID_KEYS = (
    "mid",
    "message_id",
    "messageId",
    "uuid",
    "id",
)

_TS_KEYS = (
    "timestamp",
    "ts",
    "time",
    "date",
    "created_at",
    "createdAt",
    "create_time",
    "inserted_at",
)

_PROJECT_KEYS = (
    "project",
    "project_id",
    "projectId",
    "project_uuid",
    "project_name",
    "projectName",
    "workspace",
    "workspace_id",
    "workspace_name",
)

_SOURCE_KEYS = (
    "source",
    "product",
    "provider",
    "app",
)

_METADATA_BASENAMES = {
    "chat_session_index.json",
    "manifest.json",
    "user.json",
    "users.json",
    "account.json",
    "accounts.json",
    "index.json",
}


def _bump(stats: collections.Counter, key: str, amount: int = 1) -> None:
    stats[key] += amount


def _stable_id(prefix: str, *parts: Any) -> str:
    payload = "\x1f".join("" if part is None else str(part) for part in parts)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return "%s-%s" % (prefix, digest)


def _canonical_source(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("name") or value.get("id") or value.get("role")
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    lowered = text.lower()
    if lowered in ("web", "ios", "android", "desktop", "mobile", "unknown", "n/a"):
        return ""
    return _SOURCE_ALIASES.get(lowered, text)


def _infer_source_from_name(origin: str) -> str:
    lowered = origin.lower()
    for needle, source in _PRODUCT_HINTS:
        if needle in lowered:
            return source
    return ""


def _resolve_source(
    explicit: Any, origin: str, default: str
) -> str:
    canonical = _canonical_source(explicit)
    if canonical:
        return canonical
    inferred = _infer_source_from_name(origin)
    return inferred or default


def _source_from_record(record: Dict[str, Any]) -> str:
    for key in _SOURCE_KEYS:
        value = record.get(key)
        canonical = _canonical_source(value)
        if canonical:
            return canonical
    return ""


def _string_value(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, dict):
        for key in ("name", "title", "id"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
    return ""


def _first_string(record: Dict[str, Any], keys: Sequence[str]) -> str:
    for key in keys:
        if key in record:
            value = _string_value(record.get(key))
            if value:
                return value
    return ""


def _first_scalar(
    record: Dict[str, Any], keys: Sequence[str]
) -> Optional[Any]:
    for key in keys:
        value = record.get(key)
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    continue
            return value
    return None


def _normalize_ts(value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return ""
        if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
            try:
                return int(text) if "." not in text else float(text)
            except ValueError:
                return text
        return text
    return ""


def _timestamp_from(record: Dict[str, Any], fallback: Any = "") -> Any:
    for key in _TS_KEYS:
        if key in record:
            value = _normalize_ts(record.get(key))
            if value != "":
                return value
    return _normalize_ts(fallback)


def _timestamp_usable(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return math.isfinite(float(value))
    return isinstance(value, str) and bool(value.strip())


def _normalize_role(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        value = value.get("role") or value.get("name") or value.get("type")
    if value is None:
        return None
    role = str(value).strip().lower()
    if not role:
        return None
    if role in ("user", "human", "me", "prompt", "question"):
        return "user"
    if role in (
        "assistant",
        "ai",
        "model",
        "bot",
        "gpt",
        "claude",
        "response",
    ):
        return "assistant"
    if role in ("system", "developer", "instruction", "instructions"):
        return "system"
    if role.startswith("tool") or role in (
        "function",
        "function_call",
        "function_result",
        "execution_output",
    ):
        return "tool"
    return None


def _role_from_record(record: Dict[str, Any]) -> Tuple[Optional[str], Any]:
    for key in ("role", "sender", "author", "speaker", "from"):
        if key in record:
            return _normalize_role(record.get(key)), record.get(key)
    if "message" in record and isinstance(record.get("message"), dict):
        nested = record["message"]
        for key in ("role", "sender", "author", "speaker", "from"):
            if key in nested:
                return _normalize_role(nested.get(key)), nested.get(key)
    if "type" in record:
        normalized = _normalize_role(record.get("type"))
        if normalized:
            return normalized, record.get("type")
    return None, None


def _extract_visible_content(value: Any) -> Tuple[str, Optional[str]]:
    """Return user-visible text and, when empty, a skip reason."""

    if value is None:
        return "", None
    if isinstance(value, str):
        return value.strip(), None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value), None
    if isinstance(value, list):
        pieces: List[str] = []
        first_reason: Optional[str] = None
        for item in value:
            text, reason = _extract_visible_content(item)
            if text:
                pieces.append(text)
            elif reason and first_reason is None:
                first_reason = reason
        if pieces:
            return "\n".join(pieces), None
        return "", first_reason
    if not isinstance(value, dict):
        return "", None

    type_value = value.get("type")
    if type_value is None:
        type_value = value.get("content_type")
    type_name = str(type_value or "").strip().lower()
    if type_name in _REASON_TYPES:
        return "", "reasoning"
    if type_name in _TOOL_TYPES:
        return "", "tool"
    if type_name in _CONTEXT_TYPES:
        return "", "context"
    if type_name in _ATTACHMENT_TYPES:
        return "", "attachment"

    for key in (
        "parts",
        "text",
        "content",
        "value",
        "body",
        "answer",
        "response",
        "output",
        "prompt",
        "query",
    ):
        if key in value and value.get(key) is not None:
            candidate = value.get(key)
            if key == "content" and isinstance(candidate, dict):
                nested_type = candidate.get("type") or candidate.get("content_type")
                if nested_type is None and candidate.get("role"):
                    continue
            text, reason = _extract_visible_content(candidate)
            if text:
                return text, None
            if reason:
                return "", reason

    for key in _REASON_KEYS:
        if value.get(key):
            return "", "reasoning"
    for key in _TOOL_KEYS:
        if value.get(key):
            return "", "tool"
    return "", None


def _scan_hidden_content(value: Any) -> collections.Counter:
    """Count hidden blocks inside a content tree that also has visible text."""

    counts = collections.Counter()

    def walk(item: Any) -> None:
        if isinstance(item, list):
            for child in item:
                walk(child)
            return
        if not isinstance(item, dict):
            return
        type_value = item.get("type")
        if type_value is None:
            type_value = item.get("content_type")
        type_name = str(type_value or "").strip().lower()
        if type_name in _REASON_TYPES:
            counts["reasoning"] += 1
            return
        if type_name in _TOOL_TYPES:
            counts["tool"] += 1
            return
        if type_name in _CONTEXT_TYPES:
            counts["context"] += 1
            return
        if type_name in _ATTACHMENT_TYPES:
            counts["attachment"] += 1
            return
        for key in ("parts", "text", "content", "message", "value", "body"):
            if key in item:
                walk(item.get(key))
        for key in _REASON_KEYS:
            if item.get(key):
                counts["reasoning"] += 1
        for key in _TOOL_KEYS:
            if item.get(key):
                counts["tool"] += 1

    walk(value)
    return counts


def _add_hidden_counts(
    stats: collections.Counter, counts: collections.Counter
) -> None:
    for reason, amount in counts.items():
        if amount:
            stats[reason] += amount


def _extract_message_content(message: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    content = message.get("content")
    if content is not None:
        text, reason = _extract_visible_content(content)
        if text:
            return text, None
        if reason:
            return "", reason

    if isinstance(message.get("text"), str):
        text = message["text"].strip()
        if text:
            return text, None

    for key in _REASON_KEYS:
        if message.get(key):
            return "", "reasoning"
    if message.get("attachments") or message.get("files"):
        return "", "attachment"
    return "", None


def _branch_from_mapping(
    mapping: Dict[str, Any], current_node: Any
) -> List[Dict[str, Any]]:
    if not isinstance(mapping, dict) or not mapping:
        return []

    selected: Optional[str] = None
    if current_node is not None and str(current_node) in mapping:
        selected = str(current_node)

    if selected is None:
        best_depth = -1
        seen_best: Optional[str] = None
        for node_id, node in mapping.items():
            depth = 0
            cursor: Optional[Any] = str(node_id)
            visited = set()
            while isinstance(cursor, str) and cursor in mapping and cursor not in visited:
                visited.add(cursor)
                parent = mapping[cursor].get("parent") if isinstance(mapping[cursor], dict) else None
                if parent is None:
                    break
                cursor = str(parent)
                depth += 1
            if depth >= best_depth:
                best_depth = depth
                seen_best = str(node_id)
        selected = seen_best

    chain: List[Dict[str, Any]] = []
    visited = set()
    cursor = selected
    while cursor is not None and cursor in mapping and cursor not in visited:
        visited.add(cursor)
        node = mapping[cursor]
        if isinstance(node, dict):
            chain.append(node)
            parent = node.get("parent")
            cursor = None if parent is None else str(parent)
        else:
            break
    chain.reverse()
    return chain


def _mapping_source(
    mapping: Dict[str, Any],
    explicit: Any,
    origin: str,
) -> str:
    canonical = _canonical_source(explicit)
    if canonical:
        return canonical
    inferred = _infer_source_from_name(origin)
    if inferred:
        return inferred
    for node in mapping.values():
        if not isinstance(node, dict):
            continue
        message = node.get("message")
        if isinstance(message, dict):
            if message.get("reasoning_content") or message.get("thinking_content"):
                return "DeepSeek"
            content = message.get("content")
            if isinstance(content, dict) and content.get("content_type") in _REASON_TYPES:
                return "DeepSeek"
    return "ChatGPT"


def _conversation_session(
    conversation: Dict[str, Any],
    source: str,
    origin: str,
    index: int,
) -> str:
    explicit = _first_scalar(
        conversation,
        ("id", "conversation_id", "conversationId", "uuid", "session_id", "sessionId"),
    )
    if explicit is not None:
        return str(explicit)
    title = _first_string(conversation, ("title", "name"))
    return _stable_id("session", source, origin, index, title)


def _project_from(record: Dict[str, Any], fallback: str = "") -> str:
    project = _first_string(record, _PROJECT_KEYS)
    return project or fallback


def _event(
    source: str,
    session: str,
    mid: Any,
    ts: Any,
    role: str,
    text: str,
    project: str,
    _message_index: int,
) -> Event:
    message_id = _string_value(mid)
    if not message_id:
        message_id = _stable_id("msg", session, role, ts, text[:240])
    return {
        "source": source,
        "session": session,
        "mid": message_id,
        "ts": ts if ts is not None else "",
        "role": role,
        "text": text,
        "project": project,
    }


def _iter_mapping_conversation(
    conversation: Dict[str, Any],
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
    index: int,
    project_hint: str = "",
) -> Iterator[Event]:
    mapping = conversation.get("mapping")
    if not isinstance(mapping, dict):
        _bump(stats, "malformed")
        return

    source = _mapping_source(mapping, source_hint or _source_from_record(conversation), origin)
    session = _conversation_session(conversation, source, origin, index)
    project = _project_from(conversation, project_hint)
    chain = _branch_from_mapping(mapping, conversation.get("current_node"))
    emitted_index = 0

    for node in chain:
        message = node.get("message")
        if not isinstance(message, dict):
            continue
        meta = message.get("metadata")
        if isinstance(meta, dict) and meta.get("is_visually_hidden_from_conversation"):
            _bump(stats, "context")
            continue
        raw_role = message.get("role")
        if raw_role is None:
            raw_role = message.get("author")
        role = _normalize_role(raw_role)
        if role == "system":
            _bump(stats, "system")
            continue
        if role == "tool":
            _bump(stats, "tool")
            continue
        if role not in ("user", "assistant"):
            _bump(stats, "unknown_role")
            continue

        recipient = message.get("recipient")
        if (
            role == "assistant"
            and isinstance(recipient, str)
            and recipient.strip()
            and recipient.strip().lower() != "all"
        ):
            _bump(stats, "tool")
            continue

        text, reason = _extract_message_content(message)
        if not text:
            tool_keys = any(message.get(key) for key in _TOOL_KEYS)
            _bump(stats, reason or ("tool" if tool_keys else "empty"))
            continue
        _add_hidden_counts(stats, _scan_hidden_content(message))

        ts = _timestamp_from(message)
        if not _timestamp_usable(ts):
            _bump(stats, "missing_ts")
            continue
        mid = _first_scalar(message, ("id", "uuid", "message_id", "messageId"))
        emitted_index += 1
        yield _event(
            source,
            session,
            mid,
            ts,
            role,
            text,
            project,
            emitted_index,
        )


def _iter_claude_conversation(
    conversation: Dict[str, Any],
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
    index: int,
    project_hint: str = "",
) -> Iterator[Event]:
    source = _resolve_source(source_hint or _source_from_record(conversation), origin, "Claude")
    session = _conversation_session(conversation, source, origin, index)
    project = _project_from(conversation, project_hint)
    messages = conversation.get("chat_messages")
    if not isinstance(messages, list):
        _bump(stats, "malformed")
        return

    emitted_index = 0
    for message in messages:
        if not isinstance(message, dict):
            _bump(stats, "malformed")
            continue
        raw_role = message.get("sender", message.get("role", message.get("author")))
        role = _normalize_role(raw_role)
        if role == "system":
            _bump(stats, "system")
            continue
        if role == "tool":
            _bump(stats, "tool")
            continue
        if role not in ("user", "assistant"):
            _bump(stats, "unknown_role")
            continue

        text, reason = _extract_message_content(message)
        if not text:
            _bump(stats, reason or "empty")
            continue
        _add_hidden_counts(stats, _scan_hidden_content(message))

        ts = _timestamp_from(message)
        if not _timestamp_usable(ts):
            _bump(stats, "missing_ts")
            continue
        mid = _first_scalar(message, ("uuid", "id", "message_id", "messageId"))
        emitted_index += 1
        yield _event(
            source,
            session,
            mid,
            ts,
            role,
            text,
            project,
            emitted_index,
        )


def _deepseek_branch(
    messages: Sequence[Any], current_message_id: Any
) -> List[Dict[str, Any]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for message in messages:
        if not isinstance(message, dict):
            continue
        message_id = message.get("id")
        if message_id is not None:
            by_id[str(message_id)] = message
    if not by_id:
        return [message for message in messages if isinstance(message, dict)]

    selected_id: Optional[str] = None
    if current_message_id is not None and str(current_message_id) in by_id:
        selected_id = str(current_message_id)

    if selected_id is None:
        # The official importer falls back to the greatest numeric message id.
        numeric_candidates: List[Tuple[float, str]] = []
        for key, message in by_id.items():
            raw_id = message.get("id")
            if isinstance(raw_id, (int, float)) and not isinstance(raw_id, bool):
                numeric_candidates.append((float(raw_id), key))
        if numeric_candidates:
            selected_id = max(numeric_candidates)[1]
        elif by_id:
            selected_id = next(reversed(by_id))

    chain: List[Dict[str, Any]] = []
    visited = set()
    cursor = selected_id
    while cursor is not None and cursor in by_id and cursor not in visited:
        visited.add(cursor)
        message = by_id[cursor]
        chain.append(message)
        parent = message.get("parent_id")
        cursor = None if parent is None else str(parent)
    chain.reverse()
    return chain


def _iter_deepseek_v3(
    conversation: Dict[str, Any],
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
    index: int,
    project_hint: str = "",
) -> Iterator[Event]:
    source = _resolve_source(source_hint or _source_from_record(conversation), origin, "DeepSeek")
    session = _conversation_session(conversation, source, origin, index)
    project = _project_from(conversation, project_hint)
    messages = conversation.get("messages")
    if not isinstance(messages, list):
        _bump(stats, "malformed")
        return

    chain = _deepseek_branch(messages, conversation.get("current_message_id"))
    emitted_index = 0

    for message in chain:
        role = _normalize_role(message.get("role"))
        if role == "system":
            _bump(stats, "system")
            continue
        if role == "tool":
            _bump(stats, "tool")
            continue
        if role not in ("user", "assistant"):
            _bump(stats, "unknown_role")
            continue

        fragments = message.get("fragments")
        pieces: List[str] = []
        fragment_types = set()
        first_reason: Optional[str] = None
        if isinstance(fragments, list):
            allowed = "REQUEST" if role == "user" else "RESPONSE"
            for fragment in fragments:
                if not isinstance(fragment, dict):
                    continue
                fragment_type = str(fragment.get("type") or "").upper()
                fragment_types.add(fragment_type)
                if fragment_type == allowed:
                    text, reason = _extract_visible_content(fragment.get("content"))
                    if text:
                        pieces.append(text)
                    elif reason and first_reason is None:
                        first_reason = reason
        else:
            text, reason = _extract_visible_content(message.get("content"))
            if text:
                pieces.append(text)
            elif reason:
                first_reason = reason

        visible = "\n".join(piece for piece in pieces if piece).strip()
        if not visible:
            if "THINK" in fragment_types:
                _bump(stats, "reasoning")
            elif any(
                item
                in {
                    "TOOL_SEARCH",
                    "TOOL_OPEN",
                    "TOOL_FIND",
                    "TOOL_IMAGE_SEARCH",
                    "READ_LINK",
                }
                for item in fragment_types
            ):
                _bump(stats, "tool")
            elif "TEMPLATE_RESPONSE" in fragment_types:
                _bump(stats, "template")
            elif first_reason:
                _bump(stats, first_reason)
            else:
                _bump(stats, "empty")
            continue
        if isinstance(fragments, list):
            for fragment in fragments:
                if not isinstance(fragment, dict):
                    continue
                fragment_type = str(fragment.get("type") or "").upper()
                if fragment_type == "THINK":
                    _bump(stats, "reasoning")
                elif fragment_type in {
                    "READ_LINK",
                    "TOOL_FIND",
                    "TOOL_IMAGE_SEARCH",
                    "TOOL_OPEN",
                    "TOOL_SEARCH",
                }:
                    _bump(stats, "tool")
                elif fragment_type == "TEMPLATE_RESPONSE":
                    _bump(stats, "template")

        ts = _timestamp_from(message)
        if not _timestamp_usable(ts):
            _bump(stats, "missing_ts")
            continue
        mid = _first_scalar(message, ("id", "message_id", "uuid"))
        emitted_index += 1
        yield _event(
            source,
            session,
            mid,
            ts,
            role,
            visible,
            project,
            emitted_index,
        )


def _is_conversation_wrapper(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    if isinstance(value.get("mapping"), dict):
        return True
    if isinstance(value.get("chat_messages"), list):
        return True
    if isinstance(value.get("messages"), list):
        return True
    if isinstance(value.get("turns"), list):
        return True
    return False


def _iter_conversation(
    conversation: Any,
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
    index: int,
    project_hint: str = "",
) -> Iterator[Event]:
    if not isinstance(conversation, dict):
        _bump(stats, "malformed")
        return
    if isinstance(conversation.get("chat_messages"), list):
        yield from _iter_claude_conversation(
            conversation, origin, source_hint, stats, index, project_hint
        )
        return
    if isinstance(conversation.get("mapping"), dict):
        yield from _iter_mapping_conversation(
            conversation, origin, source_hint, stats, index, project_hint
        )
        return
    if isinstance(conversation.get("messages"), list):
        messages = conversation.get("messages") or []
        looks_v3 = "current_message_id" in conversation or any(
            isinstance(item, dict)
            and (
                "fragments" in item
                or "parent_id" in item
                or item.get("role") in ("USER", "ASSISTANT")
            )
            for item in messages
        )
        if looks_v3:
            yield from _iter_deepseek_v3(
                conversation, origin, source_hint, stats, index, project_hint
            )
        else:
            source = _resolve_source(
                source_hint or _source_from_record(conversation),
                origin,
                "Generic JSON",
            )
            session = _conversation_session(conversation, source, origin, index)
            project = _project_from(conversation, project_hint)
            yield from _iter_generic_records(
                messages,
                origin,
                source,
                session,
                stats,
                project,
            )
        return
    if isinstance(conversation.get("turns"), list):
        source = _resolve_source(
            source_hint or _source_from_record(conversation),
            origin,
            "Generic JSON",
        )
        session = _conversation_session(conversation, source, origin, index)
        project = _project_from(conversation, project_hint)
        yield from _iter_generic_records(
            conversation["turns"],
            origin,
            source,
            session,
            stats,
            project,
        )
        return
    _bump(stats, "not_chat")


def _looks_message_record(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    if _is_conversation_wrapper(value):
        return False
    if any(key in value for key in ("role", "sender", "author", "speaker", "from")):
        return True
    if any(
        key in value
        for key in ("text", "content", "prompt", "response", "reply", "answer", "query")
    ):
        return True
    return False


def _extract_record_text(
    record: Dict[str, Any], role: str
) -> Tuple[str, Optional[str]]:
    if role == "user":
        keys = (
            "text",
            "content",
            "message",
            "parts",
            "body",
            "value",
            "prompt",
            "query",
            "question",
            "input",
        )
    else:
        keys = (
            "text",
            "content",
            "message",
            "parts",
            "body",
            "value",
            "response",
            "reply",
            "answer",
            "output",
        )
    first_reason: Optional[str] = None
    for key in keys:
        if key not in record:
            continue
        value = record.get(key)
        if key == "message" and isinstance(value, dict) and (
            value.get("role") or value.get("sender") or value.get("author")
        ):
            value = value.get("content", value.get("text"))
        text, reason = _extract_visible_content(value)
        if text:
            return text, None
        if reason and first_reason is None:
            first_reason = reason
    for key in _REASON_KEYS:
        if record.get(key):
            return "", "reasoning"
    for key in _TOOL_KEYS:
        if record.get(key):
            return "", "tool"
    return "", first_reason


def _iter_generic_records(
    records: Iterable[Any],
    origin: str,
    source_hint: Any,
    session_default: str,
    stats: collections.Counter,
    project_hint: str = "",
) -> Iterator[Event]:
    emitted_index = 0
    for _, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            _bump(stats, "malformed")
            continue

        explicit_source = _source_from_record(record) or source_hint
        source = _resolve_source(explicit_source, origin, "Generic JSON")
        session_value = _first_scalar(record, _SESSION_KEYS)
        session = str(session_value) if session_value is not None else session_default
        project = _project_from(record, project_hint)
        role, raw_role = _role_from_record(record)
        ts = _timestamp_from(record)

        if role == "system":
            _bump(stats, "system")
            continue
        if role == "tool":
            _bump(stats, "tool")
            continue

        if role in ("user", "assistant"):
            text, reason = _extract_record_text(record, role)
            if not text:
                _bump(stats, reason or "empty")
                continue
            _add_hidden_counts(stats, _scan_hidden_content(record))
            if not _timestamp_usable(ts):
                _bump(stats, "missing_ts")
                continue
            mid = _first_scalar(record, _MID_KEYS)
            emitted_index += 1
            yield _event(
                source,
                session,
                mid,
                ts,
                role,
                text,
                project,
                emitted_index,
            )
            continue

        if raw_role is not None:
            _bump(stats, "unknown_role")
            continue

        # Some generic exports represent a turn as separate prompt/response
        # fields in one row even though they do not carry an explicit role.
        emitted_pair = False
        pending_pairs: List[Tuple[str, str]] = []
        base_mid = _first_scalar(record, _MID_KEYS)
        for pair_role, keys in (
            ("user", ("prompt", "query", "question", "input", "user")),
            ("assistant", ("response", "reply", "answer", "output", "assistant")),
        ):
            matched_key: Optional[str] = None
            for key in keys:
                if key in record and record.get(key) not in (None, ""):
                    matched_key = key
                    break
            if matched_key is None:
                continue
            text, reason = _extract_visible_content(record.get(matched_key))
            if not text:
                if reason or matched_key in record:
                    _bump(stats, reason or "empty")
                continue
            pending_pairs.append((pair_role, text))
        if pending_pairs:
            emitted_pair = True
            if not _timestamp_usable(ts):
                _bump(stats, "missing_ts")
                continue
            for pair_role, text in pending_pairs:
                emitted_index += 1
                mid = None
                if base_mid is not None:
                    mid = "%s:%s" % (base_mid, pair_role)
                yield _event(
                    source,
                    session,
                    mid,
                    ts,
                    pair_role,
                    text,
                    project,
                    emitted_index,
                )
        if emitted_pair:
            continue

        if any(record.get(key) for key in _REASON_KEYS):
            _bump(stats, "reasoning")
        elif any(record.get(key) for key in _TOOL_KEYS):
            _bump(stats, "tool")
        else:
            _bump(stats, "not_chat")


def _iter_json_document(
    document: Any,
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
    default_source: str,
    project_hint: str = "",
) -> Iterator[Event]:
    if isinstance(document, list):
        if not document:
            return
        if any(_is_conversation_wrapper(item) for item in document if isinstance(item, dict)):
            for index, item in enumerate(document, start=1):
                if _is_conversation_wrapper(item):
                    yield from _iter_conversation(
                        item, origin, source_hint, stats, index, project_hint
                    )
                elif _looks_message_record(item):
                    source = _resolve_source(
                        source_hint, origin, default_source
                    )
                    session = _stable_id("session", source, origin, "list")
                    yield from _iter_generic_records(
                        [item], origin, source, session, stats, project_hint
                    )
                else:
                    _bump(stats, "not_chat")
            return

        if any(_looks_message_record(item) for item in document):
            source = _resolve_source(source_hint, origin, default_source)
            session = _stable_id("session", source, origin, "list")
            yield from _iter_generic_records(
                document, origin, source, session, stats, project_hint
            )
            return

        _bump(stats, "not_chat")
        return

    if not isinstance(document, dict):
        _bump(stats, "not_chat")
        return

    explicit_source = source_hint or _source_from_record(document)
    project = _project_from(document, project_hint)

    for wrapper_key in ("conversations", "chats", "threads", "sessions"):
        wrappers = document.get(wrapper_key)
        if isinstance(wrappers, list):
            for index, item in enumerate(wrappers, start=1):
                yield from _iter_conversation(
                    item, origin, explicit_source, stats, index, project
                )
            return

    for single_key in ("conversation", "chat", "thread", "session"):
        single = document.get(single_key)
        if isinstance(single, dict) and _is_conversation_wrapper(single):
            yield from _iter_conversation(
                single, origin, explicit_source, stats, 1, project
            )
            return

    if _is_conversation_wrapper(document):
        yield from _iter_conversation(
            document, origin, explicit_source, stats, 1, project
        )
        return

    if _looks_message_record(document):
        source = _resolve_source(explicit_source, origin, default_source)
        session = _stable_id("session", source, origin, "single")
        yield from _iter_generic_records(
            [document], origin, source, session, stats, project
        )
        return

    for wrapper_key in ("data", "items", "events", "records"):
        items = document.get(wrapper_key)
        if isinstance(items, list):
            if any(_is_conversation_wrapper(item) for item in items):
                for index, item in enumerate(items, start=1):
                    yield from _iter_conversation(
                        item, origin, explicit_source, stats, index, project
                    )
            elif any(_looks_message_record(item) for item in items):
                source = _resolve_source(explicit_source, origin, default_source)
                session = _stable_id("session", source, origin, wrapper_key)
                yield from _iter_generic_records(
                    items, origin, source, session, stats, project
                )
            else:
                _bump(stats, "not_chat")
            return

    _bump(stats, "not_chat")


def _iter_jsonl_text(
    text: str,
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
    default_source: str = "Generic JSONL",
) -> Iterator[Event]:
    source = _resolve_source(source_hint, origin, default_source)
    session = _stable_id("session", source, origin, "jsonl")
    records: List[Dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            value = json.loads(stripped)
        except (json.JSONDecodeError, TypeError):
            _bump(stats, "malformed")
            continue
        if not isinstance(value, dict):
            _bump(stats, "malformed")
            continue
        if _is_conversation_wrapper(value):
            yield from _iter_conversation(
                value, origin, source_hint, stats, line_number
            )
        else:
            records.append(value)
    if records:
        yield from _iter_generic_records(
            records, origin, source, session, stats
        )


def _normalize_header(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return normalized


def _first_header(headers: Dict[str, str], candidates: Sequence[str]) -> Optional[str]:
    for candidate in candidates:
        if candidate in headers:
            return headers[candidate]
    return None


def _iter_csv_text(
    text: str,
    origin: str,
    source_hint: Any,
    stats: collections.Counter,
) -> Iterator[Event]:
    try:
        reader = csv.DictReader(io.StringIO(text))
        raw_headers = reader.fieldnames or []
    except csv.Error:
        _bump(stats, "malformed")
        return
    if not raw_headers:
        _bump(stats, "malformed")
        return

    header_map: Dict[str, str] = {}
    for raw_header in raw_headers:
        if raw_header is None:
            continue
        header_map[_normalize_header(raw_header)] = raw_header

    headers_blob = " ".join(header_map).lower()
    source = source_hint
    if not source and ("copilot" in origin.lower() or "copilot" in headers_blob):
        source = "Microsoft Copilot"
    default_source = "Generic CSV"

    role_header = _first_header(
        header_map, ("role", "sender", "author", "speaker", "from")
    )
    text_header = _first_header(
        header_map, ("text", "content", "message", "body", "value")
    )
    prompt_header = _first_header(
        header_map, ("prompt", "query", "question", "user_prompt", "user_message", "input")
    )
    response_header = _first_header(
        header_map, ("response", "reply", "answer", "assistant_response", "assistant_message", "output")
    )
    session_header = _first_header(
        header_map,
        (
            "session_id",
            "conversation_id",
            "thread_id",
            "chat_id",
            "session",
            "conversation",
        ),
    )
    mid_header = _first_header(
        header_map, ("message_id", "mid", "uuid", "id")
    )
    ts_header = _first_header(
        header_map,
        ("timestamp", "time", "date", "created_at", "activity_time", "event_time"),
    )
    project_header = _first_header(
        header_map, ("project", "project_id", "project_name", "workspace")
    )

    default_session = _stable_id(
        "session",
        _resolve_source(source, origin, default_source),
        origin,
        "csv",
    )
    records: List[Dict[str, Any]] = []
    try:
        for row_number, row in enumerate(reader, start=1):
            if not isinstance(row, dict):
                continue
            session_value = row.get(session_header) if session_header else None
            session_value = (
                session_value.strip()
                if isinstance(session_value, str) and session_value.strip()
                else default_session
            )
            project_value = row.get(project_header) if project_header else ""
            timestamp = row.get(ts_header) if ts_header else ""
            base_mid = row.get(mid_header) if mid_header else None

            if role_header and text_header:
                record = {
                    "role": row.get(role_header),
                    "text": row.get(text_header),
                    "session_id": session_value,
                    "project": project_value,
                    "timestamp": timestamp,
                }
                if base_mid:
                    record["message_id"] = base_mid
                else:
                    record["message_id"] = _stable_id(
                        "msg", default_session, row_number, 0
                    )
                records.append(record)
                continue

            row_emitted = False
            for role, column in (("user", prompt_header), ("assistant", response_header)):
                if not column:
                    continue
                value = row.get(column)
                if value is None or not str(value).strip():
                    continue
                record = {
                    "role": role,
                    "text": value,
                    "session_id": session_value,
                    "project": project_value,
                    "timestamp": timestamp,
                }
                if base_mid:
                    record["message_id"] = "%s:%s" % (base_mid, role)
                else:
                    record["message_id"] = _stable_id(
                        "msg", default_session, row_number, role
                    )
                records.append(record)
                row_emitted = True
            if not row_emitted:
                _bump(stats, "not_chat")
    except csv.Error:
        _bump(stats, "malformed")
        return

    yield from _iter_generic_records(
        records,
        origin,
        source,
        default_session,
        stats,
    )


def _decode_text(data: bytes, stats: collections.Counter) -> Optional[str]:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        _bump(stats, "malformed")
        return None


def _iter_payload(
    data: bytes,
    origin: str,
    member_kind: str,
    source_hint: Any,
    stats: collections.Counter,
) -> Iterator[Event]:
    text = _decode_text(data, stats)
    if text is None or not text.strip():
        return
    if member_kind == "jsonl":
        yield from _iter_jsonl_text(text, origin, source_hint, stats)
        return
    if member_kind == "csv":
        yield from _iter_csv_text(text, origin, source_hint, stats)
        return
    try:
        document = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        _bump(stats, "malformed")
        return
    yield from _iter_json_document(
        document,
        origin,
        source_hint,
        stats,
        "Generic JSON",
    )


def _member_kind(name: str) -> str:
    lowered = name.lower()
    if lowered.endswith(".jsonl") or lowered.endswith(".ndjson"):
        return "jsonl"
    if lowered.endswith(".csv"):
        return "csv"
    if lowered.endswith(".json"):
        return "json"
    return ""


def _decode_zip_name(info: zipfile.ZipInfo) -> str:
    name = info.filename
    if info.flag_bits & 0x800:
        return name
    try:
        raw = name.encode("cp437")
    except UnicodeEncodeError:
        return name
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return name


def _is_ignored_member(name: str) -> bool:
    normalized = name.replace("\\", "/").lstrip("/")
    parts = normalized.split("/")
    base = parts[-1].lower()
    if not base or base.startswith("._") or base == ".ds_store":
        return True
    if "__MACOSX" in parts:
        return True
    if base in _METADATA_BASENAMES:
        return True
    if "_files/" in normalized.lower() or normalized.lower().startswith("chat_sessions/") and "_files/" in normalized.lower():
        return True
    return False


def _is_known_chat_member(name: str) -> bool:
    normalized = name.replace("\\", "/").lstrip("/").lower()
    base = normalized.rsplit("/", 1)[-1]
    if not _member_kind(base):
        return False
    if base.startswith("conversation"):
        return True
    if normalized.startswith("chat_sessions/") and base.endswith(".json"):
        return True
    if base.startswith("myactivity") or ("gemini" in normalized and "activity" in normalized):
        return True
    if base.endswith((".jsonl", ".ndjson")):
        return True
    return False


def _zip_candidates(
    infos: Sequence[zipfile.ZipInfo],
) -> List[zipfile.ZipInfo]:
    usable: List[zipfile.ZipInfo] = []
    for info in infos:
        if info.is_dir():
            continue
        name = _decode_zip_name(info)
        if _is_ignored_member(name) or not _member_kind(name):
            continue
        usable.append(info)

    known = [
        info
        for info in usable
        if _is_known_chat_member(_decode_zip_name(info))
    ]
    return known if known else usable


def _read_zip_bytes(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    limit: int,
) -> bytes:
    chunks: List[bytes] = []
    total = 0
    with archive.open(info, "r") as handle:
        while True:
            chunk = handle.read(64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise _LimitError()
            chunks.append(chunk)
    return b"".join(chunks)


def _events_zip(
    path: pathlib.Path,
    stats: collections.Counter,
) -> Iterator[Event]:
    try:
        archive = zipfile.ZipFile(path, "r")
    except (OSError, zipfile.BadZipFile):
        _bump(stats, "bad_zip")
        return

    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            _bump(stats, "zip_limit")
            return

        declared_total = 0
        for info in infos:
            if info.file_size < 0 or info.compress_size < 0:
                _bump(stats, "zip_limit")
                return
            declared_total += info.file_size
            if declared_total > MAX_ZIP_TOTAL_BYTES:
                _bump(stats, "zip_limit")
                return
            if (
                info.file_size >= MAX_RATIO_CHECK_BYTES
                and info.compress_size > 0
                and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO
            ):
                _bump(stats, "zip_limit")
                return

        candidates = _zip_candidates(infos)
        for info in candidates:
            if info.file_size > MAX_ZIP_ENTRY_BYTES:
                _bump(stats, "zip_limit")
                return

        for info in candidates:
            if info.flag_bits & 0x1:
                _bump(stats, "encrypted")
                continue
            member_name = _decode_zip_name(info)
            origin = "%s:%s" % (path.name, member_name)
            try:
                data = _read_zip_bytes(archive, info, MAX_ZIP_ENTRY_BYTES)
            except _LimitError:
                _bump(stats, "zip_limit")
                continue
            except (EOFError, OSError, RuntimeError, zipfile.BadZipFile, zlib.error):
                _bump(stats, "bad_zip")
                continue
            yield from _iter_payload(
                data,
                origin,
                _member_kind(member_name),
                _infer_source_from_name(str(path.name)),
                stats,
            )


def _read_bounded_file(
    path: pathlib.Path,
    limit: int,
) -> bytes:
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise _LimitError()
    return data


def events(
    path: pathlib.Path,
    stats: collections.Counter,
) -> Iterator[Event]:
    """Yield normalized events from a local export.

    ``stats`` is updated in place with English short skip codes such as
    ``system``, ``tool``, ``reasoning``, ``empty``, ``malformed`` and
    ``zip_limit``.
    """

    source_path = pathlib.Path(path)
    if not source_path.is_file():
        _bump(stats, "missing")
        return

    try:
        with source_path.open("rb") as handle:
            magic = handle.read(4)
    except OSError:
        _bump(stats, "missing")
        return

    if magic.startswith(b"PK\x03\x04") or source_path.suffix.lower() == ".zip":
        yield from _events_zip(source_path, stats)
        return

    suffix = source_path.suffix.lower()
    origin = source_path.name
    source_hint = _infer_source_from_name(origin)

    if suffix in (".jsonl", ".ndjson"):
        try:
            data = _read_bounded_file(source_path, MAX_FILE_BYTES)
        except _LimitError:
            _bump(stats, "file_limit")
            return
        except OSError:
            _bump(stats, "missing")
            return
        text = _decode_text(data, stats)
        if text is not None:
            yield from _iter_jsonl_text(text, origin, source_hint, stats)
        return

    if suffix == ".csv":
        try:
            data = _read_bounded_file(source_path, MAX_FILE_BYTES)
        except _LimitError:
            _bump(stats, "file_limit")
            return
        except OSError:
            _bump(stats, "missing")
            return
        text = _decode_text(data, stats)
        if text is not None:
            yield from _iter_csv_text(text, origin, source_hint, stats)
        return

    try:
        data = _read_bounded_file(source_path, MAX_FILE_BYTES)
    except _LimitError:
        _bump(stats, "file_limit")
        return
    except OSError:
        _bump(stats, "missing")
        return

    text = _decode_text(data, stats)
    if text is None or not text.strip():
        return
    stripped = text.lstrip()
    if stripped.startswith(("{", "[")):
        try:
            document = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            _bump(stats, "malformed")
            return
        yield from _iter_json_document(
            document,
            origin,
            source_hint,
            stats,
            "Generic JSON",
        )
        return

    _bump(stats, "unsupported")


__all__ = ["events"]

#!/usr/bin/env python3
"""Convert one explicitly selected local export to private transcript JSONL."""
import argparse
from collections import Counter
from datetime import timezone
import json
import os
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
import cloud
from dialogue import mask
from features import clean, when

CLIENTS = ('豆包工作', '千问工作台', 'WorkBuddy')
TIMES = cloud._TS_KEYS + ('createTime', 'send_time', 'sendTime', 'sent_at', 'sentAt', 'timestamp_ms')
SESSIONS = cloud._SESSION_KEYS + ('sessionID', 'conversationID', 'dialog_id', 'dialogId')
PAIRS = {
    'user': ('question', 'query', 'prompt', 'input', 'user', 'user_query', 'userQuery', '问题', '提问'),
    'assistant': ('answer', 'reply', 'response', 'output', 'assistant', '回答', '回复'),
}
ROLES = ('role', 'sender', 'author', 'speaker', 'from', 'senderType', 'sender_type')
HIDDEN = cloud._TOOL_KEYS + (
    'toolCalls', 'toolCallId', 'toolUseResult', 'functionCall', 'toolResult', 'functionResponse',
    'isPartial', 'partial', 'isStreaming', 'is_internal', 'isInternal', 'is_system', 'is_tool',
    'is_visually_hidden_from_conversation', 'isThinking', 'isReasoning',
    'isSidechain', 'isMeta', 'isCompactSummary', 'isSystem', 'isTool',
    'hidden', 'is_hidden', 'isHidden', 'internal', 'synthetic', 'ignored', 'thought',
)
PRIVATE_TAG = re.compile(r'</?(?:think(?:ing)?|analysis|reasoning|tool(?:[_-]\w+)?|system|developer|function_call)\b', re.I)


def role_of(obj):
    """Reject ambiguous or unrecognized role labels, even on nested blocks."""
    roles = set()
    for key in ROLES + ('type', 'content_type', 'contentType', 'kind', 'messageType', 'message_type'):
        if key not in obj:
            continue
        value = obj[key]
        if key not in ROLES and str(value).lower() in (
                'message', 'text', 'input_text', 'output_text', 'plain_text', 'chat', 'qa', 'conversation', 'session'):
            continue
        role = cloud._normalize_role(value)
        if isinstance(value, str):
            role = {'用户': 'user', '助手': 'assistant', 'answer': 'assistant',
                    'reply': 'assistant'}.get(value.lower(), role)
        if role not in PAIRS:
            return 'blocked'
        roles.add(role)
    if len(roles) > 1 or any(obj.get(k) for k in HIDDEN) or obj.get('visible') is False:
        return 'blocked'
    if (obj.get('phase') not in (None, 'final', 'final_answer', 'answer')
            or obj.get('channel') in ('analysis', 'commentary', 'tool', 'system')
            or obj.get('subtype') not in (None, '', 'final', 'answer', 'text')
            or obj.get('provenance') not in (None, '', 'real_user', 'model')
            or obj.get('finish_reason') not in (None, 'stop', 'end_turn', 'completed')
            or obj.get('final', True) is not True or obj.get('isFinal', True) is not True
            or obj.get('recipient') not in (None, '', 'all', 'user')
            or obj.get('status') in ('streaming', 'pending', 'in_progress')):
        return 'blocked'
    for key in ('origin', 'metadata'):
        meta = obj.get(key)
        if isinstance(meta, dict) and (meta.get('kind') in ('agent', 'system', 'task', 'tool')
                                      or any(meta.get(k) for k in HIDDEN)):
            return 'blocked'
    return next(iter(roles), None)


def visible(value, role):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return '\n'.join(filter(None, (visible(item, role) for item in value)))
    if isinstance(value, dict) and role_of(value) in (None, role):
        for key in ('content', 'text', 'parts', 'body', 'message', *PAIRS[role]):
            if key in value:
                return visible(value[key], role)
    return ''


def records(data, session=None):
    """Inherit conversation identifiers only. Container dates are not turn dates."""
    if isinstance(data, list):
        for item in data:
            yield from records(item, session)
    elif isinstance(data, dict):
        role = role_of(data)
        if role == 'blocked':
            return
        sid = cloud._first_scalar(data, SESSIONS)
        if sid is not None:
            session = ('id', str(sid))
        if not role and 'message' not in data:
            for key in ('conversations', 'sessions', 'chats', 'messages', 'turns', 'records', 'items', 'list', 'data'):
                if key == 'data' and any(k in data for k in (*PAIRS['user'], *PAIRS['assistant'])):
                    continue
                if not isinstance(data.get(key), (list, dict)):
                    continue
                if key in ('messages', 'turns', 'records'):
                    ident = cloud._first_scalar(data, ('id', 'uuid'))
                    if session is None:
                        session = ('id', str(ident)) if ident is not None else object()
                yield from records(data[key], session)
                return
        message = data.get('message')
        if isinstance(message, dict):
            inner = role_of(message)
            if inner == 'blocked' or (role and inner and role != inner):
                return
            role = inner or role
            sid = cloud._first_scalar(message, SESSIONS)
            if sid is not None:
                session = ('id', str(sid))
        if role:
            yield session, role, data, message if isinstance(message, dict) else data
        elif not isinstance(message, dict):
            for side, keys in PAIRS.items():
                for key in keys:
                    if key in data and data[key] is not None:
                        yield session, side, data, data[key]
                        break


def timestamp(row, value, role):
    prefixes = ('question', 'query', 'prompt', 'user') if role == 'user' else ('answer', 'reply', 'response', 'assistant')
    specific = tuple(p + suffix for p in prefixes for suffix in ('_time', 'Time', '_timestamp', 'Timestamp', '_at', 'At'))
    for obj, keys in ((value, TIMES), (row, specific), (row, TIMES)):
        if isinstance(obj, dict):
            for key in keys:
                if key in obj and obj[key] not in (None, ''):
                    ms, dt = when(obj[key], timezone.utc)
                    if not 2000 <= dt.year <= 9998:
                        raise ValueError()
                    return ms
    raise ValueError()


def convert(source, path, out):
    if not path.is_file() or path.suffix.lower() not in ('.json', '.jsonl'):
        raise ValueError()
    sessions = {}
    counts = Counter()
    with path.open(encoding='utf-8-sig') as fp:
        docs = (json.loads(line) for line in fp if line.strip()) if path.suffix.lower() == '.jsonl' else [json.load(fp)]
        for doc in docs:
            for sid, role, row, value in records(doc):
                if role == 'user' and any(isinstance(obj, dict) and isinstance(obj.get('providerData'), dict)
                                          and obj['providerData'].get('startsNewUserRequest') is False
                                          for obj in (row, value)):
                    continue
                body = visible(value, role)
                if role == 'user':
                    body = clean(body, source)
                if not body or PRIVATE_TAG.search(body):
                    continue
                try:
                    ms = timestamp(row, value, role)
                except (ValueError, TypeError, OverflowError, OSError):
                    counts['invalid_time'] += 1
                    continue
                session = sessions.setdefault(sid, 's%d' % (len(sessions) + 1))
                item = dict(source=source, session_id=session, role=role, timestamp=ms, content=mask(body))
                out.write(json.dumps(item, ensure_ascii=False) + '\n')
                counts[role] += 1
    if not sessions:
        raise ValueError()
    return dict(source=source, sessions=len(sessions), user=counts['user'],
                assistant=counts['assistant'], invalid_time=counts['invalid_time'])


def main(argv=None):
    parser = argparse.ArgumentParser(description='本地 JSON / JSONL 转换为脱敏 transcript JSONL。仅保留带时间的可见消息。')
    parser.add_argument('--client', required=True, type=cloud._canonical_source, choices=CLIENTS,
                        help='可用 doubao-work、qwen-workbench、workbuddy 或对应产品名')
    parser.add_argument('--input', required=True, type=Path, help='单个本地 .json 或 .jsonl 文件')
    parser.add_argument('--out', required=True, type=Path, help='新建私有 JSONL 文件，不覆盖已有文件')
    args = parser.parse_args(argv)
    try:
        target = args.out.expanduser()
        out = open(target, 'x', encoding='utf-8', opener=lambda p, flags: os.open(p, flags, 0o600))
        try:
            with out:
                summary = convert(args.client, args.input.expanduser(), out)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    except FileExistsError:
        parser.error('输出文件已存在，请指定新文件。')
    except (ValueError, OSError, RuntimeError):
        parser.error('无法转换，请检查输入格式、消息时间和文件权限。')
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())

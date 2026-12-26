"""Project aggregates built from the de-duplicated turns view.

Project names are never read or returned. Only integer project ids leave this
module, and topic labels are filtered before they reach the result.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any, Dict, List, Optional


_PROJECT_FILTER = "t.project IS NOT NULL AND t.project <> ''"

_AGGREGATE_SQL = f"""
SELECT t.project,
       count(*) AS n,
       count(DISTINCT t.session) AS sessions,
       count(DISTINCT t.day) AS days,
       min(t.day) AS start_day,
       max(t.day) AS end_day,
       coalesce(sum(t.chars), 0) AS chars,
       count(DISTINCT t.source) AS sources
FROM turns t
WHERE {_PROJECT_FILTER}
GROUP BY t.project
"""

_TOPIC_SQL = f"""
SELECT t.project, g.topic, count(DISTINCT t.id) AS n
FROM turns t
JOIN tags g ON g.event_id = t.id
WHERE {_PROJECT_FILTER} AND g.topic IS NOT NULL
GROUP BY t.project, g.topic
ORDER BY t.project, n DESC, g.topic ASC
"""

_EXAMPLE_SQL = f"""
WITH ranked AS (
  SELECT t.id AS id,
         t.project AS project,
         t.utc_ms AS utc_ms,
         t.chars AS chars,
         row_number() OVER (
           PARTITION BY t.project ORDER BY t.utc_ms, t.id
         ) AS first_rn,
         row_number() OVER (
           PARTITION BY t.project ORDER BY t.utc_ms DESC, t.id DESC
         ) AS last_rn,
         row_number() OVER (
           PARTITION BY t.project ORDER BY t.chars DESC, t.utc_ms, t.id
         ) AS long_rn
  FROM turns t
  WHERE {_PROJECT_FILTER}
)
SELECT project, id, utc_ms, chars, first_rn, last_rn, long_rn
FROM ranked
WHERE first_rn = 1 OR last_rn = 1 OR long_rn <= 3
"""

_CONTROL_RE = re.compile(r'[\x00-\x1f\x7f]')
_PATH_RE = re.compile(r'[\\/]|^~|^[A-Za-z]:')
_EMAIL_RE = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
_URL_RE = re.compile(r'[A-Za-z][A-Za-z0-9+.\-]*://|^www\.', re.I)
_LONG_DIGITS_RE = re.compile(r'\d{5,}')
_LONG_HEX_RE = re.compile(r'\b[0-9a-fA-F]{16,}\b')
_TOKEN_RE = re.compile(
    r'(?i)(?:^|\b)(?:sk-|ghp_|gho_|github_pat_|xox[baprs]-|AKIA)[A-Za-z0-9_\-]{4,}'
)


def _project_id(value: Any) -> Optional[int]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return None
    return None


def _safe_topic(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    topic = value.strip()
    if not topic or len(topic) > 32 or _CONTROL_RE.search(topic):
        return None
    if _PATH_RE.search(topic) or _EMAIL_RE.search(topic) or _URL_RE.search(topic):
        return None
    if _LONG_DIGITS_RE.search(topic) or _LONG_HEX_RE.search(topic) or _TOKEN_RE.search(topic):
        return None
    return topic


def _day_bounds(start: Any, end: Any) -> tuple:
    start_text = str(start)[:10] if start is not None else ''
    end_text = str(end)[:10] if end is not None else ''
    try:
        span = (date.fromisoformat(end_text) - date.fromisoformat(start_text)).days + 1
    except ValueError:
        span = 0
    return start_text, end_text, span


def summarize(db: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Return per-project stats ordered by message count descending, then id."""
    entries: Dict[int, Dict[str, Any]] = {}

    for row in db.execute(_AGGREGATE_SQL):
        project = _project_id(row[0])
        if project is None:
            continue
        start_text, end_text, span = _day_bounds(row[4], row[5])
        entries[project] = {
            'id': project,
            'n': int(row[1]),
            'sessions': int(row[2]),
            'days': int(row[3]),
            'start': start_text,
            'end': end_text,
            'span': span,
            'chars': int(row[6]),
            'sources': int(row[7]),
            'topics': [],
            'examples': [],
        }

    if not entries:
        return []

    for row in db.execute(_TOPIC_SQL):
        project = _project_id(row[0])
        entry = entries.get(project)
        if entry is None or len(entry['topics']) >= 3:
            continue
        topic = _safe_topic(row[1])
        if topic is None or topic in entry['topics']:
            continue
        entry['topics'].append(topic)

    candidates: Dict[int, List[tuple]] = {}
    for row in db.execute(_EXAMPLE_SQL):
        project = _project_id(row[0])
        if project not in entries:
            continue
        candidates.setdefault(project, []).append(
            (int(row[1]), int(row[2]), int(row[3]), int(row[4]), int(row[5]), int(row[6]))
        )

    for project, rows in candidates.items():
        first = next((item for item in rows if item[3] == 1), None)
        last = next((item for item in rows if item[4] == 1), None)
        examples: List[int] = []
        for item in (first, last):
            if item is not None and item[0] not in examples:
                examples.append(item[0])
        for item in sorted(rows, key=lambda value: value[5]):
            if item[0] not in examples:
                examples.append(item[0])
                break
        entries[project]['examples'] = examples

    return sorted(entries.values(), key=lambda item: (-item['n'], item['id']))

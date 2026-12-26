from __future__ import annotations

import json
from contextlib import closing
import sqlite3
import sys
import unittest
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'scripts'))
import projects  # noqa: E402

FIELDS = ['id', 'n', 'sessions', 'days', 'start', 'end', 'span', 'chars', 'sources', 'topics', 'examples']


def make_db() -> sqlite3.Connection:
    db = sqlite3.connect(':memory:')
    db.executescript((BASE / 'sql/schema.sql').read_text(encoding='utf8'))
    return db


def add_event(
    db: sqlite3.Connection,
    eid: int,
    *,
    project=1,
    session=1,
    source='Codex',
    day='2026-01-01',
    utc_ms=None,
    chars=10,
    hour=10,
    duplicate_of=None,
) -> None:
    if utc_ms is None:
        utc_ms = eid * 1000
    db.execute(
        'INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
        (eid, source, session, project, utc_ms, day, hour, '未分类', chars, 0, 0, duplicate_of),
    )


def add_tags(db: sqlite3.Connection, eid: int, *topics: str) -> None:
    for topic in topics:
        db.execute('INSERT OR IGNORE INTO tags VALUES(?,?)', (eid, topic))


class ProjectSummaryTests(unittest.TestCase):
    def test_empty_database(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 1, project=None)
            self.assertEqual(projects.summarize(db), [])

    def test_aggregates_fields_and_ordering(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 10, project=2, session=1, source='Codex',
                      day='2026-03-01', utc_ms=1000, chars=5)
            add_event(db, 11, project=2, session=1, source='Claude Code',
                      day='2026-03-03', utc_ms=2000, chars=20)
            add_event(db, 12, project=2, session=2, source='Codex',
                      day='2026-03-03', utc_ms=3000, chars=7)
            add_tags(db, 10, '调试修复', 'Python')
            add_tags(db, 11, '调试修复')
            add_tags(db, 12, '测试审查')

            add_event(db, 20, project=1, session=5, source='Codex',
                      day='2026-01-01', utc_ms=100, chars=100)
            add_event(db, 21, project=1, session=5, source='Codex',
                      day='2026-01-10', utc_ms=200, chars=50)

            result = projects.summarize(db)
            self.assertEqual([item['id'] for item in result], [2, 1])
            self.assertEqual(list(result[0].keys()), FIELDS)
            self.assertEqual(result[0], {
                'id': 2,
                'n': 3,
                'sessions': 2,
                'days': 2,
                'start': '2026-03-01',
                'end': '2026-03-03',
                'span': 3,
                'chars': 32,
                'sources': 2,
                'topics': ['调试修复', 'Python', '测试审查'],
                'examples': [10, 12, 11],
            })
            self.assertEqual(result[1], {
                'id': 1,
                'n': 2,
                'sessions': 1,
                'days': 2,
                'start': '2026-01-01',
                'end': '2026-01-10',
                'span': 10,
                'chars': 150,
                'sources': 1,
                'topics': [],
                'examples': [20, 21],
            })
            for item in result:
                self.assertIsInstance(item['id'], int)
                for key in ('n', 'sessions', 'days', 'span', 'chars', 'sources'):
                    self.assertIsInstance(item[key], int)
                self.assertIsInstance(item['start'], str)
                self.assertIsInstance(item['end'], str)
                self.assertTrue(all(isinstance(v, str) for v in item['topics']))
                self.assertTrue(all(isinstance(v, int) for v in item['examples']))

    def test_equal_message_count_sorts_by_project_id(self) -> None:
        with closing(make_db()) as db:
            for eid, project in ((1, 5), (2, 5), (3, 3), (4, 3)):
                add_event(db, eid, project=project)
            self.assertEqual([item['id'] for item in projects.summarize(db)], [3, 5])

    def test_null_empty_text_project_and_duplicates_are_excluded(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 1, project=None)
            add_event(db, 2, project='')
            add_event(db, 3, project='/Users/alice/SecretProject')
            add_event(db, 4, project=7)
            add_event(db, 5, project=7, duplicate_of=4)
            add_tags(db, 4, 'Python')
            add_tags(db, 5, '调试修复')

            result = projects.summarize(db)
            self.assertEqual([item['id'] for item in result], [7])
            self.assertEqual(result[0]['n'], 1)
            self.assertEqual(result[0]['topics'], ['Python'])
            self.assertEqual(result[0]['examples'], [4])
            payload = json.dumps(result, ensure_ascii=False)
            self.assertNotIn('/Users/alice', payload)
            self.assertNotIn('SecretProject', payload)

    def test_multilabel_tags_do_not_double_count_and_sensitives_are_filtered(self) -> None:
        with closing(make_db()) as db:
            for eid in range(1, 12):
                add_event(db, eid, project=4, chars=1)
            for eid in range(1, 5):
                add_tags(db, eid, '调试修复')
            for eid in range(5, 8):
                add_tags(db, eid, '部署配置')
            for eid in range(8, 10):
                add_tags(db, eid, 'Python')
            add_tags(db, 10, '测试审查')
            add_tags(db, 11, 'SQL')
            add_tags(db, 1, '/Users/alice/Secret', 'alice@example.test')
            add_tags(db, 2, '12345678901', 'https://example.test/x')
            add_tags(db, 3, 'sk-abcdefgh12345', '~/private')

            result = projects.summarize(db)
            self.assertEqual(len(result), 1)
            item = result[0]
            self.assertEqual(item['n'], 11)
            self.assertEqual(item['sessions'], 1)
            self.assertEqual(item['days'], 1)
            self.assertEqual(item['chars'], 11)
            self.assertEqual(item['topics'], ['调试修复', '部署配置', 'Python'])
            payload = json.dumps(result, ensure_ascii=False)
            for secret in ('/Users/alice', 'alice@example.test', 'https://example.test',
                           '12345678901', 'sk-abcdefgh', '~/private'):
                self.assertNotIn(secret, payload)

    def test_duplicate_tag_rows_do_not_inflate_topics(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 1, project=1)
            add_event(db, 2, project=1)
            db.executescript('DROP TABLE tags; CREATE TABLE tags(event_id INTEGER, topic TEXT);')
            add_tags(db, 1, 'Python', 'Python')
            add_tags(db, 2, 'Python')
            add_tags(db, 2, 'SQL')
            item = projects.summarize(db)[0]
            self.assertEqual(item['n'], 2)
            self.assertEqual(item['topics'], ['Python', 'SQL'])

    def test_days_span_and_calendar_boundaries(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 1, project=9, day='2026-02-27')
            add_event(db, 2, project=9, day='2026-02-27')
            add_event(db, 3, project=9, day='2026-02-28')
            add_event(db, 4, project=9, day='2026-03-01')
            add_event(db, 5, project=8, day='2026-12-31')
            add_event(db, 6, project=7, day='2026-01-01')
            add_event(db, 7, project=7, day='2026-12-31')

            by_id = {item['id']: item for item in projects.summarize(db)}
            self.assertEqual(by_id[9]['n'], 4)
            self.assertEqual(by_id[9]['days'], 3)
            self.assertEqual(by_id[9]['start'], '2026-02-27')
            self.assertEqual(by_id[9]['end'], '2026-03-01')
            self.assertEqual(by_id[9]['span'], 3)
            self.assertEqual(by_id[8]['days'], 1)
            self.assertEqual(by_id[8]['span'], 1)
            self.assertEqual(by_id[7]['days'], 2)
            self.assertEqual(by_id[7]['span'], 365)

    def test_examples_pick_earliest_latest_and_longer_distinct(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 101, project=10, utc_ms=1000, chars=5)
            add_event(db, 102, project=10, utc_ms=2000, chars=50)
            add_event(db, 103, project=10, utc_ms=2000, chars=10)
            add_event(db, 104, project=10, utc_ms=3000, chars=8)
            add_event(db, 105, project=10, utc_ms=2500, chars=8)

            add_event(db, 201, project=11, utc_ms=1000, chars=99)
            add_event(db, 202, project=11, utc_ms=2000, chars=5)
            add_event(db, 203, project=11, utc_ms=3000, chars=10)

            add_event(db, 301, project=12, utc_ms=1000, chars=90)
            add_event(db, 302, project=12, utc_ms=1500, chars=5)
            add_event(db, 303, project=12, utc_ms=2000, chars=30)
            add_event(db, 304, project=12, utc_ms=3000, chars=80)

            add_event(db, 401, project=13, utc_ms=1000, chars=10)

            add_event(db, 501, project=14, utc_ms=1000, chars=10)
            add_event(db, 502, project=14, utc_ms=1000, chars=10)

            add_event(db, 601, project=15, utc_ms=7000, chars=10)
            add_event(db, 602, project=15, utc_ms=7000, chars=10)
            add_event(db, 603, project=15, utc_ms=7000, chars=10)

            by_id = {item['id']: item for item in projects.summarize(db)}
            self.assertEqual(by_id[10]['examples'], [101, 104, 102])
            self.assertEqual(by_id[11]['examples'], [201, 203, 202])
            self.assertEqual(by_id[12]['examples'], [301, 304, 303])
            self.assertEqual(by_id[13]['examples'], [401])
            self.assertEqual(by_id[14]['examples'], [501, 502])
            self.assertEqual(by_id[15]['examples'], [601, 603, 602])
            for item in by_id.values():
                self.assertEqual(len(item['examples']), len(set(item['examples'])))
                self.assertLessEqual(len(item['examples']), 3)

    def test_row_factory_sqlite_row_is_supported(self) -> None:
        with closing(make_db()) as db:
            add_event(db, 1, project=3, day='2026-05-01', chars=4)
            add_event(db, 2, project=3, day='2026-05-02', chars=6)
            add_tags(db, 1, 'SQL')
            tuple_result = projects.summarize(db)
            db.row_factory = sqlite3.Row
            self.assertEqual(projects.summarize(db), tuple_result)

    def test_query_count_is_constant_across_project_counts(self) -> None:
        def build(count: int) -> sqlite3.Connection:
            db = make_db()
            eid = 1
            for project in range(1, count + 1):
                for offset in range(3):
                    add_event(
                        db, eid, project=project, session=project,
                        source='Codex' if offset % 2 else 'Claude Code',
                        day=f'2026-01-{offset + 1:02d}', chars=10 + offset, hour=offset,
                    )
                    add_tags(db, eid, 'Python' if offset % 2 else 'SQL')
                    eid += 1
            return db

        def statements_for(count: int) -> int:
            with closing(build(count)) as db:
                statements = []
                db.set_trace_callback(statements.append)
                result = projects.summarize(db)
                db.set_trace_callback(None)
                self.assertEqual(len(result), count)
                return len(statements)

        self.assertEqual(statements_for(2), 3)
        self.assertEqual(statements_for(25), 3)


if __name__ == '__main__':
    unittest.main()

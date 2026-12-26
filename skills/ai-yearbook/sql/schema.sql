-- SQLite >= 3.25. 每次构建一个自然年。逐条消息只保存统计特征，编号仅在单次构建内有效。
PRAGMA user_version=1;
CREATE TABLE run(year INTEGER, zone TEXT, built_on TEXT, sample INTEGER);
CREATE TABLE audit(adapter TEXT, reason TEXT, n INTEGER NOT NULL, PRIMARY KEY(adapter,reason));
CREATE TABLE events(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, session INTEGER NOT NULL, project INTEGER,
 utc_ms INTEGER NOT NULL, day TEXT NOT NULL, hour INTEGER NOT NULL CHECK(hour BETWEEN 0 AND 23),
 intent TEXT NOT NULL, chars INTEGER NOT NULL, constrained INTEGER NOT NULL,
 verification INTEGER NOT NULL, duplicate_of INTEGER REFERENCES events(id)
);
CREATE INDEX by_thread ON events(session,utc_ms);
CREATE INDEX by_date ON events(day,hour);
CREATE TABLE tags(event_id INTEGER REFERENCES events(id), topic TEXT, PRIMARY KEY(event_id,topic));
CREATE VIEW turns AS
 SELECT e.*, substr(day,1,7) month, (cast(strftime('%w',day) AS integer)+6)%7 weekday
 FROM events e WHERE duplicate_of IS NULL;
CREATE VIEW overview AS
 SELECT count(*) n, count(DISTINCT session) sessions, count(DISTINCT source) sources,
 count(DISTINCT day) days, count(DISTINCT month) months, count(DISTINCT project) workspaces,
 min(day) first_day,max(day) last_day,coalesce(sum(constrained),0) limits,
 coalesce(sum(verification),0) checks,coalesce(sum(intent='未分类'),0) unknown_n FROM turns;
CREATE VIEW clients AS
 SELECT source,count(*) n,count(DISTINCT session) sessions,count(DISTINCT day) days,
 min(day) first_day,max(day) last_day FROM turns GROUP BY source;
CREATE VIEW daily AS SELECT day,count(*) n,count(DISTINCT session) sessions FROM turns GROUP BY day;
CREATE VIEW rhythm AS SELECT weekday,hour,count(*) n FROM turns GROUP BY weekday,hour;
CREATE VIEW timeline AS
 SELECT month,source,intent,count(*) n FROM turns GROUP BY month,source,intent;
CREATE VIEW topics AS
 SELECT topic,count(*) n,count(DISTINCT month) months,min(day) first_day,max(day) last_day
 FROM turns t JOIN tags g ON t.id=g.event_id GROUP BY topic;
CREATE VIEW question_change AS
 WITH q AS (
   SELECT *,row_number() OVER(PARTITION BY month ORDER BY chars,id) pos,
          count(*) OVER(PARTITION BY month) size FROM turns
 )
 SELECT month,count(*) n,count(DISTINCT day) days,
 round(avg(CASE WHEN pos IN ((size+1)/2,(size+2)/2) THEN chars END),1) median_chars,
 sum(constrained) limits,sum(verification) checks,sum(intent='未分类') unknown_n
 FROM q GROUP BY month;
CREATE VIEW streaks AS
 WITH s AS (SELECT day,julianday(day)-row_number() OVER(ORDER BY day) grp FROM daily)
 SELECT min(day) start_day,max(day) end_day,count(*) days FROM s GROUP BY grp;
-- 20 分钟内的相邻提问归到同一段，绝不把对话跨度当工时。
CREATE VIEW chains AS
 WITH pin AS (
   SELECT *,utc_ms-lag(utc_ms) OVER(PARTITION BY session ORDER BY utc_ms,id) delta FROM turns
 ), groups_ AS (
   SELECT *,sum(CASE WHEN delta IS NULL OR delta>1200000 THEN 1 ELSE 0 END)
      OVER(PARTITION BY session ORDER BY utc_ms,id) grp FROM pin
 )
 SELECT session,source,grp,min(day) start_day,max(day) end_day,count(*) n,
 round((max(utc_ms)-min(utc_ms))/60000.0,1) minutes FROM groups_ GROUP BY session,source,grp;
-- 每个日历日、每个整点、每类任务的数量，供 HTML 交互使用。
CREATE VIEW activity AS SELECT day,hour,intent,count(*) n FROM turns GROUP BY day,hour,intent;
CREATE VIEW day_topics AS
 SELECT day,topic,count(*) n FROM turns t JOIN tags g ON g.event_id=t.id GROUP BY day,topic;
CREATE VIEW day_clients AS
 SELECT day,source,count(*) n FROM turns GROUP BY day,source;

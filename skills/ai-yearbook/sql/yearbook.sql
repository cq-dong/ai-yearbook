-- 直接在本工具生成的 SQLite 库运行。每段可单独复制。无需 Python UDF 或外部扩展。
-- sqlite3 -header -column yearbook.sqlite < sql/yearbook.sql
SELECT * FROM run;
SELECT * FROM overview;
SELECT * FROM clients ORDER BY n DESC,source;
SELECT * FROM daily ORDER BY n DESC,day LIMIT 10;
SELECT * FROM streaks ORDER BY days DESC,start_day LIMIT 3;
SELECT * FROM chains ORDER BY n DESC,start_day,session,grp LIMIT 5;
SELECT hour, sum(n) AS questions FROM rhythm GROUP BY hour ORDER BY hour;
SELECT * FROM rhythm ORDER BY weekday,hour;
SELECT month,round(median_chars,1) AS median_chars,n,days,
 round(100.0*limits/n,1) AS constraint_pct,round(100.0*checks/n,1) AS verification_pct,
 round(100.0*(n-unknown_n)/n,1) AS classified_pct FROM question_change ORDER BY month;
SELECT month,intent,sum(n) AS questions,
 round(100.0*sum(n)/sum(sum(n)) OVER (PARTITION BY month),1) AS pct
 FROM timeline GROUP BY month,intent ORDER BY month,questions DESC,intent;
SELECT month,source,sum(n) AS questions FROM timeline GROUP BY month,source ORDER BY month,questions DESC,source;
SELECT * FROM topics ORDER BY months DESC,n DESC,topic LIMIT 12;
SELECT hour,intent,count(*) AS questions FROM turns GROUP BY hour,intent ORDER BY hour,questions DESC,intent;
SELECT source,count(*) AS duplicates FROM events WHERE duplicate_of IS NOT NULL GROUP BY source;
SELECT * FROM audit WHERE n>0 ORDER BY adapter,reason;
-- 高峰日聊了哪些主题，主要使用哪些工具。多标签主题会重叠。
SELECT * FROM day_topics WHERE day=(SELECT day FROM daily ORDER BY n DESC,day LIMIT 1) ORDER BY n DESC,topic;
SELECT * FROM day_clients WHERE day=(SELECT day FROM daily ORDER BY n DESC,day LIMIT 1) ORDER BY n DESC,source;

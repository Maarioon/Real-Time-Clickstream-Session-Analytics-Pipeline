-- Athena: sessionize with a 30 minute inactivity gap
WITH ordered AS (
  SELECT user_id, event_id, event_ts,
         LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts) AS prev_ts
  FROM silver.clicks_dedup
), flagged AS (
  SELECT *, CASE WHEN prev_ts IS NULL OR date_diff('second', prev_ts, event_ts) > 1800 THEN 1 ELSE 0 END AS new_session
  FROM ordered
)
SELECT user_id, event_id, event_ts,
       user_id || '-' || CAST(SUM(new_session) OVER (PARTITION BY user_id ORDER BY event_ts) - 1 AS varchar) AS session_id
FROM flagged;

SELECT
  COUNT(DISTINCT CASE WHEN type = 'page_view'   THEN user_id END) AS viewed,
  COUNT(DISTINCT CASE WHEN type = 'add_to_cart' THEN user_id END) AS carted,
  COUNT(DISTINCT CASE WHEN type = 'purchase'    THEN user_id END) AS purchased
FROM silver.clicks_sessionized;

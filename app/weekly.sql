-- Prices are frozen before calibration and the test. No later prices enter the simulation.
WITH matched AS (
 SELECT p.*, s.sell_price FROM panel p LEFT JOIN prices s
 USING (store_id, item_id, wm_yr_wk)
 WHERE week BETWEEN 70 AND 277
)
SELECT week, week_start, store_id, item_id, units, events,
 ROUND(median(sell_price) FILTER (WHERE week <= 225)
 OVER (PARTITION BY store_id,item_id),2) AS price_anchor
FROM matched ORDER BY week, store_id, item_id

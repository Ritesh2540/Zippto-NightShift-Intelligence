-- Q01
SELECT COUNT(*) AS delivered_orders FROM orders;

-- Q02
SELECT city, ROUND(SUM(net_gmv),2) AS net_gmv_inr,
       RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM post GROUP BY city ORDER BY city_rank;

-- Q03
SELECT 100.0 * SUM(time_band='Night') / COUNT(*) AS night_share_pct FROM post;

-- Q04
SELECT time_band, AVG(gmv) AS aov_inr
FROM post GROUP BY time_band ORDER BY time_band DESC;

-- Q05
SELECT time_band, 100.0 * AVG(on_time) AS on_time_pct
FROM post GROUP BY time_band ORDER BY time_band DESC;

-- Q06
SELECT time_band, COUNT(*) AS orders,
       (SUM(variable_cm) - CASE WHEN time_band='Night'
         THEN (SELECT SUM(fixed_cost) FROM store_nights) ELSE 0 END)
       / COUNT(*) AS cm_per_order_inr
FROM post GROUP BY time_band ORDER BY time_band DESC;

-- Q07
WITH v AS (SELECT city,COUNT(*) n,SUM(variable_cm) cm
            FROM post WHERE time_band='Night' GROUP BY city),
     s AS (SELECT city,SUM(fixed_cost) cost FROM store_nights GROUP BY city)
SELECT v.city,(cm-cost)/n AS night_cm_per_order_inr
FROM v JOIN s USING(city) ORDER BY night_cm_per_order_inr LIMIT 1;

-- Q08
WITH c AS (SELECT customer_id,COUNT(*) n FROM post
           WHERE time_band='Night' GROUP BY customer_id)
SELECT COUNT(*) AS night_customers,SUM(n>=2) AS repeat_customers,
       100.0*AVG(n>=2) AS night_repeat_pct FROM c;

-- Q09
SELECT time_band,100.0*SUM(refund_gmv)/SUM(gmv) AS refund_rate_pct
FROM post GROUP BY time_band ORDER BY time_band DESC;

-- Q10
SELECT COUNT(*)-COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_order_keys;

-- Q11
SELECT COUNT(*) AS raw_utc_rows FROM raw_order_keys
WHERE created_at LIKE '%Z';

-- Q12
WITH user_orders AS (
  SELECT customer_id,COUNT(*) n FROM post WHERE time_band='Night' GROUP BY customer_id
), g AS (
  SELECT a.experiment_group,COUNT(*) AS assigned_users,
         SUM(COALESCE(u.n,0)) AS night_orders,
         AVG(1.0*COALESCE(u.n,0)) AS night_orders_per_user
  FROM assigned_users a LEFT JOIN user_orders u USING(customer_id)
  GROUP BY a.experiment_group
)
SELECT *,100.0*((SELECT night_orders_per_user FROM g WHERE experiment_group='free_delivery')/
              (SELECT night_orders_per_user FROM g WHERE experiment_group='control')-1) AS lift_pct
FROM g ORDER BY experiment_group DESC;

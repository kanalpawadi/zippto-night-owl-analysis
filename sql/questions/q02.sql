-- Q2. Net GMV (GMV - refunds) by city since launch, ranked
-- Refunds are attributed to the original order via order_id.
SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS rnk,
       city,
       round(sum(gmv), 2)           AS gmv,
       round(sum(refund_amount), 2) AS refunds,
       round(sum(net_gmv), 2)       AS net_gmv
FROM f_orders
WHERE since_launch
GROUP BY city
ORDER BY rnk;

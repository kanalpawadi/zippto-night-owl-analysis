-- Q12. Night orders per ASSIGNED user since launch, free_delivery vs control, % lift.
-- Denominator = every assigned user (intention-to-treat), not just those who ordered.
WITH g AS (
    SELECT e.experiment_group,
           count(DISTINCT e.customer_id) AS assigned_users,
           count(f.order_id)             AS night_orders
    FROM experiment_assignment e
    LEFT JOIN f_orders f
           ON f.customer_id = e.customer_id AND f.since_launch AND f.is_night
    GROUP BY e.experiment_group
)
SELECT experiment_group, assigned_users, night_orders,
       round(night_orders * 1.0 / assigned_users, 4) AS night_orders_per_user,
       round(100.0 * (night_orders * 1.0 / assigned_users)
             / max(CASE WHEN experiment_group = 'control' THEN night_orders * 1.0 / assigned_users END) OVER () - 100, 2)
             AS lift_vs_control_pct
FROM g
ORDER BY experiment_group DESC;

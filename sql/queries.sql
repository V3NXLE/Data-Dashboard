-- name: kpis
SELECT COUNT(*)                                            AS jobs,
       SUM(j.quantity)                                     AS units,
       100.0 * SUM(j.defects) / SUM(j.quantity)            AS defect_pct,
       100.0 * SUM(s.status = 'Shipped' AND s.shipped_date > s.due_date)
             / SUM(s.status = 'Shipped')                   AS late_pct,
       SUM(s.status = 'Pending')                           AS pending
FROM jobs j JOIN shipments s USING (job_id);

-- name: defects_by_wear
SELECT MIN(holes_before_job / 200, 7) * 200                AS wear_from,
       SUM(quantity)                                       AS units,
       100.0 * SUM(defects) / SUM(quantity)                AS defect_pct
FROM jobs GROUP BY wear_from ORDER BY wear_from;

-- name: defects_by_month
SELECT CAST(strftime('%m', date_made) AS INTEGER)          AS month,
       CASE WHEN machine_id = 'M05' THEN 'M05' ELSE 'Other machines' END AS grp,
       100.0 * SUM(defects) / SUM(quantity)                AS defect_pct
FROM jobs GROUP BY month, grp ORDER BY month;

-- name: defects_by_machine
SELECT machine_id, SUM(quantity) AS units,
       100.0 * SUM(defects) / SUM(quantity)                AS defect_pct,
       100.0 * SUM(quantity * (item_type = 'C')) / SUM(quantity) AS item_c_pct
FROM jobs GROUP BY machine_id ORDER BY defect_pct DESC;

-- name: late_reasons
SELECT s.delay_reason, COUNT(*) AS late_jobs,
       AVG(julianday(s.shipped_date) - julianday(s.due_date)) AS avg_days_late
FROM shipments s JOIN jobs j USING (job_id)
WHERE s.status = 'Shipped' AND s.shipped_date > s.due_date
GROUP BY s.delay_reason ORDER BY late_jobs DESC;

-- name: machine_usage
SELECT machine_id,
       100.0 * SUM(hours_running) / SUM(hours_running + hours_idle + hours_down) AS running,
       100.0 * SUM(hours_idle)    / SUM(hours_running + hours_idle + hours_down) AS idle,
       100.0 * SUM(hours_down)    / SUM(hours_running + hours_idle + hours_down) AS down
FROM machine_log GROUP BY machine_id ORDER BY machine_id;

-- name: tool_life
SELECT COUNT(*) AS bits, AVG(holes_drilled) AS avg_holes,
       100.0 * AVG(holes_drilled > 1000) AS pct_over_1000
FROM tools WHERE date_replaced IS NOT NULL;

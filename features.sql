WITH history AS (
    SELECT a.application_id, count(t.amount) AS observations,
           sum(t.amount) FILTER (WHERE t.amount > 0) AS inflow,
           -sum(t.amount) FILTER (WHERE t.amount < 0) AS outflow
    FROM applications a LEFT JOIN transactions t
      ON t.application_id=a.application_id
      AND t.event_at >= a.applied_at - INTERVAL 90 DAY
      AND t.event_at <= a.applied_at AND t.available_at <= a.applied_at
    GROUP BY a.application_id
), settlement AS (
    SELECT a.application_id,
           sum(r.amount) FILTER (WHERE r.event_at <= a.applied_at + INTERVAL 90 DAY
             AND r.available_at <= a.applied_at + INTERVAL 94 DAY) AS paid
    FROM applications a LEFT JOIN repayments r USING (application_id)
    GROUP BY a.application_id
)
SELECT a.*, p.gc_id, g.segment, b.trade, h.observations,
       coalesce(h.inflow,0)/a.principal AS inflow_ratio,
       coalesce(h.outflow,0)/greatest(coalesce(h.inflow,0),1) AS cost_ratio,
       a.applied_at + INTERVAL 94 DAY AS label_at,
       CASE WHEN a.applied_at + INTERVAL 94 DAY <= getvariable('cutoff')
            THEN CAST(coalesce(s.paid,0) < a.principal AS INTEGER) END AS bad
FROM applications a JOIN borrowers b USING (borrower_id)
JOIN projects p USING (project_id) JOIN contractors g USING (gc_id)
JOIN history h USING (application_id) JOIN settlement s USING (application_id)
ORDER BY a.application_id

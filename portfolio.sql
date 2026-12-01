WITH timeline AS (
    SELECT a.application_id, a.principal, a.applied_at, d.month_end,
           CAST(d.month_end AS TIMESTAMP) + INTERVAL 1 DAY AS asof,
           date_diff('month',a.applied_at,d.month_end) AS mob
    FROM applications a
    CROSS JOIN LATERAL (
        SELECT last_day(month_start) AS month_end
        FROM generate_series(date_trunc('month',a.applied_at),
            date_trunc('month',getvariable('cutoff')-INTERVAL 1 DAY), INTERVAL 1 MONTH)
            AS series(month_start)
    ) d
), balances AS (
    SELECT t.*, greatest(t.principal-coalesce(sum(r.amount),0),0) AS balance
    FROM timeline t LEFT JOIN repayments r
      ON r.application_id=t.application_id AND r.event_at<t.asof AND r.available_at<t.asof
    GROUP BY t.application_id,t.principal,t.applied_at,t.month_end,t.asof,t.mob
)
SELECT *, CASE WHEN balance<=0 THEN 'Paid'
              WHEN date_diff('day',applied_at,month_end)<=60 THEN 'Current'
              WHEN date_diff('day',applied_at,month_end)<=89 THEN '1-29'
              WHEN date_diff('day',applied_at,month_end)<=119 THEN '30-59'
              ELSE '60+' END AS state
FROM balances

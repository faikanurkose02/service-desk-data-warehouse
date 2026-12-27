-- SLA denominator: resolved tickets only; open backlog reported separately.
SELECT month_key,team,SUM(tickets) AS tickets,SUM(open_tickets) AS backlog,
       SUM(resolved_tickets) AS resolved,
       ROUND(100.0*SUM(sla_met_count)/NULLIF(SUM(resolved_tickets),0),2) AS sla_pct,
       ROUND(1.0*SUM(total_resolution_minutes)/NULLIF(SUM(resolved_tickets),0),2) AS mean_resolution_minutes,
       ROUND(1.0*SUM(csat_total)/NULLIF(SUM(csat_responses),0),2) AS mean_csat
FROM vw_daily_team GROUP BY month_key,team ORDER BY month_key,team;

# Power BI import and measures
Import outputs/vw_daily_team.csv into Power BI as DailyTeam. Set date_key to Date. Create measures:
```dax
Tickets = SUM(DailyTeam[tickets])
Resolved = SUM(DailyTeam[resolved_tickets])
Open Cases = SUM(DailyTeam[open_tickets])
SLA Met = SUM(DailyTeam[sla_met_count])
SLA Attainment = DIVIDE([SLA Met], [Resolved])
Mean Resolution Minutes = DIVIDE(SUM(DailyTeam[total_resolution_minutes]), [Resolved])
Mean CSAT = DIVIDE(SUM(DailyTeam[csat_total]), SUM(DailyTeam[csat_responses]))
```
Cards: Tickets, Open Cases, SLA Attainment, Mean CSAT. Team SLA bar chart and month backlog chart. Slicers: month_key, team. Validate against outputs/executive_summary.md. Use weighted sums as above rather than averaging pre-computed rates.

For a star-schema report instead, import fact_ticket.csv and dim tables, join each dimension's key to fact_ticket and create measures from the fact. Do not join fact and aggregate together without a defined semantic model.

No PBIX delivered. The offline HTML dashboard works without Power BI; the manual DAX guide has not been executed in Power BI Desktop.

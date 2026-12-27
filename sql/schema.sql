PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS dim_date (
  date_key TEXT PRIMARY KEY, month_key TEXT NOT NULL, calendar_year INTEGER NOT NULL, calendar_month INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_agent (agent_key TEXT PRIMARY KEY, team TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dim_category (category_key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS dim_priority (priority_key TEXT PRIMARY KEY, sla_minutes INTEGER NOT NULL CHECK(sla_minutes>0));
CREATE TABLE IF NOT EXISTS fact_ticket (
  ticket_id TEXT PRIMARY KEY,
  opened_date_key TEXT NOT NULL REFERENCES dim_date(date_key),
  agent_key TEXT NOT NULL REFERENCES dim_agent(agent_key),
  category_key TEXT NOT NULL REFERENCES dim_category(category_key),
  priority_key TEXT NOT NULL REFERENCES dim_priority(priority_key),
  opened_at TEXT NOT NULL, updated_at TEXT NOT NULL, resolved_at TEXT,
  status TEXT NOT NULL CHECK(status IN ('OPEN','RESOLVED')),
  resolution_minutes REAL, sla_met INTEGER CHECK(sla_met IN (0,1)), csat INTEGER CHECK(csat BETWEEN 1 AND 5),
  CHECK((status='OPEN' AND resolution_minutes IS NULL AND sla_met IS NULL AND resolved_at IS NULL AND csat IS NULL)
  OR (status='RESOLVED' AND resolution_minutes>=0 AND sla_met IS NOT NULL AND resolved_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ix_ticket_date ON fact_ticket(opened_date_key);
CREATE INDEX IF NOT EXISTS ix_ticket_agent ON fact_ticket(agent_key);
CREATE TABLE IF NOT EXISTS etl_run(
  run_id INTEGER PRIMARY KEY AUTOINCREMENT,batch TEXT NOT NULL, loaded INTEGER NOT NULL, skipped INTEGER NOT NULL, rejected INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS etl_reject(
  reject_id INTEGER PRIMARY KEY AUTOINCREMENT,batch TEXT NOT NULL,ticket_id TEXT,reason TEXT NOT NULL
);
CREATE VIEW IF NOT EXISTS vw_daily_team AS
SELECT d.date_key,d.month_key,a.team,
       COUNT(*) AS tickets,
       SUM(CASE WHEN f.status='RESOLVED' THEN 1 ELSE 0 END) AS resolved_tickets,
       SUM(CASE WHEN f.status='OPEN' THEN 1 ELSE 0 END) AS open_tickets,
       SUM(COALESCE(f.sla_met,0)) AS sla_met_count,
       SUM(COALESCE(f.resolution_minutes,0)) AS total_resolution_minutes,
       COUNT(f.csat) AS csat_responses,SUM(COALESCE(f.csat,0)) AS csat_total
FROM fact_ticket f JOIN dim_date d ON d.date_key=f.opened_date_key
JOIN dim_agent a ON a.agent_key=f.agent_key GROUP BY d.date_key,d.month_key,a.team;

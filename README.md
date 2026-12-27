Service Desk Data Warehouse & BI

An end-to-end synthetic support reporting pipeline demonstrating ETL, incremental upserts, dimensional modeling, SQL and BI KPI design.

Run
Python 3.11+, standard library only.
```bash
python etl.py
python -m unittest discover -s tests -v
```

Open [outputs/dashboard.html](outputs/dashboard.html) in any modern browser. [Executive summary](outputs/executive_summary.md) explains results and caveats. Everything runs offline; source batches are seeded synthetic data.

Repository
- data/ — two CSV snapshots including updates, stale records and invalid records
- sql/schema.sql — working SQLite star schema and aggregate view
- sql/postgresql_schema.sql — PostgreSQL adaptation (not executed here)
- sql/reporting.sql — reporting SQL
- etl.py — validation, incremental load, reject handling and output generation
- outputs/ — SQLite warehouse, exported facts/dimensions, run audit, reports and dashboard
- [Data model and KPI definitions](docs/model.md)
- [Power BI import guide and DAX](docs/power_bi.md)
- tests/ — idempotency, stale-update protection, aggregate reconciliation and quality

Analyst decisions
Choose one current-state record per ticket, calculate SLA only on resolved tickets and expose open backlog separately. Reprocessing a batch does not increase fact counts. Operational logs remain append-only. This is an illustrative portfolio project, not an actual service desk or production deployment.

Portfolio provenance
AI-assisted educational case study. Review the code, assumptions, and results before presenting it. No claim of client work or real deployment is made.

Optional dashboard logic test (Node.js): `node tests/dashboard_check.cjs`. Tests run against a mocked DOM, not a rendered browser.

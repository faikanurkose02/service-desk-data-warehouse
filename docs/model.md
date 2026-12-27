# Data warehouse design

**Grain:** one current-state record per support ticket. This is an accumulating snapshot-style current-state fact, not a history of every status change. Newer source timestamps overwrite existing facts; older/equal versions are skipped. A separate event fact would be required for historical as-of backlog.

```mermaid
flowchart LR
  A[Batch 01 CSV] --> C[Validate and reconcile]
  B[Batch 02 CSV] --> C
  C --> D[Reject log]
  C --> E[Load dimensions]
  E --> F[Upsert fact ticket]
  F --> G[Daily team aggregate view]
  G --> H[Reporting and dashboard]
```

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_TICKET : opened_on
    DIM_AGENT ||--o{ FACT_TICKET : assigned_to
    DIM_CATEGORY ||--o{ FACT_TICKET : grouped_by
    DIM_PRIORITY ||--o{ FACT_TICKET : targets
    FACT_TICKET {
      text ticket_id PK
      text opened_date_key FK
      text agent_key FK
      text category_key FK
      text priority_key FK
      text status
      real resolution_minutes
      integer sla_met
      integer csat
    }
```

| KPI | Definition | Caveat |
|---|---|---|
| Ticket count | Count of current unique tickets | Opening-date cohort |
| Open cases | Status OPEN | Current state, not historical backlog |
| SLA attainment | SLA-met resolved tickets / all resolved tickets | Open overdue cases excluded |
| Mean resolution | Sum of elapsed calendar minutes / resolved tickets | Business hours not modeled |
| CSAT | Sum of observed 1–5 scores / response count | Missing responses excluded |

## Data quality and operational considerations
Dimension lookup, chronological validation, status consistency, primary-key uniqueness, fact/dimension referential checks, audit counts and stale-version handling. Batch processing is transactional. Rows with malformed fields are quarantined. Replays do not duplicate facts; operational reject/audit logs intentionally retain each run. Same-timestamp conflicting payloads are skipped by convention; production should quarantine such collisions and use source sequence numbers.

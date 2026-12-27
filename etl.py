"""Synthetic service desk star schema ETL; ticket grain is current state, one row per ticket."""
from pathlib import Path
from datetime import datetime,timedelta
import csv, random, sqlite3, json, collections
ROOT=Path(__file__).resolve().parent
TEAMS={'A01':'Support','A02':'Support','A03':'Support','A04':'Technical','A05':'Technical','A06':'Billing','A07':'Billing'}
TARGETS={'P1':120,'P2':480,'P3':1440}
CATEGORIES=['Access','Billing','Configuration','General']
FIELDS=['ticket_id','agent','category','priority','opened_at','updated_at','resolved_at','status','csat']

def csv_write(path,rows,fields=None):
    rows=list(rows)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)

def iso(t):return t.isoformat(timespec='seconds')
def generate():
    rng=random.Random(87)
    def ticket(i,start,span):
        opened=start+timedelta(minutes=rng.randrange(span*1440));priority=rng.choices(list(TARGETS),[10,40,50])[0]
        agent=rng.choice(list(TEAMS));category=rng.choice(CATEGORIES)
        resolved=rng.random()<.74
        duration=int(TARGETS[priority]*rng.uniform(.15,1.65))
        end=opened+timedelta(minutes=duration)
        updated=end if resolved else opened
        csat=rng.choices([1,2,3,4,5],[3,7,20,40,30])[0] if resolved and rng.random()<.65 else ''
        return dict(ticket_id=f'T{i:05}',agent=agent,category=category,priority=priority,opened_at=iso(opened),updated_at=iso(updated),resolved_at=iso(end) if resolved else '',status='RESOLVED' if resolved else 'OPEN',csat=csat)
    first=[ticket(i,datetime(2026,1,1),70) for i in range(1,1201)]
    updates=[]
    candidate=[r for r in first if r['status']=='OPEN'][:150]
    for r in candidate:
        end=datetime(2026,3,15)+timedelta(minutes=rng.randrange(1440))
        updates.append(dict(r,updated_at=iso(end),resolved_at=iso(end),status='RESOLVED',csat=rng.randrange(2,6)))
    second=updates+[ticket(i,datetime(2026,3,16),12) for i in range(1201,1321)]
    second += [dict(first[0]),dict(first[1],ticket_id='INVALID1',priority='P9'),dict(first[2],ticket_id='INVALID2',opened_at='not-a-date')]
    return first,second

def connect(path):
    con=sqlite3.connect(path);con.row_factory=sqlite3.Row
    con.executescript((ROOT/'sql/schema.sql').read_text())
    with con:
        con.executemany('INSERT OR IGNORE INTO dim_agent VALUES (?,?)',TEAMS.items())
        con.executemany('INSERT OR IGNORE INTO dim_category VALUES (?)',[(c,) for c in CATEGORIES])
        con.executemany('INSERT OR IGNORE INTO dim_priority VALUES (?,?)',TARGETS.items())
    return con

def validate(r):
    if not r['ticket_id'] or r['agent'] not in TEAMS or r['priority'] not in TARGETS or r['category'] not in CATEGORIES:
        raise ValueError('invalid ticket or dimension')
    opened=datetime.fromisoformat(r['opened_at']);updated=datetime.fromisoformat(r['updated_at'])
    resolved=datetime.fromisoformat(r['resolved_at']) if r['resolved_at'] else None
    if any(t is not None and t.tzinfo is not None for t in (opened,updated,resolved)):
        raise ValueError('expected naive UTC timestamp')
    if updated<opened or (resolved and not opened<=resolved<=updated):raise ValueError('invalid timestamp order')
    if r['status'] not in ('OPEN','RESOLVED') or (r['status']=='RESOLVED')!=(resolved is not None):raise ValueError('inconsistent status')
    minutes=(resolved-opened).total_seconds()/60 if resolved else None
    sla=int(minutes<=TARGETS[r['priority']]) if minutes is not None else None
    csat=int(r['csat']) if r['csat']!='' else None
    if csat is not None and (not 1<=csat<=5 or not resolved):raise ValueError('invalid CSAT')
    return (r['ticket_id'],opened.date().isoformat(),r['agent'],r['category'],r['priority'],iso(opened),iso(updated),
            iso(resolved) if resolved else None,r['status'],minutes,sla,csat)

def load(con,rows,batch):
    loaded=skipped=rejected=0
    with con:
        for r in rows:
            try:
                v=validate(r)
                old=con.execute('SELECT updated_at,opened_at FROM fact_ticket WHERE ticket_id=?',(v[0],)).fetchone()
                if old and old['opened_at']!=v[5]:raise ValueError('opened_at cannot change')
                if old and old['updated_at']>=v[6]:skipped+=1;continue
                d=datetime.fromisoformat(v[1])
                con.execute('INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?)',(v[1],v[1][:7],d.year,d.month))
                con.execute('''INSERT INTO fact_ticket VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(ticket_id) DO UPDATE SET agent_key=excluded.agent_key,category_key=excluded.category_key,
                    priority_key=excluded.priority_key,updated_at=excluded.updated_at,resolved_at=excluded.resolved_at,
                    status=excluded.status,resolution_minutes=excluded.resolution_minutes,sla_met=excluded.sla_met,csat=excluded.csat''',v)
                loaded+=1
            except (KeyError,TypeError,ValueError) as e:
                rejected+=1;con.execute('INSERT INTO etl_reject(batch,ticket_id,reason) VALUES (?,?,?)',(batch,r.get('ticket_id',''),str(e)))
        con.execute('INSERT INTO etl_run(batch,loaded,skipped,rejected) VALUES (?,?,?,?)',(batch,loaded,skipped,rejected))
    return loaded,skipped,rejected

def export(con):
    out=ROOT/'outputs'
    query=(ROOT/'sql/reporting.sql').read_text()
    monthly=[dict(r) for r in con.execute(query)]
    csv_write(out/'monthly_team.csv',monthly)
    for table in ['fact_ticket','dim_date','dim_agent','dim_category','dim_priority','etl_run','etl_reject','vw_daily_team']:
        csv_write(out/f'{table}.csv',[dict(r) for r in con.execute(f'SELECT * FROM {table}')])
    compact=[dict(r) for r in con.execute('SELECT * FROM vw_daily_team ORDER BY date_key,team')]
    (out/'dashboard.html').write_text((ROOT/'docs/dashboard_template.html').read_text().replace('__DATA__',json.dumps(compact)))
    k=con.execute('''SELECT COUNT(*) AS n, SUM(status='OPEN') AS backlog,SUM(status='RESOLVED') AS resolved,
                       AVG(sla_met) AS sla,AVG(resolution_minutes) AS resolution,AVG(csat) AS csat,COUNT(csat) AS surveys FROM fact_ticket''').fetchone()
    team=con.execute('''SELECT a.team,AVG(f.sla_met) AS sla FROM fact_ticket f JOIN dim_agent a ON a.agent_key=f.agent_key GROUP BY a.team ORDER BY sla LIMIT 1''').fetchone()
    (out/'executive_summary.md').write_text(f"""# Service desk performance
Warehouse snapshot from two synthetic source batches.
- Unique tickets: {k['n']:,}; resolved: {k['resolved']:,}; open: {k['backlog']:,}.
- Resolved-ticket SLA attainment: {k['sla']:.1%}; mean resolution: {k['resolution']:.1f} minutes.
- CSAT: {k['csat']:.2f}/5 from {k['surveys']} responses.
- Lowest resolved-ticket SLA by team: {team['team']} ({team['sla']:.1%}).

## Interpretation
Review the lowest-SLA team's priority mix and aged backlog before drawing staffing conclusions. Long-lived open cases are deliberately resolved in the second batch, which can lower the overall SLA. The sample is synthetic; CSAT response bias and the absence of staffing/demand data prevent causal interpretation.

## Metric caveats
Resolved-only SLA is not total SLA compliance. Open cases may already be overdue and should be monitored separately using a defined as-of time. Resolution time uses elapsed calendar minutes, not business hours. Opened-date cohorts show the current state of tickets originally opened in each period, not historic snapshots.
""")

def main():
    first,second=generate()
    for name,rows in [('tickets_batch_01.csv',first),('tickets_batch_02.csv',second)]:
        csv_write(ROOT/'data'/name,rows,FIELDS)
    db=ROOT/'outputs/warehouse.sqlite'
    db.unlink(missing_ok=True)
    con=connect(db)
    try:
        for file in sorted((ROOT/'data').glob('tickets_batch_*.csv')):
            with file.open() as f: print(file.name,load(con,csv.DictReader(f),file.name))
        export(con)
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    finally:con.close()
if __name__=='__main__':main()

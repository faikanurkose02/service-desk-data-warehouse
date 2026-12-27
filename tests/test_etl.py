import unittest
from etl import generate,connect,load
class Tests(unittest.TestCase):
    def setUp(self):self.con=connect(':memory:');self.a,self.b=generate()
    def tearDown(self):self.con.close()
    def test_incremental_and_idempotent(self):
        self.assertEqual(load(self.con,self.a,'A'),(1200,0,0))
        self.assertEqual(load(self.con,self.b,'B'),(270,1,2))
        self.assertEqual(load(self.con,self.b,'B-retry'),(0,271,2))
        self.assertEqual(self.con.execute('SELECT COUNT(*) FROM fact_ticket').fetchone()[0],1320)
    def test_newer_version_wins(self):
        load(self.con,self.a,'A');load(self.con,self.b,'B')
        key=self.b[0]['ticket_id']
        load(self.con,self.a,'stale')
        self.assertEqual(self.con.execute('SELECT status FROM fact_ticket WHERE ticket_id=?',(key,)).fetchone()[0],'RESOLVED')
    def test_aggregate_reconciliation(self):
        load(self.con,self.a,'A');load(self.con,self.b,'B')
        n=self.con.execute('SELECT COUNT(*) FROM fact_ticket').fetchone()[0]
        sums=self.con.execute('SELECT SUM(tickets),SUM(resolved_tickets),SUM(open_tickets) FROM vw_daily_team').fetchone()
        self.assertEqual(sums[0],n);self.assertEqual(sums[1]+sums[2],n)
        self.assertEqual(self.con.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_quality(self):
        load(self.con,self.a,'A');load(self.con,self.b,'B')
        self.assertEqual(self.con.execute('SELECT COUNT(*) FROM etl_reject').fetchone()[0],2)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM fact_ticket WHERE status='OPEN' AND sla_met IS NOT NULL").fetchone()[0],0)
if __name__=='__main__':unittest.main()

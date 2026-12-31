"""PostgreSQL reporting tests. No persistent dataset or installed views required."""
from decimal import Decimal as D
from uuid import uuid4

import pytest
from psycopg import sql

from scripts.phase1 import connect
from scripts.phase3 import install
from src.revintel.data_generation.population import generate
from src.revintel.etl.pipeline import ingest, statement


@pytest.fixture(scope="module")
def report():
    # Rebuild the full source in isolation so a stale local snapshot cannot mask regressions.
    with connect() as conn:
        conn.autocommit = True
        with conn.transaction(force_rollback=True):
            source, target = "phase2_" + uuid4().hex, "analytics_" + uuid4().hex
            ingest(conn, generate(), source)
            install(conn, source, target)
            install(conn, source, target)
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, {}").format(
                sql.Identifier(target), sql.Identifier(source)))
            yield conn


def test_independent_financial_controls(report):
    assert report.execute("""
        SELECT claims,billed,confirmed,estimated,patient_due,payer_due,gross,reversals,
               net,difference,outstanding,awaiting_count,awaiting_first
        FROM executive
    """).fetchone() == (
        50000,D("80048705.90"),D("44157349.21"),D("3990366.44"),D("6167810.20"),
        D("37989539.01"),D("37670654.28"),D("-1308319.18"),D("36362335.10"),
        D("1627203.91"),D("1627203.91"),1459,D("1196934.37"))
    assert report.execute("""
        SELECT count(*),count(DISTINCT claim_id),sum(net),sum(billed) FROM claim_detail
    """).fetchone() == report.execute("""
        SELECT count(*),count(DISTINCT id),(SELECT sum(amount) FROM payments),
               (SELECT sum(charge) FROM lines) FROM claims
    """).fetchone()


def test_every_claim_and_child_grain(report):
    assert report.execute("""
        WITH source AS (
            SELECT c.id, c.confirmed-c.patient_due AS due,
                   (SELECT sum(charge) FROM lines WHERE claim=c.id) AS charges,
                   (SELECT count(*) FROM denials WHERE claim=c.id) AS reasons,
                   coalesce((SELECT sum(amount) FROM payments WHERE claim=c.id),0) AS paid
            FROM claims c
        )
        SELECT count(*) FROM source s FULL JOIN claim_detail d ON s.id=d.claim_id
        WHERE (s.id,s.due,s.charges,s.reasons,s.paid)
              IS DISTINCT FROM (d.claim_id,d.payer_due,d.billed,d.reason_count,d.net)
    """).fetchone() == (0,)
    assert report.execute("""
        SELECT sum(affected_claims),sum(multiple_reasons) FROM denial_patterns
    """).fetchone() == (6287,1948)
    assert report.execute("""
        SELECT count(*) FROM claim_detail WHERE reason_count>1
    """).fetchone() == (974,)


def test_rates_appeals_and_turnaround(report):
    assert report.execute("""
        SELECT decided,denied,approved,pending,current_denied,current_approved,current_pending,
               denial_rate=5313::numeric/49210,approval_rate=43897::numeric/49210,
               collection_ratio=36362335.10/37989539.01,
               appeals,overturned,upheld,pending_appeals,filing_rate=3566::numeric/5313,
               success_rate=1889::numeric/3434,
               mean_resolution_days=(SELECT avg(resolved-filed) FROM appeals),
               post_appeal_net=(SELECT sum(p.amount) FROM appeals a JOIN denials d ON d.id=a.denial
                   JOIN payments p ON p.claim=d.claim WHERE a.outcome='overturned' AND p.posted>=a.resolved)
        FROM executive
    """).fetchone() == (49210,5313,43897,790,3424,45786,790,True,True,True,
                         3566,1889,1545,132,True,True,True,True)


def test_subtotals_and_ranks(report):
    actual = report.execute("""
        SELECT scope,sum(claims),sum(net),sum(outstanding),sum(denied),sum(appeals),
               sum(billed),sum(estimated),sum(payer_due)
        FROM scorecard GROUP BY scope
    """).fetchall()
    assert {scope for scope,*_ in actual} == {
        "executive","payer","department","month","quarter","payer month"}
    assert len({tuple(values) for _,*values in actual}) == 1
    assert set(report.execute("""
        SELECT coalesce(payer,department) FROM performance WHERE balance_rank=1
    """)) == {("Cedar",),("Surgery",)}


def test_periods_match_postings_and_submissions(report):
    for unit, n in (("month",24),("quarter",8)):
        rows = report.execute("""
            SELECT period,claims,cohort_net,posted_net,posted_change,posted_yoy,rolling_three_net
            FROM trends WHERE unit=%s ORDER BY period
        """, (unit,)).fetchall()
        assert len(rows) == n
        source = dict(report.execute("""
            SELECT date_trunc(%s,posted)::date,sum(amount) FROM payments GROUP BY 1
        """, (unit,)))
        assert {period: paid for period,_,_,paid,*_ in rows} == source
        assert sum(volume for _,volume,*_ in rows) == 50000
        assert sum(net for _,_,net,*_ in rows) == D("36362335.10")
        assert rows[0][4:] == (None,None,None)
        assert rows[-1][4] == rows[-1][3]-rows[-2][3]
        assert rows[-1][5] == rows[-1][3]-rows[-1-n//2][3]
        assert abs(rows[-1][6]*3-sum(row[3] for row in rows[-3:])) < D(".000001")


def test_aging_and_balance_partition(report):
    assert report.execute("SELECT sum(claims),sum(outstanding) FROM ar_aging").fetchone() == (
        6011,D("1627203.91"))
    assert set(report.execute("""
        SELECT balance_class,count(*),sum(outstanding) FROM claim_detail
        WHERE outstanding>0 GROUP BY balance_class
    """)) == {("awaiting first payment",1459,D("1196934.37")),
              ("balance with reversal",183,D("35319.90")),
              ("partially paid",4369,D("394949.64"))}


@pytest.fixture
def edge():
    with connect() as conn, conn.transaction(force_rollback=True):
        source, target = "tiny_" + uuid4().hex, "views_" + uuid4().hex
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(source)))
        conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(source)))
        conn.execute(statement("phase2.sql"))
        conn.execute("""
            INSERT INTO payers VALUES(1,'P');
            INSERT INTO departments VALUES(1,'D');
            INSERT INTO contracts VALUES(1,1,'2024-01-01','2025-12-31',90);
            INSERT INTO providers VALUES(1,1);
            INSERT INTO patients VALUES(1,1);
        """)
        install(conn, source, target)
        yield conn


def test_pending_only_and_undefined_ratios(edge):
    edge.execute("""INSERT INTO claims VALUES(1,1,1,1,'2025-12-31','2025-12-31',NULL,
                    'pending','pending',100,NULL,NULL,NULL)""")
    assert edge.execute("""
        SELECT decided,pending,denial_rate,approval_rate,filing_rate,success_rate,
               collection_ratio,outstanding,mean_payment_days FROM executive
    """).fetchone() == (0,1,None,None,None,None,None,None,None)


def test_boundaries_and_cutoff(edge):
    expected = {0:"0-30",30:"0-30",31:"31-60",60:"31-60",61:"61-90",90:"61-90",
                91:"91-120",120:"91-120",121:"121+"}
    edge.execute("""
        INSERT INTO claims
        SELECT n,1,1,1,day,day,day,'approved','approved',120,100,NULL,10
        FROM (SELECT n,DATE '2025-12-31'-n AS day FROM unnest(%s::int[]) n) s
    """, (list(expected),))
    edge.execute("""INSERT INTO payments VALUES
        (1,30,'2025-12-31',20),(2,30,'2026-01-01',70),(3,31,'2025-12-30',90),
        (4,31,'2025-12-31',-90),(5,31,'2026-01-01',90)""")
    assert dict(edge.execute("SELECT age_days,aging_band FROM claim_detail")) == expected
    assert set(edge.execute("""
        SELECT claim_id,net,outstanding,potential_underpayment,balance_class
        FROM claim_detail WHERE postings>0
    """)) == {(30,20,70,70,"partially paid"),(31,0,90,None,"balance with reversal")}
    assert edge.execute("SELECT sum(posted_net) FROM trends WHERE unit='month'").fetchone() == (20,)


def test_credit_does_not_offset_other_claim(edge):
    edge.execute("""
        INSERT INTO claims SELECT n,1,1,1,'2025-10-01','2025-10-02','2025-10-03',
            'approved','approved',120,100,NULL,10 FROM generate_series(1,2) n;
        INSERT INTO payments VALUES(1,1,'2025-10-04',100)
    """)
    assert edge.execute("SELECT difference,outstanding FROM executive").fetchone() == (80,90)


def test_appeal_cash_is_date_limited(edge):
    edge.execute("""
        INSERT INTO claims VALUES
        (1,1,1,1,'2025-01-01','2025-01-02','2025-01-03','denied','approved',100,90,NULL,0),
        (2,1,1,1,'2025-11-01','2025-11-02','2025-11-03','denied','denied',100,NULL,90,NULL);
        INSERT INTO denials VALUES
        (1,1,'2025-01-03','Coding'), (2,1,'2025-01-03','Eligibility'), (3,2,'2025-11-03','Coding');
        INSERT INTO appeals VALUES
        (1,1,'2025-01-04','2025-01-14','overturned'), (2,3,'2025-11-06',NULL,'pending');
        INSERT INTO payments VALUES
        (1,1,'2025-01-12',10),(2,1,'2025-01-14',80),(3,1,'2025-01-16',-20)
    """)
    assert edge.execute("""
        SELECT appeals,resolved,success_rate,post_appeal_net,net FROM executive
    """).fetchone() == (2,1,1,60,70)
    assert edge.execute("""
        SELECT affected_claims,affected_months,associated_estimate FROM denial_patterns WHERE reason='Coding'
    """).fetchone() == (2,2,90)


def test_zero_payer_liability(edge):
    edge.execute("""INSERT INTO claims VALUES(1,1,1,1,'2025-01-01','2025-01-02','2025-01-03',
                    'approved','approved',100,90,NULL,90)""")
    assert edge.execute("""
        SELECT payer_due,collection_ratio,awaiting_count,outstanding FROM executive
    """).fetchone() == (0,None,0,0)

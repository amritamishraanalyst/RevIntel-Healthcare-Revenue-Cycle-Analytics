"""Real PostgreSQL, independent full delivery, rollback-only schemas and examples."""
from datetime import date, timedelta
from decimal import Decimal as D
from functools import partial
from uuid import uuid4

import psycopg
from psycopg import sql
import pytest

from scripts import phase1, phase3
from src.revintel.data_generation.population import generate
from src.revintel.etl.pipeline import ingest
from src.revintel.recovery import workflow

START = date(2026, 1, 1)
DAY = timedelta(days=1)


@pytest.fixture(scope="module")
def snapshot():
    suffix = uuid4().hex
    source, report, target = (prefix + suffix for prefix in ("phase2_", "report_", "recovery_"))
    with phase1.connect() as conn:
        conn.autocommit = True
        with conn.transaction(force_rollback=True):
            ingest(conn, generate(), source)
            phase3.install(conn, source, report)
            assert workflow.install(conn, target, report, source) == workflow.EXPECTED
            conn.execute(sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(sql.Identifier(target)))
            yield conn, target, report, source


@pytest.fixture
def db(snapshot):
    conn, target, *_ = snapshot
    with conn.transaction(force_rollback=True):
        yield conn


@pytest.fixture
def record(db, snapshot):
    return (partial(workflow.action, db, target=snapshot[1]),
            partial(workflow.receipt, db, target=snapshot[1]))


def test_march_fixture_isolation(db, snapshot):
    march = sql.Identifier("march_" + uuid4().hex)
    db.execute(sql.SQL("CREATE SCHEMA {}").format(march))
    db.execute(sql.SQL("SET LOCAL search_path TO {}").format(march))
    phase1.load(db)
    assert workflow.march_order(db, snapshot[1]) == [("C03", 600), ("C01", 1000)]
    rows = phase1.verify(db)[0]
    assert {r[0]: r[5] for r in rows} == {"C01": 1000, "C02": 0, "C03": None, "C04": None, "C05": 0}
    assert next(r for r in rows if r[0] == "C04")[2] == "Pending"


def test_worklist_reconciles_at_claim_grain(db):
    assert db.execute("""
        SELECT count(*),count(distinct claim_id),sum(outstanding),sum(denied_estimate),
               count(*) FILTER (WHERE category='partially paid'),
               count(*) FILTER (WHERE category='balance with reversal'),
               count(*) FILTER (WHERE category='awaiting first payment'),
               count(*) FILTER (WHERE queue_rank IS NULL OR next_action IS NULL OR explanation IS NULL),
               sum(linked_cash),sum(confirmed_recovery),sum(reviewed_amount)
        FROM worklist_on('2026-01-01')
    """).fetchone() == (9435,9435,D('1627203.91'),D('3990366.44'),4369,183,1459,0,None,None,None)
    assert db.execute("""
        SELECT reason,denied_estimate,potential FROM worklist WHERE claim_id=35
    """).fetchall() == [('Authorization, Eligibility', D('148.20'), None)]
    assert db.execute("SELECT count(*) FROM cases WHERE claim_id=30").fetchone() == (0,)
    assert db.execute("SELECT count(*) FROM worklist_on('2025-12-30')").fetchone() == (0,)


def test_boundaries_and_stable_ranking(db):
    assert db.execute("""
        SELECT priority_code(date '2026-01-01'+n,date '2026-01-01')
        FROM unnest(ARRAY[-1,0,1,7,8,NULL]) n
    """).fetchall() == [(4,), (1,), (1,), (1,), (2,), (3,)]
    expected = db.execute("""
        SELECT claim_id FROM cases ORDER BY
        CASE WHEN deadline IS NULL THEN 3 WHEN deadline<'2026-01-01' THEN 4
             WHEN deadline<='2026-01-08' THEN 1 ELSE 2 END, exposure DESC,claim_id
    """).fetchall()
    assert db.execute("""
        SELECT claim_id FROM worklist_on('2026-01-01') ORDER BY queue_rank
    """).fetchall() == expected
    assert db.execute("""
        SELECT count(*)-count(distinct (priority,exposure)) FROM worklist_on('2026-01-01')
    """).fetchone()[0] > 0
    assert db.execute("SELECT id FROM schedule('deadline',100,1)").fetchall() == expected[:100]


def test_replay_preserves_ownership(db, snapshot, record):
    action, _ = record
    first = ("A",7,START,"lead","team1","assigned","check variance")
    assert action(*first)
    assert action("B",7,START,"lead","team2","assigned","reroute")
    workflow.install(*snapshot)
    assert not action(*first)
    with pytest.raises(ValueError, match="Conflicting"):
        action(*first[:-1],"changed")
    assert db.execute("SELECT owner_name,review_status FROM worklist WHERE claim_id=7").fetchone() == (
        "team2","assigned")
    with pytest.raises(psycopg.errors.UniqueViolation), db.transaction():
        db.execute("INSERT INTO cases SELECT * FROM cases WHERE claim_id=7")
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        db.execute("UPDATE cases SET exposure=1 WHERE claim_id=7")


def test_bad_transitions_and_atomic_rollback(db, record):
    action, _ = record
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        action("start",7,START,"lead","team","assigned","assign")
        action("skip",7,START,"lead","team","closed","skip review")
    assert db.execute("SELECT count(*) FROM actions").fetchone() == (0,)
    action("a",7,START,"lead","team","assigned","assign")
    for day,owner in [(START-DAY,"team"),(START,"other")]:
        with pytest.raises(psycopg.errors.RaiseException):
            action("r",7,day,"team",owner,"reviewed","investigate")
    action("r",7,START,"team","team","reviewed","investigate")
    action("c",7,START,"team","team","closed","final disposition")
    with pytest.raises(psycopg.errors.RaiseException):
        action("reopen",7,START,"lead","team","assigned","new")
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        db.execute("DELETE FROM actions WHERE event_id='c'")


def test_cash_evidence_reversal_and_as_of(db, record):
    action, receipt = record
    key = db.execute("SELECT min(claim_id) FROM cases WHERE potential>=20").fetchone()[0]
    action("a",key,START,"lead","team","assigned","assign")
    action("r",key,START+DAY,"team","team","reviewed","dispute documented variance")
    posting = ("pay",key,"r",START+2*DAY,D("10.00"),"link1","remit")
    assert receipt(*posting)
    assert not receipt(*posting)
    with pytest.raises(ValueError):
        receipt(*posting[:4],D("11"),"link1","remit")
    with pytest.raises(psycopg.errors.UniqueViolation):
        receipt("copy",key,"r",START+2*DAY,D("1"),"link1")
    receipt("other",key,"r",START+2*DAY,D("2"),"link2")
    receipt("void",key,"r",START+3*DAY,D("-10"),"link3",reverses="pay")
    with pytest.raises(psycopg.Error):
        receipt("void2",key,"r",START+4*DAY,D("-10"),"link4",reverses="pay")
    def state(day):
        return db.execute("""
            SELECT review_status,reviewed_amount,linked_cash,confirmed_recovery,queue_rank IS NULL
            FROM worklist_on(%s) WHERE claim_id=%s
        """,(day,key)).fetchone()
    exposure = db.execute("SELECT exposure FROM cases WHERE claim_id=%s",(key,)).fetchone()[0]
    assert state(START-DAY) == ("open",None,None,None,False)
    assert state(START) == ("assigned",None,None,None,False)
    assert state(START+DAY) == ("reviewed",exposure,None,None,True)
    assert state(START+2*DAY) == ("reviewed",exposure,12,10,True)
    assert state(START+3*DAY) == ("reviewed",exposure,2,0,True)


def test_unsupported_or_mislinked_payments(db, record):
    action, receipt = record
    action("a",8,START,"lead","ops","assigned","assign")
    action("r",8,START,"ops","ops","reviewed","payer trace")
    for key,reference,day,amount,proof in [
        (7,"r",1,"1",None),(8,"a",1,"1",None),(8,"r",0,"1",None),
        (8,"r",1,"1.001",None),(8,"r",1,"87",None),(8,"r",1,"1","unsupported"),
    ]:
        with pytest.raises(psycopg.Error):
            receipt("bad",key,reference,START+DAY*day,D(amount),"link",proof)
    receipt("ok",8,"r",START+DAY,D("1"),"trace")
    assert db.execute("SELECT linked_cash,confirmed_recovery FROM worklist WHERE claim_id=8").fetchone() == (1,None)


@pytest.mark.parametrize("policy", ["deadline","oldest","largest"])
def test_strategy_capacity_no_lookahead(db, policy):
    def plan(days):
        return db.execute("""
            SELECT id,reviewed_on FROM schedule(%s,23,%s) ORDER BY reviewed_on,id
        """,(policy,days)).fetchall()
    short, long = plan(4), plan(15)
    assert len(set(key for key,_ in long)) == 345
    assert short == long[:92] == plan(4)
    assert all(sum(day==START+DAY*i for _,day in long)==23 for i in range(15))
    assert db.execute("""
        SELECT count(*),count(distinct claim_id),count(reviewed_on),count(payment_id)-count(distinct payment_id),
               count(*) FILTER (WHERE posted<=reviewed_on OR posted>'2026-01-15' OR reversed_on>'2026-01-15'
                               OR (reversed_on IS NOT NULL AND linked_net<>0))
        FROM scenario(%s,23,15)
    """,(policy,)).fetchone() == (9435,9435,345,0,0)


def test_comparison_and_capacity_bounds(db):
    for inputs in [('other',1,1),('oldest',0,1),('deadline',1,0)]:
        with pytest.raises(psycopg.errors.RaiseException), db.transaction():
            db.execute("SELECT * FROM schedule(%s,%s,%s)",inputs)
    assert db.execute("SELECT count(*) FROM schedule('largest',10000,2)").fetchone()==(9435,)
    assert db.execute("SELECT count(payment_id) FROM scenario('largest',1000,1)").fetchone()==(0,)
    metrics = db.execute("SELECT * FROM compare(100,30)").fetchall()
    assert metrics == [
        ("deadline",3000,2153,D("3089065.17"),D("164206.21"),D("14193.83"),6435),
        ("largest",3000,3738,D("4946429.78"),D("199729.64"),D("4006.05"),6435),
        ("oldest",3000,3765,D("1588381.87"),D("22530.75"),D("8602.51"),6435),
    ]


def test_signed_scenario_evidence(db):
    assert db.execute("""
        SELECT count(*)=count(distinct payment_id),count(reverses)>0,
               sum(signed_usd),sum(signed_usd) FILTER (WHERE confirmation_ref IS NOT NULL),
               count(*) FILTER (WHERE confirmation_ref IS NOT NULL AND settlement_ref IS NULL)
        FROM scenario_cash('deadline',100,30)
    """).fetchone() == (True,True,D('164206.21'),D('14193.83'),0)
    assert db.execute("SELECT count(*) FROM receipts").fetchone() == (0,)


def test_capacity_consumed_and_backdated_replacement_rejected(db, record):
    action, receipt = record
    action("assign",8,START,"lead","ops","assigned","follow up")
    action("review",8,START,"ops","ops","reviewed","trace receipt")
    action("close",8,START,"ops","ops","closed","complete")
    assert db.execute("SELECT count(*) FROM daily_queue(%s,2)", (START,)).fetchone() == (1,)
    assert db.execute("SELECT count(*) FROM daily_queue(%s,2)", (START+DAY,)).fetchone() == (2,)
    receipt("pay",8,"review",START+DAY,D("86.64"),"link")
    receipt("void",8,"review",START+3*DAY,D("-86.64"),"reverse",reverses="pay")
    with pytest.raises(psycopg.errors.RaiseException, match="Out-of-order"):
        receipt("backdated",8,"review",START+2*DAY,D("86.64"),"replacement")
    assert receipt("replacement",8,"review",START+4*DAY,D("86.64"),"replacement")
    assert db.execute("""
        SELECT linked_cash,confirmed_recovery FROM worklist_on(%s) WHERE claim_id=8
    """,(START+3*DAY,)).fetchone() == (0,None)


def test_conflicting_intake_and_source_drift_roll_back(db, snapshot):
    _, target, report, source = snapshot
    with pytest.raises(psycopg.errors.RaiseException, match="Recovery intake differs"), db.transaction():
        other = "delivery_" + uuid4().hex
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(other)))
        db.execute(sql.SQL("""
            CREATE VIEW {}.denials AS
            SELECT claim,occurred,CASE WHEN claim=35 THEN 'different' ELSE reason END AS reason
            FROM {}.denials
        """).format(sql.Identifier(other),sql.Identifier(source)))
        db.execute(sql.SQL("CREATE VIEW {}.claims AS SELECT * FROM {}.claims").format(
            sql.Identifier(other), sql.Identifier(source)))
        workflow.install(db, target, report, other)
    assert db.execute("SELECT reasons FROM cases WHERE claim_id=35").fetchone() == (
        'Authorization, Eligibility',)


def test_snapshot_mismatch_prevents_install(db, snapshot):
    _, target, report, source = snapshot
    with pytest.raises(ValueError, match="December snapshot mismatch"), db.transaction():
        bad = "bad_" + uuid4().hex
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(bad)))
        db.execute(sql.SQL("""
            CREATE VIEW {}.claim_detail AS SELECT * FROM {}.claim_detail WHERE claim_id<>7
        """).format(sql.Identifier(bad), sql.Identifier(report)))
        workflow.install(db, target, bad, source)
    assert db.execute("SELECT count(*) FROM cases").fetchone() == (9435,)


def test_simulation_cannot_see_operational_interventions(db, record):
    action, _ = record
    before = db.execute("SELECT * FROM compare(50,5)").fetchall()
    key = db.execute("SELECT id FROM schedule('deadline',1,1)").fetchone()[0]
    for stage in ("assigned", "reviewed"):
        action(stage,key,START,"lead","team",stage,"separate intervention")
    assert db.execute("SELECT * FROM compare(50,5)").fetchall() == before
    assert db.execute("SELECT claim_id FROM daily_queue(%s,2)", (START,)).fetchone()[0] != key


def test_eligibility_against_original_events(db, snapshot):
    source = sql.Identifier(snapshot[3])
    rows = db.execute(sql.SQL("""
        WITH cash AS (
            SELECT claim, min(posted) FILTER (WHERE amount>0) AS paid,
                   min(posted) FILTER (WHERE amount<0) AS reversed
            FROM {s}.payments WHERE posted<=DATE '2025-12-31' GROUP BY claim
        ), decisions AS (
            SELECT d.claim, min(d.occurred) AS denied,
                   min(a.resolved) FILTER (WHERE a.outcome='overturned') AS overturned
            FROM {s}.denials d LEFT JOIN {s}.appeals a ON a.denial=d.id GROUP BY d.claim
        )
        SELECT k.claim_id, k.eligible_on, k.proposed_deadline, k.deadline, k.notice_ref,
               CASE WHEN c.status='denied' THEN d.denied
                    WHEN p.reversed IS NOT NULL THEN p.reversed
                    WHEN p.paid IS NOT NULL THEN p.paid
                    WHEN c.initial='denied' THEN d.overturned ELSE c.decided END
        FROM cases k JOIN {s}.claims c ON c.id=k.claim_id
        LEFT JOIN cash p ON p.claim=c.id LEFT JOIN decisions d ON d.claim=c.id
    """).format(s=source)).fetchall()
    assert len(rows) == 9435
    rejected = set()
    same_day = 0
    for key, eligible, proposed, deadline, ref, event in rows:
        assert eligible == event < START
        if proposed and proposed < event:
            rejected.add(key)
        same_day += proposed == event
        accepted = proposed is not None and proposed >= event
        assert deadline == (proposed if accepted else None)
        assert ref == (f"SYN-NOTICE-{key}" if accepted else None)
    assert same_day == 13
    assert rejected == {
        760, 989, 1139, 3480, 3568, 4393, 4517, 5176, 5947, 6369, 6926,
        16042, 16644, 16692, 17477, 20129, 23998, 25460, 27309, 28329, 30802,
        31813, 32717, 33274, 34098, 35829, 39064, 39753, 42134, 47208, 47579,
    }
    assert db.execute("""
        SELECT count(*) FROM worklist_on('2026-01-01')
        WHERE claim_id=ANY(%s) AND priority=3
          AND next_action='Obtain dated notice and verify review window'
    """, (list(rejected),)).fetchone() == (31,)
    assert dict(db.execute("""
        SELECT priority,count(*) FROM worklist_on('2026-01-01') GROUP BY priority
    """).fetchall()) == {1: 1193, 2: 5517, 3: 1762, 4: 963}


def test_notice_boundaries_and_missing_evidence(db):
    assert db.execute("""
        SELECT valid_deadline(d-1,d), valid_deadline(d,d), valid_deadline(d+1,d),
               valid_deadline(NULL,d), valid_deadline(d,NULL)
        FROM (VALUES (DATE '2025-12-31')) AS dates(d)
    """).fetchone() == (None, START-DAY, START, None, None)
    assert db.execute("""
        SELECT claim_id, proposed_deadline, eligible_on FROM deadline_audit
        WHERE claim_id IN (27309,5947,20129,16042) ORDER BY claim_id
    """).fetchall() == [
        (5947, START-5*DAY, START-DAY),
        (16042, START-7*DAY, START-6*DAY),
        (20129, START-7*DAY, START-6*DAY),
        (27309, START-7*DAY, START-3*DAY),
    ]


def test_legacy_upgrade_preserves_history_and_rolls_back(db, snapshot):
    _, _, report, source = snapshot
    legacy = "legacy_" + uuid4().hex
    db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(legacy)))
    db.execute(sql.SQL("SET LOCAL search_path TO {}, {}, {}, pg_temp").format(
        *map(sql.Identifier, (legacy, report, source))))
    db.execute("CREATE TEMP TABLE baseline ON COMMIT DROP AS SELECT * FROM claim_detail")
    db.execute((workflow.SQL / "recovery.sql").read_text(encoding="utf8"))
    db.execute("DROP TABLE pg_temp.baseline, pg_temp.intake")
    for stage in ("assigned", "reviewed"):
        workflow.action(db, stage, 6369, START, "lead", "team", stage, "check", target=legacy)
    receipt = partial(workflow.receipt, db, "payment", 6369, "reviewed", START+DAY,
                      D("1.00"), "link", target=legacy)
    assert receipt()

    def history():
        return (db.execute("SELECT 'cases'::regclass::oid").fetchone(),
                db.execute("SELECT * FROM actions ORDER BY sequence_id").fetchall(),
                db.execute("SELECT * FROM receipts").fetchall())

    original = history()
    with db.transaction(force_rollback=True):
        db.execute("ALTER TABLE cases DISABLE TRIGGER protect_cases")
        db.execute("UPDATE cases SET deadline=deadline+1 WHERE claim_id=6369")
        db.execute("ALTER TABLE cases ENABLE TRIGGER protect_cases")
        with pytest.raises(psycopg.errors.RaiseException, match="legacy snapshot"):
            workflow.install(db, legacy, report, source)
        assert history() == original
    with db.transaction(force_rollback=True):
        workflow.install(db, legacy, report, source)
        assert db.execute("SELECT deadline FROM cases WHERE claim_id=6369").fetchone() == (None,)
    assert db.execute("SELECT deadline FROM cases WHERE claim_id=6369").fetchone() == (START-3*DAY,)
    for _ in range(2):
        workflow.install(db, legacy, report, source)
        assert history() == original
        assert not receipt()
        assert db.execute("""
            SELECT deadline, owner_name, review_status, linked_cash
            FROM worklist_on('2026-01-02') WHERE claim_id=6369
        """).fetchone() == (None, "team", "reviewed", D("1.00"))
        with pytest.raises(psycopg.errors.RaiseException), db.transaction():
            db.execute("UPDATE cases SET deadline=NULL WHERE claim_id=6369")


def test_largest_cash_delta_is_unconfirmed(db):
    assert db.execute("""
        SELECT s.claim_id,s.reviewed_on,s.posted,s.linked_net,s.confirmed_net
        FROM scenario('largest',100,30) s JOIN deadline_audit USING (claim_id)
        WHERE disposition='notice before eligibility' AND linked_net>0 ORDER BY s.claim_id
    """).fetchall() == [
        (6369, START+7*DAY, START+20*DAY, D("881.60"), None),
        (47208, START+6*DAY, START+16*DAY, D("965.12"), None),
    ]

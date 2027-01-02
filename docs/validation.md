# Technical validation and limitations

Use the [Windows runbook](runbook.md) for a clean checkout of `main`. The complete suite includes 120 tests against local Python and PostgreSQL 16. The Power BI checks in pytest inspect project files. Live refresh, DAX results and interactions have separate [Desktop evidence](power-bi.md#desktop-validation).

## What to verify

| Layer | Independent check | Expected result |
|---|---|---|
| Environment | Run `python -m pip check` inside the virtual environment and [authenticate from Python](../tests/test_database.py) | Pinned dependencies resolve and the host can query PostgreSQL 16 |
| Source and ETL | Load seed 42 twice and run [source checks](../db/phase2_verify.sql) | 236,040 records, 236,032 accepted, eight rejected payments ($250), zero unexplained dollars |
| Reporting | Compare [source aggregates](../dashboards/powerbi/controls.sql) with the scorecard | Zero differences across six scopes, including 96 payer-months |
| Recovery | Check [chronology](../analytics/sql/chronology.sql) and [policy results](recovery.md) | 31 early notices excluded, 13 same-day notices retained, 28,305 scenario rows across three policies |
| Initial screening | Run [the original SQL audit](../scripts/phase6_audit.py) after scoring | Daily rankings, outcomes and Brier loss agree with the saved predictions |
| Independent panels | Follow the [frozen protocol](phase6-1-protocol.md) and [reproduction steps](phase6-1.md#reproduce) | Source fingerprint and selection match the [lock](phase61-lock.json). The [audit](../scripts/phase61_audit.py) matches 420 allocation groups across seven methods |

## Five-claim reconciliation

As of **31 March 2026**, all five submissions are in March. Amounts below are USD.

| Claim | First decision | Allowed / patient responsibility | Signed payer transactions | Expected routing |
|---|---|---|---|---|
| C01 | Approved | 8,000 / 500 | 4,000; 2,500 | 1,000 underpayment |
| C02 | Approved | 1,000 / 100 | 900 | Zero gap |
| C03 | Denied | 600 **estimated** / 0 | None | Open missing-authorization review; due 3 April |
| C04 | Pending | NULL / NULL | None | Pending; do not infer zero liability |
| C05 | Approved | 500 / 50 | 500; −50 | Zero gap after reversal |

The [fixture](../scripts/phase1_fixture.py) has four decided claims and one initial denial (25%). Confirmed allowances of $9,500 less $650 patient responsibility leave $8,850 expected from payers. The separate $600 estimate stays outside this calculation. Five accepted transactions reconcile to $7,900 less $50 in reversals, or $7,850 net. P06 for unknown C99 remains in quarantine with batch and reason. Its $75 brings signed input to $7,925.

The [regression tests](../tests/test_phase1.py) check original, reversed and shuffled inputs. Raising C01 allowed and patient amounts by $100 each preserves the gap but fails the independent component checks. Replay preserves current claim and review statuses. Conflicts in source fields abort the transaction, including earlier inserts.

## Independent controls

[Source checks](../analytics/sql/acceptance.sql) grouped signed remittances before joining 50,000 claims. The initial rate was 5,313 / 49,210 = 10.80%. Net receipts were $36,362,335.10. Of $1,627,203.91 open, $1,196,934.37 awaited first payment (73.56%). Denied estimates totaled $3,990,366.44. The worklist contained 3,424 denials and 6,011 approved balances. Supported variance was $142,296.36 on 2,204 cases.

The [three policy results](case-study.md) reproduced for January 2026 at 100 reviews per day. The [four held-out model results](denial-risk.md) reproduced at all three capacities. At ten slots, hit counts were 57, 67, 85 and 85 for prevalence, high charge, logistic and forest, respectively. All results are synthetic.

CLI elapsed seconds were 14.40 for generation and first load, 9.77 for replay, 1.03 for views, 1.93 and 1.50 for the two recovery installations, 1.53 for comparison, 35.09 for model evaluation and 0.93 for its SQL audit. These figures include startup. They do not describe production throughput.


## Evidence boundaries

- An isolated Windows checkout with its own virtual environment and PostgreSQL volume reproduced the original prediction CSV and JSON byte for byte. For isolation, set a unique `COMPOSE_PROJECT_NAME` and free `POSTGRES_PORT` before setup. The Desktop project expects port 5433.
- The [follow-up study](phase6-1.md) used 32,658 later synthetic submissions across two seeds. Preserve the original output files. The independent SQL audit checks existing results without rerunning selection.
- Replay scans full snapshots. Interrupted attempts require a subsequent bootstrap and identifiable session ownership. The loader cannot infer the fate of older attempts without owner information.
- The five dashboard previews come from the unfiltered Desktop export. They exclude simulated interventions and model scores. Recent claims have less follow-up. No comparison establishes causal savings or performance in another hospital.

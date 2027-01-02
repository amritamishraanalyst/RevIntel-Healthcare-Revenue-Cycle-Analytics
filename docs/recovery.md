# Recovery management and scheduling

This system creates one investigation case for each currently denied claim or positive approved balance at December 31, 2025. It does not change claims, payments, appeals, the March regression or Power BI. All records and evidence are fictional. Values are USD.

## Run locally

Use the [Windows setup](runbook.md) through SQL reporting, including the March fixture. From the repository root run the following commands in PowerShell.

```powershell
.\.venv\Scripts\python -m scripts.phase5 install
.\.venv\Scripts\python -m scripts.phase5 march
.\.venv\Scripts\python -m scripts.phase5 queue --date 2026-01-01 --capacity 100
.\.venv\Scripts\python -m scripts.phase5 history 15
.\.venv\Scripts\python -m scripts.phase5 demo
.\.venv\Scripts\python -m scripts.phase5 compare --capacity 100 --days 30
Get-Content analytics/sql/recovery_review.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U revintel -d revintel
.\.venv\Scripts\python -m pytest tests -q
```

Installation verifies source totals in a transaction, reads a single temporary copy of SQL reporting claim detail, groups reasons before joining, then checks every intake row on replay. An unexpected change aborts the install. No review history is reset. The installer restores the previous PostgreSQL search path. March uses its own stored claims and the same priority function at March 31, 2026. C03 ($600 estimated, April 3) precedes C01 ($1,000 gap, no deadline). C02 and C05 balance and C04 is pending.

The queue defaults to today's date. Use the explicit January date to reproduce the historical comparison. Dates after the simulated windows can put every known deadline into the expired group. The demo uses a rollback transaction. On fresh intake claim 15 has a $35.91 gap and a synthetic $30.52 supported variance. A $20 receipt on January 3 is fully reversed January 4. Linked and confirmed values go from NULL to $20 to zero. No action or payment rows persist.

## Working a case

1. Select an unreviewed case from the daily queue. Check the category, current status, deadline source, evidence and next action. Unknown deadlines require a notice. Expired deadlines require an exception review.
2. Assign an owner. Reassignment is allowed before review. Record the intervention with its effective date and note. The first review consumes one daily slot and removes the case from the first-review queue.
3. Enter subsequent synthetic payments only with a distinct payment ID, matching review event, claim ID and independent link reference. A confirmation reference additionally requires settlement support. A full reversal references the original payment. Close the review with a disposition. Late payments can arrive after closure.
4. Read history to see adjudication evidence, actions and signed receipts. Recheck linked net after a reversal. Closure does not guarantee payment.

These optional commands **write workflow records** for a previously unused synthetic case. Use the rollback demo for exploration.

```powershell
.\.venv\Scripts\python -m scripts.phase5 action A15 15 2026-01-01 lead variance assigned "Check final remittance"
.\.venv\Scripts\python -m scripts.phase5 action R15 15 2026-01-02 variance variance reviewed "Submit correction against SYN-FINAL-15"
.\.venv\Scripts\python -m scripts.phase5 receipt P15 15 R15 2026-01-05 30.52 TRACE15 --confirmation DECISION15
.\.venv\Scripts\python -m scripts.phase5 action C15 15 2026-01-06 variance variance closed "Supported variance paid"
.\.venv\Scripts\python -m scripts.phase5 history 15
```

The supported writer locks the case, compares the complete payload for a reused event or payment ID and ignores an identical replay. Conflicts fail. PostgreSQL validates dates, one review, matching ownership, signed amount, full reversal and cash limits. Actions and receipts are append-only. Effective dates control the as-of view. Recorded timestamps explain entry time. Late entries can restate effective-date reports. A daily queue is a recommendation with completed reviews subtracted, not a concurrent staff reservation system. Actors and evidence references are supplied by trusted local operators. No external payer verification, user authentication or multi-round reopening is modeled.

## Evidence and scheduling assumptions

The [intake SQL](../analytics/sql/recovery.sql) retains denial dates and distinct reasons, appeal filing and resolution where observed, and the cutoff decision. It adds a versioned synthetic notice and final remittance stream known at cutoff. No contractual timing comes from age. The reproducible draw is the first byte of the MD5 digest of `revintel-v1/stream/claim_id`. Each stream uses a separate label.

- For a notice draw of at least 48, the proposed synthetic review deadline is cutoff plus (draw modulo 52) minus six days. Discard dates before submission. Apply the event check below. Missing notices remain NULL.
- Only partial balances with remittance draw below 128 have a supported amount. It is 50 through 100 percent of the gap, using 50 plus draw modulo 51, rounded to cents. All other potential amounts stay NULL.
- At January 1, 1,193 cases are due today through day seven inclusive. Then come 5,517 later deadlines, 1,762 unknown deadlines and 963 already expired deadlines. Every group orders by exposure descending and numeric claim ID ascending. Known actionable windows take precedence. Missing dates need verification before assuming expiration. Expired cases remain visible. Lower groups can be starved at low capacity.
- Review value is the frozen outstanding balance or the denial estimate, counted once per reviewed claim. Potential and confirmed amounts are separate measures. The original source never acquires simulated cash.

## Deadline eligibility and migration

The original generator checked submission alone. The [chronology check](../analytics/sql/chronology.sql) uses the earliest observed event for the category at December 31. It requires an event from submission through cutoff inclusive. Earlier proposals lose both operational deadline and notice reference. Missing events or proposals also yield NULL and route open cases to notice verification. Same-day notices are valid at day precision. No date is shifted.

| Category | First qualifying evidence | Cases | Early proposals | Example in December 2025 (proposal / event) |
|---|---|---:|---:|---|
| Current denial | Earliest denial decision across reasons, even if later upheld | 3,424 | 1 | 27309, Dec 25 / 29 |
| Awaiting payment | Initial approval or the resolution overturning an initial denial | 1,459 | 21 | 16042, Dec 25 / 26 (overturn) |
| Partial | First positive posting on a claim still partially paid at cutoff | 4,369 | 8 | 5947, Dec 27 / 31 |
| Reversal balance | First negative posting on a claim with reversal history and a positive open balance | 183 | 1 | 20129, Dec 25 / 26 |

These dates establish the earliest signal for the snapshot category. They cannot establish a final shortfall, an episode after each replacement payment, a contractual filing window or when a notice actually arrived. The source validates payment timing against approval. No January action or simulated response can establish December eligibility.

Run the normal install during a quiet period. It takes an exclusive case lock, compares legacy rows against the unchanged generator, adds the eligibility and proposal columns once and updates evidence in place. Only the case update guard is suspended for this update and restored within the transaction. Foreign keys and both operational ledgers remain intact. A constraint checks the derived deadline. Replay compares the entire corrected intake. Conflicts roll back the transaction. Use phase5.deadline_audit to distinguish 7,673 accepted proposals (13 same-day), 1,731 absent notices and 31 rejected dates. All cases have a qualifying event.

## Strategy comparison

Each arm starts with the same 9,435 cases and no prior interventions on January 1, 2026. The default horizon ends January 30 inclusive. Each day admits up to 100 unique first reviews, weekends included. No arrivals. Deadline-aware reclassifies remaining deadlines daily. Oldest uses submission date ascending and largest uses exposure descending. Both break ties by claim ID. No arm sees response flags, future postings, later operator actions or other arms' selections.

A deadline is missed if due within the observation window and still unreviewed at the end of its due date. Late review cannot erase a miss. Already expired and unknown deadlines stay outside the denominator. Of 4,483 deadlines in the window, 2,330 were met by the deadline-aware arm. Backlog counts cases without first review, including expired and undated cases.

The [simulation](../analytics/sql/strategies.sql) assigns one intervention per selection. Approved cases reviewed before or on a known deadline, or with no known deadline, receive hypothetical linked cash when the response draw is below 128. Cash equals supported potential where available or half the open balance rounded to cents. Denied cases have no modeled approval path in this short window. A receipt posts one to 14 days later (one plus lag modulo 14). A void draw below 26 reverses it three days later. Ignore events after the observation window. Only settlement-supported receipts with confirmation draw below 192 also carry simulated confirmation evidence. Voids undo both kinds of cash. Scenario identifiers are scoped to policy, capacity and horizon. Never append alternative arms as actual transactions.

| Strategy | Reviewed | Missed | Exposure reviewed | Linked net | Confirmed net | Backlog |
|---|---:|---:|---:|---:|---:|---:|
| Deadline-aware | 3,000 | 2,153 | $3,089,065.17 | $164,206.21 | $14,193.83 | 6,435 |
| Oldest | 3,000 | 3,765 | $1,588,381.87 | $22,530.75 | $8,602.51 | 6,435 |
| Largest | 3,000 | 3,738 | $4,946,429.78 | $199,729.64 | $4,006.05 | 6,435 |

Compared with commit 26f4c3b, all 31 rejected dates moved from expired to unknown. None was due in January. Review dates, misses and confirmed totals stayed constant across the three arms. Only largest-first linked net changed, from $197,882.92 to $199,729.64 (+$1,846.72). The unchanged response rule permits undated reviews. Claim 47208 added $965.12 on January 17 and 6369 added $881.60 on January 21. Neither had confirmation. The simulation assumes an unknown window can still produce a response, while operators must verify it.

Deadline-aware missed 1,585 fewer deadlines than largest. Largest produced $35,523.43 more simulated linked cash. The response assumptions favor timely reviews and exclude denial cash. The results measure this scenario only. They cannot establish incremental recovery or predict real payer behavior.

## Examples and verification

- Rank 1, Cedar Surgery 46855, $14,476.80 estimated. January 3 notice. Verify eligibility and appeal documents.
- Rank 2, Elm Surgery 3791, $10,210.20 estimated. January 8 is inside the seven-day boundary. Its amount breaks the tie ahead of smaller cases due earlier in the same band.
- Rank 96, Cedar Surgery 7377, $1,630.72 open. January 3 notice. Submit the $1,027.35 documented synthetic variance for correction.

PostgreSQL and an independent Python calculation from SQL reporting matched selection dates, missed flags, reviewed amounts, signed linked cash and confirmation totals across all 28,305 arm-case rows. The deadline scenario reconciled 475 distinct signed posting IDs. The persistent operational ledger remained empty during acceptance.

On local PostgreSQL 16, three warm EXPLAIN ANALYZE runs on all 9,435 cases returned 42.560, 39.631 and 36.047 ms. The daily 100-row queue took 31.791, 34.542 and 38.162 ms. The three-arm comparison took 1,138.992, 1,280.435 and 1,060.567 ms. These are server execution times with empty operational history, measured while the regression suite ran, excluding transport and UI. Reproduce with [review queries](../analytics/sql/recovery_review.sql).

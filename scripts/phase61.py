"""Two-stage synthetic follow-up with a frozen development manifest."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from threadpoolctl import threadpool_limits

from scripts.phase1 import ROOT, connect
from src.revintel.ml.followup import FINAL, mature, panel
from src.revintel.ml.selection import baseline, develop, refit, select

OUTPUT = ROOT / "data" / "processed"
PLAN = OUTPUT / "phase61-plan.json"
FINAL_FILE = OUTPUT / "phase61.json"


def fingerprint():
    files = [ROOT / "docs/phase6-1-protocol.md", ROOT / "requirements.txt",
             ROOT / "src/revintel/data_generation/population.py", Path(__file__)]
    files.extend(sorted((ROOT / "src/revintel/ml").glob("*.py")))
    return sha256("\n".join(p.read_text(encoding="utf8") for p in files).encode()).hexdigest()


def lock_summary(plan):
    return dict(source=plan["source"], selection=plan["selection"],
                thresholds={n: round(plan["validation"][n]["cutoff"], 9)
                            for n in plan["selection"]["policies"]})


def verify(plan):
    published = json.loads((ROOT / "docs/phase61-lock.json").read_text(encoding="utf8"))
    if published != lock_summary(plan):
        raise ValueError("Selection changed since freeze")
    locked = plan["selection"]
    if (plan["source"] != fingerprint()
            or any(locked[k] != v for k, v in select(plan["validation"]).items())):
        raise ValueError("Development manifest mismatch")


def final_rows():
    return [r for seed in FINAL for r in mature(panel(seed, 2027), date(2028, 1, 1),
                                                date(2028, 8, 31), date(2028, 12, 31))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["develop", "final"])
    stage = parser.parse_args().stage
    OUTPUT.mkdir(exist_ok=True, parents=True)
    if FINAL_FILE.exists():
        raise FileExistsError("Completed evaluation exists. Use the saved evidence.")
    with connect() as conn, threadpool_limits(1):
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL search_path TO phase2_s42_n50000, pg_temp")
        original = baseline(conn)
        if stage == "develop":
            plan = dict(develop(original), source=fingerprint())
            print(plan["selection"])
            PLAN.write_text(json.dumps(plan, allow_nan=False, indent=2), encoding="utf8")
            return
        from scripts.followup_review import evaluate
        plan = json.loads(PLAN.read_text(encoding="utf8"))
        verify(plan)
        models = refit(original, plan)
        with FINAL_FILE.open("x", encoding="utf8") as out:
            result = evaluate(models, final_rows(), plan, OUTPUT)
            json.dump(result, out, allow_nan=False, indent=2)


if __name__ == "__main__":
    main()

"""Run with python -m scripts.phase6 [--validation-only]. No database writes."""
import argparse
import csv
from importlib.metadata import version
import json
import platform

from threadpoolctl import threadpool_limits

from scripts.phase1 import ROOT, connect
from src.revintel.ml.models import SEED, tune
from src.revintel.ml.review import review
from src.revintel.ml.source import TRAIN, VALID, TEST, read

OUTPUT = ROOT / "data" / "processed"


def run(conn, validation_only=False):
    train, valid = read(conn, TRAIN), read(conn, VALID)
    models, report = tune(train, valid)
    report.update(seed=SEED, python=platform.python_version(),
                  versions={n: version(n) for n in ("scikit-learn", "numpy", "scipy")})
    if validation_only:
        return report, None
    test = read(conn, TEST)
    if (set(train.ids) & set(valid.ids) or set(test.ids) & (set(train.ids) | set(valid.ids))
            or max(train.decided) >= min(valid.days) or max(valid.decided) >= min(test.days)):
        raise ValueError("Split overlap or look-ahead")
    diagnostics, scores = review(train, test, models, report["winner"])
    report.update(diagnostics)
    report["patient_overlap"] = {
        name: len(set(a.patients) & set(b.patients))
        for name, a, b in (("train_valid", train, valid), ("train_test", train, test),
                           ("valid_test", valid, test))}
    return report, (test, scores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation-only", action="store_true")
    args = parser.parse_args()
    with connect() as conn, threadpool_limits(limits=1):
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL search_path TO phase2_s42_n50000, pg_temp")
        report, output = run(conn, args.validation_only)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / ("phase6_validation.json" if args.validation_only else "phase6.json")
    path.write_text(json.dumps(report, allow_nan=False, indent=2), encoding="utf8")
    if output:
        test, scores = output
        with (OUTPUT / "phase6_scores.csv").open("w", newline="", encoding="utf8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["claim", "submitted", *scores])
            writer.writerows(zip(test.ids, test.days, *scores.values(), strict=True))
    print("Validation selection", report["winner"])
    for name, stats in report.get("test", report["validation"]).items():
        print(name, "ROC", stats["roc"], "AP", stats["ap"], "Brier", stats["brier"],
              "TP at 10/day", stats["capacity"][10]["tp"])


if __name__ == "__main__":
    main()

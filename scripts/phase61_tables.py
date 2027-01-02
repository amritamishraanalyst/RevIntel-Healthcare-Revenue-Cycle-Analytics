"""Publish aggregate tables only. No individual predictions or fitted models."""
import json

from scripts.phase61_audit import ROOT, OUTPUT


def pct(x):
    return f"{x:.2%}" if x is not None else "undefined"


def tables(report, plan):
    yield "# Follow-up evidence tables"
    yield "\nAll values refer to synthetic panels. [Study and definitions](phase6-1.md)"
    yield "\n## Forward validation only"
    yield "\n12,464 drafts, 1,409 denials. Stepwise average precision (AP). Hits at ten slots."
    yield "\n| Candidate | Hits | ROC-AUC | AP | Brier | Cutoff |"
    yield "|---|---:|---:|---:|---:|---:|"
    for name, s in plan["validation"].items():
        yield (f'| {name} | {s["hits"]} | {s["roc"]:.4f} | {s["ap"]:.4f} | '
               f'{s["brier"]:.6f} | {s["cutoff"]:.6f} |')
    yield "\n## Locked classification results"
    yield "\nRates use each model's frozen cutoff. The confusion counts are TN, FP, FN, TP."
    yield "\n| Model | Accuracy | Precision | Recall | F1 | ROC | AP | Brier | Counts |"
    yield "|---|---:|---:|---:|---:|---:|---:|---:|---|"
    for name, s in report["results"].items():
        c = s["classification"]
        counts = " / ".join(str(c[k]) for k in ("tn", "fp", "fn", "tp"))
        yield (f'| {name} | {pct(c["accuracy"])} | {pct(c["precision"])} | {pct(c["recall"])} | '
               f'{c["f1"]:.4f} | {s["roc"]:.4f} | {s["ap"]:.4f} | {s["brier"]:.6f} | {counts} |')

    for name in ("forest", "GB-compact"):
        s = report["results"][name]
        yield f"\n## {name} allocation"
        yield "\nLift compares precision with the global charge rule at the same capacity."
        yield "\n| Slots | Policy | Reviews | Hits | Missed | Precision | Recall | Worst recall | Lift |"
        yield "|---:|---|---:|---:|---:|---:|---:|---:|---:|"
        for k in ("5", "10", "20"):
            for policy, by_k in s["policies"].items():
                c = by_k[k]
                yield (f'| {k} | {policy} | {c["reviewed"]} | {c["tp"]} | {c["fn"]} | '
                       f'{pct(c["precision"])} | {pct(c["recall"])} | {pct(c["worst"])} | '
                       f'{c["rule_lift"]:.3f} |')
        yield "\n### Department results"
        yield "\n| Slots | Policy | Department | Reviews | Hits | Missed | Precision | Recall |"
        yield "|---:|---|---|---:|---:|---:|---:|---:|"
        for k in ("5", "10", "20"):
            for policy, by_k in s["policies"].items():
                for unit, c in by_k[k]["units"].items():
                    yield (f'| {k} | {policy} | {unit} | {c["reviewed"]} | {c["tp"]} | '
                           f'{c["fn"]} | {pct(c["precision"])} | {pct(c["recall"])} |')
        yield "\n### Global queue at ten slots by subgroup"
        yield "\n| Slice | Group | Drafts | ROC | AP | Brier | Precision | Recall |"
        yield "|---|---|---:|---:|---:|---:|---:|---:|"
        for field, g in s["groups"].items():
            for level, c in g.items():
                yield (f'| {field} | {level} | {c["n"]} | {c["roc"]:.3f} | {c["ap"]:.3f} | '
                       f'{c["brier"]:.5f} | {pct(c["precision"])} | {pct(c["recall"])} |')


if __name__ == "__main__":
    report, plan = (json.loads((OUTPUT / f"phase61{suffix}.json").read_text(encoding="utf8"))
                    for suffix in ("", "-plan"))
    (ROOT/"docs/phase61-tables.md").write_text("\n".join(tables(report, plan))+"\n", encoding="utf8")

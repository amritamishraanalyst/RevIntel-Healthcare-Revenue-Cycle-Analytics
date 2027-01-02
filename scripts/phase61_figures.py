"""Render portfolio figures from saved scores and metrics, using only local files."""
from html import escape
import json

from scripts.phase61_audit import OUTPUT, ROOT

NAVY, TEAL, GOLD, GREY = "#112b44", "#006e72", "#ae4a10", "#4a6377"
MODELS = ("forest", "GB-compact")
COLORS = (TEAL, GOLD)
DOCS = ROOT / "docs"
svg = []


def label(x, y, text, size=16, color=NAVY, weight=400, anchor="start"):
    svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-weight="{weight}" '
               f'font-size="{size}" text-anchor="{anchor}">{escape(str(text))}</text>')


def line(x, y, a, b, color="#dce5ec", width=1):
    svg.append(f'<path d="M{x} {y} L{a} {b}" fill="none" stroke="{color}" stroke-width="{width}"/>')


def start(title, subtitle, height, names):
    svg.clear()
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {height}" '
               f'width="1120" height="{height}" font-family="Segoe UI,Arial,sans-serif">'
               f'<title>{escape(title)}</title><rect width="100%" height="100%" fill="#fff"/>')
    label(40, 37, "REVINTEL    /    DENIAL REVIEW     +     SYNTHETIC FOLLOW-UP     /     JAN-AUG 2028", 14, TEAL, 700)
    label(40, 82, title, 32, NAVY, 700)
    label(40, 114, subtitle, 18, GREY)
    for i, name in enumerate(names):
        x = 42 + 275*i
        line(x, 149, x+27, 149, COLORS[i], 5)
        label(x+38, 155, name, 17, COLORS[i], 600)
    line(40, 178, 1080, 178)


def finish(name):
    (DOCS / name).write_text("\n".join(svg)+"\n</svg>\n", encoding="utf8")


def chart(x, y, title, xticks, low, high, ys, series, marker=False, reference=None):
    w, h = 417, 179
    label(x-45, y-27, title, 19, NAVY, 650)

    def point(a, b):
        return round(x+a*w, 2), round(y+h*(high-b)/(high-low), 2)

    for tick in ys:
        _, yy = point(0, tick)
        line(x, yy, x+w, yy)
        label(x-12, yy+5, f"{tick:.2f}", 14, GREY, anchor="end")
    for i, name in enumerate(xticks):
        xx, _ = point(i/(len(xticks)-1), low)
        label(xx, y+h+24, name, 14, GREY, anchor="middle")
    if reference:
        line(*point(*reference[0]), *point(*reference[1]), GREY, 1.5)
    for values, color in zip(series, COLORS):
        coords = [point(a, b) for a, b in values]
        points = " ".join(f"{a},{b}" for a, b in coords)
        svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{points}"/>')
        if marker:
            for a, b in coords:
                svg.append(f'<circle cx="{a}" cy="{b}" r="4" fill="{color}"/>')


def performance(m):
    start("Small ranking gains did not repeat across seeds",
          "32,658 submissions   /   3,572 denials   /   488 daily queues across two synthetic panels",
          888, ("Original random forest", "Gradient boosting"))
    for i, (metric, title) in enumerate([("roc","ROC-AUC"), ("ap","Average precision"),
                                         ("brier","Brier loss"), ("hits","Hits at 10/day")]):
        x = 43+i*269
        label(x, 211, title, 16, GREY, 600)
        for n, color, offset in zip(MODELS, COLORS, (0, 104)):
            t = m[n]
            v = t["policies"]["global"]["10"]["tp"] if metric == "hits" else f"{t[metric]:.5f}"
            label(x+offset, 244, v, 22, color, 700)
    both = [m[n] for n in MODELS]
    curves = [[(a,b) for a,b in t["curve"] if a >= .01] for t in both]
    top = max(.3, max(b for curve in curves for _,b in curve)+.01)
    chart(90, 316, "Precision by recall", ["0%", "25%", "50%", "75%", "100%"],
          .08, top, [.10,.15,.20,.25,.30], curves, reference=((0,.109376),(1,.109376)))
    bins = [[(b["predicted"]/.26, b["observed"]) for b in t["reliability"]] for t in both]
    chart(636, 316, "Observed rate by predicted risk", ["0%", "13%", "26%"],
          0,.26,[0,.05,.10,.15,.20,.25], bins, True, ((0,0),(1,.26)))
    trends = [[(i/7, v["roc"]) for i,v in enumerate(t["groups"]["month"].values())] for t in both]
    chart(90, 602, "Monthly ROC-AUC", "Jan Feb Mar Apr May Jun Jul Aug".split(),
          .54,.62,[.54,.56,.58,.60,.62], trends, True)
    label(591, 575, "Mean AP drop after shuffling", 19, NAVY, 650)
    for i, k in enumerate(["payer","cents","department","month","lines"]):
        y = 616 + 37*i
        label(591, y, "Billed" if k=="cents" else k.title(), 15)
        for t, color, dy in zip(both,COLORS,(-10,3)):
            v = t["explanation"]["permutation"][k]
            line(700,y+dy,700+v*14900,y+dy,color,7)
            label(1006,y+dy+5,f"{v:.4f}",13,color)
    label(40,845,"PR curves sampled from 1% recall. Grey lines show prevalence and perfect calibration.",15,GREY)
    label(40,869,"Five shared inputs shown. Three shuffles per input. Correlated features can mask or redistribute importance.",15,GREY)
    finish("phase61-performance.svg")


def allocation(t):
    start("Broader department coverage costs some denial hits",
          "Same forest scores and daily budgets. Hybrid assigns half the slots by draft volume, then fills by risk.",
          724, ("Global risk ranking", "Hybrid allocation"))
    policies = [t["policies"][k] for k in ("global", "hybrid")]
    label(40, 216, "Share of department denials identified at ten reviews per day", 20, NAVY, 650)
    for i, unit in enumerate(policies[0]["10"]["units"]):
        y = 258 + 47*i
        label(40,y,unit,17)
        for table, color, dy in zip(policies,COLORS,(-12,6)):
            r = table["10"]["units"][unit]
            end = 184 + 920*r["recall"]
            line(184,y+dy,end,y+dy,color,11)
            label(end+10,y+dy+5,f'{r["recall"]:.1%}  ({r["tp"]}/{r["tp"]+r["fn"]})',15,color,600)
    line(40, 480, 1080, 480)
    for i, k in enumerate(("5","10","20")):
        x = 41+i*352
        label(x,519,f"{k} daily slots",18,NAVY,650)
        for j, (table, color) in enumerate(zip(policies, COLORS)):
            a = table[k]
            label(x,558+32*j,f'{a["tp"]:,} hits   /   {a["precision"]:.2%} precision',18,color,600)
        label(x, 628, f'{policies[0][k]["reviewed"]:,} drafts reviewed',15,GREY)
    line(40,653,1080,653)
    label(40,691,"At ten slots hybrid gained 90 Outpatient hits but lost 39 hits overall. No intervention effect is measured.",17,GREY)
    finish("phase61-coverage.svg")


if __name__ == "__main__":
    models = json.loads((OUTPUT/"phase61.json").read_text(encoding="utf8"))["results"]
    performance(models)
    allocation(models["forest"])

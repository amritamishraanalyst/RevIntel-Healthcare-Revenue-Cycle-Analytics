"""Offline project checks only. These tests never claim to render or execute Power BI."""
import json
import re
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "dashboards" / "powerbi"
REPORT = ROOT / "RevIntel.Report" / "definition"
MODEL = ROOT / "RevIntel.SemanticModel" / "definition"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def pages():
    folder = REPORT / "pages"
    for key in read(folder / "pages.json")["pageOrder"]:
        page = read(folder / key / "page.json")
        assert key == page["name"]
        yield page, [read(f) for f in (folder / key / "visuals").glob("*/visual.json")]


def test_project_bindings():
    project = read(ROOT / "RevIntel.pbip")
    report = ROOT / project["artifacts"][0]["report"]["path"]
    model = read(report / "definition.pbir")["datasetReference"]["byPath"]["path"]
    assert (report / model / "definition").resolve() == MODEL
    assert len(list(pages())) == 5
    for page, visuals in pages():
        assert len([v for v in visuals if v["visual"]["visualType"] == "slicer"]) == 3
        actions = [v["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]
                   for v in visuals if v["visual"]["visualType"] == "actionButton"]
        targets = {a["navigationSection"]["expr"]["Literal"]["Value"].strip("'")
                   for a in actions if "navigationSection" in a}
        assert targets == {p["name"] for p, _ in pages()}
        assert sum(a["type"]["expr"]["Literal"]["Value"] == "'ClearAllSlicers'"
                   for a in actions) == 1
        assert sum(a["type"]["expr"]["Literal"]["Value"] == "'Back'"
                   for a in actions) == int(page.get("type") == "Drillthrough")


def test_layout_bounds():
    for page, visuals in pages():
        assert page["width"] * 9 == page["height"] * 16
        boxes = [v["position"] for v in visuals]
        for b in boxes:
            assert 0 <= b["x"] <= page["width"] - b["width"]
            assert 0 <= b["y"] <= page["height"] - b["height"]
        for a, b in combinations(boxes, 2):
            assert any(a[k] + a[d] <= b[k] or b[k] + b[d] <= a[k]
                       for k, d in [("x", "width"), ("y", "height")])


def declared_fields(body):
    """Desktop omits quotes around simple TMDL identifiers when saving."""
    pattern = r"^\s*(measure|column)\s+(?:'((?:''|[^'])+)'|(\w+))(?=\s|=|$)"
    return [(kind, (quoted or bare).replace("''", "'"))
            for kind, quoted, bare in re.findall(pattern, body, re.M)]


def test_model_sources_and_fields():
    tables = {p.stem: p.read_text(encoding="utf8") for p in (MODEL / "tables").glob("*.tmdl")}
    assert len(tables) == 12
    for body in tables.values():
        assert "mode: import" in body
        for term in ["scorecard", "denial_patterns", "password=", "postgres_password"]:
            assert term not in body.lower()
    assert "TREATAS(VALUES('Reason'[claim])" in tables["Claim"]
    assert "SUM('Claim'[estimate])" in tables["Claim"]
    for _, visuals in pages():
        for visual in visuals:
            roles = visual["visual"].get("query", {}).get("queryState", {})
            for role in roles.values():
                for item in role["projections"]:
                    (kind, field), = item["field"].items()
                    table = field["Expression"]["SourceRef"]["Entity"]
                    assert (kind.lower(), field["Property"]) in declared_fields(tables[table])
    relations = (MODEL / "relationships.tmdl").read_text(encoding="utf8")
    assert len(re.findall("^relationship ", relations, re.M)) == 11
    assert "bothDirections" not in relations


def test_desktop_field_names_are_unique():
    """Desktop compares names without case, even for hidden columns."""
    for path in (MODEL / "tables").glob("*.tmdl"):
        body = path.read_text(encoding="utf8")
        folded = [name.casefold() for _, name in declared_fields(body)]
        assert folded
        duplicates = {name for name in folded if folded.count(name) > 1}
        assert not duplicates, (path.stem, duplicates)


def test_navigation_button_state_labels():
    for _, visuals in pages():
        for item in visuals:
            visual = item["visual"]
            if visual["visualType"] != "actionButton":
                continue
            label = visual["visualContainerObjects"]["general"][0]["properties"]["altText"]
            text = visual["objects"]["text"]
            assert text[0]["properties"]["show"]["expr"]["Literal"]["Value"] == "true"
            states = {entry["selector"]["id"]: entry["properties"]["text"] for entry in text[1:]}
            assert states == dict.fromkeys(["default", "hover", "selected", "disabled"], label)


def test_month_axes_and_denial_formatting():
    visuals = [v["visual"] for _, items in pages() for v in items]
    trends = [v for v in visuals if v["visualType"] == "lineChart"]
    assert len(trends) == 2
    assert {v["query"]["queryState"]["Category"]["projections"][0]["queryRef"]
            for v in trends} == {"Posted.Month start", "Submitted.Month start"}
    for v in trends:
        axis = v["objects"]["categoryAxis"][0]["properties"]
        assert axis["axisType"]["expr"]["Literal"]["Value"] == "'Scalar'"
    matrix, = [v for v in visuals if v["visualType"] == "pivotTable"]
    rule, = [r for r in matrix["objects"]["values"] if "backColor" in r["properties"]]
    assert rule["selector"]["metadata"] == "Claim.Denial rate"
    assert rule["selector"]["data"] == [{"dataViewWildcard": {"matchingOption": 1}}]
    assert rule["properties"]["backColor"]["solid"]["color"]["expr"]["Measure"]["Property"] == "Denial heat"


def test_investigation_and_comparison_bindings():
    by_name = {p["displayName"]: items for p, items in pages()}
    assert "Open Balances & Payment Gaps" in by_name

    def find(page, reference):
        for item in by_name[page]:
            query = item["visual"].get("query", {})
            fields = query.get("queryState", {}).get("Values", {}).get("projections", [])
            refs = {f["queryRef"] for f in fields}
            if reference in refs:
                return query, refs
        raise AssertionError(reference)

    query, refs = find("Payer Performance", "Claim.Payer rank")
    assert "Claim.Cash share" in refs
    order = query["sortDefinition"]["sort"][0]
    assert order["direction"] == "Ascending"
    assert order["field"]["Measure"]["Property"] == "Payer rank"
    find("Payer Performance", "Claim.Paid claims exact")
    _, refs = find("Recovery Overview", "Claim.claim_id")
    assert {"Claim.Review initial", "Claim.Review reasons", "Claim.Review appeal"} <= refs
    assert "Claim.Review claims" not in refs
    claim = (MODEL / "tables" / "Claim.tmdl").read_text(encoding="utf8")
    assert 'FORMAT([Net payments], "$#,##0.00;($#,##0.00);$0.00", "en-US")' in claim
    assert 'FORMAT([Paid claims], "#,##0", "en-US")' in claim


def test_tab_order_and_accessible_labels():
    for _, items in pages():
        assert len({v["position"]["tabOrder"] for v in items}) == len(items)
        for item in items:
            general = item["visual"]["visualContainerObjects"]["general"][0]
            assert general["properties"]["altText"]["expr"]


def test_export_label_units():
    """Do not round small balances to zero or collapse distinct counts to 2K."""
    expected = {
        "Claim.Review dollars": (1000, 1),
        "Claim.After overturn": (1000, 1),
        "Claim.Reason claims": (1, 0),
        "Claim.Review claims": (1, 0),
    }
    checked = []
    for _, items in pages():
        for item in items:
            visual = item["visual"]
            if visual["visualType"] != "clusteredBarChart":
                continue
            ref = visual["query"]["queryState"]["Y"]["projections"][0]["queryRef"]
            if ref in expected:
                props = visual["objects"]["labels"][0]["properties"]
                for name, value in zip(("labelDisplayUnits", "labelPrecision"), expected[ref]):
                    assert props[name]["expr"]["Literal"]["Value"] == f"{value}D", ref
                checked.append(ref)
    assert sorted(checked) == sorted([*expected, "Claim.Review dollars"])


def test_action_labels_and_reset_operations():
    destinations = {
        "Overview": "Executive Overview",
        "Denials": "Denial Analytics",
        "Payers": "Payer Performance",
        "Open balances": "Open Balances & Payment Gaps",
        "Recovery": "Recovery Overview",
    }
    titles = {p["name"]: p["displayName"] for p, _ in pages()}
    for page, items in pages():
        slicers = set()
        for item in items:
            v = item["visual"]
            if v["visualType"] == "slicer":
                field, = v["query"]["queryState"]["Values"]["projections"]
                slicers.add(field["queryRef"])
                assert not item.get("filterConfig", {}).get("filters")
                assert all("filter" not in g["properties"] for g in v["objects"].get("general", []))
            if v["visualType"] != "actionButton":
                continue
            style = v["visualContainerObjects"]
            label = style["general"][0]["properties"]["altText"]["expr"]["Literal"]["Value"].strip("'")
            action = style["visualLink"][0]["properties"]
            assert action["show"]["expr"]["Literal"]["Value"] == "true"
            kind = action["type"]["expr"]["Literal"]["Value"]
            if label == "Clear slicers":
                assert kind == "'ClearAllSlicers'"
                assert "bookmark" not in action and "navigationSection" not in action
            elif label == "Back":
                assert kind == "'Back'" and page["displayName"] == "Recovery Overview"
            else:
                assert kind == "'PageNavigation'"
                target = action["navigationSection"]["expr"]["Literal"]["Value"].strip("'")
                assert titles[target] == destinations[label]
        assert slicers == {"Payer.label", "Department.label", "Submitted.Month"}


def test_drillthrough_and_default_filters():
    assert not read(REPORT / "report.json").get("filterConfig", {}).get("filters")
    sources = set()
    targets = []
    for page, items in pages():
        filters = page.get("filterConfig", {}).get("filters", [])
        if page.get("type") == "Drillthrough":
            targets.append(page["displayName"])
            param, = page["pageBinding"]["parameters"]
            binding, = filters
            assert binding["name"] == param["boundFilter"]
            assert binding["field"] == param["fieldExpr"] == {
                "Column": {"Expression": {"SourceRef": {"Entity": "Claim"}}, "Property": "claim_id"}
            }
            assert "filter" not in binding
        else:
            assert not filters
        for item in items:
            v = item["visual"]
            if v["visualType"] == "tableEx":
                fields = v["query"]["queryState"]["Values"]["projections"]
                if any(f["queryRef"] == "Claim.claim_id" for f in fields):
                    sources.add(page["displayName"])
    assert targets == ["Recovery Overview"]
    assert sources == {"Denial Analytics", "Open Balances & Payment Gaps", "Recovery Overview"}


def test_active_relationship_endpoints():
    text = (MODEL / "relationships.tmdl").read_text(encoding="utf-8-sig")
    assert not re.search(r"isActive:\s*false|fromCardinality:\s*one|toCardinality:\s*many", text)
    edges = re.findall(r"fromColumn: (\S+)\s+toColumn: (\S+)", text)
    assert len(edges) == 11
    assert dict(edges) == {
        "Claim.payer": "Payer.label", "Claim.department": "Department.label",
        "Claim.provider": "Provider.id", "Claim.submitted": "Submitted.Day",
        "Payment.claim": "Claim.claim_id", "Payment.posted": "Posted.Day",
        "Reason.claim": "Claim.claim_id", "Appeal.claim_id": "Claim.claim_id",
        "Appeal.filed": "Filed.Day", "Service.claim": "Claim.claim_id",
        "Service.procedure_id": "Procedure.id",
    }

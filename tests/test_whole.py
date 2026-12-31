import csv
from pathlib import Path
from statistics import mean

import pytest
from backchannel.catalog import load, roles
from backchannel.classify import SHARED
from bench.calibrate import evaluate
from bench.whole import ROOT, agreed, errors, replay


def test_development():
    rows = load(ROOT / "development.json")
    assert len(rows) == 320 and len({x[0] for x in rows.values()}) == 3
    results, cfg = evaluate(rows)
    assert cfg == load(SHARED / "classifier.json")
    for tag, actual in results.items():
        expected = load(ROOT.parent / "whole-development.json")[tag]
        assert actual.pop("oof_ece") == pytest.approx(expected.pop("oof_ece"))
        assert actual == expected


def test_example():
    data = load(ROOT / "example.json")
    assert data["role"] == "ai-engineering" and data["passed"]
    assert data["order"][0] == "inbox"
    assert data["claims"] == ["Python"]
    text = Path("bench/sample-page.txt").read_text()
    for item in data["met"]:
        assert item["quote"] in text


def test_original_claim_counts():
    with Path("bench/grades.csv").open() as f:
        rows = list(csv.DictReader(f))

    def values(arm, kind):
        return [
            int(r["flagged"]) for r in rows if r["arm"] == arm and r["label"] == kind
        ]

    def score(arm):
        return 50 * (
            1
            - mean(values(arm, "true"))
            + mean(values(arm, "false") + values(arm, "unknown"))
        )

    assert (
        len(values("one", "true"))
        == len(values("one", "false"))
        == len(values("paper", "true"))
        == 216
    )
    assert sum(values("one", "false")) == 216
    assert values("one", "true").count(0) == 209
    assert values("paper", "true").count(0) == 8
    assert round(score("panel") - score("same_money"), 1) == 2.1
    for f in ("README.md", "site/index.html"):
        doc = Path(f).read_text()
        assert all(
            s in doc for s in ("209 of 216", "216 of 216", "8 of 216", "2.1-point lead")
        )


def test_design_and_replay():
    pages = load(ROOT / "pages.json")
    jobs = load(ROOT / "jobs.json")
    assert len(pages) == len({r["id"] for r in pages}) == 320
    assert sum(r["depth"] == "weak" for r in pages) == 40
    assert sum(r["brief"] == "none" for r in pages) == 40
    for k in roles():
        assert sum(r["brief"] == k and r["depth"] != "weak" for r in pages) == 30
    assert len(jobs) >= 60 and jobs[0]["id"] == 0
    for j in jobs:
        assert sum(j[k] for k in ("ours", "plain", "tfidf")) == pytest.approx(1)
        for order in j["orders"].values():
            if order:
                assert len(set(order)) == len(order) == 4
    result = replay(pages, jobs)
    assert result == load(ROOT / "summary.json")
    assert result["expanded"]["complete"] >= 60
    assert errors(pages, jobs) == load(ROOT / "errors.json")
    costs = load(ROOT / "usage.json")
    assert sum(row["cost"] for row in costs["calls"]) == pytest.approx(
        costs["measured"]
    )
    assert costs["upper_budget"] <= 20 and costs["models"]["claude-opus-5-6"] <= 8


def test_vote_credit_and_disagreements():
    jobs = load(ROOT / "jobs.json")
    for row in jobs:
        expected = dict.fromkeys(["ours", "tfidf", "plain"], 0.0)
        for choice in row["choices"]:
            selected = row["orders"][choice]
            assert selected
            same = [k for k, v in row["orders"].items() if v == selected]
            for k in same:
                expected[k] += 0.5 / len(same)
        assert all(expected[k] == pytest.approx(row[k]) for k in expected)
    details = load(ROOT / "errors.json")
    causes = load(ROOT / "causes.json")
    assert set(causes) == {
        ("job" + str(x["job"]) if "job" in x else "page" + x["page"]) for x in details
    }
    assert all(causes.values())

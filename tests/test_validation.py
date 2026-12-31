import json
from collections import Counter
from pathlib import Path

import pytest

from backchannel.catalog import roles

ROOT = Path("bench/validation_results")


def test_final_denominators_and_endpoints():
    rows = list(map(json.loads, (ROOT / "resumes.jsonl").open()))
    summary = json.loads((ROOT / "resumes.json").read_text())
    people = [r for r in rows if not r["weak"]]
    scoped = [r for r in people if r["brief"] != "none"]
    assert len(rows) == len({r["id"] for r in rows}) == 320
    assert len(people) == 280 and len(scoped) == 240
    assert Counter(r["brief"] for r in scoped) == dict.fromkeys(roles(), 30)
    assert all(len(r["votes"]) == 2 and all(r["votes"]) for r in rows)
    for name in rows[0]["joint"]:
        assert summary[name]["joint"][0] == pytest.approx(
            sum(r["joint"][name] for r in scoped) / 240, abs=0.00001
        )
        assert all(
            r["joint"][name] == (r["first"][name] and r["lead"][name]) for r in rows
        )
    for name in rows[0]["probabilities"]:
        assert all(
            sum(r["probabilities"][name].values()) == pytest.approx(1) for r in rows
        )
        assert (
            sum(sum(row.values()) for row in summary[name]["confusion"].values()) == 280
        )


def test_reader_votes_and_ledger():
    jobs = list(map(json.loads, (ROOT / "jobs.jsonl").open()))
    contests = [j for j in jobs if j["pick"] is not None]
    assert len(contests) >= 60 and len(jobs) == 78
    assert all(
        j["pick"] + j["plain"] + j["tfidf"] == pytest.approx(1) for j in contests
    )
    ledger = json.loads((ROOT / "usage.json").read_text())
    assert ledger["total"] == pytest.approx(
        ledger["previous"] + sum(r["cost"] for r in ledger["calls"])
    )
    assert ledger["total"] <= 25 and ledger["opus"] <= 8

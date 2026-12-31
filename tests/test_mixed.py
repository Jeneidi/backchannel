from collections import Counter
from pathlib import Path

import pytest

from backchannel.catalog import load, roles
from backchannel.classify import MODELS, average, band, describe
from bench import mixed

ROOT = mixed.ROOT
LABELS = {*roles(), "none"}


def best(d):
    return max(d, key=d.get)


def test_selection():
    dev = load(ROOT / "development.json")
    rows = dev["pages"]
    assert len(rows) == 64
    for row in rows:
        assert row["mean"] == average(row["L"], row["Lm"])
    matched = {
        m: sum(best(r[m]) in [best(r["A"]), best(r["O"])] for r in rows)
        for m in dev["costs"]
    }
    assert matched == {k: v for k, v in dev["matched"].items() if k in dev["costs"]}
    near = [
        k for k, v in matched.items() if max(matched.values()) - v <= len(rows) * 0.01
    ]
    assert (
        min(near, key=dev["costs"].get) == "T" and MODELS["shares"] == "gpt-6.1-terra"
    )
    cfg = load(ROOT / "shares.json")
    for k, p in cfg["reliability"].items():
        group = [r for r in rows if (band(r["T"]) == "close") == (k == "close")]
        correct = [best(r[m]) == best(r["T"]) for r in group for m in ("A", "O")]
        assert p == pytest.approx((sum(correct) / 2 + 1) / (len(group) + 2))
    picks = dev["picks"]
    assert len(picks["orders"]) == 12
    scores = Counter()
    for i, orders in picks["orders"].items():
        scores.update(
            mixed.credit(dict(orders=orders, choices=[v[i] for v in picks["votes"]]))
        )
    for arm in scores:
        assert scores[arm] / 12 == pytest.approx(picks["scores"][arm])
    assert (
        max(scores, key=scores.get) == "T"
        and MODELS["picker"] == MODELS["shares"]
        and MODELS["reads"] == 1
    )
    assert (
        len(dev["research"]) == 13
        and sum(v >= 2 for v in dev["research"].values()) == 12
    )


def test_frozen_inputs_and_replay():
    pages, posts, targets = mixed.observations()
    assert len(pages) == len({r["id"] for r in pages}) == 160
    assert Counter(r["kind"] for r in pages) == {"mixed": 100, "clear": 40, "weak": 20}
    cfg = load(ROOT / "shares.json")
    for r in pages:
        if r["kind"] == "mixed":
            assert 2 <= len(r["brief"]) <= 3 and 35 <= max(r["brief"].values()) <= 65
        assert sum(r["brief"].values()) == 100
        for scores in [*r["readers"], r["shares"]]:
            assert (
                set(scores) == LABELS
                and min(scores.values()) >= 0
                and sum(scores.values()) == 100
            )
        assert [best(v) for v in r["readers"]] == r["votes"]
        c = describe(r["shares"], cfg["reliability"])
        assert c["role"] == r["ours"] and c["confidence"] == r["confidence"]
        assert all(r[k] in LABELS for k in mixed.ARMS)
        assert set(r["passed"]) == {
            k
            for k, n in r["work"].items()
            if n >= 2
            and (
                k == r["ours"]
                or k in c["between"]
                and max(r["shares"].values()) - r["shares"][k] <= 5
            )
        }
    assert (
        sum(r["kind"] == "clear" and best(r["brief"]) == "ai-research" for r in pages)
        >= 20
    )
    assert len(targets) == len({r["id"] for r in targets}) == 40
    assert Counter(r["target"] for r in targets) == dict.fromkeys(roles(), 5)
    for r in targets:
        assert 10 <= r["size"] <= 14 and r["target"] != r["other"]
        assert all(
            len(v) == 2 and all(0 <= p <= 100 for p in v) for v in r["points"].values()
        )
    assert len(posts) == len({r["id"] for r in posts}) == 60
    for r in posts:
        assert len(r["votes"]) == len(r["choices"]) == 2 and set(r["votes"]) <= LABELS
        assert sum(mixed.credit(r).values()) == pytest.approx(1)
        if r["role"]:
            assert best(r["shares"]) == r["role"] and sum(r["shares"].values()) == 100
        else:
            assert not r["orders"]["ours"]
    for r in [*posts, *targets]:
        for ids in r["orders"].values():
            if ids:
                assert len(ids) == len(set(ids)) == 4
    assert mixed.replay(pages, posts, targets) == load(ROOT / "summary.json")
    errors = mixed.errors(pages, posts, targets)
    assert errors == load(ROOT / "errors.json")
    causes = load(ROOT / "causes.json")
    assert set(causes) == set(errors) and all(causes.values())


def test_cost():
    ledger = load(ROOT / "usage.json")
    costs = Counter()
    for call in ledger["calls"]:
        assert not call.get("pending") and call["cost"] >= 0
        costs[call["model"]] += call["cost"]
    assert costs == pytest.approx(ledger["models"])
    assert sum(costs.values()) == pytest.approx(ledger["measured"])
    assert ledger["measured"] <= 15 and costs["claude-opus-5-6"] <= 6


def test_example():
    example = load(ROOT / "example.json")
    page = Path("bench/sample-page.txt").read_text()
    report = Path("site/field-report.html").read_text()
    assert example["classifier"]["clarity"] == "mixed"
    assert example["target"]["move_up"] == ["Pulse"]
    assert example["target"]["swaps"] == [["Inbox", "Route counts"]]
    assert example["job_pass"] and example["order"][0] == "inbox"
    assert all(x in page for x in ["Pulse", "Trends", "Relay", "Inbox"])
    assert "Route counts" in Path("bench/sample-blocks.json").read_text()
    for t in ("Move up Pulse", "Swap Inbox for Route counts", "15 of 100"):
        assert t in report
    assert report.index("Overall role screen: Below the bar") < report.index("points")
    runs = example["runs"]
    points = [r["shares"]["data-analytics"] for r in runs]
    assert len(runs) == 5 and all(r["job_pass"] for r in runs)
    assert f"analytics got {min(points)} to {max(points)} points" in Path(
        "README.md"
    ).read_text()
    assert [r["swaps"][0][0] for r in runs].count("Inbox") == 4
    assert all(r["swaps"][0][1] == "Route counts" for r in runs)


def test_published_example_and_history():
    doc = Path("README.md").read_text()
    site = Path("site/index.html").read_text()
    example = load(ROOT / "example.json")["classifier"]["shares"]
    assert len(example) == 9 and sum(example.values()) == 100
    for label, slug in [
        ("AI engineering", "ai-engineering"),
        ("Data science", "data-science"),
        ("Data engineering", "data-engineering"),
        ("Data analytics", "data-analytics"),
    ]:
        assert f"| {label} | {example[slug]} |" in doc
        assert f"<td>{label}</td><td>{example[slug]}</td>" in site
    s = load(ROOT / "summary.json")
    m, j, t = s["mixed"], s["posts"], s["targets"]
    history = Path("HISTORY.md").read_text()
    for v in (
        m["ceiling"],
        m["agreement"]["ours"],
        m["agreement"]["names"],
        s["roles"]["machine-learning"]["wrong"],
        j["role"],
        j["votes"]["ours"],
    ):
        assert f"{v[0]:.1%}" in history
    assert f"{100 * s['all']['ece'][0]:.1f} points" in history
    assert f"{t['gain']['direct'][0]:.1f} points" in history
    assert f"{j['n']} posts from {j['employers']} employers" in history
    assert j["failures"] == 1 and j["delta"][1] > 0

from collections import Counter
from pathlib import Path

import pytest

from backchannel.catalog import load, roles
from backchannel.classify import MODELS, SHARED, describe
from backchannel.workflow import screen_score
from bench import mixed, rival, robust, whole

ROOT = robust.ROOT


def test_frozen_settings():
    dev = robust.development()
    posts = load(ROOT / "development.json")["posts"]
    previous = [x for x in load(mixed.ROOT / "posts.json") if whole.agreed(x)]
    assert len(posts) == 24
    assert [x["id"] for x in posts] == [x["id"] for x in previous[:24]]
    assert dev["posts"] == {"L": 20, "T": 20}
    assert MODELS["default"] == "gpt-6-luna"
    assert dev["matches"]["endpoint"] == max(dev["matches"].values())
    assert dev["squared_error"]["margin"] < min(
        dev["squared_error"][k] for k in ("top", "old")
    )
    cfg = load(SHARED / "shares.json")
    cfg["reliability"] = load(ROOT.parent / "duty_results/prior.json")
    p, q, r = dev["margin_rates"]
    assert cfg["reliability"] == {"close": p, "split": q, "strong": r, "clear": r}
    assert {k for k, v in dev["passes"].items() if v["choice"] == "winner"} == set(
        cfg["winner_only"]
    )
    assert sum(x["n"] for x in dev["margin"]) == 100


def test_samples_and_replay():
    pages, posts, picks = robust.observations()
    assert Counter(x["kind"] for x in pages) == {"mixed": 120, "clear": 20}
    assert len({x["id"] for x in pages}) == 140
    planned = Counter(robust.top(x["brief"]) for x in pages if x["kind"] == "mixed")
    assert planned["data-science"] == planned["machine-learning"] == 30
    cfg = load(SHARED / "shares.json")
    cfg["reliability"] = load(ROOT.parent / "duty_results/prior.json")
    cat = roles()
    for x in pages:
        assert sum(x["brief"].values()) == 100
        assert x["kind"] == "clear" or 40 <= max(x["brief"].values()) <= 65
        assert x["votes"] == list(map(robust.top, x["readers"]))
        for shares in [x["shares"], *x["readers"]]:
            assert (
                set(shares) == set(cat) | {"none"}
                and sum(shares.values()) == 100
                and min(shares.values()) >= 0
            )
        c = describe(x["shares"], cfg["reliability"])
        assert c["role"] == x["ours"] and c["confidence"] == x["confidence"]
        assert set(x["passed"]) == {
            k
            for k, n in x["work"].items()
            if n >= 2
            and (
                k == x["ours"]
                or k not in cfg["winner_only"]
                and k in c["between"]
                and max(x["shares"].values()) - x["shares"][k] <= 5
            )
        }
    assert len(posts) == len({x["id"] for x in posts}) == 102
    for cohort in (posts[:100], [r for r in posts if r["id"] not in {"11", "88"}]):
        assert len(cohort) == 100
        assert len({r["employer"] for r in cohort if r["student"]}) == 50
    assert len({x["employer"] for x in posts if x["student"]}) >= 50
    assert max(Counter(x["employer"] for x in posts).values()) <= 5
    for x in posts:
        assert len(x["votes"]) == len(x["levels"]) == 2
        assert set(x["votes"]) <= set(cat) | {"none"}
        assert set(x["levels"]) <= {"student", "experienced"}
        if x["ours"]:
            assert (
                x["ours"] == robust.top(x["shares"])
                and sum(x["shares"].values()) == 100
            )
            assert 2 <= x["calls"] <= 4
    old = load(mixed.ROOT / "targets.json")
    assert len(picks) == 40 and {x["id"] for x in picks} == {x["id"] for x in old}
    assert all(
        len(x["ids"]) == len(set(x["ids"])) == 4 and sum(x["shares"].values()) == 100
        for x in picks
    )
    assert robust.replay(pages, posts, picks) == load(ROOT / "summary.json")
    errors = robust.errors(pages, posts, picks)
    assert errors == load(ROOT / "errors.json")
    causes = load(ROOT / "causes.json")
    assert causes.keys() == errors.keys() and all(causes.values())


def test_winner_only_roles():
    cat = roles()
    cfg = load(SHARED / "shares.json")
    for k in ("machine-learning", "data-engineering", "data-science", "security"):
        scores = dict.fromkeys([*cat, "none"], 0) | {"ai-programs": 52, k: 48}
        hits = {n["name"]: dict(grade=2) for n in cat[k]["needs"][:2]}

        def passed(scores=scores, hits=hits, k=k):
            c = describe(scores, cfg["reliability"])
            page = dict(classifier=c, blocks=[dict(hits=hits)], issues=[])
            return screen_score(page, cat, None)["fields"][k]["pass"]

        assert passed() == (k == "security")
        scores["ai-programs"], scores[k] = 48, 52
        assert passed()


def test_spending():
    u = load(ROOT / "usage.json")
    costs = Counter()
    assert len(u["calls"]) == len({r["name"] for r in u["calls"]})
    for x in u["calls"]:
        assert x["cost"] >= 0
        costs[x["model"]] += x["cost"]
    assert costs == pytest.approx(u["models"])
    assert sum(costs.values()) == pytest.approx(u["measured"])
    assert u["measured"] <= 12 and costs["claude-opus-5-6"] <= 5


def test_published_page_numbers():
    doc = Path("README.md").read_text()
    site = Path("site/index.html").read_text()
    history = Path("HISTORY.md").read_text()
    pages, posts, picks = robust.observations()
    s = load(ROOT / "summary.json")
    a, m, r = [s[k] for k in ("all", "mixed", "roles")]
    assert 'requires-python = ">=3.11"' in Path("pyproject.toml").read_text()
    assert len(roles()) == 8 and doc.count("--slots 4") == 2
    assert "below the 5% limit" in doc
    assert "AGENTS.md" in doc and "hooks and plugins" in doc
    assert "python -m bench.robust" in doc

    def pct(row):
        return f"{row[0]:.1%}"

    def count(n):
        return str(n)

    def points(n):
        return f"{n:.1f}"

    def interval(row, scale=100):
        return f"{points(row[1] * scale)} to {points(row[2] * scale)}"

    for k, label in [
        ("ours", "Backchannel"),
        ("names", "Role names, smaller model (Luna)"),
        ("previous", "Previous version"),
    ]:
        assert (
            f"| {label} | {pct(a['agreement'][k])} | {pct(m['agreement'][k])} |" in doc
        )
    assert (
        f"| Readers agree with each other | {pct(a['ceiling'])} | {pct(m['ceiling'])} |"
        in doc
    )
    assert f"95% interval of {interval(m['agreement']['ours'])}%" in doc
    assert f"on {pct(m['agreement']['ours'])} of pages" in doc
    assert (
        f"both called all {count(len(pages) - m['n'])} clear pages clear" in doc.lower()
    )
    for confidence in set(x["confidence"] for x in pages):
        members = [x for x in pages if x["confidence"] == confidence]
        assert (
            sum(x["votes"].count(x["ours"]) for x in members)
            > 2 * len(members) * confidence
        )
    diff = m["paired"]["names"]
    assert f"{points(diff[0] * 100)} points ({interval(diff)})" in doc
    later = rival.replay(load(rival.FILE))
    assert later == load(rival.FILE)["summary"]
    row = [pct(later[k]["rival"]) for k in ("all", "mixed")]
    assert f"| Role names, same model (Terra) | {row[0]} | {row[1]} |" in doc
    lead = later["mixed"]["paired"]
    assert f"{points(lead[0] * 100)} points ({interval(lead)})" in doc
    assert lead[1] <= 0 <= lead[2] and "counts as a tie" in doc
    n = later["posts"]["n"]
    assert later["posts"]["rival"] == later["posts"]["ours"]
    gap = later["posts"]["paired"]
    assert f"{points(gap[0])} points ({interval(gap)})" in doc
    assert doc.count(f"47 of {n} | {pct(later['posts']['rival'])}") == 2
    for text in (doc, site, history):
        assert row[1] in text and "counts as a tie" in text
    assert f"also matched {round(n * later['posts']['rival'][0])} of {n}" in doc
    assert "also matched 47 of 48" in site and "The model does the sorting" in site
    groups = Counter(x["kind"] for x in pages)
    assert f"{count(len(pages))} fictional pages" in doc
    assert (
        f"{count(groups['mixed'])} mixed pages and {count(groups['clear'])} clear"
        in doc
    )
    inside = [
        sum(
            40 <= max(r["readers"][i].values()) <= 65
            for r in pages
            if r["kind"] == "mixed"
        )
        for i in (0, 1)
    ]
    assert (
        f"Astra put {count(inside[0])} in that range. Opus put {count(inside[1])} there."
        in doc
    )
    assert all(
        max(v.values()) >= 70
        for r in pages
        if r["kind"] == "clear"
        for v in r["readers"]
    )
    for k in ["data-science", "machine-learning", "data-analytics"]:
        assert f"{count(r[k]['correct'])} of {count(r[k]['n'])}" in doc
    assert f"wrongly passed {pct(r['machine-learning']['wrong'])}" in doc
    assert (
        max(v["wrong"][0] for v in r.values() if v["wrong"])
        == r["ai-engineering"]["wrong"][0]
        < 0.05
    )
    wrong = r["ai-engineering"]["wrong"]
    assert f"highest rate at {pct(wrong)} ({interval(wrong)}%)" in doc
    assert {k for k, v in r.items() if v["n"] >= 15} == {
        "data-science",
        "machine-learning",
        "data-analytics",
    }
    assert all(v["first"][0] >= 0.85 for v in r.values() if v["n"] >= 15)
    assert f"Calibration error was {points(a['ece'][0] * 100)} points" in doc
    assert f"limit of 6 by {points(a['ece'][0] * 100 - 6)} points" in doc
    for result in [m["agreement"]["ours"], m["ceiling"]]:
        assert pct(result) in site
    assert pct(m["agreement"]["ours"]) in history
    assert (
        f"{load(whole.ROOT / 'summary.json')['pages']['macro']['ours'][0]:.1%}" in site
    )
    assert sum(r["names"] is None for r in pages) == 1

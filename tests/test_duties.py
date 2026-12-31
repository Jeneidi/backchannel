import json
from pathlib import Path

import pytest

from backchannel import match, search, workflow
from backchannel.catalog import load, roles
from backchannel.classify import SHARED
from bench import duties

CAT = roles()


def need(s):
    return dict(quote=s, options=[s])


def post():
    work = [f"Build test number {i}" for i in range(9)]
    gates = [
        "Enrolment",
        "Bachelor's degree",
        "GPA 3.0",
        "Graduation in June 2027",
        "Visa",
        "Location in town",
        "Start date",
        "10 weeks",
    ]
    text = "\n".join(
        [
            "Intern",
            "About us",
            "About our business",
            "What You Will Work On",
            *work,
            *gates,
            "Python",
            "R",
        ]
    )
    text = match.job_text(text)
    assert "our business" not in text
    raw = dict(
        level="student",
        shares={"security": 100},
        tools=[],
        gates=[],
        duties=list(map(need, [*reversed(work), work[4], "Made up"])),
        required=list(map(need, gates + ["Python"])),
        preferred=[need("R")],
    )
    j = match.parse_job(text, CAT, raw)
    assert [n["quote"] for n in j["duties"]] == work[:8]
    assert [g["quote"] for g in j["gates"]] == gates
    assert j["stress"] == work[:5] and j["dropped"] == 1
    assert [n["need"] for n in match.needs(j)] == work[:8] + ["Python", "R"]
    return j


def test_legacy():
    j = post()
    j.pop("duties")
    j["required"].append(dict(need("GPA 3.0"), need="GPA", kind="required"))
    workflow.validate_job(j, CAT)
    assert j["duties"] == [] and j["stress"] == ["Python", "R"]
    j["duties"] = [dict(need("Missing quote"), need="x")]
    with pytest.raises(ValueError, match="Unverified"):
        workflow.validate_job(j, CAT)


def test_screen_and_advice():
    j = post()
    hits = {n["name"]: dict(grade=2) for n in CAT["security"]["needs"][:2]}
    page = dict(
        views=["Page"],
        blocks=[dict(hits=hits, section="experience")],
        classifier=dict(role="security", shares={"security": 100}, between=[]),
        job_blocks=[dict(hits={"Python": dict(grade=3)})],
        issues=[],
    )
    result = workflow.screen_score(page, {"security": CAT["security"]}, j)
    assert not result["pass"] and result["job_score"] == round(200 / 27, 4)

    def ask(p, s):
        assert json.dumps([n["need"] for n in match.needs(j)]) in p
        return dict(pulls="none", order=[], move_up=[], drop=[], swaps=[])

    workflow.suggest(page, result, CAT, j, [], "security", ask)
    assert [f["need"] for f in result["fixes"]] == [n["need"] for n in j["duties"]] + [
        "R"
    ]
    for n in j["duties"][:4]:
        page["job_blocks"][0]["hits"][n["need"]] = dict(grade=2)
    assert workflow.screen_score(page, {"security": CAT["security"]}, j)["pass"]


def test_bare_tool_requirement():
    page = "Inbox | Python, FastAPI\nBuilt an agent in Go.\nSkills: R, Java (basic)\nLEARNING\nRust, C"
    tools = ["Python", "Go", "R", "Java", "Rust", "C"]

    def line(*options):
        hit = match.listed([page], dict(options=options), tools)
        return hit and (hit["line"], hit["grade"])

    for ask in ("Use Python", "Python", "Go or Python", "Experience with Python"):
        assert line(ask) == (1, 1)
    assert line("Rust", "Java") == (3, 1) and line("Python and R") == (1, 1)
    for ask in ("Strong Python", "Build a Python service", "Go", "Rust", "Python and Go"):
        assert line(ask) is None

    j = post()
    j["duties"] = []
    j["required"] = [dict(need("Use Python"), need="Use Python", kind="required")]
    j["preferred"] = []
    hits = {
        n["name"]: dict(grade=2, line=2, quote="Built an agent in Go.")
        for n in CAT["security"]["needs"][:2]
    }
    data = dict(
        views=[page],
        blocks=[dict(hits=hits)],
        classifier=dict(role="security", shares={"security": 100}, between=[]),
        job_blocks=[],
        issues=[],
    )
    result = workflow.screen_score(data, CAT, j)
    met = result["required"]["met"][0]
    assert result["pass"] and met["listed"] and result["job_score"] == 0
    assert workflow.verdict(result) == ("Overall job screen: Pass", "")
    j["required"][0] = dict(need("Test controls"), need="Test controls", kind="required")
    result = workflow.screen_score(data, CAT, j)
    assert not result["pass"]
    result["classifier"].update(clarity="clear", confidence=0.9)
    html = workflow.render(result)
    assert html.index("Overall job screen: Below the bar") < html.index("points")
    assert "Required skills: 0 of 1 shown, half needed · Not met" in html
    assert "Role check met" in html and "Pass" not in html


def test_an_empty_evidence_answer_is_asked_again():
    seen = []
    row = dict(title="Oak", section="projects", need=0, grade=2, quote="Tested each control")

    def ask(prompt, _):
        seen.append(prompt)
        return {"page": [row] if len(seen) == 2 else []}

    pages = {"page": ["Oak\nTested each control"]}
    assert match.judge(ask, pages, CAT)["page"][0]["hits"] and len(seen) == 2
    seen[:] = ["used"] * 5
    assert match.judge(ask, pages, CAT) == {"page": []} and len(seen) == 8


def blocks():
    return search.library(
        [
            dict(id=k, title=k, group=k, tools=[], bullets=["Tested each control"])
            for k in "abcd"
        ]
    )


def test_library_cache(tmp_path):
    seen = []

    def reader(p, s):
        seen.append(len(s["properties"]))
        return {
            i: dict(
                best="security",
                shares=dict.fromkeys([*CAT, "none"], 0) | {"security": 100},
            )
            for i in s["properties"]
        }

    for change in (False, False, True):
        lib = blocks()[::-1]
        lib[0]["id"] = "new"
        if change:
            lib[-1]["bullets"][0] += " again"
        workflow.library_shares(lib, tmp_path, "reader", reader, CAT)
        assert all(b["shares"]["security"] == 100 for b in lib)
    assert seen == [4, 1]
    assert len(list((tmp_path / "library").glob("*.json"))) == 5


def test_share_candidate_gap_and_proof():
    lib = blocks()
    j = post()
    for b, x in zip(lib, [10, 80, 70, 30]):
        b["shares"] = {"security": x, "none": 100 - x}
    assert json.loads(search.inputs(lib, j, 3))["library"][0]["shares"] == {
        "security": 10
    }
    rows = [
        dict(id="a", need=0, grade=2, bullet=0, quote="Tested each control"),
        dict(id="d", need=1, grade=3, bullet=0, quote="Invented a result"),
    ]
    search.apply_support(lib, j, CAT, rows)
    assert not lib[3]["hits"]
    order = [dict(id=k, reason="testing", bullet=0) for k in "abc"]
    first = search.checked_order([[k, "testing", 0] for k in "abc"], lib, 3)
    other = dict(focused=order, swaps=[], unproved=[])

    def read(pages):
        return {i: dict(shares={"security": 40 + int(i) * 20}) for i in pages}

    def compare():
        return search.assemble(lib, j, [first], other, read)

    out = compare()
    assert out["higher_share"]["ids"] == list("bcd")
    assert out["lineups"][0]["ids"] == list("abc")
    assert out["gap"] == dict(
        role="security", best_share=60, duties=[n["need"] for n in j["duties"][1:]]
    )
    search.apply_support(lib, j, CAT, [dict(rows[0], id="d")])
    out = compare()
    assert out["lineups"][0]["ids"] == out["higher_share"]["ids"] == list("bcd")


@pytest.mark.parametrize("field_only", [False, True])
def test_clear_proposal_stays(field_only):
    for top, winner in ((75, "abc"), (70, "abc"), (69, "bcd")):
        lib = blocks()
        j = dict(role="security", field_only=True) if field_only else post()
        for b, x in zip(lib, [10, 80, 70, 30]):
            b["shares"] = {"security": x, "none": 100 - x}
        order = [dict(id=k, reason="testing", bullet=0) for k in "abc"]
        first = search.checked_order([[k, "testing", 0] for k in "abc"], lib, 3)
        out = search.assemble(
            lib,
            j,
            [first],
            dict(focused=order, swaps=[], unproved=[]),
            lambda pages: {
                i: dict(shares={"security": top + int(i) * 20}) for i in pages
            },
        )
        assert out["lineups"][0]["ids"] == list(winner)
        assert out["higher_share"]["ids"] == list("bcd")


def test_fit_and_selection():
    fit = duties.refit()
    assert sum(x["n"] for x in fit.values()) == 220
    cfg = load(SHARED / "shares.json")["reliability"]
    assert cfg == {k: v["chance"] for k, v in fit.items()} | {
        "clear": fit["strong"]["chance"]
    }
    dev = load(duties.ROOT / "development.json")
    assert len(dev) == 10 and all(len(x) == 100 for x in dev.values())
    assert duties.development(dev)["selected"] == "namesT"


def test_frozen_trial():
    jobs, picks = (load(duties.ROOT / f"{name}.json") for name in ("posts", "picks"))
    assert len(jobs) == len({r["employer"] for r in jobs}) == 50
    assert sum(r["student"] for r in jobs) >= 30
    for r in jobs:
        assert len(r["votes"]) == len(r["levels"]) == 2
        assert max(r["shares"], key=r["shares"].get) == r["ours"]
        assert sum(r["shares"].values()) == 100
        assert 0 <= r["duties"] <= min(r["needs"], 8)
        assert all(i in range(r["needs"]) for i in r["eligibility"])
    assert len(picks) == len({r["id"] for r in picks}) == 24
    assert sum(r["count"] in (2, 3) for r in picks) == 12
    assert sum(r["count"] >= 4 for r in picks) == 12
    for r in picks:
        assert len(r["project_roles"]) == 8
        assert len(r["votes"]) == 2 and set(r["votes"]) <= {1, 0, -1}
        for k in ("ours", "previous"):
            assert len(r[k]["ids"]) == len(set(r[k]["ids"])) == 4
            assert sum(r[k]["shares"].values()) == 100
        if r["ours"]["ids"] == r["previous"]["ids"]:
            assert r["votes"] == [0, 0] and r["ours"] == r["previous"]
    assert duties.replay(jobs, picks) == load(duties.ROOT / "summary.json")
    assert duties.errors(jobs, picks) == load(duties.ROOT / "errors.json")
    usage = load(duties.ROOT / "usage.json")
    assert not any(r["pending"] for r in usage["calls"])
    assert sum(r["cost"] for r in usage["calls"]) == pytest.approx(usage["total"])
    assert sum(usage["models"].values()) == pytest.approx(usage["total"])
    assert usage["total"] <= 6 and usage["models"]["claude-opus-5-6"] <= 2


def test_current_numbers():
    import re

    doc = Path("README.md").read_text()
    site = Path("site/index.html").read_text()
    history = Path("HISTORY.md").read_text()
    summary = load(duties.ROOT / "summary.json")
    posts, picks = summary["posts"], summary["picker"]
    jobs = load(duties.ROOT / "posts.json")
    agreed = [r for r in jobs if len(set(r["votes"])) == 1]
    assert posts["n"] == posts["students"] == 50
    assert posts["levels"] == 50
    assert posts["complete"][0] == 1
    assert posts["level"] == posts["duties"]
    assert (
        f"level right on {sum(x['level'] == x['levels'][0] for x in jobs)} of {len(jobs)}"
        in doc
    )
    assert f"dropped {posts['dropped']} items" in doc
    assert posts["eligibility"] == 0 and "no eligibility conditions" in doc
    assert f"{len(agreed)} roles" in doc
    for key in ("ours", "names"):
        total = sum(r[key] == r["votes"][0] for r in agreed)
        rate = posts["roles"][key]
        assert f"{total} of {len(agreed)}" in doc
        assert f"{rate[0]:.1%}" in doc

    def interval(v, scale=100):
        return f"{scale * v[1]:.1f} to {scale * v[2]:.1f}"

    for rate in [*posts["roles"].values(), posts["paired"], posts["duties"]]:
        assert interval(rate) in doc
    for key in ("ours", "previous"):
        assert f"{picks['share'][key][0]:.1f}" in doc
    assert interval(picks["paired"], 1) in doc
    assert interval(picks["share"]["ours"], 1) in doc
    assert f"{picks['paired'][0]:.1f} points" in doc
    assert f"{summary['thin']['share']['ours'][0]:.1f} points" in doc
    assert f"{picks['preference'][0] * 100:.1f} percentage points" in doc
    assert f"{posts['paired'][0] * 100:.1f} points" in doc
    assert f"{posts['duties'][0]:.1%}" in doc
    assert "goal was 90%" in doc and "goal for each was 95%" in doc
    assert interval(picks["preference"]) in doc
    n = sum(r["duties"] >= 3 for r in jobs)
    for text in (doc, site, history):
        assert f"{n} of {len(jobs)}" in text
        assert f"{posts['roles']['ours'][0]:.1%}" in text
        assert f"{posts['needs']} needs" in text
        assert f"{picks['n']} invented libraries" in text
        counts = picks["counts"]
        assert (
            f"{counts['1']} wins, {counts['0']} ties and {counts['-1']} losses" in text
        )
        assert f"{sum(v['n'] for v in summary['fit'].values())} mixed pages" in text
        assert all(
            x in text
            for x in ("209 of 216", "216 of 216", "8 of 216", "2.1-point lead")
        )
    # The semantic checks here and in test_mixed, test_whole and test_robust
    # cover values. Pin their order and multiplicity so a new claim needs a test.
    expected = """
        100
        47 48 47 48 95.0 90.0
        35
        25
        25
        15
        15 20
        3.11 0.174 0 0.154 0
        4
        4
        1
        140 120 20 40 65 73 76 20
        90.7 89.2
        95.7 95.0
        90.7 90.0
        74.3 70.8
        90.0 88.3
        95 95 90.8 98.3 5.0 0.0 10.8 24.2 16.7 32.5
        24 24 29 30 13 15 2.1 4.4 0.9 8.8 5
        14.3 6 8.3 220
        24 80.2 70.8 88.5 0.0 0.0 0.0 60.4
        3 33 12 -18.8 -37.5 0.0
        50 50 48 47 48 97.9 93.8 100.0 90
        47 48 97.9 93.8 100.0
        47 48 97.9 93.8 100.0
        31 48 64.6 50.0 77.1
        0.0 -6.2 6.2 33.3 20.8 47.9 100
        50 49 50 49 50 98.0 94.0 100.0 95
        17 697
        95
        209 216 216 216 8 216 2.1
    """
    assert re.findall(r"-?\d+(?:\.\d+)?", doc) == expected.split()

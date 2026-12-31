import json
import shutil
import subprocess

import pytest

from backchannel import schemas
from backchannel.catalog import ROOT, load, roles
from backchannel.classify import MODELS, classify
from backchannel.cli import main
from backchannel.llm import Scripted
from backchannel.match import checked, job
from backchannel.models import Codex
from backchannel.search import library, pick
from backchannel.workflow import request

CAT = roles()
PAGE = "Saffron\nDesigned a controlled test with two groups.\nEstimated how attendance changed by comparing groups."
EVIDENCE = [
    ["Saffron", "projects", 20, 2, "Designed a controlled test with two groups."],
    [
        "Saffron",
        "projects",
        21,
        3,
        "Estimated how attendance changed by comparing groups.",
    ],
]
POST = "Student placement\nDesign a controlled test.\nPython or R\nMust have work authorization."
JOB = dict(
    title="Student placement",
    shares={"data-science": 100},
    level="student",
    required=[
        dict(options=["Design a controlled test"], quote="Design a controlled test.")
    ],
    preferred=[dict(options=["Python", "R"], quote="Python or R")],
    tools=["Python", "R"],
    gates=[dict(type="permission", quote="Must have work authorization.")],
)


def points(values):
    return dict(
        best=max(values, key=values.get),
        shares=dict.fromkeys([*CAT, "none"], 0) | values,
    )


def evidence(rows):
    return [dict(zip(("title", "section", "need", "grade", "quote"), r)) for r in rows]


def test_catalog(tmp_path):
    assert main(["check"]) == 0
    root = tmp_path / "copy"
    shutil.copytree(ROOT, root)
    shutil.copytree(root / "roles/security", root / "roles/new")
    with pytest.raises(ValueError, match="definitions"):
        roles(root)


def test_quotes_drop_unverified():
    views = ["Saffron\nDesigned a con-\ntrolled test with two groups."]
    blocks = checked(
        views,
        EVIDENCE + [["Invented", "projects", 0, 2, "Designed a controlled test"]],
        list(range(40)),
    )
    assert len(blocks) == 1 and list(blocks[0]["hits"]) == [20]
    for g in [-1, 0, 4, True]:
        assert not checked(
            [PAGE], [["Saffron", "projects", 0, g, EVIDENCE[0][-1]]], ["x"]
        )[0]["hits"]


def posting(data=JOB):
    return job(
        POST,
        CAT,
        lambda prompt, schema: {
            "post": data if "Each value has keys" in prompt else data["shares"]
        },
    )


def test_job():
    out = posting()
    assert out["preferred"][0]["options"] == ["Python", "R"]
    assert out["gates"][0]["type"] == "permission"
    partial = posting(
        dict(JOB, required=JOB["required"] + [dict(options=["x"], quote="not a quote")])
    )
    assert partial["required"] == out["required"] and partial["dropped"] == 1
    assert (
        partial["preferred"] == out["preferred"]
        and sum(partial["shares"].values()) == 100
    )


def test_post_two_retries_and_independent_role():
    seen = []

    def ask(prompt, schema):
        seen.append(prompt)
        if len(seen) < 3:
            return {}
        if len(seen) == 3:
            return {"post": {"machine-learning": 55, "ai-research": 45}}
        return {"post": dict(JOB, shares={"ai-research": 70, "machine-learning": 30})}

    result = job(POST, CAT, ask)
    assert result["role"] == "machine-learning" and len(seen) == 4
    assert "finding about a method" not in seen[0]
    assert "duties" in seen[-1]
    seen.clear()
    with pytest.raises(ValueError, match="two retries"):
        job(POST, CAT, lambda p, schema: seen.append(p))
    assert len(seen) == 3


def test_missing_headings_cache_and_stages(tmp_path, monkeypatch):
    prompts = []

    def answer(_, p):
        prompts.append(p)
        if "Allocate exactly" in p:
            return json.dumps(
                {"page": points({"data-science": 62, "data-analytics": 38})}
            )
        if "Advise this" in p:
            return json.dumps(
                dict(
                    pulls="Reporting",
                    drop=[],
                    move_up=["Saffron"],
                    order=["Saffron"],
                    swaps=[],
                )
            )
        return json.dumps({"page": evidence(EVIDENCE)})

    model = Scripted(answer)
    monkeypatch.setattr("backchannel.workflow.provider", lambda name: model)
    src = tmp_path / "student.txt"
    src.write_text("Emil Stone\nemil@example.net\n" + PAGE)
    run = tmp_path / "audit"
    out = tmp_path / "screen.json"
    args = ["screen", str(src), "--run", str(run), "--out", str(out)]
    assert main(args + ["--stop-after", "1"]) == 0 and not prompts
    assert main(args + ["--resume-from", "2"]) == 0
    assert all(
        "Emil" not in p and "example.net" not in p and "Saffron" in p for p in prompts
    )
    assert load(out)["classifier"]["shares"]["data-science"] == 62
    assert load(out)["fields"]["data-science"]["strongest"]["proof"]["quote"] in PAGE
    assert main(args) == 0 and len(prompts) == 2
    assert len(list(run.glob("0*.json"))) == 5
    path = run / "02_find-evidence.json"
    path.write_text(
        path.read_text().replace(
            "Designed a controlled test with two groups.", "Made up large metric.", 1
        )
    )
    assert main(args + ["--resume-from", "3"]) == 2
    src.write_text(PAGE + "\nmore")
    assert main(args) == 2


def test_distribution_and_confidence_are_separate():
    def read(p, schema):
        return {"x": points({"security": 43, "data-science": 40, "none": 17})}

    c = classify(read, {"x": [PAGE]}, CAT)["x"]
    assert c["between"] == ["security", "data-science"]
    assert c["clarity"] == "mixed" and len(c["shares"]) == 9
    assert sum(c["shares"].values()) == 100
    assert sum(c["probabilities"].values()) == pytest.approx(1)
    assert c["confidence"] == c["probabilities"]["security"] != 0.43
    for row in [
        {"none": 0},
        {"bad": 100},
        {"security": True},
        {"security": -1, "none": 100},
    ]:
        with pytest.raises(ValueError):
            classify(
                lambda _, schema, row=row: {
                    "x": dict(
                        best=next(iter(row)),
                        shares=dict.fromkeys([*CAT, "none"], 0) | row,
                    )
                },
                {"x": [PAGE]},
                CAT,
            )


def test_search():
    rows = [
        dict(
            id=str(i),
            group=str(i // 2),
            title="Block " + str(i),
            tools=[],
            bullets=["Performed the task " + str(i)],
        )
        for i in range(12)
    ]
    j = posting()
    prompts = []

    def order(ids):
        return [dict(id=i, reason="Shows the task", bullet=0) for i in ids]

    def ask(p, schema):
        prompts.append(p)
        if len(prompts) == 1:
            return {"case": []}
        if "Choose the strongest" in p:
            return {"case": order("0246")}
        if "demonstrated work (grades" in p:
            return {
                "case": [
                    dict(id="0", need=0, bullet=0, grade=2, quote="Performed the task")
                ]
            }
        return {
            "case": {
                "focused": order("8246"),
                "swaps": [dict(current=k, replacement="3") for k in "24"],
                "unproved": [],
            }
        }

    def reader(p, schema):
        if len(schema["properties"]) == 12:
            return {
                str(i): points(
                    {
                        "data-science": 100 if i % 2 == 0 else 0,
                        "none": 0 if i % 2 == 0 else 100,
                    }
                )
                for i in range(12)
            }
        return {
            "0": points({"data-science": 40, "security": 60}),
            "1": points({"data-science": 70, "security": 30}),
        }

    result = pick(library(rows), j, 4, ask, reader)
    assert len(prompts) == 4 and all(
        POST.splitlines()[1] in x and "Block 11" in x
        for x in [*prompts[:2], prompts[-1]]
    )
    assert json.dumps(CAT["data-science"]["guide"], ensure_ascii=False) in prompts[0]
    assert result["lineups"][0]["ids"] == list("0246")
    assert (
        result["higher_share"]["score"] == 70 and result["swaps"]["0"][0]["id"] == "8"
    )
    field = pick(library(rows), dict(j, field_only=True), 4, ask, reader)
    assert field["lineups"][0]["ids"] == list("8246") and field["higher_share"] is None
    assert result["swaps"]["2"] and not result["swaps"]["4"]
    assert (
        result["lineups"][0]["projects"][0]["reasons"][0]["proof"]["quote"]
        == rows[0]["bullets"][0]
    )
    with pytest.raises(ValueError):
        library([{}])
    for invalid in [
        order("0146"),
        order("0249")[:-1],
        order("024z"),
        [dict(id="0", reason="fake", bullet=1), *order("246")],
    ]:
        with pytest.raises(ValueError, match="after retry"):
            pick(
                library(rows),
                j,
                4,
                lambda _, schema, invalid=invalid: {"case": invalid},
                reader,
            )


def test_cache_identity(tmp_path):
    m = Scripted(lambda s, p: "{}")
    for p in ["a", "a", "b"]:
        request(p, tmp_path, m, schemas.obj())
    m.name = "other"
    request("a", tmp_path, m, schemas.obj())
    assert m.calls == 3


def test_no_provider(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PATH", "")
    assert (
        main(["job", "bench/sample-job.txt", "--out", str(tmp_path / "out.json")]) == 2
    )
    assert "Model" in capsys.readouterr().err


def test_codex_startup_warning(monkeypatch):
    events = [
        dict(type="item.completed", item=dict(type="error")),
        dict(type="turn.started"),
        dict(type="item.completed", item=dict(type="agent_message", text="{}")),
        dict(type="turn.completed", usage=dict(input_tokens=100, output_tokens=2)),
    ]

    def mock(cmd, **kw):
        assert MODELS["default"] in cmd and "--ignore-user-config" in cmd
        assert not any("login" in x for x in cmd)
        return subprocess.CompletedProcess(cmd, 0, "\n".join(map(json.dumps, events)))

    monkeypatch.setattr(subprocess, "run", mock)
    assert Codex()("read", "x", schemas.obj()).text == "{}"


def test_job_and_field_need_sets_are_graded_separately(tmp_path, monkeypatch):
    def answer(_, p):
        if "Allocate exactly" in p:
            return json.dumps(
                {"page": points({"data-science": 62, "data-analytics": 38})}
            )
        if "Advise this" in p:
            return json.dumps(
                dict(
                    pulls="Reporting",
                    drop=[],
                    move_up=["Saffron"],
                    order=["Saffron"],
                    swaps=[],
                )
            )
        rows = (
            EVIDENCE
            if "Job: null" in p
            else [["Saffron", "projects", 0, 2, EVIDENCE[0][4]]]
        )
        return json.dumps({"page": evidence(rows)})

    model = Scripted(answer)
    monkeypatch.setattr("backchannel.workflow.provider", lambda _: model)
    src = tmp_path / "resume.txt"
    src.write_text(PAGE)
    jobfile = tmp_path / "profile.json"
    jobfile.write_text(json.dumps(posting()))
    dest = tmp_path / "screen.json"
    assert main(["screen", str(src), "--job", str(jobfile), "--out", str(dest)]) == 0
    assert model.calls == 4
    assert load(dest)["required"]["met"][0]["proof"]["quote"] == EVIDENCE[0][4]


def test_research_duties_do_not_compete_with_other_roles(tmp_path, monkeypatch):
    page = "Mina Dovell\nPROJECTS\nWillow\nCompared two training schedules with equal compute.\nRepeated across six random splits."
    src = tmp_path / "research.txt"
    src.write_text(page)

    def answer(_, p):
        assert "Dovell" not in p
        if "Allocate exactly" in p:
            return json.dumps(
                {"page": points({"ai-research": 85, "machine-learning": 15})}
            )
        if "Advise this" in p:
            return json.dumps(
                dict(
                    pulls="Also trained models.",
                    order=["Willow"],
                    drop=[],
                    move_up=["Willow"],
                    swaps=[],
                )
            )
        if "Read this role independently" in p:
            assert CAT["ai-research"]["guide"] in p
            return json.dumps(
                {
                    "page": evidence(
                        [
                            ["Willow", "projects", 4, 2, page.splitlines()[3]],
                            ["Willow", "projects", 21, 2, page.splitlines()[4]],
                            ["Willow", "projects", 3, 3, "Published the benchmark"],
                        ]
                    )
                }
            )
        return json.dumps({"page": evidence([["Willow", "projects", -1, 0, "Willow"]])})

    monkeypatch.setattr("backchannel.workflow.provider", lambda _: Scripted(answer))
    out = tmp_path / "screen.json"
    assert main(["screen", str(src), "--field", "ai-research", "--out", str(out)]) == 0
    result = load(out)
    assert result["fields"]["ai-research"]["work"] == 2
    assert result["target"]["move_up"] == ["Willow"] and result["target"]["share"] == 85


def test_weak_page_fails_and_render_escapes_text(tmp_path, monkeypatch):
    def reply(_, p):
        if "Allocate exactly" in p:
            return json.dumps(
                {"page": points({"data-science": 62, "data-analytics": 38})}
            )
        if "Advise this" in p:
            return json.dumps(
                dict(
                    pulls="Reporting",
                    drop=[],
                    move_up=["<script>"],
                    order=["<script>"],
                    swaps=[],
                )
            )
        return json.dumps(
            {
                "page": evidence(
                    [
                        [
                            "<script>",
                            "projects",
                            20,
                            1,
                            "Designed a controlled test with two groups.",
                        ]
                    ]
                )
            }
        )

    monkeypatch.setattr("backchannel.workflow.provider", lambda _: Scripted(reply))
    src = tmp_path / "resume.txt"
    src.write_text(PAGE.replace("Saffron", "<script>"))
    assert (
        main(["screen", str(src), "--field", "data-science", "--out", str(tmp_path)])
        == 1
    )
    html = (tmp_path / "report.html").read_text()
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_vote_uses_positions_and_avoids_repeated_groups():
    from backchannel.search import checked_order, vote

    blocks = [dict(id=k, title=k, bullets=[k], group=k.lower()) for k in "aAbcde"]

    def read(ids):
        return checked_order([[k, "because", 0] for k in ids], blocks, 3)

    proposals = [read(ids) for ids in ("bcd", "ace", "abd")]
    result = vote(proposals, blocks)
    assert result["ids"] == ["a", "c", "d"]
    assert [p["reasons"][0]["proof"]["quote"] for p in result["projects"]] == result[
        "ids"
    ]
    # First read places another variant of the winning group second.
    assert vote([read("bAc"), read("abc"), read("ade")], blocks)["ids"] == [
        "a",
        "b",
        "c",
    ]


@pytest.mark.parametrize("field", [True, False])
def test_cli_field_and_outside_post(tmp_path, monkeypatch, field):
    def answer(_, p):
        if "demonstrated work (grades" in p:
            return json.dumps({"case": []})
        if '"3": [' in p:
            return json.dumps({str(i): points({"security": 100}) for i in range(4)})
        rows = [dict(id=k, reason="reason", bullet=0) for k in "abc"]
        if "Choose the strongest" in p:
            return json.dumps({"case": rows})
        if "maximizing target" in p:
            return json.dumps(
                {
                    "case": {
                        "focused": [dict(id="d", reason="reason", bullet=0), *rows[1:]],
                        "swaps": [],
                        "unproved": [],
                    }
                }
            )
        return json.dumps(
            {
                "0": points({"security": 25, "none": 75}),
                "1": points({"security": 90, "none": 10}),
            }
        )

    model = Scripted(answer)
    monkeypatch.setattr("backchannel.workflow.provider", lambda name: model)
    lib, post, out = [
        tmp_path / name for name in ("lib.json", "post.json", "pick.json")
    ]
    lib.write_text(
        json.dumps(
            [
                dict(id=k, group=k, title=k, tools=[], bullets=["Checked controls"])
                for k in "abcd"
            ]
        )
    )
    post.write_text(json.dumps(posting(dict(JOB, shares={"none": 100}))))
    aim = ["--field", "security"] if field else ["--job", str(post)]
    assert (
        main(["pick", *aim, "--library", str(lib), "--slots", "3", "--out", str(out)])
        == 0
    )
    answer = load(out)
    assert answer["lineups"][0]["ids"] == list("dbc" if field else "abc")
    assert ("warning" in answer) != field

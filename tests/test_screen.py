import json
from pathlib import Path

import pytest

from backchannel.fields import extract, field, learn, profile
from backchannel.posting import Posting
from backchannel.resume import Resume
from backchannel.screen import DATA, best, evidence, screen


def test_train_from_counts():
    rows = [
        json.loads(line)
        for line in Path("bench/training.jsonl").read_text().splitlines()
    ]
    assert learn(rows) == json.loads(DATA.read_text())
    assert len(rows) == 688 and all(type(r["company"]) is int for r in rows)
    assert not any("url" in r for r in rows)
    x = {"company": "a", "needs": {"SQL": "required"}, "level": "intern", "gates": []}
    assert (
        profile([x] * 20 + [dict(x, company="b", needs={})])["needs"]["SQL"]["rate"]
        == 0.5
    )


def test_fields():
    assert not field("Software Engineer") and not field("UX Researcher, AI")
    assert field("Forward Deployed Engineer") == "ai-engineering"
    assert field("Machine Learning Research Scientist") == "ai-research"
    n, g, l = extract(
        "Minimum qualifications\nPython or JavaScript\n3+ years of experience\nPreferred qualifications\nSQL\nPhD"
    )
    assert n == {"JavaScript or Python": "required", "SQL": "preferred"}
    assert g == {"years": 3} and l == "experienced"
    assert extract("SQL", "Data Analyst Intern")[2] == "intern"
    assert extract("SQL", "New Grad Data Analyst")[2] == "entry"


def test_spam_and_clauses():
    data, warnings = evidence(
        Resume(
            "Wrote Python scripts to process data. Tools: Git, AWS. SQL SQL SQL.\nNo Java experience.",
            hidden="Rust",
        )
    )
    assert warnings
    assert [
        best(data.values(), s)["grade"]
        for s in ("Python", "AWS", "SQL", "Java", "Rust")
    ] == [
        2,
        1,
        0,
        0,
        0,
    ]


def test_code_and_points():
    class Source:
        name, commit = "queue", "abcde"

        def __init__(self):
            self.files = {"a.py": 42, "test.md": 13}

        def text(self, f):
            return "import torch as t\nimport jax\nt.ones(3)\n# SQL"

    paper = Resume(
        "Project: queue\nUsed PyTorch and Python to train models.\nProject: report\nCreated SQL dashboards in Tableau for 80 users.\nSkills: AWS"
    )
    job = Posting(
        "Data Engineer",
        "",
        "Required\nPython or Java\nPyTorch\nSQL\nAWS\n5 years of experience",
    )
    result = screen(paper, [Source()], job=job, about="2 years")
    rows = {r["need"]: r["proof"] for r in result["posting"]["rows"]}
    assert rows["Java or Python"]["grade"] == 4 and rows["PyTorch"]["source"].endswith(
        "a.py:3"
    )
    assert (
        rows["SQL"]["grade"] == 3
        and rows["SQL"]["line"] == 4
        and rows["AWS"]["grade"] == 1
    )
    assert result["posting"]["gates"]["years"]["status"] == "below stated years"
    assert result["fields"]["data-analytics"]["projects"][0][0] == "report"
    for f in result["fields"].values():
        assert sum(r["points"] for r in f["rows"]) == pytest.approx(f["score"])
        assert sum(r["possible"] for r in f["rows"]) == pytest.approx(100)


def test_unknown_post():
    with pytest.raises(ValueError):
        screen(Resume("SQL"), job=Posting("Role", "", "unknown"))


def test_frozen_ranking_replay():
    from bench.fields import ndcg, rank

    profiles = json.loads(DATA.read_text())
    train = {
        json.loads(line)["company"]
        for line in Path("bench/training.jsonl").read_text().splitlines()
    }
    rows = [
        json.loads(line)
        for line in Path("bench/transfer_results/final.jsonl").read_text().splitlines()
    ]
    assert not train.intersection(r["company"] for r in rows)
    assert len(rows) == 517 and not any("url" in r for r in rows)
    for row in rows:
        order = rank(profiles[row["field"]]["needs"])
        assert round(ndcg(order, row["needs"]), 7) == row["ranking"]["field"]
    assert ndcg(["Python", "Java"], {"Java or Python": "required"}) == 1
    assert ndcg(["SQL"], {}) == 0


def test_invalid_label_batches_are_errors():
    from bench.prompts import parse

    q = {"1": {"needs": ["SQL", "ML"]}}
    for s in ["{}", '{"1":12}', '{"1":"1"}', '{"1":"44"}']:
        with pytest.raises(ValueError):
            parse(s, q)


def test_gates_and_identity_do_not_score():
    from backchannel.resume import redact
    from backchannel.screen import check_gates

    job = Posting(
        "Intern",
        "",
        "Required\nSQL\n3 years of experience\nGraduate between 2027 and 2028\nActive security clearance\nNo sponsorship\nPhD",
    )
    _, gates, _ = extract(job.text)
    checks = check_gates(
        gates, "Graduating 2029. Need sponsorship. No PhD. No clearance."
    )
    assert checks["graduation"]["status"] == "year outside range"
    assert all(
        checks[k]["status"] == "possible mismatch"
        for k in ["PhD", "authorization", "clearance"]
    )
    results = []
    for name, school, years in [
        ("Example A", "Sample College", 2),
        ("Example B", "Another University", 4),
    ]:
        text = redact(
            f"{name}\n{school}\nProject: Trends\nUsed SQL to monitor traffic.", name
        )
        results.append(screen(Resume(text), job=job, about=f"{years} years"))
    assert {r["need"]: r["mode"] for r in results[0]["posting"]["rows"]} == {
        "SQL": "required"
    }
    assert "clearance" in results[0]["posting"]["gates"]
    assert results[0]["fields"] == results[1]["fields"]
    assert results[0]["posting"]["score"] == results[1]["posting"]["score"]
    assert (
        results[0]["posting"]["gates"]["years"]
        != results[1]["posting"]["gates"]["years"]
    )


def test_evidence_order_and_hidden_text():
    def score(text, hidden=""):
        return screen(Resume(text, hidden=hidden), field="data-science")["fields"][
            "data-science"
        ]["score"]

    no = score("Project: Trends")
    listed = score("Skills: SQL")
    used = score("Used SQL to reconcile invoices.")
    measured = score("Used SQL to reconcile invoices for 300 users.")
    assert no < listed < used < measured
    assert score("SQL SQL SQL SQL") == score("", hidden="Used SQL for invoices.") == no

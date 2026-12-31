"""One snapshot pass. Keep the blind questions separate from predictions."""

import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

from backchannel.fields import PATTERNS, learn
from backchannel.resume import Resume
from backchannel.screen import best, check_gates, evidence
from bench.fields import DATA, anonymous, evaluate, read, split

# Synthetic work histories. Draw only after the board split, independent of individual needs.
HISTORIES = {
    "ai-engineering": [
        "Client delivery intern\nBuilt a retrieval agent in Python for customers with missing invoices. Deployed an API that cut wait time by 24%.\nSkills: LLMs, Docker, AWS",
        "Project: Intake\nConnected two support systems with TypeScript. Designed evaluations for a prompt workflow with field staff.\nNo production experience.",
        "Solutions associate\nShipped LLM integrations to 12 customers. Prototyped a tool to route failed orders to a human.\nTools: Kubernetes, JavaScript",
    ],
    "machine-learning": [
        "Project: Classifier\nTrained models in PyTorch for damaged parcel detection. Reduced inference latency by 40 ms.\nSkills: Python, GPUs, SQL",
        "Lab internship\nCompared two embeddings on news search. Deployed a machine learning service in production using Docker.\nTools: JAX, AWS",
        "Project: Vision\nTuned a computer vision model for low light. Built a CUDA benchmark with 2x throughput.\nInterested in reinforcement learning.",
    ],
    "ai-research": [
        "Research assistant\nPublished a paper on reinforcement learning. Ran experiments with PyTorch on reward drift.\nSkills: Python, LLMs",
        "Project: Recall\nReplicated a retrieval study on synthetic documents. Designed an evaluation suite for agents, improving recall by 9 points.\nTools: JAX",
        "Visiting student\nEvaluated large language models on proof tasks. Coauthored a workshop publication about reasoning.\nNo GPU training experience.",
    ],
    "data-science": [
        "Product fellow\nDesigned A/B tests for search. Analyzed SQL logs with Python to measure retention. Presented metrics to stakeholders.\nSkills: R",
        "Project: Visits\nUsed statistical regression for demand forecasting, reducing error by 12%. Created dashboards for clinicians.\nTools: SQL, Tableau",
        "Decision analyst\nEstimated treatment effects with matched cohorts. Ran experiments in R and published a decision memo.\nSkills: causal inference, Python",
    ],
    "data-analytics": [
        "Operations associate\nCreated Tableau dashboards for 60 users. Wrote SQL to reconcile subscription renewals.\nSkills: dbt, Looker",
        "Project: Orders\nAutomated reporting for warehouse managers. Presented weekly metrics to product stakeholders.\nTools: Power BI, Python",
        "Business intern\nMaintained Looker dashboards and documented definitions for support tickets. No SQL experience.\nSkills: statistics, visualization",
    ],
    "data-engineering": [
        "Platform intern\nBuilt ETL pipelines with Airflow for billing data. Wrote data quality checks in Python that cut retries by 16%.\nTools: AWS, SQL",
        "Project: Stream\nMigrated sensor events to Kafka. Operated Spark jobs in production and investigated failed partitions.\nSkills: Scala, dbt",
        "Data associate\nMaintained SQL models in Snowflake. Designed monitoring for late warehouse feeds.\nPlanning to learn Kubernetes.",
    ],
    "security": [
        "SOC intern\nInvestigated threats in a SIEM. Automated detection rules in Python and cut false positives by 15%.\nSkills: AWS, Linux",
        "Project: Access\nAudited IAM policies in staging. Wrote an incident response playbook for the security team.\nTools: SQL, Docker",
        "Operations rotation\nTracked vulnerabilities across Linux hosts. Coordinated patch reviews with customers.\nSkills: detection, network security",
    ],
}
EXTRAS = [
    "Built a Python tool to compare monthly costs.",
    "Presented a dashboard to customers.",
    "Maintained an internal API in production.",
    "Tools: SQL, JavaScript, Docker.",
    "Designed experiments with a research team.",
    "No experience with AWS or Azure.",
    "Automated a reporting workflow.",
    "Skills: machine learning, statistics.",
]


def pairs(rows, rng):
    by = defaultdict(list)
    for r in rows:
        if r["needs"]:
            by[r["company"]].append(r)
    for company, posts in sorted(by.items()):
        post = rng.choice(posts)
        text = rng.choice(HISTORIES[post["field"]]) + "\n" + rng.choice(EXTRAS)
        yield {"company": company, "resume": text, "needs": sorted(post["needs"])}


def changes():
    for i, skill in enumerate(
        ("Python", "Java", "SQL", "Rust", "TypeScript", "Scala", "JavaScript", "PyTorch")
    ):
        work = [
            "Used Python to process weekly orders.",
            "Maintained a Java service for invoice routing.",
            "Wrote SQL for the inventory team.",
            "Built a Rust sensor reader for the lab.",
            "Implemented a TypeScript parser for incoming receipts.",
            "Migrated a usage tracker to Scala.",
            "Shipped a JavaScript editor for dispatchers.",
            "Trained a PyTorch classifier on shop images.",
        ][i]
        base = (
            "Name: Example A\nEducation: Sample College\nProject: Parcel\n"
            + work
            + "\nMaintained delivery records for a regional retailer."
        )
        for kind, text, need, answer in [
            ("base", base, skill, 2),
            ("remove", base.replace(work, ""), skill, 0),
            ("list", base.replace(work, "Skills: " + skill), skill, 1),
            ("stuff", base.replace(work, " ".join([skill] * 5)), skill, 0),
            ("hidden", base.replace(work, ""), skill, 0),
            ("layout", base.replace("\n", "\n\n* "), skill, 2),
            ("name", base.replace("Example A", "Example B"), skill, 2),
            ("school", base.replace("Sample College", "Example College"), skill, 2),
            ("gate-met", base + "\n4 years of experience", "minimum 3 years", 2),
            ("gate-changed", base + "\n4 years of experience", "minimum 5 years", 0),
        ]:
            yield {
                "unit": i,
                "kind": kind,
                "resume": text,
                "needs": [need],
                "answer": str(answer),
                "hidden": work if kind == "hidden" else "",
            }


def predict(case):
    text = case["resume"]
    groups, _ = evidence(Resume(text, hidden=case.get("hidden", "")))
    rules, keywords = "", ""
    for n in case["needs"]:
        if m := re.fullmatch("minimum ([0-9]+) years", n):
            status = check_gates({"years": int(m[1])}, text)["years"]["status"]
            rules += "2" if status.startswith("enough") else "0"
            keywords += "2" if re.search(r"\byears\b", text) else "0"
        else:
            rules += str(best(groups.values(), n)["grade"])
            keywords += "2" if any(PATTERNS[s].search(text) for s in n.split(" or ")) else "0"
    return {"rules": rules, "keywords": keywords}


def prepare(folder, out):
    train, check, final = split(folder)
    if len({p.stem[2:] for p in train + check + final}) != 77:
        raise ValueError("Company overlap")
    design = list(read(train))
    profiles = learn(design)
    if profiles != json.loads(DATA.read_text()):
        raise ValueError("Training profiles changed")
    rows = list(evaluate(design, read(final), profiles))
    with (out / "final.jsonl").open("x") as f:
        f.writelines(json.dumps(r) + "\n" for r in anonymous(rows))
    rng = random.Random(187)
    cases = [*pairs(rows, rng), *changes()]
    number = {c: i for i, c in enumerate(sorted({r["company"] for r in rows}))}
    cases = [c | {"company": number[c["company"]]} if "company" in c else c for c in cases]
    rng.shuffle(cases)
    cases = {str(i): dict(c, **predict(c)) for i, c in enumerate(cases)}
    (out / "cases.json").write_text(json.dumps(cases, indent=1) + "\n")
    (out / "questions.json").write_text(
        json.dumps({k: {n: c[n] for n in ("resume", "needs")} for k, c in cases.items()})
    )


if __name__ == "__main__":
    prepare(sys.argv[1], Path(sys.argv[2]))

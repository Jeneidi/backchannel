"""Candidate-side work sample coverage. This module makes no model calls."""

import ast
import json
import re
from pathlib import Path

from .fields import GATES, IDEA, PATTERNS, extract
from .resume import ORDERS

DATA = Path(__file__).with_name("profiles.json")
PROOF = ("missing", "listed", "used", "measured", "code")
ACTION = re.compile(
    r"\b(?:built|made|created|developed|ran|implemented|wrote|designed|led|delivered|analy[sz]ed|trained|tested|used|operated|optimized|deployed|launched|shipped|released|produced|constructed|maintained|migrated|authored|integrated|automated|managed|improved|reduced|cut|increased|evaluated|monitored|published|scaled|measured|investigated|tuned|configured|diagnosed|presented|partnered|worked|collaborated|supported|visualized|tracked|modeled|audited|detected|decreased|processed|saved|served|replaced|fine-tuned|implemented|build|design|deploy|train|maintain)\b",
    re.IGNORECASE,
)
RESULT = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|x\b|ms\b|seconds?\b|minutes?\b|hours?\b|requests?/s|points?\b|users?\b|customers?\b)|\b(?:precision|recall|accuracy|F1|AUC)\D{0,12}0\.\d+",
    re.IGNORECASE,
)
NEGATIVE = re.compile(
    r"\b(?:no|without|never|not|lack|currently learning|learning to|planning to|plan to|interested in|exposure to|want to|seeking)\b[^.;]{0,45}$",
    re.IGNORECASE,
)
HEAD = re.compile(r"^(?:project|work sample)\s*[:|/-]\s*(.+)$", re.IGNORECASE)
LIBS = {
    "torch": "PyTorch",
    "tensorflow": "TensorFlow",
    "jax": "JAX",
    "airflow": "Airflow",
    "pyspark": "Spark",
    "kafka": "Kafka",
    "boto3": "AWS",
}


def code_refs(repo):
    """Find executable syntax in pinned blobs, never comments, READMEs or bare imports."""
    refs = {}
    paths = sorted(f for f in repo.files if f.endswith((".py", ".sql")) and repo.files[f] < 200_000)
    for file in paths[:100]:
        body = repo.text(file)
        if not body:
            continue

        def cite(skill, line, file=file):
            refs.setdefault(skill, f"{repo.name}@{repo.commit[:10]} {file}:{line}")

        if file.endswith(".sql"):
            for i, line in enumerate(body.splitlines(), 1):
                if re.match(r"^\s*select\b.+\bfrom\b", line, re.IGNORECASE):
                    cite("SQL", i)
                    break
            continue
        try:
            tree = ast.parse(body)
        except (ValueError, SyntaxError, RecursionError):
            continue
        aliases = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for item in node.names:
                    root = (getattr(node, "module", None) or item.name).split(".")[0]
                    if root in LIBS:
                        aliases[item.asname or item.name.split(".")[0]] = LIBS[root]
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                cite("Python", node.lineno)
                target = node.func
                while isinstance(target, ast.Attribute):
                    target = target.value
                if isinstance(target, ast.Name) and target.id in aliases:
                    cite(aliases[target.id], node.lineno)
    return refs


def evidence(paper, repos=()):
    warnings = []
    if paper.hidden:
        warnings.append("Hidden text or invisible characters found. Check the exported PDF.")
    if paper.orders:
        warnings.append("Directions to a reviewer were ignored.")
    if re.search(r"\S[ \t]{5,}\S|�|\(cid:\d+\)", paper.text):
        warnings.append("Possible columns or damaged text. Check the extracted line order.")
    if len(paper.text.splitlines()) < 3:
        warnings.append("Few line breaks. Separate projects and results onto their own lines.")
    projects = {}
    current = ""
    by_project = {}
    refs = {r.name.lower(): code_refs(r) for r in repos}
    ignored = 0
    for i, raw in enumerate(paper.text.splitlines(), 1):
        line = raw.strip(" \t#•*-")
        if not line or ORDERS.search(line):
            continue
        if re.fullmatch(
            r"(?:technical )?skills|education|(?:work |professional )?experience|summary|projects|certifications",
            line,
            re.IGNORECASE,
        ):
            current = ""
            continue
        heading = HEAD.match(line)
        if heading or raw.lstrip().startswith("### "):
            title = (heading[1] if heading else line).split("|")[0].strip()
            current = title
            projects.setdefault(current, [])
            projects[current].append(line)
            if "|" not in line:
                continue
            line = line.split("|", 1)[1].strip()
        if re.match(
            r"^(?:(?:technical )?skills|tools|languages|education|about|experience)\s*:",
            line,
            re.IGNORECASE,
        ):
            current = ""
        if re.search(r"\[school\]|\[name\]|university|college|^education:|^name:", line, re.IGNORECASE):
            continue
        if current:
            projects[current].append(line)
        content = re.sub(r"https?://\S+", "", line)
        for clause in re.split(r";\s*|(?<=[.!?])\s+", content):
            if re.search(r"\b(\w+)(?:[ ,;/]+\1\b){2,}", clause, re.IGNORECASE) or re.match(
                r"keywords?\s*:", clause, re.IGNORECASE
            ):
                ignored += 1
                continue
            for skill, pat in PATTERNS.items():
                match = pat.search(clause)
                if not match or NEGATIVE.search(clause[: match.start()]):
                    continue
                used = (
                    ACTION.search(clause)
                    and len(clause.split()) >= 4
                    and not re.match(r"^(skills|tools|languages):", clause, re.IGNORECASE)
                )
                grade = (3 if RESULT.search(clause) else 2) if used else 1
                bucket = by_project.setdefault(current, {})
                if grade > bucket.get(skill, {}).get("grade", 0):
                    bucket[skill] = {"grade": grade, "line": i, "text": line, "project": current}
    if ignored:
        warnings.append(f"Ignored {ignored} keyword spam fragments.")
    for project, lines in projects.items():
        for name, proof in refs.items():
            if name == project.lower() or any(
                re.search(
                    r"github\.com/[\w.-]+/" + re.escape(name) + r"(?:\.git)?(?:[/\s)]|$)", l, re.IGNORECASE
                )
                for l in lines
            ):
                for skill, ev in by_project.get(project, {}).items():
                    if skill in proof and ev["grade"] >= 2:
                        ev.update(grade=4, source=proof[skill])
    if not projects:
        warnings.append("No project headings found. Use “Project: name” before each work sample.")
    return by_project, warnings


def best(groups, need):
    return max(
        (dict(x, skill=s) for g in groups for s in need.split(" or ") if (x := g.get(s))),
        key=lambda e: e["grade"],
        default={"grade": 0},
    )


def grade(items, groups):
    total = sum(x["weight"] for x in items.values())
    if not total:
        raise ValueError("No recognized needs to score")
    rows = []
    for n, x in sorted(items.items(), key=lambda pair: (-pair[1]["weight"], pair[0])):
        proof = best(groups, n)
        possible = 100 * x["weight"] / total
        rows.append(
            dict(
                need=n,
                proof=proof,
                points=possible * (0, 0.2, 0.6, 0.85, 1)[proof["grade"]],
                possible=possible,
                idea=IDEA[n.split(" or ")[0]],
                **x,
            )
        )
    return {"score": sum(r["points"] for r in rows), "rows": rows}


def check_gates(gates, about):
    """Only compare explicit facts. Silence and ambiguous clauses require review."""
    result = {}
    for k, clause in gates.items():
        status = "check manually"
        if k == "years" and (m := re.search(r"\b(\d{1,2})\+? years?\b", about, re.IGNORECASE)):
            status = "enough stated years" if int(m[1]) >= clause else "below stated years"
        if k in {"degree", "PhD", "clearance", "authorization", "location"}:
            if re.search(GATES[k], about, re.IGNORECASE):
                status = "mentioned, compare details"
            if k == "PhD" and re.search(r"\bno PhD\b", about, re.IGNORECASE):
                status = "possible mismatch"
            if (
                k == "authorization"
                and re.search("need[s]? (?:visa )?sponsorship", about, re.IGNORECASE)
                and re.search(
                    "no sponsorship|cannot sponsor|not sponsor|unable to sponsor", clause, re.IGNORECASE
                )
            ):
                status = "possible mismatch"
            if k == "clearance" and re.search(r"\bno (?:active )?clearance", about, re.IGNORECASE):
                status = "possible mismatch"
        if k == "graduation":
            years = [int(y) for y in re.findall("20[0-9]{2}", clause)]
            if years and (m := re.search(r"graduat\w*.{0,25}?(20\d\d)", about, re.IGNORECASE)):
                status = (
                    "year in range, check month"
                    if min(years) <= int(m[1]) <= max(years)
                    else "year outside range"
                )
        result[k] = {"ask": clause, "status": status}
    return result


def screen(paper, repos=(), field=None, job=None, about=""):
    groups, warnings = evidence(paper, repos)
    profiles = json.loads(DATA.read_text())

    def match(items):
        summary = grade(items, groups.values())
        scores = {k: grade(items, [v])["score"] for k, v in groups.items() if k}
        summary["projects"] = sorted(scores.items(), key=lambda p: -p[1])
        return summary

    fields = {}
    for k, p in profiles.items():
        if field and k != field:
            continue
        order = sorted(p["needs"], key=lambda n: (-p["needs"][n]["weight"], n))
        fields[k] = dict(match({n: p["needs"][n] for n in order[:10]}), profile=p)
    if not fields:
        raise ValueError("Unknown field")
    report = {"warnings": warnings, "fields": dict(sorted(fields.items(), key=lambda p: -p[1]["score"]))}
    if job:
        # Clearance is an eligibility condition, not domain experience.
        needs, gates, level = extract(job.text, job.title)
        if re.search(r"\bsecurity clearance\b", job.text, re.IGNORECASE):
            skills_only = re.sub(r"\bsecurity clearance\b", "clearance", job.text, flags=re.IGNORECASE)
            needs, _, _ = extract(skills_only, job.title)
        items = {
            n: {"weight": {"required": 1, "preferred": 0.5, "mentioned": 0.65}[mode], "mode": mode}
            for n, mode in needs.items()
        }
        report["posting"] = dict(
            match(items), title=job.title, level=level, gates=check_gates(gates, about + "\n" + paper.text)
        )
    return report

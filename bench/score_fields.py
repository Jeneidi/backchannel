"""Replay the paired comparisons from public predictions. No API calls or raw posts."""

import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from bench.prompts import parse
from bench.transfer import predict


def interval(values):
    rng = random.Random(2026)
    draws = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(10000))
    return [round(100 * x, 2) for x in (fmean(values), draws[250], draws[9749])]


def compare(groups, primary):
    by = {unit: {m: fmean(row[m] for row in rows) for m in rows[0]} for unit, rows in groups.items()}
    result = {}
    for m in next(iter(by.values())):
        result[m] = interval([r[m] for r in by.values()])
        if m != primary:
            result[primary + " minus " + m] = interval([r[primary] - r[m] for r in by.values()])
    return result


def analyze(folder):
    rows = [json.loads(line) for line in (folder / "final.jsonl").read_text().splitlines()]
    result = {
        "posts": len(rows),
        "companies": len({r["company"] for r in rows}),
        "empty": sum(not r["needs"] for r in rows),
    }
    for task, primary in [("ranking", "field"), ("pred", "blend")]:
        groups = defaultdict(list)
        for r in rows:
            groups[r["company"]].append(
                r[task] if task == "ranking" else {m: v == r["field"] for m, v in r[task].items()}
            )
        result[task] = compare(groups, primary)
    result["by_field"] = {}
    for field in sorted({r["field"] for r in rows}):
        groups = defaultdict(list)
        for r in rows:
            if r["field"] == field:
                groups[r["company"]].append(r["ranking"])
        result["by_field"][field] = {"companies": len(groups), **compare(groups, "field")}
    cases = json.loads((folder / "cases.json").read_text())
    labels = {m: parse((folder / (m + ".answers")).read_text(), cases) for m in ("astra", "opus", "luna")}
    decisions = json.loads((folder / "decisions.json").read_text())
    disagreements = set()
    tasks = {key: defaultdict(list) for key in ["judgments", "demonstrated", "planted"]}
    kinds = defaultdict(list)
    for k, c in cases.items():
        outputs = predict(c)
        if any(c[m] != v for m, v in outputs.items()):
            raise ValueError("Prediction drift")
        outputs["luna"] = labels["luna"][k]
        if "answer" in c:
            hit = {m: s == c["answer"] for m, s in outputs.items()}
            tasks["planted"][c["unit"]].append(hit)
            kinds[c["kind"]].append(hit)
            continue
        for i, (a, b) in enumerate(zip(labels["astra"][k], labels["opus"][k], strict=True)):
            gold = a
            if a != b:
                key = f"{k}.{i}"
                disagreements.add(key)
                gold = decisions[key][0]
                if gold not in list("0123") or not decisions[key][1]:
                    raise ValueError("Bad resolution")
            tasks["judgments"][c["company"]].append({m: s[i] == gold for m, s in outputs.items()})
            tasks["demonstrated"][c["company"]].append(
                {m: (s[i] >= "2") == (gold >= "2") for m, s in outputs.items()}
            )
    if disagreements != decisions.keys():
        raise ValueError("Resolution key mismatch")
    result["disagreements"] = len(disagreements)
    for task, groups in tasks.items():
        result[task] = {
            "n": sum(map(len, groups.values())),
            "units": len(groups),
            **compare(groups, "rules"),
        }
    result["change_hits"] = {k: {m: sum(r[m] for r in rs) for m in rs[0]} for k, rs in kinds.items()}
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            analyze(
                Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("transfer_results")
            ),
            indent=1,
        )
    )

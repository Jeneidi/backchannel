"""Replay the frozen whole-page trial using anonymous observations only."""

import random
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from backchannel.catalog import load, roles

ROOT = Path(__file__).parent / "whole_results"
ARMS = ("ours", "luna", "haiku", "tfidf")
BARS = {"first": 0.90, "lead": 0.85, "wrong": 0.05, "refused": 0.25}


def estimate(values, stat=fmean):
    if not values:
        return None
    rng = random.Random(71)
    draws = sorted(stat(rng.choices(values, k=len(values))) for _ in range(2000))
    return [round(v, 6) for v in (stat(values), draws[50], draws[1950])]


def agreed(r):
    a, b = r["votes"]
    return a if a and a == b else None


def calibration(rows):
    gaps = [0.0] * 10
    for correct, p in rows:
        gaps[min(9, int(10 * p))] += correct - p
    return sum(map(abs, gaps)) / len(rows)


def macro(rows):
    grouped = defaultdict(list)
    for k, right in rows:
        grouped[k].append(right)
    return fmean(map(fmean, grouped.values()))


def page_results(pages):
    rows = [r for r in pages if agreed(r)]
    result = {}
    for k in roles():
        members = [r for r in rows if agreed(r) == k]
        good = [r for r in members if r["depth"] != "weak"]
        negative = [r for r in rows if agreed(r) != k or r["depth"] == "weak"]
        leads = [r for r in good if r["brief"] == k]
        values = dict(
            first=[r["ours"] == k for r in members],
            lead=[r["lead"] for r in leads],
            wrong=[k in r["passed"] for r in negative],
            refused=[k not in r["passed"] for r in good],
        )
        result[k] = {
            name: dict(n=len(v), count=sum(v), estimate=estimate(v))
            for name, v in values.items()
        }
    return dict(
        agreed=len(rows),
        by_role=result,
        pooled={tag: estimate([r[tag] == agreed(r) for r in rows]) for tag in ARMS},
        macro={
            tag: estimate(
                [(agreed(r), r[tag] == agreed(r)) for r in rows if agreed(r) != "none"],
                macro,
            )
            for tag in ARMS
        },
        calibration=estimate(
            [(r["ours"] == agreed(r), r["confidence"] or 0) for r in rows], calibration
        ),
    )


def job_results(rows):
    def cluster(key, only_agreed=False):
        groups = defaultdict(list)
        for r in rows:
            if not only_agreed or agreed(r):
                groups[r["employer"]].append(key(r))
        return estimate(list(map(fmean, groups.values())))

    return dict(
        posts=len(rows),
        employers=len({r["employer"] for r in rows}),
        complete=sum(bool(r["orders"].get("ours")) and all(r["choices"]) for r in rows),
        agreed=sum(bool(agreed(r)) for r in rows),
        role=cluster(lambda r: r["role"] == agreed(r), True),
        advantage=cluster(lambda r: r["ours"] - r["plain"]),
        **{k: cluster(lambda r, k=k: r[k]) for k in ["ours", "plain", "tfidf"]},
    )


def errors(pages, jobs):
    out = []
    for r in pages:
        k = agreed(r)
        why = []
        if not k:
            why.append("Readers disagree or a reader is missing")
        for arm in ARMS:
            if not r[arm]:
                why.append(f"{arm} missing")
            elif k and r[arm] != k:
                why.append(f"{arm} chose {r[arm]} over {k}")
        if not r["graded"]:
            why.append("No valid grading response")
        if k:
            good = r["depth"] != "weak" and k != "none"
            if good and k not in r["passed"]:
                why.append(
                    "Refused with fewer than two verified duties"
                    if r["work"] < 2 and r["brief"] == k
                    else "Refused outside leading roles or short of duties"
                )
            if good and k == r["brief"] and not r["lead"]:
                why.append(
                    "Other project ranked higher"
                    if r["recovered"]
                    else "No verified project with intended title"
                )
            for t in r["passed"]:
                if t != k or not good:
                    why.append("Credited weak or off-role evidence for " + t)
        if why:
            out.append(dict(page=r["id"], votes=r["votes"], issues=why))
    for r in jobs:
        why = []
        if not agreed(r):
            why.append("Readers disagree or a reader is missing")
        elif r["role"] != agreed(r):
            why.append(f"Post read as {r['role']} instead of {agreed(r)}")
        if not r["orders"].get("ours"):
            why.append(
                "Empty direct proposal prevented comparison"
                if not r["orders"].get("plain")
                else "Missing lineup after post validation failed"
            )
        for n, c in enumerate(r["choices"]):
            if not c:
                why.append(f"Missing vote {n + 1}")
            elif r["orders"][c] != r["orders"].get("ours"):
                ours = r["orders"].get("ours") or []
                other = r["orders"][c]
                difference = (
                    "same set, different order"
                    if set(ours) == set(other)
                    else "different project set"
                )
                why.append(f"Reader {n + 1} preferred {c}, {difference}")
        if why:
            out.append(dict(job=r["id"], votes=r["votes"], issues=why))
    return out


def replay(pages, jobs):
    return dict(
        pages=page_results(pages),
        primary=job_results(jobs[:60]),
        expanded=job_results(jobs),
    )


if __name__ == "__main__":
    pages = load(ROOT / "pages.json")
    jobs = load(ROOT / "jobs.json")
    assert replay(pages, jobs) == load(ROOT / "summary.json")
    assert errors(pages, jobs) == load(ROOT / "errors.json")
    print("Reproduced page and employer estimates, intervals and error inventory.")

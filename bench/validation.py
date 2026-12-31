"""Replay anonymous rows. Intervals resample people, or employers for job trials."""

import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .develop import metrics


def interval(values):
    ordered = sorted(values)
    return [round(ordered[int(len(ordered) * p)], 5) for p in (0.025, 0.975)]


def estimate(values):
    if not values:
        return None
    rng = random.Random(71)
    return [
        round(mean(values), 5),
        *interval(
            [sum(rng.choices(values, k=len(values))) / len(values) for _ in range(2000)]
        ),
    ]


def reliability(rows):
    bins = defaultdict(list)
    for correct, p in rows:
        bins[min(9, int(10 * p))].append((correct, p))
    return round(
        sum(abs(sum(y - p for y, p in values)) for values in bins.values()) / len(rows),
        5,
    )


def binary(rows):
    tp = sum(a and b for a, b in rows)
    actual = sum(a for a, b in rows)
    predicted = sum(b for a, b in rows)
    return (
        tp / (actual or 1),
        tp / (predicted or 1),
        2 * tp / ((actual + predicted) or 1),
    )


def summary(data, method, labels):
    rows = [(r["truth"], r["probabilities"][method]) for r in data if not r.get("weak")]
    result = metrics(rows, labels)
    table = {k: dict.fromkeys(labels, 0) for k in labels}
    for y, p in rows:
        table[y][max(p, key=p.get)] += 1
    result["confusion"] = table
    result["ece"] = reliability(
        [(max(p, key=p.get) == y, max(p.values())) for y, p in rows]
    )
    result["roles"] = {}
    for k in labels:
        pairs = [(y == k, max(p, key=p.get) == k) for y, p in rows]
        rng = random.Random(71)
        boot = list(
            zip(*(binary(rng.choices(pairs, k=len(pairs))) for _ in range(2000)))
        )
        r = {
            name: [round(x, 5), *interval(samples)]
            for name, x, samples in zip(
                ["recall", "precision", "f1"], binary(pairs), boot
            )
        }
        r["brier"] = round(mean((p[k] - (k == y)) ** 2 for y, p in rows), 5)
        r["ece"] = reliability([(y == k, p[k]) for y, p in rows])
        result["roles"][k] = r
    return result


def evaluate(data):
    labels = list(data[0]["probabilities"]["selected"])
    active = [r for r in data if not r["weak"] and r["brief"] != "none"]
    result = {k: summary(data, k, labels) for k in data[0]["probabilities"]}
    result["labels"] = dict(
        n=len(data),
        agreed=sum(r["votes"][0] == r["votes"][1] for r in data),
        dual=sum(len(r["accepted"]) == 2 for r in data),
        complete=sum(all(r["votes"]) for r in data),
    )
    for m in data[0]["joint"]:
        result.setdefault(m, {})
        x = result[m]
        x["joint"] = estimate([r["joint"][m] for r in active])
        x["paired_vs_selected"] = estimate(
            [int(r["joint"]["selected"]) - int(r["joint"][m]) for r in active]
        )
        if "probabilities" in data[0] and m in data[0]["probabilities"]:
            x["accepted_top1"] = estimate(
                [
                    max(r["probabilities"][m], key=r["probabilities"][m].get)
                    in r["accepted"]
                    for r in data
                    if not r["weak"]
                ]
            )
        x["by_brief"] = {}
        for k in labels:
            if k == "none":
                continue
            pos = [r for r in active if r["brief"] == k]
            neg = [r for r in data if r["weak"] or k not in r["accepted"]]
            truth = [r for r in data if not r["weak"] and k in r["accepted"]]
            x["by_brief"][k] = dict(
                joint=estimate([r["joint"][m] for r in pos]),
                lead=estimate([r["lead"][m] for r in pos]),
                first=estimate([r["first"][m] for r in pos]),
            )
            if m == "selected":
                x["by_brief"][k].update(
                    false_pass=estimate([r["strict"][k] for r in neg]),
                    missed=estimate([not r["strict"][k] for r in truth]),
                    false_n=len(neg),
                    true_n=len(truth),
                )
    result["parser"] = {
        str(i): estimate([r["parsed"][i] for r in data]) for i in range(4)
    }
    return result


def job_summary(data):
    result = {}
    for k in ["all", *sorted({r["truth"] for r in data})]:
        rows = [r for r in data if k == "all" or r["truth"] == k]

        def clustered(key, rows=rows):
            groups = defaultdict(list)
            for r in rows:
                if r[key] is not None:
                    groups[r["company_id"]].append(r[key])
            return estimate([mean(g) for g in groups.values()])

        result[k] = dict(
            n=len(rows),
            **{
                name: clustered(name)
                for name in ["correct", "agree", "tailored", "pick", "plain", "tfidf"]
            },
        )
    return result


if __name__ == "__main__":
    for target, fn in [("resumes", evaluate), ("jobs", job_summary)]:
        root = Path(sys.argv[1])
        rows = [
            json.loads(s) for s in (root / (target + ".jsonl")).read_text().splitlines()
        ]
        (root / (target + ".json")).write_text(json.dumps(fn(rows), indent=2) + "\n")

"""Replay the job and picker trial from anonymous observations."""

from pathlib import Path
from statistics import fmean

from backchannel.catalog import load
from backchannel.classify import band
from . import mixed, robust
from .whole import agreed, estimate

ROOT = Path(__file__).parent / "duty_results"
VARIANTS = ("names", "title", "third", "page", "ours")


def refit():
    earlier = load(robust.ROOT / "development.json")["pages"]["endpoint"]
    groups = {"close": [], "split": [], "strong": []}
    for src in (mixed.ROOT, robust.ROOT):
        for r in load(src / "pages.json"):
            if r["kind"] == "mixed":
                shares = earlier[r["id"]] if src == mixed.ROOT else r["shares"]
                key = band(shares)
                groups["strong" if key == "clear" else key].append(
                    r["votes"].count(robust.top(shares)) / 2
                )
    return {
        k: dict(n=len(g), hits=sum(g), chance=(sum(g) + 1) / (len(g) + 2))
        for k, g in groups.items()
    }


def development(predictions):
    rows = [x for x in load(robust.ROOT / "posts.json")[:100] if agreed(x)]
    scores = {
        v + m: mixed.employer_metric(
            rows, lambda r, pred=predictions[v + m]: pred.get(r["id"]) == agreed(r)
        )
        for v in VARIANTS
        for m in "LT"
    }
    cutoff = max(x[0] for x in scores.values()) - 0.01
    return dict(
        scores=scores, selected=next(k for k, v in scores.items() if v[0] >= cutoff)
    )


def posts(rows):
    agreed_roles = [r for r in rows if agreed(r)]
    agreed_levels = [r for r in rows if len(set(r["levels"])) == 1]
    return dict(
        n=len(rows),
        students=sum(r["student"] for r in rows),
        complete=estimate([bool(r["ours"]) for r in rows]),
        agreed=len(agreed_roles),
        readers=estimate([bool(agreed(r)) for r in rows]),
        roles={
            k: estimate([r[k] == agreed(r) for r in agreed_roles])
            for k in ("ours", "names")
        },
        paired=estimate(
            [(r["ours"] == agreed(r)) - (r["names"] == agreed(r)) for r in agreed_roles]
        ),
        levels=len(agreed_levels),
        level=estimate([r["level"] == r["levels"][0] for r in agreed_levels]),
        duties=estimate([r["duties"] >= 3 for r in rows]),
        needs=sum(r["needs"] for r in rows),
        eligibility=sum(len(r["eligibility"]) for r in rows),
        affected=estimate([bool(r["eligibility"]) for r in rows]),
        dropped=sum(r["dropped"] for r in rows),
    )


def target(r, arm):
    return r[arm]["shares"][r["target"]]


def picker(rows):
    return dict(
        n=len(rows),
        share={k: estimate([target(r, k) for r in rows]) for k in ("ours", "previous")},
        paired=estimate([target(r, "ours") - target(r, "previous") for r in rows]),
        votes={
            k: estimate([r["votes"][i] for r in rows])
            for i, k in enumerate(("astra", "opus"))
        },
        preference=estimate([fmean(r["votes"]) for r in rows]),
        same=sum(r["ours"]["ids"] == r["previous"]["ids"] for r in rows),
        counts={str(k): sum(r["votes"].count(k) for r in rows) for k in (1, 0, -1)},
    )


def errors(jobs, picks):
    out = {}
    for r in jobs:
        issues = []
        for labels, fields in [("votes", ("ours", "names")), ("levels", ("level",))]:
            a, b = r[labels]
            if a != b:
                issues.append(f"Readers split on {a} / {b}")
            for k in fields:
                if r[k] not in (a, b):
                    issues.append(f"{k} gave {r[k]} against {a} / {b}")
        if r["duties"] < 3:
            issues.append(f"Only {r['duties']} verified duties")
        if r["dropped"]:
            issues.append(f"Dropped {r['dropped']} unverified quotes")
        if r["eligibility"]:
            issues.append(f"Eligibility at need indices {r['eligibility']}")
        if issues:
            out["post" + r["id"]] = issues
    for r in picks:
        issues = []
        delta = target(r, "ours") - target(r, "previous")
        if delta < 0:
            issues.append(f"Target share lower by {-delta} points")
        for m, v in zip(("Astra", "Opus"), r["votes"]):
            if v < 0:
                issues.append(m + " preferred the previous order")
        if issues:
            out["pick" + r["id"]] = issues
    return out


def replay(jobs, picks):
    return dict(
        development=development(load(ROOT / "development.json")),
        fit=refit(),
        posts=posts(jobs),
        picker=picker(picks),
        thin=picker([r for r in picks if r["count"] < 4]),
        full=picker([r for r in picks if r["count"] >= 4]),
    )


if __name__ == "__main__":
    data = load(ROOT / "posts.json"), load(ROOT / "picks.json")
    assert replay(*data) == load(ROOT / "summary.json")
    assert errors(*data) == load(ROOT / "errors.json")
    print("Reproduced development, confidence fit, blind comparisons and misses.")

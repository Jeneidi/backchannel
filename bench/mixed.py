"""Replay the frozen person and employer comparisons without model access."""

from collections import defaultdict
from pathlib import Path
from statistics import fmean

from backchannel.catalog import load, roles

from .whole import agreed, calibration, estimate

ROOT = Path(__file__).parent / "mixed_results"
ARMS = ("ours", "names", "tfidf", "previous")


def distance(a, b):
    return sum(abs(a[k] - b[k]) for k in a) / 2


def page_metrics(rows, arms=ARMS):
    consensus = [r for r in rows if agreed(r)]
    split = [r for r in rows if not agreed(r)]
    reference = []
    for r in rows:
        a, b = r["readers"]
        midpoint = {k: (v + b[k]) / 2 for k, v in a.items()}
        reference.append((distance(a, b), distance(r["shares"], midpoint)))
    return dict(
        n=len(rows),
        agreed=len(consensus),
        ceiling=estimate([bool(agreed(r)) for r in rows]),
        agreement={k: estimate([r[k] in r["votes"] for r in rows]) for k in arms},
        consensus={k: estimate([r[k] == agreed(r) for r in consensus]) for k in arms},
        split={k: estimate([r[k] in r["votes"] for r in split]) for k in arms},
        delta=estimate([(r["ours"] in r["votes"]) - bool(agreed(r)) for r in rows]),
        reader_distance=estimate([x for x, y in reference]),
        distance=estimate([y for x, y in reference]),
        ece=estimate(
            [(r["votes"].count(r["ours"]) / 2, r["confidence"]) for r in rows],
            calibration,
        ),
        either_ece=estimate(
            [(r["ours"] in r["votes"], r["confidence"]) for r in rows], calibration
        ),
        mixed_by_reader=[
            sum(max(r["readers"][j].values()) < 70 for r in rows) for j in (0, 1)
        ],
        mixed_by_model=sum(max(r["shares"].values()) < 70 for r in rows),
    )


def by_role(rows):
    out = {}
    for k in (*roles(), "none"):
        pos = [r for r in rows if agreed(r) == k]
        good = [r for r in pos if r["kind"] != "weak"]
        neg = [r for r in rows if r["kind"] == "weak" or (agreed(r) and agreed(r) != k)]
        out[k] = dict(
            n=len(pos),
            correct=sum(r["ours"] == k for r in pos),
            first=estimate([r["ours"] == k for r in pos]),
            negatives=len(neg),
            wrong=estimate([k in r["passed"] for r in neg]) if k != "none" else None,
            positives=len(good),
            refusal=estimate([k not in r["passed"] for r in good])
            if k != "none"
            else None,
        )
    return out


def credit(r):
    scores = dict.fromkeys(r["orders"], 0.0)
    for choice in r["choices"]:
        if choice is None:
            continue
        selected = r["orders"][choice]
        assert selected
        same = [k for k, v in r["orders"].items() if v == selected]
        for k in same:
            scores[k] += 0.5 / len(same)
    return scores


def employer_metric(rows, fn):
    groups = defaultdict(list)
    for r in rows:
        groups[r["employer"]].append(fn(r))
    return estimate([fmean(v) for v in groups.values()])


def post_metrics(rows):
    known = [r for r in rows if agreed(r)]
    return dict(
        n=len(rows),
        employers=len({r["employer"] for r in rows}),
        agreed=len(known),
        student=sum(r["student"] for r in rows),
        complete=sum(all(r["orders"].values()) and all(r["choices"]) for r in rows),
        dropped=sum(r["dropped"] for r in rows),
        failures=sum(not r["role"] for r in rows),
        ceiling=employer_metric(rows, lambda r: bool(agreed(r))),
        role=employer_metric(known, lambda r: r["role"] == agreed(r)),
        pooled=estimate_by_employer(known),
        votes={
            k: employer_metric(rows, lambda r, k=k: credit(r)[k])
            for k in ("ours", "direct", "tfidf")
        },
        delta=employer_metric(rows, lambda r: credit(r)["ours"] - credit(r)["direct"]),
    )


def estimate_by_employer(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["employer"]].append(r["role"] == agreed(r))
    return estimate(
        list(groups.values()), lambda sample: fmean(x for g in sample for x in g)
    )


def target_metrics(rows):
    vals = [{k: fmean(v) for k, v in r["points"].items()} for r in rows]
    return dict(
        n=len(rows),
        shares={k: estimate([v[k] for v in vals]) for k in ("ours", "direct", "other")},
        gain={
            k: estimate([v["ours"] - v[k] for v in vals]) for k in ("direct", "other")
        },
        improved={
            k: estimate([v["ours"] > v[k] for v in vals]) for k in ("direct", "other")
        },
    )


def errors(pages, posts, targets):
    out = {}
    for r in pages:
        reasons = []
        a, b = r["votes"]
        if a != b:
            reasons.append(f"Readers split between {a} and {b}.")
        for k in ARMS:
            if r[k] not in r["votes"]:
                reasons.append(f"{k} chose {r[k]} outside the reader labels.")
        for role in r["passed"]:
            if r["kind"] == "weak" or (a == b and role != a):
                reasons.append(
                    f"{role} passed on {r['work'][role]} duties with {r['shares'][role]} points."
                )
        if a == b and a != "none" and r["kind"] != "weak" and a not in r["passed"]:
            cause = (
                f"only {r['work'][a]} duties"
                if r["work"][a] < 2
                else f"outside lead at {r['shares'][a]} points"
            )
            reasons.append(f"Refused {a}, {cause}.")
        if reasons:
            out["page" + r["id"]] = reasons
    for r in posts:
        reasons = []
        if not agreed(r):
            reasons.append("Readers split on " + " / ".join(r["votes"]) + ".")
        elif r["role"] != agreed(r):
            reasons.append(f"Read {r['role']} for {agreed(r)}.")
        if r["dropped"]:
            reasons.append(f"Dropped {r['dropped']} unsupported citations.")
        for k in r["orders"]:
            if not r["orders"][k]:
                reasons.append(f"{k} missing or invalid proposal.")
        for choice, why in zip(r["choices"], r["why"]):
            if choice and r["orders"][choice] != r["orders"]["ours"]:
                reasons.append(f"Preferred {choice}. {why}")
        if reasons:
            out["post" + r["id"]] = reasons
    for r in targets:
        issues = []
        for k in ("direct", "other"):
            gap = fmean(r["points"]["ours"]) - fmean(r["points"][k])
            if gap <= 0:
                same = set(r["orders"]["ours"]) == set(r["orders"][k])
                issues.append(
                    f"{gap:+g} vs {k} for {r['target']}. "
                    + (
                        "Same projects."
                        if same
                        else "Different projects with no added reader credit."
                    )
                )
        if issues:
            out["target" + r["id"]] = issues
    return out


def replay(pages, posts, targets):
    return {
        "all": page_metrics(pages),
        "mixed": page_metrics([r for r in pages if r["kind"] == "mixed"]),
        "roles": by_role(pages),
        "posts": post_metrics(posts),
        "targets": target_metrics(targets),
    }


def observations():
    return tuple(load(ROOT / (k + ".json")) for k in ("pages", "posts", "targets"))


if __name__ == "__main__":
    raw = observations()
    assert replay(*raw) == load(ROOT / "summary.json")
    assert errors(*raw) == load(ROOT / "errors.json")
    print("Reproduced page, post and targeting intervals and error lists.")

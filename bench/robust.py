"""Replay the frozen robustness trial using anonymous outcomes only."""

from pathlib import Path
from statistics import fmean

from backchannel.catalog import load, roles
from backchannel.classify import describe
from . import mixed
from .whole import agreed, estimate

ROOT = Path(__file__).parent / "robust_results"
ARMS = ("ours", "names", "previous")


def top(shares):
    return max(shares, key=shares.get)


def development():
    dev = load(ROOT / "development.json")
    rows = [r for r in load(mixed.ROOT / "pages.json") if r["kind"] == "mixed"]
    posts = dev["posts"]
    result = {"posts": {m: sum(agreed(r) == r[m] for r in posts) for m in ("L", "T")}}
    result["matches"] = {
        m: sum(top(pred[r["id"]]) in r["votes"] for r in rows)
        for m, pred in dev["pages"].items()
    }
    old = load(mixed.ROOT / "shares.json")["reliability"]
    obs = []
    for r in rows:
        v = dev["pages"]["endpoint"][r["id"]]
        a, b = sorted(v.values(), reverse=True)[:2]
        obs.append(
            (
                r["votes"].count(top(v)) / 2,
                describe(v, old)["confidence"],
                (a > 40) + (a > 55),
                (a - b > 10) + (a - b > 30),
            )
        )
    result["squared_error"] = {"old": fmean((x - y) ** 2 for x, y, _, _ in obs)}
    for col, what in [(2, "top"), (3, "margin")]:
        groups = [[v[0] for v in obs if v[col] == i] for i in range(3)]
        result[what] = [dict(n=len(v), score=sum(v)) for v in groups]

        def rates(groups):
            bins = []
            for v in groups:
                bins.append((sum(v) + 1, len(v) + 2, 1))
                while (
                    len(bins) > 1
                    and bins[-2][0] / bins[-2][1] > bins[-1][0] / bins[-1][1]
                ):
                    last = bins.pop()
                    bins[-1] = tuple(a + b for a, b in zip(bins[-1], last))
            return [hits / n for hits, n, size in bins for _ in range(size)]

        result[what + "_rates"] = rates(groups)
        errors = []
        for i, g in enumerate(groups):
            for j, y in enumerate(g):
                sample = groups.copy()
                sample[i] = g[:j] + g[j + 1 :]
                errors.append((y - rates(sample)[i]) ** 2)
        result["squared_error"][what] = fmean(errors)
    rules = {}
    for role in roles():
        counts = {
            "near": [0, 0],
            "winner": [0, 0],
            "positive": [0, 0],
            "over_five": [0, 0],
            "four": [0, 0],
        }
        negatives = 0
        for r in rows:
            if not agreed(r):
                continue
            wrong = int(agreed(r) != role)
            negatives += wrong
            v = dev["pages"]["endpoint"][r["id"]]
            gap = v[role] - max(v[k] for k in v if k != role)
            winner = top(v) == role
            near = winner or gap >= -5 and v[role] >= 20
            duties = r["work"][role]
            for k, eligible in zip(
                counts, [near, winner, gap > 0, gap > 5, near and duties >= 4]
            ):
                counts[k][wrong] += int(eligible and duties >= 2)
        choice = "near"
        if counts[choice][1] > 0.05 * negatives:
            choice = min(
                (k for k in counts if counts[k][1] <= 0.05 * negatives),
                key=lambda k: (-counts[k][0], counts[k][1]),
            )
        rules[role] = dict(negatives=negatives, counts=counts, choice=choice)
    result["passes"] = rules
    return result


def page_scores(rows):
    scores = mixed.page_metrics(rows, ARMS)
    scores["paired"] = {
        k: estimate([(r["ours"] in r["votes"]) - (r[k] in r["votes"]) for r in rows])
        for k in ARMS[1:]
    }
    return scores


def post_scores(rows):
    out = dict(
        n=len(rows),
        employers=len({r["employer"] for r in rows}),
        students=sum(r["student"] for r in rows),
        empty=sum(r["needs"] == 0 for r in rows),
        dropped=sum(r["dropped"] for r in rows if r["ours"]),
        failed={k: sum(not r[k] for r in rows) for k in ARMS},
        completion={
            k: mixed.employer_metric(rows, lambda r, k=k: bool(r[k])) for k in ARMS
        },
    )
    for label, field, keys in [
        ("role", "votes", ARMS),
        ("level", "levels", ("level", "previous_level")),
    ]:
        group = [r for r in rows if len(set(r[field])) == 1]
        out[label] = dict(
            agreed=len(group),
            employers=len({r["employer"] for r in group}),
            readers=mixed.employer_metric(
                rows, lambda r, field=field: len(set(r[field])) == 1
            ),
            scores={
                k: mixed.employer_metric(
                    group, lambda r, k=k, field=field: r[k] == r[field][0]
                )
                for k in keys
            },
            paired={
                k: mixed.employer_metric(
                    group,
                    lambda r, k=k, field=field, first=keys[0]: (
                        (r[first] == r[field][0]) - (r[k] == r[field][0])
                    ),
                )
                for k in keys[1:]
            },
            matches={k: sum(r[k] == r[field][0] for r in group) for k in keys},
        )
    return out


def replay(pages, posts, picks):
    original = {r["id"]: r for r in load(mixed.ROOT / "targets.json")}
    equal = [set(r["ids"]) == set(original[r["id"]]["orders"]["ours"]) for r in picks]
    picker = dict(
        n=len(picks),
        equal=sum(equal),
        rate=estimate(equal),
        share=estimate([r["shares"][original[r["id"]]["target"]] for r in picks]),
    )
    return dict(
        development=development(),
        all=page_scores(pages),
        mixed=page_scores([r for r in pages if r["kind"] == "mixed"]),
        roles=mixed.by_role(pages),
        posts=post_scores([r for r in posts if int(r["id"]) < 100]),
        alias_check=post_scores([r for r in posts if r["id"] not in {"11", "88"}]),
        picker=picker,
    )


def errors(pages, posts, picks):
    result = {}
    for r in pages:
        items = []
        a = agreed(r)
        if not a:
            items.append("Readers split on " + " / ".join(r["votes"]))
        for k in ARMS:
            if not r[k]:
                items.append(f"{k} missing usable shares")
            elif r[k] not in r["votes"]:
                items.append(f"{k} chose {r[k]} outside the reader labels")
        if a:
            for role in r["passed"]:
                if role != a:
                    items.append(
                        f"Wrong pass for {role} on {r['work'][role]} duties and {r['shares'][role]} points"
                    )
            if a != "none" and a not in r["passed"]:
                items.append(
                    f"Refused {a} with {r['work'][a]} duties and {r['shares'][a]} points"
                )
        if items:
            result["page" + r["id"]] = items
    for r in posts:
        items = []
        for field, keys in [("votes", ARMS), ("levels", ("level", "previous_level"))]:
            a, b = r[field]
            if a != b:
                items.append(f"Readers split on {a} / {b}")
            for k in keys:
                if r[k] is None:
                    items.append(k + " unavailable after retries")
                elif r[k] not in (a, b):
                    items.append(f"{k} gave {r[k]} against {a} / {b}")
        if r.get("needs") == 0:
            items.append("No verified required or preferred duties")
        if r.get("dropped"):
            items.append(f"Dropped {r['dropped']} unverified quotes")
        if items:
            result["post" + r["id"]] = items
    prior = {r["id"]: r["orders"]["ours"] for r in load(mixed.ROOT / "targets.json")}
    for r in picks:
        old = set(prior[r["id"]])
        new = set(r["ids"])
        if old != new:
            result["pick" + r["id"]] = [
                f"Set changed from {sorted(old - new)} to {sorted(new - old)}"
            ]
    return result


def observations():
    return tuple(load(ROOT / (name + ".json")) for name in ("pages", "posts", "picks"))


if __name__ == "__main__":
    data = observations()
    assert replay(*data) == load(ROOT / "summary.json")
    assert errors(*data) == load(ROOT / "errors.json")
    print(
        "Reproduced the development fits, page, post and picker comparisons and error list."
    )

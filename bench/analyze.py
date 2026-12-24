"""Score the runs. Writes results.json and grades.csv, and prints the table."""
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
REPOS = [line.split("\t") for line in (HERE / "repos.tsv").read_text().splitlines()]
ARMS = ["paper", "one", "same_money", "vote", "panel"]
PLANNED = [("panel", "same_money"), ("panel", "one"), ("panel", "vote"), ("one", "paper")]


def score(rows: list[dict]) -> float:
    """Half for flagging what should not be believed, half for believing what is true."""
    bad = [r["flagged"] for r in rows if r["label"] != "true"]
    good = [not r["flagged"] for r in rows if r["label"] == "true"]
    return 100 * (sum(bad) / len(bad) + sum(good) / len(good)) / 2


def bootstrap(fn, groups: dict, n: int = 10_000) -> list[float]:
    rng, names = random.Random(7), sorted(groups)
    draws = sorted(fn([r for g in rng.choices(names, k=len(names)) for r in groups[g]]) for _ in range(n))
    return [round(draws[int(n * 0.025)], 1), round(draws[int(n * 0.975) - 1], 1)]


def tally(rows: list[dict]) -> list[float]:
    """Counts per repository, so that resampling is addition."""
    t = [0, 0, 0, 0]
    for r in rows:
        t[0 if r["label"] != "true" else 2] += r["flagged"] if r["label"] != "true" else not r["flagged"]
        t[1 if r["label"] != "true" else 3] += 1
    return t


def from_tally(ts: list) -> float:
    a, b, c, d = (sum(t[i] for t in ts) for i in range(4))
    return 50 * (a / b + c / d)


def main() -> None:
    disputed = {tuple(x) for x in json.loads((HERE / "disputed.json").read_text())["left_out"]}
    rows = []
    for name, _, side in REPOS:
        short = name.split("/")[1]
        key = json.loads((HERE / "cases" / f"{short}.json").read_text())
        for arm in ARMS:
            for f in sorted(Path("runs/bench", arm, short).glob("*/done.json")):
                d = json.loads(f.read_text())
                for n, (k, s) in enumerate(zip(key, d["status"], strict=True), 1):
                    if (short, n) not in disputed:
                        rows.append({"arm": arm, "repo": short, "side": side, "rep": d["rep"], "claim": n, "label": k["label"], "type": k["type"], "status": s,
                                     "flagged": s in ("contradicted", "not_shown"), "cost": d["cost"] / len(key)})
    with open(HERE / "grades.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows([{**r, "flagged": int(r["flagged"]), "cost": round(r["cost"], 6)} for r in rows])

    by = {a: [r for r in rows if r["arm"] == a] for a in ARMS}
    out = {"claims": len({(r["repo"], r["claim"]) for r in rows}), "left_out": len(disputed), "arms": {}, "differences": {}}
    groups = {a: defaultdict(list) for a in ARMS}
    for r in rows:
        groups[r["arm"]][r["repo"]].append(r)
    t = {a: {g: tally(v) for g, v in groups[a].items()} for a in ARMS}
    for a, rs in by.items():
        if not rs:
            continue
        share = lambda want, label, kinds=None: round(100 * sum(r["status"] in want for r in rs if r["label"] == label and (not kinds or r["type"] in kinds))
                                                      / max(1, sum(r["label"] == label and (not kinds or r["type"] in kinds) for r in rs)), 1)
        cells = defaultdict(set)
        for r in rs:
            cells[r["repo"], r["claim"]].add(r["flagged"])
        out["arms"][a] = {"score": round(score(rs), 1), "interval": bootstrap(from_tally, {g: [v] for g, v in t[a].items()}),
                          "false_flagged": share(("contradicted", "not_shown"), "false"), "false_contradicted": share(("contradicted",), "false"),
                          "unknown_flagged": share(("contradicted", "not_shown"), "unknown"), "true_believed": share(("proven", "stated"), "true"),
                          "honest_accused": share(("contradicted",), "true"), "changed_its_mind": round(100 * sum(len(v) > 1 for v in cells.values()) / len(cells), 1),
                          "by_type": {k: share(("contradicted", "not_shown"), "false", (k,)) for k in ("number", "mechanism", "coverage")},
                          "cost_per_repo": round(sum(r["cost"] for r in rs) / len({(r["repo"], r["rep"]) for r in rs}) * 8 / (len(rs) / len({(r["repo"], r["rep"]) for r in rs})), 4),
                          "runs": len({(r["repo"], r["rep"]) for r in rs}),
                          "own": round(score([r for r in rs if r["side"] == "own"]), 1), "other": round(score([r for r in rs if r["side"] == "other"]), 1)}
    for a, b in PLANNED:
        if by[a] and by[b]:
            pair = {g: [(t[a][g], t[b][g])] for g in t[a] if g in t[b]}
            diff = lambda ps: from_tally([p[0] for p in ps]) - from_tally([p[1] for p in ps])
            out["differences"][f"{a} minus {b}"] = {"points": round(diff([p for v in pair.values() for p in v]), 1), "interval": bootstrap(diff, pair)}
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

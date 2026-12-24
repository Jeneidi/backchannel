"""Run every arm on every case. Finished work is read from the logs, never paid for twice."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from arms import ARMS
from backchannel.llm import ClaudeCLI, ModelError
from backchannel.log import EventLog
from backchannel.panel import BadAnswer, Claim, OutOfBudget, Panel
from backchannel.repo import Repo

HERE, RUNS = Path(__file__).parent, Path("runs/bench")
REPOS = [line.split("\t") for line in (HERE / "repos.tsv").read_text().splitlines()]


def go(arm: str, name: str, commit: str, rep: int, model: str) -> dict:
    out = RUNS / arm / name.split("/")[1] / str(rep)
    if (out / "done.json").exists():
        return json.loads((out / "done.json").read_text())
    budget = 5.0
    if arm == "same_money":
        budget = json.loads((RUNS / "panel" / name.split("/")[1] / str(rep) / "done.json").read_text())["cost"]
    key = json.loads((HERE / "cases" / f"{name.split('/')[1]}.json").read_text())
    claims = [Claim(f"C{n}", k["claim"]) for n, k in enumerate(key, 1)]
    repo = Repo.open(f"https://github.com/{name}", Path("runs/repos"), commit)
    p, failed = Panel(EventLog(out / "log.jsonl"), ClaudeCLI(model), budget=budget), ""
    try:
        ARMS[arm](p, repo, claims)
    except (BadAnswer, OutOfBudget) as e:
        failed = f"{type(e).__name__}: {e}"
        for c in claims:
            c.status = "not_shown"
    done = {"arm": arm, "repo": name, "rep": rep, "cost": p.spent, "calls": sum(p._turns.values()), "dropped": sum(p.dropped.values()),
            "failed": failed, "status": [c.status for c in claims], "disputed": [c.disputed for c in claims]}
    (out / "done.json").write_text(json.dumps(done))
    return done


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", default=list(ARMS))
    ap.add_argument("--reps", nargs="+", type=int, default=[0, 1, 2])
    ap.add_argument("--only", nargs="+", default=[])
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    for wave in (["paper", "one", "vote", "panel"], ["same_money"]):
        jobs = [(arm, n, c, r, a.model) for r in a.reps for n, c, _ in REPOS for arm in wave
                if arm in a.arms and (not a.only or n.split("/")[1] in a.only)]

        def safe(j):
            try:
                d = go(*j)
                print(f"{d['arm']} {d['repo']} {d['rep']} ${d['cost']:.4f} {d['failed']}", flush=True)
            except (ModelError, FileNotFoundError) as e:  # outside trouble: left undone, so the next run picks it up
                print(f"UNFINISHED {j[:2]} {j[3]}: {str(e)[:200]}", flush=True)

        with ThreadPoolExecutor(a.workers) as pool:
            list(pool.map(safe, jobs))


if __name__ == "__main__":
    main()

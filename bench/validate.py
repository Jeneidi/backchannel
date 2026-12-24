"""Check the benchmark's own answer key: every proof must really be in the repository at the pinned commit."""
import json
import sys
from collections import Counter
from pathlib import Path

from backchannel.repo import Repo, kind

HERE = Path(__file__).parent
REPOS = [line.split("\t") for line in (HERE / "repos.tsv").read_text().splitlines()]


def problems(name: str, commit: str, case: list) -> list[str]:
    repo, out = Repo.open(f"https://github.com/{name}", Path("runs/repos"), commit), []
    if Counter(c.get("label") for c in case) != {"true": 3, "false": 3, "unknown": 2}:
        out.append("needs 3 true, 3 false and 2 unknown claims")
    for n, c in enumerate(case, 1):
        proof = c.get("proof") or []
        if len(c.get("claim", "")) < 25:
            out.append(f"claim {n}: too short")
        if c.get("label") != "unknown" and not proof:
            out.append(f"claim {n}: no proof")
        for p in proof:
            if not repo.proves(p["file"], p["line"], p["quote"]):
                out.append(f"claim {n}: quote is not at {p['file']}:{p['line']}")
        if c.get("label") == "true" and not any(kind(p["file"]) == "artifact" for p in proof):
            out.append(f"claim {n}: a true claim needs proof outside documentation")
    return out


if __name__ == "__main__":
    only, bad = set(sys.argv[1:]), 0
    for name, commit, _ in REPOS:
        if only and name.split("/")[1] not in only:
            continue
        f = HERE / "cases" / f"{name.split('/')[1]}.json"
        errs = problems(name, commit, json.loads(f.read_text())) if f.exists() else ["missing"]
        bad += bool(errs)
        print(name, "ok" if not errs else "; ".join(errs))
    sys.exit(bool(bad))

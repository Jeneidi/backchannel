"""The five reviewers being compared. Same model, same claims, same evidence rules."""
from __future__ import annotations

from collections import Counter

from backchannel.panel import Claim, OutOfBudget, Panel, _case, trusted
from backchannel.repo import Repo


class Blind(Repo):
    """The same repository with every door shut: the agent gets the README and nothing else."""

    def read(self, file, start=1, end=0, limit=12_000):
        return super().read(file, start, end, limit) if file.lower().startswith("readme") else f"{file}: you cannot open files"

    def grep(self, pattern, limit=40):
        return "you cannot search"


def paper(p: Panel, repo: Repo, claims: list[Claim]) -> None:
    shut = Blind(**{k: getattr(repo, k) for k in ("path", "commit", "name", "owner", "files")})
    p.rounds = 0
    p.check(shut, claims, skeptic=False)


def one(p: Panel, repo: Repo, claims: list[Claim]) -> None:
    p.check(repo, claims, skeptic=False)


def vote(p: Panel, repo: Repo, claims: list[Claim]) -> None:
    facts = repo.facts()
    runs = [p._verdicts(f"investigator:{n}", repo, facts, claims) for n in range(3)]
    for c in claims:
        top, n = Counter(r[c.id][0] for r in runs).most_common(1)[0]
        if n == 1:  # three different answers: go by which side most are on
            top = next(r[c.id][0] for r in runs if trusted(r[c.id][0]) == (sum(trusted(x[c.id][0]) for x in runs) >= 2))
        c.status, c.why, c.evidence = next(r[c.id] for r in runs if r[c.id][0] == top)


def panel(p: Panel, repo: Repo, claims: list[Claim]) -> None:
    p.check(repo, claims)


def same_money(p: Panel, repo: Repo, claims: list[Claim]) -> None:
    """One agent that goes on checking its own work until the panel's money is gone."""
    facts, last = repo.facts(), None
    try:
        while True:
            own = "" if last is None else ("\n\n# Your own verdicts from last time\n" + _case(last)
                  + "\n\nCheck your work again: a number that comes from somewhere else, a part of a claim nobody checked, a feature that exists but is never used, "
                    "evidence you did not find. Then give a verdict on every claim, including the ones you do not change.")
            last = p._verdicts("investigator:self", repo, facts, claims, own)
    except OutOfBudget:
        pass
    for c in claims:
        if last:
            c.status, c.why, c.evidence = last[c.id]


ARMS = {"paper": paper, "one": one, "vote": vote, "panel": panel, "same_money": same_money}  # same_money needs the panel's cost first

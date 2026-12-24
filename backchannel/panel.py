"""The panel: a fixed order of work, with models proposing and code deciding.

    posting -> analyst -> criteria        code: every quote must be in the posting
    resume  -> clerk   -> claims          code: every quote must be in the resume
    in parallel:
      screener x3    criteria from the resume alone, the way an applicant system sees it
      recruiter      a 30 second read
      per repository:
        investigator   checks every claim (with second_look: -> skeptic -> arbiter, only for what those two disagree on)
        engineer     what the code says about the criteria
    assessor x3 -> criteria with everything on the table
    chair       -> what to do next

No agent can settle anything alone. A verdict stands on evidence that a program found in the
file, and whatever is left without evidence becomes "not shown".
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Callable

from .llm import Model
from .log import EventLog
from .posting import Posting
from .repo import Repo, flat, kind
from .resume import Resume
from .roles import ROLES

SETTLED = ("proven", "stated", "contradicted", "not_shown")


class OutOfBudget(Exception):
    pass


class BadAnswer(Exception):
    pass


def parse(text: str) -> dict:
    """The last complete JSON object in a reply, fenced or not."""
    decoder, best = json.JSONDecoder(), None
    i = text.find("{")
    while i != -1:
        try:
            obj, end = decoder.raw_decode(text, i)
            if isinstance(obj, dict):
                best = obj
            i = text.find("{", end)
        except json.JSONDecodeError:
            i = text.find("{", i + 1)
    if best is None:
        raise BadAnswer("no JSON object in the answer")
    return best


def rows(data: dict, key: str, **shape) -> list[dict]:
    """data[key] as a list of objects with exactly these fields. A tuple is a list of allowed values."""
    items = data.get(key)
    if not isinstance(items, list):
        raise BadAnswer(f'"{key}" must be a list')
    out = []
    for n, item in enumerate(items):
        if not isinstance(item, dict):
            raise BadAnswer(f"{key}[{n}] must be an object")
        row = {}
        for name, want in shape.items():
            value = item.get(name, [] if want is list else "" if want is str else None)
            if isinstance(want, tuple):
                if value not in want:
                    raise BadAnswer(f"{key}[{n}].{name} must be one of {', '.join(want)}")
            elif not isinstance(value, want):
                raise BadAnswer(f"{key}[{n}].{name} must be a {want.__name__}")
            row[name] = value
        out.append(row)
    return out


@dataclass
class Claim:
    id: str
    text: str
    quote: str = ""
    project: str = ""
    status: str = "not_shown"
    why: str = ""
    evidence: list[dict] = field(default_factory=list)
    disputed: bool = False
    checked: bool = False


@dataclass
class Criterion:
    id: str
    text: str
    kind: str
    quote: str
    resume_only: str = "unclear"
    resume_only_votes: dict = field(default_factory=dict)
    verdict: str = "unclear"
    votes: dict = field(default_factory=dict)
    why: str = ""
    refs: list[str] = field(default_factory=list)


def sift(repo: Repo, facts: dict, evidence: list) -> list[dict]:
    """Keep only the evidence a program can find. Each piece is marked with what kind of thing it is."""
    kept = []
    for e in evidence[:8]:
        if not isinstance(e, dict):
            continue
        if isinstance(e.get("file"), str) and isinstance(e.get("quote"), str):
            line = e.get("line")
            if isinstance(line, int) and repo.proves(e["file"], line, e["quote"]):
                kept.append({"file": e["file"], "line": line, "quote": e["quote"][:400], "kind": kind(e["file"])})
        elif isinstance(e.get("fact"), str) and facts.get(e["fact"]) is not None:
            kept.append({"fact": e["fact"], "value": facts[e["fact"]], "kind": "git"})
        elif isinstance(e.get("search"), str) and len(e["search"]) > 2 and repo.grep(e["search"]).startswith("0 matching"):
            kept.append({"search": e["search"][:200], "kind": "absence"})
    return kept


def settle(verdict: str, evidence: list[dict]) -> str:
    """What a verdict is worth once the evidence has been checked."""
    kinds = {e["kind"] for e in evidence}
    if verdict == "supported":
        return "proven" if kinds & {"artifact", "git"} else "stated" if "prose" in kinds else "not_shown"
    if verdict == "contradicted" and kinds:
        return "contradicted"
    return "not_shown"


def majority(votes: list[str]) -> str:
    """The verdict more than half agree on, otherwise unclear."""
    top, n = Counter(votes).most_common(1)[0] if votes else ("unclear", 0)
    return top if n * 2 > len(votes) else "unclear"


@dataclass
class Panel:
    log: EventLog
    model: Model
    budget: float = 5.0  # US dollars at list price. No call starts once this is spent
    rounds: int = 5  # how many times an agent may ask for files
    repeats: int = 3
    second_look: bool = False  # a skeptic and an arbiter too. The benchmark did not show they are worth the money
    spent: float = 0.0
    dropped: Counter = field(default_factory=Counter)  # quotes that were not where the agent said
    gaps: list[str] = field(default_factory=list)  # parts of the review that did not finish
    _turns: Counter = field(default_factory=Counter)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _running: int = 0
    _dearest: float = 0.0

    # --- the only way to reach a model ---

    def ask(self, seat: str, prompt: str) -> str:
        """seat is a role, or role:something when several of them work at once."""
        with self._lock:
            self._turns[seat] += 1
            turn = self._turns[seat]
        role, system = seat.split(":")[0], ROLES[seat.split(":")[0]]
        key = hashlib.sha256(json.dumps([self.model.name, seat, turn, system, prompt]).encode()).hexdigest()
        event = self.log.done.get(key)
        if event is None:
            with self._lock:
                # Until one call has a price, assume a tenth of the budget each, so a first burst cannot blow through it.
                if self.spent + self._running * (self._dearest or self.budget / 10) >= self.budget:
                    raise OutOfBudget
                self._running += 1
            cost = 0.0
            try:
                r = self.model(system, prompt)
                cost = r.cost
                event = self.log.append("reply", key=key, role=role, seat=seat, turn=turn, prompt=prompt, text=r.text,
                                        tokens_in=r.tokens_in, tokens_out=r.tokens_out, cost=r.cost, secs=round(r.secs, 1))
            finally:
                with self._lock:
                    self.spent += cost
                    self._dearest = max(self._dearest, cost)
                    self._running -= 1
        else:
            with self._lock:
                self.spent += event["cost"]
        return event["text"]

    def answer(self, seat: str, prompt: str, read: Callable[[dict], object], repo: Repo | None = None):
        """Ask until the answer has the right shape. Agents with a repository may look at files first."""
        looks, retries, talk = self.rounds if repo else 0, 2, prompt
        while True:
            note = f"\n\nRounds left for looking at files: {looks}." + ("" if looks else " Give your final answer now.") if repo else ""
            text = self.ask(seat, talk + note)
            try:
                data = parse(text)
                if repo and isinstance(data.get("ask"), list) and looks:
                    looks -= 1
                    found = "\n\n".join(self._fetch(repo, a) for a in data["ask"][:8] if isinstance(a, dict))
                    talk += f"\n\nYou asked:\n{json.dumps(data['ask'][:8])}\n\n<data>\n{_fence(found)}\n</data>"
                    continue
                return read(data)
            except BadAnswer as e:
                if not retries:
                    raise
                retries -= 1
                talk += f"\n\nYour last answer could not be used: {e}. Answer again in the exact shape asked for."

    @staticmethod
    def _fetch(repo: Repo, a: dict) -> str:
        if isinstance(a.get("read"), str):
            lo, hi = a.get("from"), a.get("to")
            return repo.read(a["read"], lo if isinstance(lo, int) else 1, hi if isinstance(hi, int) else 0)
        return repo.grep(a["grep"]) if isinstance(a.get("grep"), str) and a["grep"] else "unknown request"

    # --- checking claims against one repository ---

    def _verdicts(self, seat: str, repo: Repo, facts: dict, claims: list[Claim], extra: str = "") -> dict[str, tuple]:
        ids = {c.id for c in claims}

        def read(data):
            got = {r["claim"]: r for r in rows(data, "verdicts", claim=str, verdict=("supported", "contradicted", "not_shown"), why=str, evidence=list)
                   if r["claim"] in ids}
            if missing := sorted(ids - set(got)):
                raise BadAnswer(f"no verdict for {', '.join(missing)}")
            return got

        listing = "\n".join(f"{c.id}: {c.text}" for c in claims)
        got = self.answer(seat, f"# Claims\n<data>\n{_fence(listing)}\n</data>\n\n{_brief(repo, facts)}{extra}", read, repo)
        out = {}
        for id, r in got.items():
            kept = sift(repo, facts, r["evidence"])
            with self._lock:
                self.dropped[seat.split(":")[0]] += len(r["evidence"]) - len(kept)
            out[id] = (settle(r["verdict"], kept), r["why"][:500], kept)
        return out

    def check(self, repo: Repo, claims: list[Claim], author: str = "", skeptic: bool = True) -> None:
        """Investigator, then a skeptic with fresh eyes, then an arbiter for what they disagree on."""
        facts, name = repo.facts(author), repo.name
        first = self._verdicts(f"investigator:{name}", repo, facts, claims)
        for c in claims:
            c.status, c.why, c.evidence = first[c.id]
            c.checked = True
        if not skeptic:
            return self._note(claims)
        try:
            second = self._verdicts(f"skeptic:{name}", repo, facts, claims, "\n\n# What your colleague found\n" + _case(first))
            split = [c for c in claims if trusted(first[c.id][0]) != trusted(second[c.id][0]) or "contradicted" in (first[c.id][0], second[c.id][0]) and first[c.id][0] != second[c.id][0]]
            for c in claims:
                if c not in split and SETTLED.index(second[c.id][0]) < SETTLED.index(c.status):
                    c.status, c.why, c.evidence = second[c.id]  # same side, better evidence
            if split:
                for c in split:  # stands if the arbiter cannot finish: nobody is called a liar or cleared on a split vote
                    c.status, c.disputed = "not_shown", True
                last = self._verdicts(f"arbiter:{name}", repo, facts, split,
                                      "\n\n# First colleague\n" + _case({c.id: first[c.id] for c in split})
                                      + "\n\n# Second colleague\n" + _case({c.id: second[c.id] for c in split}))
                for c in split:
                    c.status, c.why, c.evidence = last[c.id]
        finally:
            self._note(claims)

    def _note(self, claims: list[Claim]) -> None:
        for c in claims:
            self.log.note("claim", **asdict(c))

    # --- the whole review ---

    def review(self, posting: Posting, resume: Resume, repos: list[Repo], about: str = "", extra_repos: list[Repo] | None = None) -> dict:
        """extra_repos are looked at too, so evidence the resume leaves out can be found."""
        extra_repos = extra_repos or []
        self.log.note("start", posting=posting.title, digest=posting.digest, model=self.model.name,
                      repos={r.name: r.commit for r in repos + extra_repos})
        paper = f"# Resume\n<data>\n{_fence(resume.text)}\n</data>" + (f"\n\n# What the candidate says about availability\n<data>\n{_fence(about)}\n</data>" if about else "")
        with ThreadPoolExecutor(2) as pool:
            a = pool.submit(self.answer, "analyst", f"# Posting\n<data>\n{_fence(posting.title)}\n{_fence(posting.text)}\n</data>", lambda d: self._criteria(d, posting))
            b = pool.submit(self.answer, "clerk", f"{paper}\n\n# Linked repositories\n" + ("\n".join(r.name for r in repos) or "none"),
                            lambda d: self._claims(d, resume, {r.name for r in repos}))
            criteria, claims = a.result(), b.result()
        asked = "# Criteria\n" + "\n".join(f"{k.id} ({k.kind}): {k.text}" for k in criteria)

        engineers: dict[str, dict] = {}
        jobs: dict[str, Callable] = {"recruiter": lambda: self.answer("recruiter", f"# Job: {posting.title}\n\n{paper}", _recruiter)}
        for n in range(self.repeats):
            jobs[f"screener:{n}"] = lambda n=n: self._votes(f"screener:{n}", f"{asked}\n\n{paper}", criteria, resume)
        for r in repos:
            mine = [c for c in claims if c.project == r.name]
            if mine:
                jobs[f"claims in {r.name}"] = lambda r=r, mine=mine: self.check(r, mine, resume.github, self.second_look)
        for r in repos + extra_repos:
            jobs[f"engineer:{r.name}"] = lambda r=r: engineers.__setitem__(r.name, self._engineer(r, asked, {k.id for k in criteria}, resume.github))
        done = self._all(jobs)

        evidence, listing = {}, []
        on_resume = {r.name for r in repos}
        for name in (r.name for r in repos + extra_repos):
            for s in engineers.get(name, {}).get("strengths", []):
                id = f"E{len(evidence) + 1}"
                evidence[id] = {**s, "project": name, "on_resume": name in on_resume}
                listing.append(f"{id} ({s['criterion']}, {name}): {s['why']}")
        table = f"{asked}\n\n{paper}\n\n# Claims, checked\n<data>\n" + _fence("\n".join(f"{c.id} [{c.status if c.checked else 'not checked, no repository'}]: {c.text}" for c in claims)) \
            + "\n</data>\n\n# Evidence found in the code\n<data>\n" + _fence("\n".join(listing) or "none") + "\n</data>"
        good = {c.id for c in claims if c.status != "contradicted"} | set(evidence)
        final = self._all({f"assessor:{n}": lambda n=n: self._votes(f"assessor:{n}", table, criteria, resume, good) for n in range(self.repeats)})

        for k in criteria:
            early = [done[s][k.id][0] for s in done if s.startswith("screener") and done[s]]
            late = [final[s][k.id] for s in final if final[s]]
            k.resume_only, k.resume_only_votes = majority(early), dict(Counter(early))
            k.verdict, k.votes = majority([v[0] for v in late]), dict(Counter(v[0] for v in late))
            if said := next((v for v in late if v[0] == k.verdict), None):
                k.why, k.refs = said[1], said[2]
            self.log.note("criterion", **asdict(k))
        settled = "\n".join(f"{k.id} ({k.kind}) {k.verdict}, from the resume alone {k.resume_only}: {k.text}. {k.why}" for k in criteria)
        risks = "\n".join(f"{n}: {r['why']} Fix: {r['fix']}" for n, e in engineers.items() for r in e["risks"])
        plan = self._all({"chair": lambda: self.answer("chair", f"# Job: {posting.title}\n\n# Settled criteria\n{settled}\n\n{table}\n\n# Risks engineers saw\n<data>\n{_fence(risks)}\n</data>",
                                                      lambda d: _plan(d, {k.id for k in criteria}, {c.id for c in claims}))})["chair"]
        return {"posting": {k: v for k, v in asdict(posting).items() if k != "text"} | {"digest": posting.digest},
                "model": self.model.name, "spent": round(self.spent, 4), "unfinished": self.gaps, "quotes_thrown_out": dict(self.dropped),
                "hidden_text": resume.hidden, "orders_in_resume": resume.orders,
                "repos": {r.name: {"commit": r.commit, "on_resume": r.name in on_resume, "facts": r.facts(resume.github), **engineers.get(r.name, {})} for r in repos + extra_repos},
                "criteria": [asdict(k) for k in criteria], "claims": [asdict(c) for c in claims], "evidence": evidence,
                "recruiter": done.get("recruiter"), "plan": plan}

    def _all(self, jobs: dict[str, Callable]) -> dict:
        """Run jobs side by side. One that fails is reported as a gap, never as a bad score."""
        def one(item):
            try:
                return item[0], item[1]()
            except Exception as e:  # noqa: BLE001 - whatever went wrong, the rest of the panel goes on
                with self._lock:
                    self.gaps.append(f"{item[0]}: {type(e).__name__} {str(e)[:160]}".strip())
                return item[0], None
        with ThreadPoolExecutor(8) as pool:
            return dict(pool.map(one, jobs.items()))

    def _criteria(self, data: dict, posting: Posting) -> list[Criterion]:
        body, out = flat(posting.text), []
        for r in rows(data, "criteria", text=str, kind=("gate", "must", "nice"), quote=str)[:16]:
            if len(flat(r["quote"])) > 5 and flat(r["quote"]) in body:
                out.append(Criterion(f"K{len(out) + 1}", r["text"][:300], r["kind"], flat(r["quote"])))
            else:
                self.dropped["analyst"] += 1
        if not out:
            raise BadAnswer("no criterion has a quote that is really in the posting")
        return out

    def _claims(self, data: dict, resume: Resume, projects: set[str]) -> list[Claim]:
        body, out = flat(resume.text), []
        for r in rows(data, "claims", text=str, quote=str, project=str)[:40]:
            if len(flat(r["quote"])) > 5 and flat(r["quote"]) in body:
                out.append(Claim(f"C{len(out) + 1}", r["text"][:400], flat(r["quote"]), r["project"] if r["project"] in projects else ""))
            else:
                self.dropped["clerk"] += 1
        return out

    def _votes(self, seat: str, prompt: str, criteria: list[Criterion], resume: Resume, refs: set[str] | None = None) -> dict[str, tuple]:
        ids, body = {k.id for k in criteria}, flat(resume.text)

        def read(data):
            got = {}
            for r in rows(data, "verdicts", criterion=str, verdict=("meets", "does_not_meet", "unclear"), why=str, quote=str, refs=list):
                if r["criterion"] not in ids:
                    continue
                quoted = len(flat(r["quote"])) > 5 and flat(r["quote"]) in body
                cited = [x for x in r["refs"] if isinstance(x, str) and refs and x in refs] + (["resume"] if quoted else [])
                verdict = r["verdict"]
                if verdict == "meets" and not cited:
                    verdict = "unclear"
                    with self._lock:
                        self.dropped[seat.split(":")[0]] += 1
                got[r["criterion"]] = (verdict, r["why"][:500], cited)
            if missing := sorted(ids - set(got)):
                raise BadAnswer(f"no verdict for {', '.join(missing)}")
            return got

        return self.answer(seat, prompt, read)

    def _engineer(self, repo: Repo, asked: str, ids: set[str], author: str) -> dict:
        facts = repo.facts(author)

        def read(data):
            strengths = [{**r, "evidence": sift(repo, facts, r["evidence"])} for r in rows(data, "strengths", criterion=str, why=str, evidence=list)[:6]]
            risks = [{**r, "evidence": sift(repo, facts, r["evidence"])} for r in rows(data, "risks", why=str, fix=str, evidence=list)[:5]]
            return {"what_it_is": str(data.get("what_it_is", ""))[:300],
                    "strengths": [r for r in strengths if r["evidence"] and r["criterion"] in ids],
                    "risks": [r for r in risks if r["evidence"]],
                    "questions": [str(q)[:300] for q in data.get("questions", [])[:3]] if isinstance(data.get("questions"), list) else []}

        return self.answer(f"engineer:{repo.name}", f"{asked}\n\n{_brief(repo, facts)}", read, repo)


def trusted(status: str) -> bool:
    """Would a reader who trusts this verdict believe the claim?"""
    return status in ("proven", "stated")


def _fence(text: str) -> str:
    return re.sub(r"</?\s*data\s*>", "[data tag]", text, flags=re.I)


def _brief(repo: Repo, facts: dict) -> str:
    readme = next((f for f in repo.files if f.lower() in ("readme.md", "readme.rst", "readme.txt", "readme")), "")
    return (f"# Repository {repo.name}\nGit facts, counted by a program: {json.dumps(facts)}\n\n<data>\n"
            + _fence(repo.tree() + (f"\n\n{repo.read(readme, limit=9000)}" if readme else "")) + "\n</data>")


def _case(found: dict[str, tuple]) -> str:
    return "<data>\n" + _fence("\n".join(f"{id} {s}: {why} Evidence: {json.dumps(e)}" for id, (s, why, e) in found.items())) + "\n</data>"


def _recruiter(d: dict) -> dict:
    if not isinstance(d.get("remember"), str) or not isinstance(d.get("lost_me"), list):
        raise BadAnswer('"remember" must be text and "lost_me" a list')
    return {"remember": d["remember"][:500], "built": str(d.get("built", ""))[:500], "lost_me": [str(x)[:200] for x in d["lost_me"][:8]],
            "move_up": str(d.get("move_up", ""))[:400], "open_a_link": d.get("open_a_link") is True}


def _plan(d: dict, criteria: set[str], claims: set[str]) -> dict:
    return {"summary": str(d.get("summary", ""))[:900], "lead_with": str(d.get("lead_with", ""))[:500],
            "fix_now": [r for r in rows(d, "fix_now", claim=str, do=str) if r["claim"] in claims],
            "gaps": [r for r in rows(d, "gaps", criterion=str, kind=("wording", "project", "experience", "gate"), do=str, done_when=str) if r["criterion"] in criteria]}

"""backchannel review --resume me.pdf --posting URL --repo URL [--repo URL ...]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import posting, report, resume
from .llm import AnthropicAPI, ClaudeCLI
from .log import EventLog
from .panel import Panel
from .repo import Repo, RepoError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="backchannel", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("review", help="check one resume against one posting")
    r.add_argument("--resume", required=True, help="PDF, Markdown or text")
    r.add_argument("--posting", required=True, help="Greenhouse or Ashby posting URL, or a text file")
    r.add_argument("--repo", action="append", default=[], help="a repository on the resume (GitHub URL or local folder)")
    r.add_argument("--also", action="append", default=[], help="a repository that is not on the resume")
    r.add_argument("--about", default="", help="graduation date, work permission, years of experience: used for fixed conditions")
    r.add_argument("--name", default="", help="your name, if the first line of the resume is not it")
    r.add_argument("--github", default="", help="your GitHub account, used to count your commits")
    r.add_argument("--out", default="runs/review", help="folder for the report, the data and the log")
    r.add_argument("--model", default="claude-opus-5-6")
    r.add_argument("--api", nargs=2, type=float, metavar=("IN", "OUT"), help="use ANTHROPIC_API_KEY, at these prices per million tokens")
    r.add_argument("--second-look", action="store_true", help="have a skeptic recheck every claim, and an arbiter settle what they disagree on")
    r.add_argument("--budget", type=float, default=10.0, help="US dollars at list price")
    a = ap.parse_args(argv)

    out = Path(a.out)
    paper = resume.load(a.resume, a.name)
    paper.github = a.github or paper.github
    job = posting.load(a.posting)
    try:
        repos = [Repo.open(u, Path("runs/repos")) for u in a.repo]
        extra = [Repo.open(u, Path("runs/repos")) for u in a.also]
    except RepoError as e:
        ap.error(f"could not open a repository. An employer cannot open a private one either. {e}")
    names = [x.name for x in repos + extra]
    if len(set(names)) != len(names):
        ap.error("two repositories have the same name")
    model = AnthropicAPI(a.model, *a.api) if a.api else ClaudeCLI(a.model)
    panel = Panel(EventLog(out / "log.jsonl"), model, budget=a.budget, second_look=a.second_look)
    result = panel.review(job, paper, repos, a.about, extra)
    (out / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    urls = {x.name: f"https://github.com/{x.owner}/{x.name}/blob/{x.commit}" for x in repos + extra if x.owner}
    (out / "report.html").write_text(report.render(result, urls), encoding="utf-8")
    met = sum(k["verdict"] == "meets" for k in result["criteria"])
    bad = sum(c["status"] == "contradicted" for c in result["claims"])
    print(f"{met} of {len(result['criteria'])} criteria met, {bad} claims contradicted, ${panel.spent:.2f}. {out / 'report.html'}")
    for gap in result["unfinished"]:
        print(f"did not finish: {gap}")
    return 1 if result["unfinished"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

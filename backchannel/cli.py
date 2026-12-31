"""backchannel review --resume me.pdf --posting URL --repo URL [--repo URL ...]"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import posting, report, resume
from .catalog import roles
from .classify import MODELS
from .llm import AnthropicAPI, ClaudeCLI
from .log import EventLog
from .panel import Panel
from .repo import Repo, RepoError


def main(argv: list[str] | None = None) -> int:
    os.umask(0o077)  # run folders hold resumes: owner only
    ap = argparse.ArgumentParser(prog="backchannel", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("review", help="check one resume against one posting")
    r.add_argument("--resume", required=True, help="PDF, Markdown or text")
    r.add_argument(
        "--posting",
        required=True,
        help="Greenhouse or Ashby posting URL, or a text file",
    )
    r.add_argument(
        "--repo",
        action="append",
        default=[],
        help="a repository on the resume (GitHub URL or local folder)",
    )
    r.add_argument(
        "--also",
        action="append",
        default=[],
        help="a repository that is not on the resume",
    )
    r.add_argument(
        "--about",
        default="",
        help="graduation date, work permission, years of experience: used for fixed conditions",
    )
    r.add_argument(
        "--name",
        default="",
        help="your name, if the first line of the resume is not it",
    )
    r.add_argument(
        "--github", default="", help="your GitHub account, used to count your commits"
    )
    r.add_argument(
        "--out",
        default="runs/review",
        help="folder for the report, the data and the log",
    )
    r.add_argument("--model", default=MODELS["review"])
    r.add_argument(
        "--api",
        nargs=2,
        type=float,
        metavar=("IN", "OUT"),
        help="use ANTHROPIC_API_KEY, at these prices per million tokens",
    )
    r.add_argument(
        "--second-look",
        action="store_true",
        help="have a skeptic recheck every claim, and an arbiter settle what they disagree on",
    )
    r.add_argument(
        "--budget", type=float, default=10.0, help="US dollars at list price"
    )
    sub.add_parser("check", help="validate role files and examples")
    j = sub.add_parser("job")
    j.add_argument("source")
    j.add_argument("--out", required=True)
    q = sub.add_parser("pick")
    q.add_argument("--library", required=True)
    aim = q.add_mutually_exclusive_group(required=True)
    aim.add_argument("--job")
    aim.add_argument("--field", choices=sorted(roles()))
    q.add_argument("--slots", type=int, default=4)
    q.add_argument("--out", required=True)
    s = sub.add_parser("screen", help="compare resume evidence across roles")
    s.add_argument("source", nargs="?")
    s.add_argument("--job")
    s.add_argument("--library")
    s.add_argument("--run")
    s.add_argument("--resume-from", type=int, default=1, choices=range(1, 6))
    s.add_argument("--stop-after", type=int, default=5, choices=range(1, 6))
    for parser in (s, j, q):
        parser.add_argument("--model", nargs="?", const=MODELS["alternative"])
    s.add_argument("--resume")
    s.add_argument("--name", default="")
    s.add_argument("--field", choices=sorted(roles()))
    s.add_argument("--posting", help="optional text file or supported job board URL")
    s.add_argument(
        "--repo", action="append", default=[], help="project Git folder or GitHub URL"
    )
    s.add_argument(
        "--about",
        default="",
        help="explicit years, degree or graduation date for gate checks",
    )
    s.add_argument("--out", default="runs/screen", help="output folder")
    a = ap.parse_args(argv)
    if a.cmd == "screen" and not (a.resume or a.source):
        ap.error("Provide a resume")
    if a.cmd in ("check", "pick", "job", "screen"):
        from .workflow import run

        try:
            if a.cmd == "screen" and (a.posting or a.repo):
                raise ValueError(
                    "Use job then screen --job, or review for repositories"
                )
            return run(a)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            RuntimeError,
        ) as error:
            print("Could not run:", ascii(str(error)), file=sys.stderr)
            return 2
    out = Path(a.out)
    try:
        paper = resume.load(a.resume, a.name)
        job = posting.load(a.posting)
    except (OSError, ValueError) as error:
        print("Could not run:", ascii(str(error)), file=sys.stderr)
        return 2
    if not paper.named:
        print(
            "Warning: No name found, so none was removed. Check the text or add --name.",
            file=sys.stderr,
        )
    paper.github = a.github or paper.github
    try:
        repos = [Repo.open(u, Path("runs/repos")) for u in a.repo]
        extra = [Repo.open(u, Path("runs/repos")) for u in a.also]
    except RepoError as e:
        ap.error(
            f"could not open a repository. An employer cannot open a private one either. {e}"
        )
    names = [x.name for x in repos + extra]
    if len(set(names)) != len(names):
        ap.error("two repositories have the same name")
    model = AnthropicAPI(a.model, *a.api) if a.api else ClaudeCLI(a.model)
    panel = Panel(
        EventLog(out / "log.jsonl"), model, budget=a.budget, second_look=a.second_look
    )
    result = panel.review(job, paper, repos, a.about, extra)
    (out / "result.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    urls = {
        x.name: f"https://github.com/{x.owner}/{x.name}/blob/{x.commit}"
        for x in repos + extra
        if x.owner
    }
    (out / "report.html").write_text(report.render(result, urls), encoding="utf-8")
    met = sum(k["verdict"] == "meets" for k in result["criteria"])
    bad = sum(c["status"] == "contradicted" for c in result["claims"])
    print(
        f"{met} of {len(result['criteria'])} criteria met, {bad} claims contradicted, ${panel.spent:.2f}. {out / 'report.html'}"
    )
    for gap in result["unfinished"]:
        print(f"did not finish: {gap}")
    return 1 if result["unfinished"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

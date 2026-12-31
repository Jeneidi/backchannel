"""Read-only view of a candidate's repository, pinned to one commit.

Nothing from the repository is ever executed or checked out. Files are read as git
blobs, so there are no symlinks to follow, no hooks to fire and no build to run.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

URL = re.compile(r"https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", re.I)
PROSE = {".md", ".rst", ".txt", ".html", ".htm", ".pdf", ".adoc"}
MAX_BLOB = 2_000_000
TESTS = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]+$|[._-](test|spec|selftest)\.[a-z]+$", re.I)


class RepoError(Exception):
    pass


def kind(path: str) -> str:
    """Prose repeats a claim. Code, tests and data can prove one."""
    return "prose" if PurePosixPath(path).suffix.lower() in PROSE else "artifact"


def flat(text: str) -> str:
    return " ".join(text.split())


@dataclass
class Repo:
    path: Path
    commit: str = ""
    name: str = ""
    owner: str = ""
    files: dict[str, int] = field(default_factory=dict)  # path -> size in bytes
    _cache: dict[str, str | None] = field(default_factory=dict)

    @classmethod
    def open(cls, where: str, cache: Path, commit: str = "HEAD") -> "Repo":
        """where is a https://github.com/owner/name URL or a local git folder."""
        if m := URL.fullmatch(where.strip()):
            owner, name = m[1], m[2]
            path = cache / f"{owner}__{name}.git"
            if not path.exists():
                cache.mkdir(parents=True, exist_ok=True)
                _git(None, "clone", "-q", "--bare", "--no-tags", "--single-branch",
                     f"https://github.com/{owner}/{name}.git", str(path), timeout=300)
            elif commit == "HEAD":  # a saved clone is from an earlier review: read today's code, not that day's
                branch = _git(path, "symbolic-ref", "HEAD").strip()
                _git(path, "fetch", "-q", "--no-tags", "origin", f"+HEAD:{branch}", timeout=300)
        else:
            path, owner = Path(where).expanduser().resolve(), ""
            name = path.name
            if not path.is_dir():
                raise RepoError(f"not a GitHub repository URL or a local folder: {where}")
        if not re.fullmatch(r"HEAD|[0-9a-f]{7,40}", commit):
            raise RepoError(f"not a commit: {commit}")
        repo = cls(path, _git(path, "rev-parse", "--verify", f"{commit}^{{commit}}").strip(), name, owner)
        for line in _git(path, "ls-tree", "-r", "-l", "-z", repo.commit).split("\0"):
            if line:
                meta, file = line.split("\t", 1)
                mode, typ, _, size = meta.split()
                if typ == "blob" and mode != "120000":
                    repo.files[file] = int(size)
        return repo

    def text(self, file: str) -> str | None:
        """The file's text, or None if it is missing, too big or binary."""
        if file not in self._cache:
            size, body = self.files.get(file), None
            if size is not None and size <= MAX_BLOB:
                raw = _git(self.path, "cat-file", "blob", f"{self.commit}:{file}", raw=True)
                if b"\0" not in raw[:8000]:
                    body = raw.decode("utf-8", "replace")
            self._cache[file] = body
        return self._cache[file]

    def read(self, file: str, start: int = 1, end: int = 0, limit: int = 12_000) -> str:
        body = self.text(file)
        if body is None:
            return f"{file}: no such readable text file in this commit"
        lines = body.splitlines()
        start = max(1, start)
        end = min(end or len(lines), len(lines))
        out, used = [], 0
        for n in range(start, end + 1):
            row = f"{n}: {lines[n - 1][:400]}"
            used += len(row) + 1
            if used > limit:
                out.append(f"... cut at line {n - 1} of {len(lines)}. Ask for {file}:{n}-{end} to go on")
                break
            out.append(row)
        return f"{file} (lines {start}-{end} of {len(lines)})\n" + "\n".join(out)

    def grep(self, pattern: str, limit: int = 40) -> str:
        try:
            out = _git(self.path, "grep", "-nIiE", "-e", pattern[:200], self.commit, timeout=15, ok=(0, 1))
        except RepoError as e:
            return f"search failed: {str(e)[:150]}"
        rows = [r.split(":", 1)[1][:260] for r in out.splitlines()]
        more = f"\n... {len(rows) - limit} more matching lines" if len(rows) > limit else ""
        return f"{len(rows)} matching lines for /{pattern[:200]}/\n" + "\n".join(rows[:limit]) + more

    def tree(self, limit: int = 220) -> str:
        """Every file when there are few, otherwise the shallow and the test files first."""
        ranked = sorted(self.files, key=lambda f: (f.count("/") > 2 and not TESTS.search(f), f.count("/"), f))
        rows = [f"{f} ({self.files[f]} bytes)" for f in ranked[:limit]]
        return "\n".join(rows) + (f"\n... and {len(ranked) - limit} more files" if len(ranked) > limit else "")

    def facts(self, author: str = "") -> dict:
        """What git itself can say. No model is involved."""
        log = [r.split("\x1f") for r in _git(self.path, "log", "--no-merges", "--format=%an\x1f%ae\x1f%ad\x1f%(trailers:key=Co-authored-by,valueonly,separator=;)",
                                            "--date=short", self.commit).splitlines()]
        people = {r[1].lower() for r in log}
        mine = [r for r in log if author and author.lower() in (r[0] + " " + r[1]).lower()]
        return {
            "commit": self.commit[:12],
            "files": len(self.files),
            "test_files": sum(1 for f in self.files if TESTS.search(f)),
            "ci": any(f.startswith(".github/workflows/") for f in self.files),
            "license": any(PurePosixPath(f).name.upper().startswith(("LICENSE", "LICENCE", "COPYING")) for f in self.files),
            "commits": len(log),
            "commit_authors": len(people),
            "commits_by_candidate": len(mine) if author else None,
            "commits_with_coauthors": sum(1 for r in log if len(r) > 3 and r[3]),
            "first_commit": log[-1][2] if log else None,
            "last_commit": log[0][2] if log else None,
        }

    def proves(self, file: str, line: int, quote: str, slack: int = 3) -> bool:
        """Is this quote really in this file, near this line? The only judge of evidence."""
        body, want = self.text(file), flat(quote)
        if body is None or len(want) < 6 or line < 1:
            return False
        lines = body.splitlines()
        span = quote.count("\n") + 1
        return want in flat("\n".join(lines[max(0, line - 1 - slack): line + span + slack]))


def _git(path: Path | None, *args: str, timeout: int = 60, ok: tuple = (0,), raw: bool = False):
    cmd = ["git", *(["-C", str(path)] if path else []), "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never",
           "-c", "protocol.https.allow=always", *args]
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": "/dev/null", "LC_ALL": "C.UTF-8", "HOME": "/nonexistent"}
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise RepoError(f"git {args[0]} took longer than {timeout} s")
    if p.returncode not in ok:
        raise RepoError(p.stderr.decode("utf-8", "replace").strip()[:300])
    return p.stdout if raw else p.stdout.decode("utf-8", "replace")

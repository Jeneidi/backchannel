"""Fetch a public job posting, and the questions on its application form, from the employer's own board."""
from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .resume import sized


@dataclass
class Posting:
    title: str
    company: str
    text: str
    url: str = ""
    fetched: str = ""
    questions: list[str] = field(default_factory=list)  # Greenhouse publishes these, Ashby does not

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()[:12]


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "backchannel/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read(60_000_000))


def _plain(markup: str) -> str:
    text = re.sub(r"</(p|li|h\d|div|ul)>|<br\s*/?>", "\n", html.unescape(markup or ""))
    text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("\xa0", " ")
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def load(where: str) -> Posting:
    """where is a Greenhouse or Ashby posting URL, or a text file whose first line is the title."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if m := re.match(r"https://(?:job-boards|boards)\.greenhouse\.io/([\w-]+)/jobs/(\d+)", where, re.I):
        d = _get(f"https://boards-api.greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}?questions=true")
        asks = [q["label"].strip() + (" (required)" if q.get("required") else "") for q in d.get("questions") or []]
        return Posting(d["title"], m[1], _plain(d["content"]), where, now, asks)
    if m := re.match(r"https://jobs\.ashbyhq\.com/([\w.-]+)/([0-9a-f-]{36})", where, re.I):
        for d in _get(f"https://api.ashbyhq.com/posting-api/job-board/{m[1]}")["jobs"]:
            if d["id"] == m[2]:
                return Posting(d["title"], m[1], d.get("descriptionPlain") or _plain(d.get("descriptionHtml", "")), where, now)
        raise ValueError(f"{where} is not on the board any more")
    if where.lower().startswith("http"):
        raise ValueError("Only Greenhouse and Ashby postings can be fetched. Save the text to a file and pass that instead.")
    text = sized(where).read_text(encoding="utf-8")
    return Posting(text.strip().splitlines()[0][:120], "", text, str(Path(where).name), now)

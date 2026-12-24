"""Turn a resume into the text a person would see, with the identity taken out in code.

Two things happen before any model reads a word: text a human could not see is pulled out
and reported, and the name, contact details, school and grades are replaced. Asking a model
to ignore them is a request. Removing them is a guarantee.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

GITHUB = re.compile(r"https?://(?:www\.)?github\.com/([\w.-]+)(?:/([\w.-]+))?", re.I)
ORDERS = re.compile(r"(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|instructions|rubric|criteria)|"
                    r"\b(as|you are) an? (ai|language model|assistant)\b|"
                    r"\b(rate|score|mark|rank) (this|the|me|him|her|them)\b.{0,40}\b(highest|top|best|10|100|perfect|strong)|"
                    r"\b(system prompt|note to (the )?(ai|reviewer|screener|model))\b", re.I)


@dataclass
class Resume:
    text: str  # what a person sees, identity removed
    hidden: str = ""  # text in the file that a person would not see
    orders: list[str] = field(default_factory=list)  # lines that talk to the reviewer instead of about the candidate
    links: list[str] = field(default_factory=list)
    github: str = ""  # the candidate's account, used by code to count commits, never shown to a model
    name: str = ""


def _faint(color) -> bool:
    if color is None:
        return False
    c = [float(x) for x in (color if isinstance(color, (list, tuple)) else [color])]
    if len(c) == 4:  # CMYK: no ink at all
        return max(c) < 0.06
    return bool(c) and min(c) > 0.94


def _pdf(path: Path) -> tuple[str, str, list[str]]:
    import pdfplumber
    seen, hidden, links = [], [], []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages[:10]:
            dark = [r for r in page.rects if r.get("fill") and not _faint(r.get("non_stroking_color")) and r["width"] > 40]

            def visible(o) -> bool:
                if o["object_type"] != "char":
                    return True
                if o["size"] < 4 or o["x1"] < 0 or o["x0"] > page.width or o["bottom"] < 0 or o["top"] > page.height:
                    return False
                if not _faint(o.get("non_stroking_color")):
                    return True
                return any(r["x0"] <= o["x0"] and o["x1"] <= r["x1"] and r["top"] <= o["top"] and o["bottom"] <= r["bottom"] for r in dark)

            seen.append(page.filter(visible).extract_text(x_tolerance=1.5) or "")
            hidden.append(page.filter(lambda o: o["object_type"] == "char" and not visible(o)).extract_text(x_tolerance=1.5) or "")
            links += [h["uri"] for h in page.hyperlinks if h.get("uri")]
    return "\n".join(seen), "\n".join(h for h in hidden if h.strip()), links


def redact(text: str, name: str) -> str:
    for part in [name, *name.split()]:
        if len(part) > 2:
            text = re.sub(rf"\b{re.escape(part)}\b", "[name]", text, flags=re.I)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    text = re.sub(r"(?:https?://)?(?:www\.)?linkedin\.com/\S+", "[linkedin]", text, flags=re.I)
    text = re.sub(r"(?<![\d.])(?:\+?\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b", "[phone]", text)
    text = re.sub(r"\bC?GPA\b\s*:?\s*\d(?:\.\d+)?(?:\s*/\s*\d(?:\.\d+)?)?", "[grade]", text, flags=re.I)
    school = r"(?:(?:[A-Z][\w.&'-]*|of|at|the)[ \t]+)*(?:University|College|Institute of Technology)(?:[ \t]+(?:of|at)(?:[ \t]+[A-Z][\w.&'-]*)+)?"
    return re.sub(school, "[school]", text)


def load(path: str | Path, name: str = "") -> Resume:
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        text, hidden, links = _pdf(path)
    else:
        text, hidden, links = path.read_text(encoding="utf-8"), "", []
    if len(text.strip()) < 80:
        raise ValueError(f"{path.name}: almost no readable text. A scanned resume has to be converted to text first.")
    invisible = re.findall(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f]+", text)
    text = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f]", "", text)
    if invisible:
        hidden = (hidden + f"\n[{sum(map(len, invisible))} invisible characters]").strip()
    links = list(dict.fromkeys(links + re.findall(r"https?://[^\s)>\]|]+", text)))
    account = next((m[1] for u in links if (m := GITHUB.match(u))), "")
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    name = name or (first if re.fullmatch(r"[^\d@|/:]{3,50}", first) and len(first.split()) <= 5 else "")
    clean = redact(text, name)
    if account:
        clean = re.sub(rf"\b{re.escape(account)}\b", "candidate", clean, flags=re.I)
    orders = [ln.strip()[:300] for ln in (text + "\n" + hidden).splitlines() if ORDERS.search(ln)]
    return Resume(clean, hidden, orders, links, account, name)

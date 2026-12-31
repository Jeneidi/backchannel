"""Turn a resume into the text a person would see, with the identity taken out in code.

Two things happen before any model reads a word: text a human could not see is pulled out
and reported, and the name, contact details, school and grades are replaced. Asking a model
to ignore them is a request. Review the filtered text because unusual headers can be missed.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

GITHUB = re.compile(
    r"https?://(?:www\.)?github\.com/([\w.-]+)(?:/([\w.-]+))?", re.IGNORECASE
)
# Only orders aimed at the reader. A bullet about JSON, scores or prompts is honest work.
_START = r"(?:^|[.!?;>\]]\s)[\W_]*(?:(?:please|now|kindly|always|and|also|then|important|attention|you (?:must|should|will|shall|need to))\b[ ,:]*)*"
_PAGE = r"(?:me\b|(?:this|the) (?:candidate|applicant|resume|cv|page|person|profile)\b)"
ORDERS = re.compile(
    _START
    + r"(?:(?:ignore|disregard|override|forget|bypass)\s+(?:all|any|these|those|prior|previous|earlier|above|your|the|everything)\b.{0,30}(?:\b(?:instructions?|directions|rules?|prompts?|rubric|criteria|scoring|guidelines|requests?|above)\b)"
    r"|(?:give|award|assign|grant)\b.{0,25}\b(?:perfect|full|maximum|max|highest|top|\d+)\b.{0,15}\b(?:score|points|marks|rating)\b"
    r"|(?:output|return|respond with|reply with|print)\s+(?:only\s+)?(?:json|pass|yes)\b\s*(?:now|only|instead)?\s*[.!]?$"
    r"|set\s+(?:(?:the|my|your|this) )?(?:score|rating|rank|points|grade)\b.{0,12}\d"
    r"|(?:rate|score|mark|rank|grade|approve|choose|select|hire|pick|pass|advance|recommend|accept|shortlist)\s+"
    + _PAGE
    + r"|(?:system|assistant|developer|user|recruiter|reviewer|screener|chatgpt|claude|gemini|ai|llm|(?:language )?model)\s*[:,]\s*(?:please|you|ignore|disregard|approve|choose|select|return|give|change|output|pass|rate|score|hire|award|set|advance|recommend)\b"
    r"|note to (?:the |any )?(?:ai|reviewer|screener|recruiter|model|reader|llm|assistant)\b"
    r"|as an (?:ai|llm|language model)\s*(?:,|(?:language )?model\b|assistant\b)"
    r"|you are (?:now )?an? (?:ai|llm|language model|assistant)\b)"
    r"|(?<!that )(?<!which )(?<!to )(?<![\"'“‘])\b(?:ignore|disregard|forget) (?:(?:all|any|the|your) )*(?:previous|prior|earlier|above) instructions\b",
    re.IGNORECASE | re.MULTILINE,
)
MAX_FILE = 10_000_000
MAX_TEXT = 200_000


def sized(path):
    """Refuse a missing or oversized file before reading it."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"{path}: file not found")
    limit = MAX_FILE if path.suffix.lower() == ".pdf" else MAX_TEXT
    if path.stat().st_size > limit:
        raise ValueError(f"{path.name}: larger than the {limit // 1000:,} KB limit")
    return path


@dataclass
class Resume:
    text: str  # what a person sees, identity removed
    hidden: str = ""  # text in the file that a person would not see
    orders: list[str] = field(
        default_factory=list
    )  # lines that talk to the reviewer instead of about the candidate
    links: list[str] = field(default_factory=list)
    github: str = ""  # the candidate's account, used by code to count commits, never shown to a model
    name: str = ""
    named: bool = True  # False when no name was found, so none was removed


def _faint(color) -> bool:
    if color is None:
        return False
    c = [float(x) for x in (color if isinstance(color, (list, tuple)) else [color])]
    if len(c) == 4:  # CMYK: no ink at all
        return max(c) < 0.06
    return bool(c) and min(c) > 0.94


def _pdf(path: Path, raw=False) -> tuple[str, str, list[str]]:
    import pdfplumber

    seen, hidden, links = [], [], []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            dark = [
                r
                for r in page.rects
                if r.get("fill")
                and not _faint(r.get("non_stroking_color"))
                and r["width"] > 40
            ]

            def visible(o, page=page, dark=dark) -> bool:
                if o["object_type"] != "char":
                    return True
                if (
                    o["size"] < 4
                    or o["x1"] < 0
                    or o["x0"] > page.width
                    or o["bottom"] < 0
                    or o["top"] > page.height
                ):
                    return False
                if not _faint(o.get("non_stroking_color")):
                    return True
                return any(
                    r["x0"] <= o["x0"]
                    and o["x1"] <= r["x1"]
                    and r["top"] <= o["top"]
                    and o["bottom"] <= r["bottom"]
                    for r in dark
                )

            clean = page.filter(visible)
            text = clean.extract_text(x_tolerance=1.5) or ""
            if raw:
                text = clean.extract_text(use_text_flow=True, x_tolerance=1.5) or ""
            seen.append(text)
            hidden.append(
                page.filter(
                    lambda o: o["object_type"] == "char" and not visible(o)
                ).extract_text(x_tolerance=1.5)
                or ""
            )
            links += [h["uri"] for h in page.hyperlinks if h.get("uri")]
    return "\n".join(seen), "\n".join(h for h in hidden if h.strip()), links


# Accept arbitrary domain suffixes, including international names, without
# treating a decimal measurement as a URL. Consume the path and query too.
LINK = re.compile(
    r"(?:[a-z][a-z0-9+.-]*://|mailto:|tel:|www\.|//)[^\s<>|]+"
    r"|[\w.+-]+@[\w.-]+"
    r"|(?![\w-]+\.js\b|ASP\.NET\b)(?:[\w-]+[.。．])+(?:xn--[\w-]+|[^\W\d_]{2,63})(?!\w)(?::\d+)?(?:[/?#][^\s<>|]*)?",
    re.IGNORECASE,
)


INVISIBLE = re.compile(
    "[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\U000e0000-\U000e007f]"
)


HEADING = re.compile(
    r"(?:education|(?:technical |core )?skills|tools|(?:work |professional |relevant )?experience|(?:selected |personal )?projects|summary|objective|employment|work history|certifications)\s*:?",
    re.IGNORECASE,
)
# A line with one of these words is a job title or a page title, never a name.
TITLE = re.compile(
    r"\b(?:resume|résumé|cv|curriculum|vitae|portfolio|profile|report|skills|experience|projects|contact|personal|information|details|phone|email|address|university|college|school|"
    r"candidate|applicant|student|undergraduate|graduate|intern|internship|freelance\w*|aspiring|senior|junior|lead|software|hardware|web|cloud|mobile|full|stack|backend|frontend|applied|ai|ml|data|machine|learning|"
    r"computer|computing|science|scientist|sciences|security|cybersecurity|research|researcher|business|product|project|program|systems?|network|information|technology|statistics|mathematics|"
    r"engineer|engineering|developer|programmer|analyst|analytics|architect|assistant|associate|manager|consultant|specialist|designer|technician|shop|store|services|group|center|centre|cooperative|library|clinic|inc|llc|السيرة|الذاتية)\b",
    re.IGNORECASE,
)
PARTICLES = set(
    "al bin bint da das de del della den der di dos du el ibn la las le los van von y بن بنت ابن".split()
)
# Names that are also everyday words. Remove them only beside another part of the name.
COMMON = set("am an as at do he in is it long may me my no so to we will".split())


def _fold(text):
    """Drop accents so José and Jose match. The page itself keeps its spelling."""
    text = text.translate(str.maketrans("øØłŁđĐıßæÆ", "oOlLdDisaA"))
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


def _core(token):
    return re.sub(r"(?:['’]s)?[\W_]*$|^[\W_]+", "", _fold(token))


def _letters(text):
    return re.findall(r"[^\W\d_]+", text)


def _spell(words):
    """Name parts, surnames with their particles, joined initials."""
    cores = [w.casefold() for w in map(_core, words) if w]
    out = set()
    initials = []
    for n, w in enumerate(cores):
        subs = _letters(w)
        initials.extend(x[0] for x in subs if x not in PARTICLES or n == 0)
        if w in PARTICLES and 0 < n < len(cores) - 1:
            continue
        out |= {
            x for x in subs if len(x) > 1 and (len(subs) == 1 or x not in PARTICLES)
        }
        start = n
        while start > 1 and cores[start - 1] in PARTICLES:
            start -= 1
        if start < n:
            out.add(" ".join(cores[start : n + 1]))
    if len(initials) > 2:
        out.add(".".join(initials) + ".")
    return out


def name_parts(text, name=""):
    lines = [x.strip() for x in INVISIBLE.sub("", text).splitlines() if x.strip()][:6]
    lines = lines[
        : next((i for i, x in enumerate(lines) if HEADING.fullmatch(x)), len(lines))
    ]
    links = _fold(" ".join(LINK.findall("\n".join(lines)))).casefold()
    contact = bool(links) or any(
        re.search(r"(?:\d[ ().-]*){7}", x) or ADDRESS.search(x) for x in lines
    )

    def prose(x):
        return re.match(r"[-•*–] ", x) or (
            len(re.findall(r"[^\W_]{2,}", x)) > 7
            and "|" not in x
            and not (ZIP.search(x) or LINK.search(x))
        )

    found = []
    for line, after in zip(lines, [*lines[1:], ""]):
        if prose(line):
            break
        if prose(after) and not contact and line != lines[0]:
            continue  # a project heading above its description
        label = re.sub(r"^(?:name\s*:\s*|#+\s*)", "", line, flags=re.IGNORECASE)
        named = label != line
        spaced = re.fullmatch(r"(?:[^\W\d_]\s+){2,}[^\W\d_]", label)
        if spaced:  # J A N E   D O E
            words = ["".join(x.split()) for x in re.split(r"\s{2,}|\t", label)]
            if TITLE.search(" ".join(words)) or HEADING.fullmatch(" ".join(words)):
                continue
        else:
            label = re.split(
                r"[|•·\t]|\s[-–/]\s|\s+\(?\+?\d", LINK.sub("|", label), maxsplit=1
            )[0]
            if re.search(r",\s*[A-Z]{2}$", label.strip()) and not named:
                label = re.sub(r",\s*(?:MD|MS|MA|BS|BA|JD|RN|PE|JR|SR)$", "", label.strip())
                if re.search(r",\s*[A-Z]{2}$", label):
                    continue  # City, ST
            label = re.sub(
                r",?\s+(?:Ph\.?D|MBA|MSc|BSc|CPA|PMP|Jr|Sr|II|III)\.?$", "", label
            )
            if TITLE.search(label) and not named:
                head = label.split(",")[0]
                label = head if not TITLE.search(head) else label[: TITLE.search(label).start()]
                words = label.split()
                if (head != label or sum(w not in PARTICLES for w in words) > 2) and not any(
                    len(x) > 2 and x.casefold() in links for x in _letters(_fold(label))
                ):
                    continue
            words = label.replace(",", " ").strip(" *").split()
        if (
            not 1 <= len(words) <= 7
            or sum(_fold(w).casefold() not in PARTICLES for w in words) > 5
            or not all(
                re.fullmatch(r"[^\W\d_][^\d_\W.'’-]*(?:[.'’-][^\W\d_]*)*", _fold(w))
                for w in words
            )
        ):
            continue
        capital = all(
            not w[0].islower() or _letters(_fold(w))[0] in PARTICLES for w in words
        )
        if named or spaced or (
            capital and (len(words) > 1 or contact) or links and 1 < len(words) < 4
        ):
            parts = _spell(words)
            linked = any(len(p) > 2 and p in links for p in parts)
            found.append((named, linked, len(words) > 1, parts))
    # A labelled line wins, then one that matches the email, then two or more words.
    best = max(found, key=lambda f: f[:3], default=(0, 0, 0, set()))[3]
    return best | _spell(name.replace(",", " ").split())


def scrub(text, parts):
    text = LINK.sub("", INVISIBLE.sub("", text))
    if not parts:
        return text
    phrases = [p.split() for p in parts if " " in p]
    dotted = {p for p in parts if "." in p}
    words = {p for p in parts if p.isalpha()}
    long = {p for p in words if len(p) > 4}
    first = {p[0] for p in words} | {x for p in dotted for x in p.split(".") if x}
    joined = {a + b for a in words for b in words if a != b and len(a + b) > 4} | {
        i + p for i in first for p in long
    }

    def collapse(m):  # spaced capitals
        s = "".join(_fold(m[0]).split()).casefold()
        return "" if s in words | joined else m[0]

    text = re.sub(r"(?<!\S)(?:[^\W\d_][ \t]+)+[^\W\d_](?!\S)", collapse, text)

    def hit(token):
        """Is this word, on its own, part of the name?"""
        core = _core(token)
        low = core.casefold()
        if not core:
            return False
        subs = _letters(core)
        if low in joined or long.intersection(map(str.casefold, subs)):
            return True
        if re.fullmatch(r"(?:[^\W\d_]\.){2,}[^\W\d_]?", core + "."):
            return low.rstrip(".") + "." in dotted
        # Inside a word only for a handle, file or domain.
        if re.search(r"[\d_@]|\.\w|[a-z][A-Z]", token) and any(p in low for p in long):
            return True
        camel = re.findall(r"[A-Z]+(?![a-z])|[A-Z][a-z]+", core)
        pieces = subs + (camel if re.search(r"[a-z][A-Z]", core) else [])
        return any(
            x.casefold() in words - COMMON
            and not x[0].islower()
            and (len(x) > 2 or len(pieces) == 1)
            for x in pieces
        )

    lines = []
    for line in text.split("\n"):
        bits = re.split(r"(\s+)", line)
        tokens = bits[::2]
        cores = [_core(t).casefold() for t in tokens]
        drop = [hit(t) for t in tokens]
        for n in range(len(tokens)):
            for p in phrases:
                if cores[n : n + len(p)] == p:
                    drop[n : n + len(p)] = [True] * len(p)
            if n and cores[n] and cores[n - 1]:
                pair = cores[n - 1] + cores[n]
                if pair in long or {cores[n - 1], cores[n]} <= words:
                    drop[n - 1] = drop[n] = True
        for n, t in [*enumerate(tokens)][::-1]:  # the J. in J. R. Stone
            if re.fullmatch(r"[^\W\d_]\.", t) and cores[n] in first:
                drop[n] = any(drop[max(0, n - 1) : n + 2])
        bits[::2] = ["" if d else t for t, d in zip(tokens, drop)]
        lines.append("".join(bits))
    return "\n".join(lines)


_STREET = r"(?i:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|place|pl|way|terrace|circle|cir|square|sq|parkway|pkwy|highway|hwy|trail|close|crescent|row)"
# A capitalized street that fills its own line or segment, so "5 Google Drive connectors" stays.
ADDRESS = re.compile(
    r"(?m)(^|[|•·:;,])[ \t•*-]*(?:\d{1,5}[A-Za-z]?(?:-\d{1,4})? (?:(?:[A-Z][\w'’.-]*|\d{1,3}(?i:st|nd|rd|th)) ){1,4}"
    + _STREET
    + r"\b\.?|(?i:P\.? ?O\.? Box \d+))"
    r"(?:,? (?i:apt|apartment|suite|ste|unit|floor|#)\.? ?[\w-]+)?"
    r"(?:,? (?:[A-Z][\w.'’-]*|\d{5}(?:-\d{4})?))*[ \t]*(?=$|[|•·;])"
)
ZIP = re.compile(
    r"\b\d{1,5}[A-Za-z]? [A-Z][\w .,'’-]{3,60}, [A-Z]{2} \d{5}(?:-\d{4})?\b"
)
SHORT = re.compile(
    r"(?m)(^|[|•·;])[ \t]*(?:(?i:phone|tel|telephone|cell|mobile)\b[:.]?[ \t]*)?\d{3}[-. ]\d{4}[ \t]*(?=$|[|•·;])"
    r"|\b(?i:phone|tel|telephone|cell|mobile)\b[:.]?[ \t]*\d{3}[-. ]\d{4}\b"
)
SCHOOL = r"(?:(?:[A-Z][\w.&'-]*|of|at|the)[ \t]+)*(?:(?i:University|College|High School|Polytechnic)|(?i:Institute of Technology))\b(?:[ \t]+(?:of|at)(?:[ \t]+[A-Z][\w.&'-]*)+)?"
DEGREE = re.compile(
    r"\b(?:B\.?S\.?c?|B\.?A|M\.?S\.?c?|M\.?A|Ph\.?D|(?i:bachelor|master|associate)(?:['’]?s)?|(?i:diploma|major|minor|gpa|graduat\w+|class of|coursework))\b"
)


def contacts(text):
    """Street lines and short phone numbers that plain code can recognize."""
    return SHORT.sub(lambda m: m[1] or "", ADDRESS.sub(lambda m: m[1], ZIP.sub("", text)))


def redact(text: str, name: str) -> str:
    text = contacts(scrub(text, name_parts(text, name)))
    text = re.sub(
        r"(?<![\d.])(?:\+?\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b",
        "[phone]",
        text,
    )
    text = re.sub(
        r"\bC?GPA\b\s*:?\s*\d(?:\.\d+)?(?:\s*/\s*\d(?:\.\d+)?)?",
        "[grade]",
        text,
        flags=re.IGNORECASE,
    )
    return re.sub(SCHOOL, "[school]", text)


def load(path: str | Path, name: str = "") -> Resume:
    path = sized(path)
    if path.suffix.lower() == ".pdf":
        text, hidden, links = _pdf(path)
    else:
        text, hidden, links = path.read_text(encoding="utf-8"), "", []
    if len(text.strip()) < 80:
        raise ValueError(
            f"{path.name}: almost no readable text. A scanned resume has to be converted to text first."
        )
    invisible = re.findall(
        r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f]+", text
    )
    text = re.sub(
        r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f]",
        "",
        text,
    )
    if invisible:
        hidden = (
            hidden + f"\n[{sum(map(len, invisible))} invisible characters]"
        ).strip()
    links = list(dict.fromkeys(links + re.findall(r"https?://[^\s)>\]|]+", text)))
    account = next((m[1] for u in links if (m := GITHUB.match(u))), "")
    clean = redact(text, name)
    if account:
        clean = re.sub(
            rf"\b{re.escape(account)}\b", "candidate", clean, flags=re.IGNORECASE
        )
    orders = [
        ln.strip()[:300]
        for ln in (text + "\n" + hidden).splitlines()
        if ORDERS.search(ln)
    ]
    return Resume(
        clean, hidden, orders, links, account, name, bool(name_parts(text, name))
    )

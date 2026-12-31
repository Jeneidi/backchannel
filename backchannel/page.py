"""Remove contact details and planted instructions before any model read."""

import re
from pathlib import Path

from . import resume

PHONE = re.compile(r"(?:\+?\d[ ().-]*){10,15}")


def unsafe(line):
    return bool(resume.ORDERS.search(resume.INVISIBLE.sub("", line)))


def orders(text, parts=()):
    """The lines clean() leaves out, for the report."""
    return [
        line.strip()[:160]
        for line in resume.contacts(resume.scrub(text, parts)).splitlines()
        if unsafe(line)
    ]


def clean(text, name="", contact=True, parts=None):
    text = resume.INVISIBLE.sub("", text)
    if not contact:
        text = resume.LINK.sub("", text)
        return "\n".join(x for x in text.splitlines() if not unsafe(x)).strip()
    parts = resume.name_parts(text, name) if parts is None else parts
    result = []
    top = 0
    school = False
    for raw, line in zip(text.splitlines(), resume.scrub(text, parts).splitlines()):
        if not raw.strip() or unsafe(line):
            result.extend([] if raw.strip() else [""])
            continue
        if resume.HEADING.fullmatch(raw.strip()):
            top = 6
            school = "education" in raw.lower()
        top += 1
        seen = resume.contacts(line)
        if top <= 6 and (
            PHONE.search(line)
            or seen != line
            or re.fullmatch(
                r"[\w .-]+, [A-Z]{2}(?: \d{5}(?:-\d{4})?)?", line.strip()
            )
        ):
            continue
        line = PHONE.sub("", seen)
        if re.fullmatch(
            r"[\w .&-]+(?:College|University|Institute of Technology)", line.strip()
        ):
            continue
        if school or resume.DEGREE.search(line):
            line = re.sub(resume.SCHOOL, "", line)
        if line.strip(" ,|;-"):
            result.append(line.rstrip())
    return "\n".join(result).strip()


def normalize(s):
    return " ".join(re.sub(r"(?<=\w)-[ \t]*\r?\n\s*(?=\w)", "", s).split())


def locate(views, q):
    if not isinstance(q, str) or not normalize(q):
        return None
    for view in views:
        pos = normalize(view).find(normalize(q))
        if pos >= 0:
            line = 1
            for n in range(1, len(view.splitlines()) + 1):
                if len(normalize("\n".join(view.splitlines()[:n]))) > pos:
                    line = n
                    break
            return line
    return None


def read_page(path, name=""):
    path = Path(path)
    issues = []
    if path.suffix.lower() == ".pdf":
        try:
            text, hidden, _ = resume._pdf(path)
            raw = resume._pdf(path, raw=True)[0]
        except Exception as e:
            raise ValueError("Unreadable PDF. Export a searchable copy.") from e
        if hidden:
            issues.append("Hidden PDF text excluded.")
        if len(text.strip()) < 45:
            raise ValueError("Too little readable text. Run OCR.")
    else:
        text = raw = path.read_text(encoding="utf8")
    parts = resume.name_parts(text, name) | resume.name_parts(raw, name)
    views = list(dict.fromkeys(clean(v, parts=parts) for v in [text, raw]))
    if not parts:
        issues.append("No name found, so none was removed. Check the text or add --name.")
    issues += [
        f"Left out a line that reads as an order to the reader: {x}"
        for x in dict.fromkeys(orders(text, parts) + orders(raw, parts))
    ]
    if not all(views):
        raise ValueError("Empty page")
    return dict(views=views, issues=issues)

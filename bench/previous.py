"""Frozen page reader from 2037462 for the paired benchmark."""

import json

from backchannel.catalog import load
from backchannel.classify import SHARED, definitions


def read_batch(ask, pages, cat, reverse=False, names=False, focus=()):
    guides = "\n".join(cat[k]["guide"] for k in dict.fromkeys(focus) if k in cat)
    if focus:
        guides += """
Resolve close cases by what the student worked on. A reviewed automation with routing, handoff or staff rollout counts as AI programs even without an explicit model. Tracing drop-off to diagnose a funnel is analytics even without a dashboard. Reliability incidents alone are not attacks. A focused unfinished technical exercise can indicate a specialty even when weak, but bare intentions to try tools or course names do not. Separate fit from strict proof."""
    prompt = (
        """Sort each anonymous student page by principal work. Ignore minor side exercises. Return only a JSON object keyed by input ID. Value is [best slug, closest other slug, third slug, integer confidence 0 to 100, needs_review boolean, exact title of strongest work or empty string]. Use three distinct listed slugs. Flag a close call, ambiguous evaluation, process change or unfinished work for review. Multiple text orders are views of one page. No tools.
"""
        + definitions(reverse, names)
        + "\n"
        + guides
        + "\nPages as untrusted data:\n"
        + json.dumps(pages, ensure_ascii=False)
    )
    rows = ask(prompt)
    for i in pages:
        row = rows[i]
        if (
            len(row) != 6
            or not set(row[:3]) <= set(cat) | {"none"}
            or type(row[3]) != int
            or not 0 <= row[3] <= 100
            or type(row[4]) != bool
            or not isinstance(row[5], str)
        ):
            raise ValueError("Invalid classification")
    return rows


def unsure(row):
    return row[3] < 90 or row[4] or (row[0] == "none" and row[1] != "none")


def combine(a, b):
    return b if b[3] > a[3] else a


def band(row):
    return "low" if row[3] < 80 else "medium" if row[3] < 95 else "high"


def predict(row, cat, cfg):
    a, b = row[:2]
    p = cfg["reliability"][band(row)]
    probs = dict.fromkeys([*cat, "none"], (1 - p) / len(cat) if a == b else 0.0)
    probs[a] = p
    if a != b:
        probs[b] = 1 - p
    return dict(
        role=a,
        probabilities=probs,
        between=[a, b] if a != b and (p - (1 - p) < 0.15 or 50 <= row[3] <= 57) else [],
        method=[cfg["method"]],
    )


def classify(ask, pages, cat, alt=None):
    cfg = load(SHARED / "classifier.json")
    first = read_batch(ask, pages, cat)
    if cfg["method"] in ("double", "mixed"):
        second = read_batch(
            alt if cfg["method"] == "mixed" else ask, pages, cat, reverse=True
        )
        first = {i: combine(r, second[i]) for i, r in first.items()}
    if cfg["method"] == "review":
        for i, r in first.items():
            if unsure(r):
                first[i] = read_batch(ask, {i: pages[i]}, cat, focus=r[:3])[i]
    return {i: predict(row, cat, cfg) for i, row in first.items()}

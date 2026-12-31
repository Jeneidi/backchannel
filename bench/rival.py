"""Role names only on Terra, added after both final tests. Replay saved answers."""

from pathlib import Path

from backchannel.catalog import load
from . import duties, robust
from .whole import agreed, estimate

FILE = Path(__file__).with_name("rival.json")


def compare(rows, ours, rival):
    return dict(
        n=len(rows),
        ours=estimate([ours(r) for r in rows]),
        rival=estimate([rival(r) for r in rows]),
        paired=estimate([ours(r) - rival(r) for r in rows]),
    )


def replay(saved):
    pages = load(robust.ROOT / "pages.json")
    posts = [r for r in load(duties.ROOT / "posts.json") if agreed(r)]

    def page(rows):
        return compare(
            rows,
            lambda r: r["ours"] in r["votes"],
            lambda r: saved["pages"][r["id"]] in r["votes"],
        )

    return dict(
        all=page(pages),
        mixed=page([r for r in pages if r["kind"] == "mixed"]),
        posts=compare(
            posts,
            lambda r: r["ours"] == agreed(r),
            lambda r: saved["posts"][r["id"]] == agreed(r),
        ),
    )


if __name__ == "__main__":
    saved = load(FILE)
    assert replay(saved) == saved["summary"]
    print("Reproduced the later comparison with role names on Terra.")

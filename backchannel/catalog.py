"""Read the same role data in source checkouts and installed wheels."""

import json
from pathlib import Path

import ats

ROOT = Path(ats.__file__).parent


def load(p):
    return p and json.loads(p.read_text(encoding="utf8"))


def roles(root=ROOT):
    out = {}
    for path in (root / "roles").iterdir():
        if not path.is_dir() or path.name.startswith("_"):
            continue
        d = load(path / "needs.json")
        d.update(
            tools=load(path / "tools.json"),
            gates=load(path / "gates.json"),
            guide=(path / "ROLE.md").read_text(),
            ideas=(path / "projects.md").read_text(),
        )
        if not (
            20 <= len(d["needs"]) <= 30
            and d["tools"]
            and d["title"] in d["guide"]
            and set(d["gates"]) <= set(load(root / "_shared/gates.json"))
        ):
            raise ValueError("Incomplete role " + path.name)
        for items in (d["needs"], d["tools"]):
            if len({n["name"] for n in items}) != len(items):
                raise ValueError("Duplicate need or tool")
            for n in items:
                for level in ("student", "experienced"):
                    c = n[level]
                    if not (
                        0 <= c["required"] <= c["companies"] <= d[level]["companies"]
                        and 0 <= c["preferred"] <= c["companies"]
                    ):
                        raise ValueError("Bad counts")
        out[path.name] = d
    short = (root / "_shared/roles-short.md").read_text().splitlines()[1:]
    if len(short) != len(out) + 1 or {x.split(":")[0] for x in short} != set(out) | {
        "none"
    }:
        raise ValueError("Short definitions and folders differ")
    return dict(sorted(out.items(), key=lambda p: p[1]["order"]))

"""Build profiles from the original board snapshot. No network or downloaded prose in outputs."""

import html
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

from backchannel.fields import TITLES, extract, field, learn, profile

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "backchannel" / "profiles.json"


def anonymous(rows):
    """Publish a number for each employer and no link."""
    rows = list(rows)
    number = {c: i for i, c in enumerate(sorted({r["company"] for r in rows}))}
    return [
        {k: v for k, v in r.items() if k not in ("url", "body")}
        | {"company": number[r["company"]]}
        for r in rows
    ]


def split(folder):
    files = sorted(Path(folder).glob("*.json"))
    if len(files) != 77:
        raise ValueError("Expected the 77-board snapshot")
    random.Random(42).shuffle(files)
    return files[32:], files[23:32], files[:23]


def read(files):
    seen = set()
    for f in files:
        board = json.loads(f.read_text())
        if not isinstance(board, list):
            raise TypeError("Expected a list of posts")
        for x in board:
            if x["co"] != f.stem[2:]:
                raise ValueError("Mixed board")
            if not (k := field(x["title"])):
                continue
            body = x.get("text")
            if body is None:
                body = re.sub(
                    "<[^>]+>",
                    " ",
                    re.sub(r"</(?:p|li|h\d|div|ul)>|<br ?/?>", "\n", html.unescape(x["html"])),
                )
            body = re.sub(r"[ \t\xa0]+", " ", html.unescape(body))
            key = (x["co"], body.strip()[:3000])
            if key in seen or not body.strip():
                continue
            seen.add(key)
            # Remove title echoes and the entire first heading when it is the title.
            body = re.sub(re.escape(x["title"].strip()), " ", body, flags=re.IGNORECASE)
            found, gates, level = extract(body, x["title"], x.get("loc"))
            yield {
                "company": x["co"],
                "field": k,
                "url": x["url"],
                "needs": found,
                "gates": list(gates),
                "level": level,
                "body": body,
            }


def rank(items, key="weight"):
    return sorted(items, key=lambda n: (-items[n][key], n))


def ndcg(order, actual):
    # One matching option suffices. A target contributes at most once.
    left = {n: {"required": 1, "preferred": 0.5, "mentioned": 0.65}[m] for n, m in actual.items()}

    def dcg(values):
        return sum(x / math.log2(i + 2) for i, x in enumerate(values[:10]))

    ideal = dcg(sorted(left.values(), reverse=True))
    scores = []
    for n in order[:10]:
        hit = max(
            (a for a in left if set(n.split(" or ")) <= set(a.split(" or "))), key=left.get, default=None
        )
        scores.append(left.pop(hit, 0))
    return dcg(scores) / ideal if ideal else 0


def tokens(p):
    return Counter(re.findall(r"[a-z][a-z0-9+#]{1,}", p["body"].lower()))


def cosine(a, b):
    return sum(x * b.get(w, 0) for w, x in a.items()) / (
        math.hypot(*a.values()) * math.hypot(*b.values()) or 1
    )


def evaluate(train, test, profiles):
    pooled = rank(profile(train)["needs"])
    df = Counter(w for p in train for w in tokens(p))

    def vector(p):
        return {
            w: (1 + math.log(c)) * math.log((1 + len(train)) / (1 + df[w]))
            for w, c in tokens(p).items()
            if df[w] > 1
        }

    centers = {k: Counter() for k in TITLES}
    for p in train:
        v = vector(p)
        norm = math.hypot(*v.values()) or 1
        centers[p["field"]].update({w: x / norm for w, x in v.items()})
    orders = {}
    for k, p in profiles.items():
        items = p["needs"]
        freq = Counter(n for t in train if t["field"] == k for n in t["needs"])
        tfidf = sorted(
            freq,
            key=lambda n: (
                -freq[n] * math.log((len(train) + 1) / (1 + sum(n in t["needs"] for t in train))),
                n,
            ),
        )
        orders[k] = {
            "field": rank(items),
            "pooled": pooled,
            "frequency": rank(items, "count"),
            "balanced": rank(items, "rate"),
            "tfidf": tfidf,
        }
    for t in test:
        k = t["field"]
        v = vector(t)
        obs = Counter(s for n in t["needs"] for s in n.split(" or "))

        def recognize(f, obs=obs):
            a = profiles[f]["needs"]
            return sum(
                math.log((a.get(n, {}).get("rate", 0) + 0.06) / (a.get(n, {}).get("other", 0) + 0.06))
                for n in obs
            )

        similarities = {f: cosine(v, centers[f]) for f in TITLES}
        pred = {
            "field": max(TITLES, key=recognize),
            "blend": max(TITLES, key=lambda f: similarities[f] + 0.008 * recognize(f)),
            "keywords": max(TITLES, key=lambda f: len(set(obs) & set(orders[f]["frequency"][:10]))),
            "tfidf": max(TITLES, key=similarities.get),
            "pooled": Counter(p["field"] for p in train).most_common(1)[0][0],
        }
        yield {
            "company": t["company"],
            "url": t["url"],
            "field": k,
            "needs": t["needs"],
            "ranking": {a: round(ndcg(o, t["needs"]), 7) for a, o in orders[k].items()},
            "pred": pred,
        }


def summary(rows):
    for task in ["ranking", "pred"]:
        for method in rows[0][task]:
            by = defaultdict(list)
            for r in rows:
                val = r[task][method]
                by[r["company"]].append(val == r["field"] if task == "pred" else val)
            print(task, method, len(by), len(rows), round(100 * fmean(map(fmean, by.values())), 2))


if __name__ == "__main__":
    design, check, _ = split(sys.argv[1])
    train = list(read(design))
    profiles = learn(train)
    for k, p in profiles.items():
        print(k, p["posts"], p["companies"], p["levels"], rank(p["needs"])[:8])
    rows = list(evaluate(train, read(check), profiles))
    summary(rows)
    print(
        "Field errors",
        Counter((r["field"], r["pred"]["field"]) for r in rows if r["field"] != r["pred"]["field"]),
    )
    DATA.write_text(json.dumps(profiles, sort_keys=True, indent=1) + "\n")
    (HERE / "training.jsonl").write_text(
        "".join(json.dumps(p) + "\n" for p in anonymous(train))
    )

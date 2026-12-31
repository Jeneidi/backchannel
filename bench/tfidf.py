"""Sparse multinomial classifier independent of strict evidence thresholds."""

import math
import re
from collections import Counter


def tokens(text):
    return Counter(re.findall(r"[a-z][a-z0-9+#]{2,}", text.lower()))


def vector(counts, idf):
    row = {w: (1 + math.log(n)) * idf[w] for w, n in counts.items() if w in idf}
    size = math.hypot(*row.values()) or 1
    return {w: v / size for w, v in row.items()}


def softmax(x, temp=1):
    m = max(x.values())
    y = {k: math.exp((z - m) / temp) for k, z in x.items()}
    return {k: v / sum(y.values()) for k, v in y.items()}


def train(rows, labels, iterations=40):
    df = Counter(w for _, x in rows for w in x)
    idf = {w: math.log((len(rows) + 1) / (n + 1)) + 1 for w, n in df.items() if n >= 2}
    docs = [(y, vector(x, idf)) for y, x in rows]
    weights = {k: Counter() for k in labels}
    for step in range(iterations):
        for y, row in docs:
            probs = softmax(dot(weights, row))
            for k, p in probs.items():
                change = ((k == y) - p) * 0.65 / (1 + step * 0.12)
                for w, v in row.items():
                    weights[k][w] += v * change
    return dict(idf=idf, weights=weights)


def dot(weights, row):
    return {
        k: sum(ws.get(w, 0) * v for w, v in row.items()) for k, ws in weights.items()
    }

"""Metrics for replay of the retired classifier."""

import math
from statistics import mean


def metrics(rows, labels):
    pairs = [(y, max(p, key=p.get)) for y, p in rows]

    def f1(k):
        return (
            2
            * sum(a == b == k for a, b in pairs)
            / max(1, sum((a == k) + (b == k) for a, b in pairs))
        )

    return dict(
        loss=round(mean(-math.log(max(p[y], 1e-15)) for y, p in rows), 6),
        macro_f1=round(mean(f1(k) for k in labels), 6),
        accuracy=round(mean(y == g for y, g in pairs), 6),
        brier=round(
            mean(sum((p[k] - (k == y)) ** 2 for k in labels) for y, p in rows), 6
        ),
    )

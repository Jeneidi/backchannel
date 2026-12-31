"""Replay selection using anonymous development outputs, grouped by actual writer brief."""

from statistics import fmean
from bench.previous import band, combine, SHARED
from backchannel.catalog import load, roles
from .whole import ROOT, calibration


def evaluate(data):
    # Each input holds brief, truth or null, three blinded reads, review and review flag.
    group = {i: v[0] for i, v in data.items()}
    truth = {i: v[1] for i, v in data.items() if v[1]}

    def expand(pair):
        return [pair[0], None, None, pair[1]]

    arms = {k: {} for k in ("once", "double", "mixed", "review")}
    for i, (_, _, first, rev, h, review, _) in data.items():
        a = expand(first)
        arms["once"][i] = a
        arms["double"][i] = combine(a, expand(rev))
        arms["mixed"][i] = combine(a, expand(h))
        arms["review"][i] = expand(review)
    cat = roles()

    def metric(rows):
        def fit(ids):
            def rate(k):
                sample = [i for i in ids if band(rows[i]) == k]
                if len(sample) < 12:
                    sample = ids
                return max(
                    0.5,
                    (1 + sum(rows[i][0] == truth[i] for i in sample))
                    / (len(sample) + 2),
                )

            return {k: rate(k) for k in ["low", "medium", "high"]}

        by = {
            k: [
                sum(truth[i] == k == rows[i][0] for i in truth),
                list(truth.values()).count(k),
            ]
            for k in [*cat, "none"]
        }
        errors = {i: [truth[i], rows[i][0]] for i in truth if truth[i] != rows[i][0]}
        cv = {g: fit([i for i in truth if group[i] != g]) for g in set(group.values())}
        gap = calibration(
            [(i not in errors, cv[group[i]][band(rows[i])]) for i in truth]
        )
        return dict(
            by=by,
            errors=errors,
            accuracy=1 - len(errors) / len(truth),
            oof_ece=gap,
            reliability=fit(list(truth)),
        )

    results = {k: metric(v) for k, v in arms.items()}
    calls = {"once": 32, "review": 32 + sum(v[-1] for v in data.values())}

    def rank(k):
        out = results[k]
        rates = [out["by"][t][0] / out["by"][t][1] for t in cat]
        return (
            sum(r >= 0.93 for r in rates),
            fmean(rates),
            out["accuracy"],
            -calls.get(k, 64),
        )

    winner = max(results, key=rank)
    return results, dict(method=winner, reliability=results[winner]["reliability"])


if __name__ == "__main__":
    actual, config = evaluate(load(ROOT / "development.json"))
    assert config == load(SHARED / "classifier.json")
    expected = load(ROOT.parent / "whole-development.json")
    for arm, v in actual.items():
        assert abs(v.pop("oof_ece") - expected[arm].pop("oof_ece")) < 1e-10
        assert v == expected[arm]
    print("Reproduced grouped errors, reliability bands and selected method.")

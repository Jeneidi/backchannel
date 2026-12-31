"""Standalone field report. No uploads, scripts or external resources."""

from html import escape

from .screen import PROOF


def render(data):
    def h(text):
        return escape(str(text))

    def label(field):
        return field.replace("-", " ").title().replace("Ai ", "AI ")

    out = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Backchannel | Project evidence</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;max-width:960px;padding:24px;color:#181b18;background:#f8f9f5;font:400 17px/1.5 system-ui;overflow-wrap:anywhere}
h1,h2,p{margin:0 0 12px}h1{line-height:1.1;font-size:clamp(2rem,5vw,3.6rem);letter-spacing:-.04em}
section,details{background:white;margin:18px 0;border:1px solid #c4cdc2;padding:18px;border-radius:10px}
summary{cursor:pointer;min-height:44px;padding:8px 0;font-weight:700}summary:focus-visible{outline:3px solid #197746}
article{padding:14px 0;border-top:1px solid #dae1d7}small{color:#445346;display:block;font-size:1rem}
meter{display:block;width:100%;height:20px;accent-color:#197746}mark{background:#b9f386;padding:0 5px}
.comparison{display:grid;grid-template-columns:minmax(0,1.4fr) 5em minmax(0,1fr);gap:4px 14px;align-items:center}
.comparison meter{grid-column:1/-1}
.score{font-variant-numeric:tabular-nums;text-align:right}
.lead{color:#14522f}
h2{font-size:1.32rem}
article p{margin:6px 0 0}
section p,section small{max-width:54ch}
section{display:grid;justify-content:center}
@media(min-width:760px){section{grid-template-columns:1fr 1fr;column-gap:30px}section h2,section small{grid-column:1/-1}}
details summary{font-size:1.12rem}
details article p{max-width:74ch}
details article b{color:#144528}
details article small{margin-top:4px}
@media(max-width:560px){body{padding:16px}.comparison{grid-template-columns:1fr auto}.lead{grid-column:1/-1}}
@media print{details{break-inside:auto}article{break-inside:avoid}}
</style><main><p>BACKCHANNEL / WORK SAMPLES</p><h1>Which project should lead?</h1>
<p>Coverage of each field’s ten highest weighted needs. These points measure evidence on the page. They do not predict hiring.</p>"""
    ]
    for warning in data["warnings"]:
        out.append(f"<p><mark>Check parsing</mark> {h(warning)}</p>")
    for field, d in data["fields"].items():
        lead = (
            "Lead with " + d["projects"][0][0]
            if d["projects"] and d["projects"][0][1]
            else "No matching project"
        )
        out.append(
            f'<article class="comparison"><b>{h(label(field))}</b><span class="score">{d["score"]:.1f}/100</span><span class="lead">{h(lead)}</span><meter aria-label="{h(field)}" max="100" value="{d["score"]}"></meter></article>'
        )
    out.append(
        """<section><h2>How to read the points</h2><p>A skill list earns 20% of the available points. Describing the work earns 60%, a measured result 85% and matching code 100%. Missing evidence earns zero. Code can show a tool in use. It cannot verify authorship or the reported result.</p><p>Required needs carry full weight, other mentions 65% and preferences 50%. Each field divides 100 points among its top ten needs. A specific posting uses all recognized needs. Each project is scored on its own. Your total uses the best evidence anywhere for each need.</p><small>Line numbers refer to extracted text. Check for split lines and missing context. Estimates come from public postings, not employer screening systems.</small></section>"""
    )

    def detail(title, d, opened):
        out.append(
            f"<details {'open' if opened else ''}><summary>{h(title)} · {d['score']:.1f}/100</summary>"
        )
        if "profile" in d:
            p = d["profile"]
            out.append(
                f"<p>{p['posts']} posts from {p['companies']} companies. Each company counts equally.</p>"
            )
            out.append(
                "<p>Post types · " + " · ".join(f"{h(k)} {v}" for k, v in p["levels"].items()) + "</p>"
            )
            out.append(
                "<p>Posts mentioning conditions or listing a location · "
                + " · ".join(f"{h(k)} {v:.0%}" for k, v in p["gates"].items())
                + "</p>"
            )
            examples = sorted(p["projects"].items(), key=lambda item: -item[1])[:3]
            out.append(
                "<p>Project ideas based on related skills</p>"
                + "".join(
                    f"<small>{h(idea)} · {rate:.0%} of posts mention a related skill</small>"
                    for idea, rate in examples
                )
            )
        else:
            out.append(f"<p>Post type · {h(d['level'])}. Conditions do not affect points.</p>")
            for gate, g in d["gates"].items():
                ask = f"Posting asks for {g['ask']} years" if gate == "years" else g["ask"]
                out.append(f"<p>{h(gate.title())} · {h(g['status'])}<small>{h(ask)}</small></p>")
        if d["projects"]:
            out.append("<p>Projects · " + " · ".join(f"{h(k)} {v:.1f}" for k, v in d["projects"]) + "</p>")
        for row in d["rows"]:
            ev = row["proof"]
            out.append(
                f"<article><b>{h(row['need'])}</b> · {PROOF[ev['grade']]} · {row['points']:.2f} of {row['possible']:.2f} points"
            )
            if "rate" in row:
                out.append(
                    f"<small>{row['rate']:.1%} here vs {row['other']:.1%} across other fields · {row['required']:.1%} required · {row['preferred']:.1%} preferred</small>"
                )
            else:
                out.append(f"<small>{h(row['mode'])}</small>")
            if ev["grade"]:
                out.append(f"<p>Line {ev['line']} · {h(ev['text'])}</p>")
                if ev.get("source"):
                    out.append(f"<small>{h(ev['source'])}</small>")
            if ev["grade"] < 2:
                out.append(f"<p>Try a project using {h(row['need'])}. {h(row['idea'])}.</p>")
            out.append("</article>")
        out.append("</details>")

    if "posting" in data:
        detail(data["posting"]["title"], data["posting"], True)
    for i, (k, d) in enumerate(data["fields"].items()):
        detail(label(k), d, i == 0 and "posting" not in data)
    return "".join(out) + "</main></html>"

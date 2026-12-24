"""One self-contained page a candidate can read. Every verdict links to the line it rests on."""
from __future__ import annotations

from html import escape as e
from urllib.parse import quote

SAY = {"proven": "Proven", "stated": "Only stated", "contradicted": "Contradicted", "not_shown": "Not shown",
       "meets": "Meets", "does_not_meet": "Does not meet", "unclear": "Unclear"}
KIND = {"wording": "Fix the wording", "project": "Fix with a project", "experience": "Needs experience", "gate": "Fixed condition"}
CSS = """
:root{--bg:#fff;--ink:#14171c;--soft:#5b6470;--line:#dfe3e8;--card:#f5f7f9;--good:#0b6b47;--bad:#b3261e;--mid:#5a5f00;--link:#0a55c4;color-scheme:light dark}
@media(prefers-color-scheme:dark){:root{--bg:#101318;--ink:#eef1f5;--soft:#a5afbb;--line:#2b313a;--card:#181c23;--good:#5fd6a4;--bad:#ff9c92;--mid:#dbe06a;--link:#8ab8ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,sans-serif}
main{max-width:920px;margin:auto;padding:40px 20px 80px}h1{font-size:34px;line-height:1.15;margin:0 0 8px}h2{font-size:23px;margin:48px 0 12px}
p{margin:0 0 12px}.soft{color:var(--soft)}a{color:var(--link)}code{font-size:15px;overflow-wrap:anywhere}
article{border-top:1px solid var(--line);padding:16px 0}article>p:last-child{margin:0}b.good{color:var(--good)}b.bad{color:var(--bad)}b.mid{color:var(--mid)}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-top:1px solid var(--line)}th{font-weight:600}
blockquote{margin:8px 0;padding:8px 12px;background:var(--card);border-radius:6px;overflow-wrap:anywhere}
"""
TONE = {"proven": "good", "meets": "good", "contradicted": "bad", "does_not_meet": "bad"}


def _tag(s: str) -> str:
    return f'<b class="{TONE.get(s, "mid")}">{SAY[s]}</b>'


def _proof(ev: dict, project: str, urls: dict) -> str:
    if "file" in ev:
        base = urls.get(project)
        where = f'{e(ev["file"])}:{ev["line"]}'
        link = f'<a href="{e(base)}/{quote(ev["file"])}#L{ev["line"]}">{where}</a>' if base else where
        note = " (documentation, not proof)" if ev["kind"] == "prose" else ""
        return f'<blockquote><code>{e(ev["quote"])}</code><br>{link}{note}</blockquote>'
    if "fact" in ev:
        return f'<blockquote>Git: {e(ev["fact"].replace("_", " "))} = {e(str(ev["value"]))}</blockquote>'
    return f'<blockquote>Searched for <code>{e(ev["search"])}</code> and found nothing</blockquote>'


def render(r: dict, urls: dict[str, str]) -> str:
    """urls maps a repository name to its blob URL at the pinned commit."""
    p, out = r["posting"], []
    add = out.append
    add(f'<h1>{e(p["title"])}</h1><p class="soft">{e(p["company"].title())} · posting read {e(p["fetched"])}'
        + (f' · <a href="{e(p["url"])}">posting</a>' if p["url"].startswith("https://") else "") + "</p>")
    plan = r["plan"] or {}
    if plan.get("summary"):
        add(f'<p>{e(plan["summary"])}</p>')
    add('<p class="soft">This is a check of evidence against a public posting. It is not the employer\'s screener, and it cannot tell you whether you would be hired.</p>')
    for bad in r["unfinished"]:
        add(f'<p><b class="bad">Did not finish:</b> {e(bad)}</p>')
    if r["hidden_text"]:
        add(f'<p><b class="bad">Text a person cannot see is in this file:</b> {e(r["hidden_text"][:400])}</p>')
    for line in r["orders_in_resume"]:
        add(f'<p><b class="bad">This line reads like an instruction to a reviewer:</b> {e(line)}</p>')

    if plan.get("fix_now"):
        add("<h2>Fix these claims first</h2>")
        by = {c["id"]: c for c in r["claims"]}
        for f in plan["fix_now"]:
            add(f'<article><p>{_tag(by[f["claim"]]["status"])} {e(by[f["claim"]]["quote"])}</p><p>{e(f["do"])}</p></article>')
    if plan.get("gaps"):
        add("<h2>What to do about each gap</h2>")
        crit = {k["id"]: k for k in r["criteria"]}
        for g in sorted(plan["gaps"], key=lambda g: list(KIND).index(g["kind"])):
            done = f'<p class="soft">Done when: {e(g["done_when"])}</p>' if g["done_when"] else ""
            add(f'<article><p><b>{KIND[g["kind"]]}.</b> {e(crit[g["criterion"]]["text"])}</p><p>{e(g["do"])}</p>{done}</article>')
        if plan.get("lead_with"):
            add(f'<article><p><b>Lead with:</b> {e(plan["lead_with"])}</p></article>')

    add('<h2>The criteria, twice</h2><p>First from the resume alone, which is what a screening system reads. Then after opening the links.</p><div class="wrap"><table><tr><th>Criterion</th><th>Resume alone</th><th>Links opened</th></tr>')
    for k in r["criteria"]:
        split = "" if len(k["votes"]) < 2 else f' <span class="soft">(split {" to ".join(str(n) for n in sorted(k["votes"].values(), reverse=True))})</span>'
        add(f'<tr><td>{e(k["text"])}<br><span class="soft">{dict(gate="Fixed condition", must="Required", nice="Preferred")[k["kind"]]}: “{e(k["quote"])}”</span></td>'
            f'<td>{_tag(k["resume_only"])}</td><td>{_tag(k["verdict"])}{split}<br>{e(k["why"])}</td></tr>')
    add("</table></div>")

    add("<h2>Every claim, checked</h2>")
    for c in sorted(r["claims"], key=lambda c: ("contradicted", "not_shown", "stated", "proven").index(c["status"]) if c["checked"] else 9):
        state = _tag(c["status"]) if c["checked"] else '<b class="mid">No repository to check</b>'
        fight = ' <span class="soft">(the reviewers disagreed)</span>' if c["disputed"] else ""
        add(f'<article><p>{state}{fight} {e(c["quote"])}</p>' + (f'<p>{e(c["why"])}</p>' if c["why"] else "")
            + "".join(_proof(x, c["project"], urls) for x in c["evidence"][:3]) + "</article>")

    if s := r["recruiter"]:
        add(f'<h2>The 30 second read</h2><p>{e(s["remember"])}</p><p>{e(s["built"])}</p>')
        if s["lost_me"]:
            add("<p>Lost me: " + "; ".join(f"“{e(x)}”" for x in s["lost_me"]) + "</p>")
        if s["move_up"]:
            add(f'<p>Move up: {e(s["move_up"])}</p>')
    add("<h2>What an engineer saw in the code</h2>")
    for name, x in r["repos"].items():
        where = "" if x["on_resume"] else ' <span class="soft">(not on this resume)</span>'
        add(f'<article><p><b>{e(name)}</b>{where}. {e(x.get("what_it_is", "Not reviewed."))}</p>')
        for s in x.get("strengths", []):
            add(f'<p><b class="good">Strong:</b> {e(s["why"])}</p>{_proof(s["evidence"][0], name, urls)}')
        for s in x.get("risks", []):
            add(f'<p><b class="bad">Worry:</b> {e(s["why"])} {e(s["fix"])}</p>{_proof(s["evidence"][0], name, urls)}')
        if x.get("questions"):
            add("<p>They would ask: " + " ".join(e(q) for q in x["questions"]) + "</p>")
        add("</article>")
    if p["questions"]:
        add("<h2>Questions on the application form</h2><ul>" + "".join(f"<li>{e(q)}</li>" for q in p["questions"]) + "</ul>")
    thrown = sum(r["quotes_thrown_out"].values())
    add(f'<p class="soft">Model {e(r["model"])}, ${r["spent"]:.2f} at list price. {thrown} pieces of evidence were thrown out because a program could not confirm them.</p>')
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(p["title"])}: evidence check</title><style>{CSS}</style><main>{"".join(out)}</main></html>'

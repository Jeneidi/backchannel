"""Extract a bounded vocabulary from public job descriptions, keeping alternatives together."""

import re
from collections import Counter, defaultdict
from statistics import fmean

TITLES = {
    "security": r"security (?:engineer|analyst|research|operations|architect)|detection (?:and|&) response|red team|threat|incident response|penetration test|offensive security|appsec|cyber",
    "data-science": r"data scien|decision scien|quantitative researcher|statistician|experimentation scientist",
    "data-analytics": r"data analy|business intelligence|analytics (?:engineer|lead)|bi (?:engineer|developer|analyst)|(?:product|business|insights) analyst",
    "data-engineering": r"data engineer|data platform|data infrastructure|etl engineer|data warehouse",
    "ai-research": r"research (?:engineer|scientist|fellow)|(?:ai|ml|applied|safety|alignment|interpretability) researcher|ai scientist|applied scientist",
    "machine-learning": r"machine learning|ml\b|mle\b|deep learning|computer vision|perception|nlp\b|recommendation|ranking engineer|model (?:training|inference)|inference\b|mlops|training infrastructure|reinforcement learning",
    "ai-engineering": r"forward[- ]deployed|applied ai|ai engineer|ai deployment|agents?\b.*(?:engineer|developer)|ai solutions? (?:engineer|architect)|(?:gen ?ai|llm|generative ai)\b.*(?:engineer|architect|specialist)|ai (?:integration|automation|implementation|enablement|operations) engineer|prompt engineer|(?<!test )automation engineer|solutions engineer.*\bai\b|ai (?:architect|developer|specialist)",
}
EXCLUDE = re.compile(
    r"\b(?:recruit\w*|sales|account|counsel|legal|marketing|pm|manager|designer|accountant|talent|physical security|security officer|technician|writer|editor|executive|director|ux|support engineer|public relations|head of|qa|industrial|manufacturing|facilities)\b",
    re.IGNORECASE,
)


def field(title):
    if not EXCLUDE.search(title):
        return next(
            (k for k, p in TITLES.items() if re.search(r"\b(?:" + p + ")", title, re.IGNORECASE)), None
        )


# Each concept belongs to one suggested work sample. Frequencies come from posts.
PROJECTS = {
    "Ship an API and measure latency": "Python Java TypeScript JavaScript C++ Rust Go APIs production latency Docker Kubernetes AWS Azure GCP distributed-systems",
    "Deploy a customer workflow and document adoption": "customers integrations automation prototyping workflows stakeholders",
    "Test a retrieval agent on a labelled question set": "agents LLMs retrieval prompts evaluations embeddings NLP",
    "Benchmark a model against a simpler baseline": "PyTorch TensorFlow JAX CUDA GPUs training inference deep-learning computer-vision ML fine-tuning reinforcement-learning",
    "Replicate a paper and publish the error analysis": "papers research experiments algorithms mathematics",
    "Estimate the effect of a product change": "statistics causal-inference A/B-testing forecasting regression R",
    "Publish a dashboard with a decision memo": "SQL Tableau Looker Power-BI dashboards visualization metrics reporting",
    "Build a monitored pipeline with replay tests": "pipelines ETL Spark Kafka Airflow dbt Snowflake BigQuery warehouses data-quality Scala monitoring",
    "Detect a simulated incident and write a response timeline": "detection incident-response threats vulnerabilities IAM SIEM network-security security Linux",
}
IDEA = {n: idea for idea, names in PROJECTS.items() for n in names.split()}
ALIASES = {
    "distributed-systems": r"distributed systems?",
    "metrics": r"metrics?|KPIs?",
    "Go": r"Golang|(?-i:Go)(?=,|/| programming| and | or |\.|$)",
    "R": r"(?-i:R)(?!&D)",
    "ML": r"machine learning|ML",
    "APIs": r"APIs?|RESTful",
    "GCP": r"GCP|Google Cloud",
    "customers": r"customers?|clients?",
    "integrations": r"integrat(?:e|ed|ing|ions?)",
    "automation": r"automat(?:e|ed|ing|ion)",
    "prototyping": r"prototyp(?:es?|ing|ed)",
    "workflows": r"workflows?",
    "stakeholders": r"stakeholders?",
    "agents": r"agentic|(?:AI |LLM )?agents?",
    "LLMs": r"LLMs?|large language models?|generative AI|genAI",
    "retrieval": r"RAG|retrieval(?:-augmented)?",
    "prompts": r"prompts?|prompting",
    "evaluations": r"evals?|evaluat(?:ion[s]?|ed|ing|e)|benchmarks?",
    "production": r"production(?:ize[ds]?)?|deployed|deployments?",
    "embeddings": r"embeddings?",
    "training": r"(?:model|pre|post)[ -]?training|train(?:ed|ing)? (?:\w+ ){0,2}models?",
    "experiments": r"experiment(?:s|ation|al)?",
    "papers": r"papers?|publications?|published|NeurIPS|ICML|ICLR",
    "statistics": r"statistics|statistical|stats",
    "mathematics": r"mathematics|math|linear algebra|calculus",
    "A/B-testing": r"A/B (?:tests?|testing)|randomized trials?",
    "Power-BI": r"Power ?BI",
    "warehouses": r"(?:data )?warehous(?:es?|ing)",
    "ETL": r"ETL|ELT",
    "SQL": r"SQL|PostgreSQL|MySQL",
    "visualization": r"visuali[sz](?:ations?|ed|ing|e)",
    "detection": r"detection|detect(?:ed|ing)? threats",
    "vulnerabilities": r"vulnerabilit(?:y|ies)",
    "threats": r"threats?",
    "security": r"(?:cyber)?security",
    "IAM": r"IAM|identity and access management",
    "TypeScript": r"TypeScript|TS",
    "JavaScript": r"JavaScript|JS",
}
PATTERNS = {
    n: re.compile(
        r"(?<!\w)(?:"
        + ALIASES.get(n, re.escape(n).replace(r"\-", "[- ]") + ("?" if n.endswith("s") else ""))
        + r")(?!\w)",
        re.IGNORECASE,
    )
    for n in IDEA
}
GATES = {
    "years": r"\b(\d{1,2})\s*(?:[-–]\s*\d+)?\+?\s*(?:years?|yrs?)\b(?: of)?(?:\s+\w+){0,5}\s+(?:experience|working|building|developing|in\b|as\b|designing)",
    "degree": r"\b(?:bachelor|master|degree|b\.?s\.?\b|m\.?s\.?\b|ph\.?d\b)",
    "PhD": r"\bph\.?d\b|doctorate",
    "graduation": r"(?:graduat\w*|class of|enrolled).{0,75}20\d\d|20\d\d.{0,35}graduat",
    "clearance": r"(?:security|secret|active|government) clearance|TS/SCI",
    "authorization": r"(?:no sponsorship|cannot sponsor|unable to sponsor|sponsorship is not|authori[sz](?:ed|ation) to work|work authori[sz]ation|(?:visa|immigration) sponsorship|right to work|work permit)",
    "location": r"(?:must (?:live|reside|be based)|in[- ]office|on[- ]site|hybrid|relocate|remote only)",
}
PREF = r"nice[- ]to[- ]have|preferred|bonus|a plus|ideally|optional|extra credit"
REQ = r"required|must[- ]have|minimum|requirements|qualifications|what (?:we|you).{0,12}(?:look|bring|need)|who we.re looking|ideal candidate|you have|you should"
END = r"benefits|compensation|equal opportunity|what we offer|pay range|our commitment to inclusion|about (?:us|the company)"
MODES = ("mentioned", "preferred", "required")


def needs(line):
    """Return disjoint choice groups. Lists joined only by commas stay separate."""
    hits = sorted((m.start(), m.end(), n) for n, p in PATTERNS.items() for m in p.finditer(line))
    group, prev, choice = [], 0, False
    for a, b, n in hits:
        join = line[prev:a].lower().strip(" ()")
        if group and join not in {",", "or", ", or", "/", "and/or"}:
            yield from [" or ".join(sorted(set(group)))] if choice else group
            group, choice = [], False
        choice |= bool(group and join != ",")
        group.append(n)
        prev = b
    if group:
        yield from [" or ".join(sorted(set(group)))] if choice else group


def extract(body, title="", location=""):
    found, gates, section = {}, {}, "mentioned"
    if location:
        gates["location"] = location
    for line in body.splitlines():
        line = line.strip(" *•:-\t")
        if not line:
            continue
        if len(line) < 80 and (
            len(line.split()) <= 7 or line.lower().startswith(("what ", "who ", "you "))
        ):
            if re.match(END, line, re.IGNORECASE):
                section = "skip"
            elif re.search(PREF, line, re.IGNORECASE):
                section = "preferred"
            elif re.search(REQ, line, re.IGNORECASE):
                section = "required"
            elif re.match(
                r"about|responsibilities|the role|what you.ll do|what you will do", line, re.IGNORECASE
            ):
                section = "mentioned"
        mode = (
            "preferred"
            if re.search(PREF, line, re.IGNORECASE)
            else "required"
            if re.search(r"\b(?:must|required|at least)\b", line, re.IGNORECASE)
            else section
        )
        if mode != "preferred":
            for gate, pattern in GATES.items():
                if m := re.search(pattern, line, re.IGNORECASE):
                    if gate == "years":
                        gates[gate] = max(int(m[1]), gates.get(gate, 0))
                    else:
                        gates.setdefault(gate, line[:250])
        if mode == "skip":
            continue
        for need in needs(line):
            found[need] = max(mode, found.get(need, mode), key=MODES.index)
    level = (
        "intern"
        if re.search(r"\bintern(?:ship)?\b|co-op", title, re.IGNORECASE)
        else "experienced"
        if gates.get("years", 0) >= 2
        else "entry"
        if re.search(r"new grad|early career|entry.level|university grad|junior", title, re.IGNORECASE)
        else "unspecified"
    )
    return found, gates, level


def profile(posts):
    companies = defaultdict(list)
    for p in posts:
        companies[p["company"]].append(p)
    if not companies:
        raise ValueError("No training companies")
    rates = Counter()
    for rows in companies.values():
        for p in rows:
            w = 1 / len(companies) / len(rows)
            for n, mode in p["needs"].items():
                rates[n, mode] += w
            for g in p["gates"]:
                rates["gate", g] += w
            for idea in {IDEA[s] for n in p["needs"] for s in n.split(" or ")}:
                rates["project", idea] += w
    items = {}
    for n, count in Counter(n for p in posts for n in p["needs"]).items():
        vals = [rates[n, m] for m in MODES]
        items[n] = {
            "count": count,
            "rate": round(sum(vals), 6),
            "required": round(vals[2], 6),
            "preferred": round(vals[1], 6),
            "weight": round(vals[0] * 0.65 + vals[1] * 0.5 + vals[2], 6),
        }
    return {
        "posts": len(posts),
        "companies": len(companies),
        "levels": dict(Counter(p["level"] for p in posts)),
        "gates": {g: round(rates["gate", g], 6) for g in GATES},
        "projects": {i: round(rates["project", i], 6) for i in PROJECTS},
        "needs": items,
    }


def learn(rows):
    profiles = {k: profile([p for p in rows if p["field"] == k]) for k in TITLES}
    for k, p in profiles.items():
        for n, item in p["needs"].items():
            item["other"] = round(
                fmean(q["needs"].get(n, {}).get("rate", 0) for f, q in profiles.items() if f != k), 6
            )
    return profiles

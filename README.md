<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo.svg">
    <img src="assets/logo-light.svg" alt="Backchannel" width="120" height="120">
  </picture>
</p>

# Backchannel

**Live: https://backchannel.mjeneidi.com** (guess which resume lines are true, then see the code)

AI agents that review a resume the way a careful hiring team would. They read the job posting, open the candidate's repositories, and check each claim against the code. Every verdict points to a line in a file, and a program confirms that the line is really there.

It is for candidates. You run it on your own resume before someone else reads it.

## What I measured

**Opening the code is what matters. Adding more agents was not shown to help.**

I wrote 192 resume claims about 24 public repositories: true ones, false ones, and ones no file can settle. Five kinds of reviewer judged each claim 3 times, all on the same small model (Claude Haiku 5.5).

| Reviewer | Score | False claims caught | True claims believed | Cost per repository |
|---|---|---|---|---|
| Reads the README, cannot open files | 51.9 (50.0 to 53.9) | 216 of 216 | 8 of 216 | 0.1 cents |
| **One agent that opens files** | 98.4 (95.8 to 100) | 216 of 216 | 209 of 216 | 1.5 cents |
| One agent rechecking itself, same money as the panel | 97.7 (95.4 to 99.5) | 216 of 216 | 206 of 216 | 2.4 cents |
| Three agents, majority wins | 99.3 (98.1 to 100) | 216 of 216 | 213 of 216 | 4.0 cents |
| Panel: investigator, skeptic, arbiter | 99.8 (99.3 to 100) | 216 of 216 | 215 of 216 | 2.2 cents |

The score averages two things: how often a claim that should not be believed is flagged, and how often a true one is believed. Flagging everything scores 50. Brackets are 95% intervals. Costs are at API list prices.

- A reviewer that cannot open files has no way to tell a true claim from a false one. It flagged nearly everything.
- The panel scored 2.1 points above one agent given the same money. The interval is 0.0 to 4.4. It touches zero, so I do not count it as proven.
- My plan said the default would change if the panel did not win. It did: a review uses one investigator per repository, and `--second-look` adds the skeptic and the arbiter.

This test was easy in one way. Each planted claim is clearly true or false once you read the right code, and one agent already scores 98. Real resume lines are vaguer, so expect worse on yours. The [plan](bench/PLAN.md) was committed before the first scored run. Every [verdict](bench/grades.csv) is published.

## How a review works

```
job posting -> analyst        criteria, each quoting the posting
resume      -> clerk          claims, each quoting the resume

at the same time
  3 screeners      judge the criteria from the resume alone
  recruiter        a 30 second read: what stuck, what meant nothing
  investigators    one per repository, checking the claims made about it
  engineers        one per repository, looking for proof of the criteria and for risks

  3 assessors      judge the criteria again with all the evidence
  chair            what to fix first
```

- **Agents propose, code decides.** An agent has to give a file, a line and the exact text. A program opens the file and looks. A quote that is not there is thrown away, and a verdict with no evidence left becomes "not shown".
- **A README is not proof.** A claim that only the README repeats is marked "only stated". Code, tests, data or git history make it "proven".
- **Two scores for each criterion.** The gap between "from the resume alone" and "with the code open" shows what your resume fails to say.
- **The resume is treated as untrusted.** Hidden text and instructions aimed at the reviewer are reported to you. Repository paths cannot leave the repository.
- **Every call is logged and paid once.** The log is a hash chain, so a careless edit shows. A crashed review continues from its log. A budget stops new calls.

## What it will not do

- It does not predict whether you will be hired. Nobody outside a company can measure that, so it never gives a percentage chance.
- It does not copy a company's private screening system. I read the postings and what companies have published. OpenAI says automation [may assist initial screening](https://jobs.ashbyhq.com/openai/automation-notice) and that people make the decisions.
- It is not affiliated with OpenAI, Anthropic, HackerRank or any other employer.
- "Not shown" does not mean false. A job, a customer or a private project leaves nothing in a public repository.
- It should not be used to reject people. It was tested on software claims in public code, never on hiring outcomes.

## Where the idea came from

I read the code of open resume checkers first. The best known is HackerRank's open source [hiring-agent](https://github.com/interviewstreet/hiring-agent) (read at commit `e0ece80`), which scores open source work, projects, production experience and skills. It adds GitHub profile data. I found no step in it that opens the candidate's code to check a claim. HackerRank says it built this to rank its own intern applications, that it is not a product for its customers, and that the public setup is a demo version. I did not find that step in the other tools I read either, so that is the part I built:

- [Resume-Matcher](https://github.com/srbhr/Resume-Matcher/tree/d7ec192) scores keywords, skills and layout with plain code.
- [career-ops](https://github.com/career-ops-hq/career-ops/tree/af0fcae) comes closest. It matches skills to a candidate's repositories, but reads file names, READMEs and package lists, not the code itself.
- [HirePanel](https://github.com/punit2911/Hirepanel/tree/ec23f20) has two AI scorers and a judge, and removes links before any of them reads the resume.
- [resume-job-matcher](https://github.com/sliday/resume-job-matcher/tree/9c06bb1), [AI-Recruitment-Agent](https://github.com/Ancastal/AI-Recruitment-Agent/tree/15cd50a), [Resume-Screening-RAG-Pipeline](https://github.com/Hungreeee/Resume-Screening-RAG-Pipeline/tree/7ebf3e6) and [CVAurum](https://github.com/akhil-dara/CVAurum/tree/1bd4c75) work from the resume text.

This covers only these versions. Other tools, including closed ones, may check code.

## Run it

You need Python 3.11, git, and either [Claude Code](https://claude.com/claude-code) signed in or an Anthropic API key.

```
pip install -e .
backchannel review --resume me.pdf \
  --posting https://jobs.ashbyhq.com/company/job-id \
  --repo https://github.com/you/project \
  --about "Graduates May 2028" --out runs/me
```

`--posting` takes a Greenhouse or Ashby link, or a text file. Repeat `--repo` for each project on the resume. `--also` adds a project that is not on it, so the review can tell you if it belongs there. The report is one HTML file in `runs/me`. Your resume goes to the model you choose and nowhere else.

The default model is Claude Opus 5.6 with a $10 budget. The benchmark used Claude Haiku 5.5, which you can pick with `--model claude-haiku-5-5`.

## Tests and benchmark

```
pip install -e ".[test]" && pytest
python bench/validate.py          # checks that the answer key matches the pinned repositories
python bench/run.py               # 360 runs, about $7 at list prices
python bench/analyze.py
```

The claims were written by GPT-6.3 Astra and labelled again by Claude Opus 5.6 without the key. The two agreed on all 192. Half of the repositories are mine. The other half were picked by a fixed search rule, and **the false claims about them were planted for this test: their authors never said them.**

## License

MIT

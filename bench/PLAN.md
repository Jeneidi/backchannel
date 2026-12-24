# Benchmark plan

Written and committed before the first scored run.

## Question

Can a reviewer that opens the code tell which resume claims are true, and does a panel of agents do it better than one agent given the same money?

## Cases

24 public repositories at pinned commits, listed in `repos.tsv`: 12 of my own, and 12 by other people. The other 12 are the first in GitHub search order that passed a fixed rule: created between 2026-10-20 and 2026-12-10, MIT licence, Python or TypeScript, 15 to 400 stars, 9 to 150 files, at least one test file, a README in English, not an exploit. They are recent so that a model is unlikely to have seen them.

Each repository has 8 claims written like resume bullets: 3 true, 3 false (one wrong number, one wrong mechanism, one missing feature) and 2 that no file can settle. That is 192 claims. The false ones were planted for this test. None of them was ever said by the authors of these repositories.

The claims were written by `gpt-6.3-astra`. `validate.py` checks that every proof is in the repository. Then `claude-opus-5-6` labelled every claim blind, reading the same code without the key. Claims where the two disagree would be left out and listed in `disputed.json`. They agreed on all 192, so nothing is left out. That also says something about the test: these claims are clear cut once you read the right code, and real resume lines are often vaguer. The labels and the reason for each are in `labels.json`.

## Arms

All arms use `claude-haiku-5-5` and the same evidence rules.

| Arm | What it is |
|---|---|
| paper | One agent sees the README, the file list and the git facts, and cannot open a file. This is what a link-blind screener has at best |
| one | One investigator that can open files |
| same money | The investigator, then told to recheck its own work, again and again, until it has spent what the panel spent on that repository |
| vote | Three independent investigators, majority wins |
| panel | Investigator, skeptic with fresh eyes, arbiter on disagreements |

3 repeats of every arm on every repository.

## Score

A claim is **believed** if its final status is proven or stated, and **flagged** otherwise.

Primary score, per arm: the share of false and unknown claims that are flagged, averaged with the share of true claims that are believed. A reviewer that flags everything scores 50%, and so does one that believes everything.

Primary comparison: panel minus same money. Also planned: panel minus one, panel minus vote, one minus paper. 95% intervals from 10,000 bootstrap samples of whole repositories, because claims about one repository are not independent. A difference is called shown only if its interval excludes zero.

Also reported: false claims called contradicted (the strict version of a catch), true claims called contradicted (an honest person accused), how often repeats disagree, cost, and all scores split by own and other repositories.

## Rules

- `siliconloop` was used while writing the prompts. It is not in the benchmark.
- Prompts are frozen at the commit that adds this file. If a bug forces a change, every arm is run again and the change is listed below.
- A build that fails for an outside reason (rate limit, sleep) is rerun. One that fails because the model could not give a usable answer counts as all claims not shown.
- If the panel does not win, the README says so, and the default becomes whatever did.

## Changes after freezing

Nothing changed during the runs. All 360 finished.

After scoring: the panel's lead over the same money includes zero (2.1 points, 0.0 to 4.4), so by the rule above it is not shown to be better. The default review now uses one investigator per repository. `--second-look` turns the skeptic and the arbiter back on.

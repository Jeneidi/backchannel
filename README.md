# Backchannel

Which role does your resume show? Backchannel divides 100 points across eight fields and work outside them. It reads jobs and projects. Tool lists earn no points.

**On job posts, Backchannel matched 47 of 48 roles that two blind readers agreed on. The same model with only the role names also matched 47 of 48.** The model does the sorting. Backchannel adds duties with quotes, eligibility gates, project picks, proof and a privacy step. On mixed resumes, it matched at least one reader on 95.0% of pages. The same model with role names got 90.0%. That gap counts as a tie.

## One page, two goals

Mira is an invented student. She built a retrieval app called Inbox. She also ran an experiment, built a warehouse pipeline and made a dashboard called Pulse.

| Work | Points |
| --- | ---: |
| AI engineering | 35 |
| Data science | 25 |
| Data engineering | 25 |
| Data analytics | 15 |

The [sample page](bench/sample-page.txt) passed for the AI engineering post. It fell short for analytics. For analytics, move Pulse up. Swap Inbox for Route counts from her [library](bench/sample-blocks.json). That project explains a spike in missed stops to dispatchers. [Read the saved report](site/field-report.html).

This is one real run. Numbers vary a little between runs. In five fresh runs, the job passed each time and analytics got 15 to 20 points. Every run added Route counts, but one swapped out Trends instead of Inbox.

## Try it

Use Python 3.11 or newer. Use a signed-in Codex CLI with Terra and Luna. Version 0.174.0 is tested. Version 0.154.0 fails. Add `--model` to use Claude Haiku instead. The model receives the full filtered page and any supplied library. Check the text first. Names, streets and links can be missed. A warning appears when no name is found. Then add `--name`. Keep run folders private.

Resumes and posts can hold planted orders, so Backchannel turns off the Codex tools, web search, hooks and plugins, and your connected apps such as mail and files. On macOS it also hides your global AGENTS.md from the model. On other systems the CLI still sends that file.

```sh
python -m pip install -e '.[test]'
backchannel check
backchannel screen bench/sample-page.txt --field data-analytics --library bench/sample-blocks.json --out runs/analytics.json
backchannel pick --field data-analytics --library bench/sample-blocks.json --slots 4 --out runs/target.json
backchannel job bench/sample-job.txt --out runs/job.json
backchannel pick --job runs/job.json --library bench/sample-blocks.json --slots 4 --out runs/pick.json
backchannel screen bench/sample-page.txt --job runs/job.json --out runs/screen.json
```

Exit code 1 means below the bar, as for analytics here. It is not an error.

A share measures how much work a field accounts for. Confidence estimates whether another reader would pick the same field first. The report shows the overall result first. A pass needs two proven duties in a leading field. Machine learning, data science and data engineering must come first. A post also needs evidence for half its duties and half its required skills, when listed. If a post only asks for a tool, naming it in a skills list is enough. The report marks it as listed, not proven. Check eligibility separately. A pass says nothing about hiring odds.

The job reader quotes up to eight duties in order. It puts eligibility in `gates`. Older job files still work. The picker reads each project once and reuses the result until the text changes. It tries an order based on role share and proof. It checks whole orders against the job. A `gap` shows the best share it found and which duties lack proof. It may miss a better combination. A pick can change between fresh runs. [Commands, JSON, cache and resume steps](ats/JOB-MODE.md).

## Blind test

Astra and Opus read 140 fictional pages written by Haiku. We asked for 120 mixed pages and 20 clear ones. On mixed pages, the planned lead was 40 to 65 points. Astra put 73 in that range. Opus put 76 there. Both called all 20 clear pages clear.

| Best role | All pages | Mixed briefs |
| --- | ---: | ---: |
| Readers agree with each other | 90.7% | 89.2% |
| Backchannel | 95.7% | 95.0% |
| Role names, same model (Terra) | 90.7% | 90.0% |
| Role names, smaller model (Luna) | 74.3% | 70.8% |
| Previous version | 90.0% | 88.3% |

A match counts if both readers agree with the result or either does when they split. One Luna answer failed the share checks and counted as a miss. We resampled people or employers for each 95% interval. The mixed result had a 95% interval of 90.8 to 98.3%. We added the Terra comparison after the test, on the same pages. On mixed pages Backchannel led it by 5.0 points (0.0 to 10.8). The interval reaches zero, so we call it a tie. The lead over Luna was 24.2 points (16.7 to 32.5).

On agreed pages, Backchannel put data science first on 24 of 24, machine learning on 29 of 30 and analytics on 13 of 15. Machine learning wrongly passed 2.1% of other agreed pages. AI engineering had the highest rate at 4.4% (0.9 to 8.8%). Each measured rate was below the 5% limit, but the range for AI engineering goes above it.

Confidence was too low in that test. Calibration error was 14.3 points against the average of the two individual readers. It missed the limit of 6 by 8.3 points. We refitted the chance of agreement on all 220 mixed pages already used. This fit has no new test.

## Aiming at a role

We tried 24 invented libraries. Half were designed with only two or three projects in the target role. Astra scored the pages without seeing the target. Both pickers averaged 80.2 points (70.8 to 88.5). The paired difference was 0.0 points (0.0 to 0.0). Both averaged 60.4 points in the thinner libraries.

The previous picker won more blind votes. Astra and Opus gave the new picker 3 wins, 33 ties and 12 losses. Identical orders counted as ties. Wins minus losses came to -18.8 percentage points (-37.5 to 0.0). The interval reached zero. The test showed no gain in preference. In every lost case the first proposal already read as the role. The picker now keeps such a proposal and reorders only when the role does not clearly lead. This now holds with a job or a field alone. The change came after the vote and has not been voted on.

## Posts and project choices

We tested 50 student posts from 50 new employers. Astra and Opus agreed on 48 roles. Backchannel matched 47 of 48, or 97.9% (93.8 to 100.0%). The goal was 90%.

| Role names alone | Matched | Rate |
| --- | ---: | ---: |
| Backchannel, Terra gives shares | 47 of 48 | 97.9% (93.8 to 100.0%) |
| Terra picks one role | 47 of 48 | 97.9% (93.8 to 100.0%) |
| Luna picks one role | 31 of 48 | 64.6% (50.0 to 77.1%) |

We added the second row after the test, on the same posts. The difference is 0.0 points (-6.2 to 6.2). The lead over Luna, 33.3 points (20.8 to 47.9), comes from the larger model. Both Terra arms in both tests ran with the same global AGENTS.md loaded. We picked the simpler prompt after trying five versions with both models on the previous 100 posts.

All 50 posts returned a profile. One batch needed a retry. Backchannel got the level right on 49 of 50 posts. It found at least three verified duties in 49 of 50. Both rates were 98.0% (94.0 to 100.0%). The goal for each was 95%.

The quote check dropped 17 items. One post had only two verified duties. A separate Terra check found no eligibility conditions among 697 needs. A verified quote shows that the words appear in the post. It cannot show that every task was found.

[Protocol](PLAN.md) · [History](HISTORY.md) · [Development](bench/duty_results/development.json) · [95% intervals](bench/duty_results/summary.json) · [Mistakes](bench/duty_results/errors.json) · [Costs](bench/duty_results/usage.json) · [Page test](bench/robust_results/summary.json) · [Terra comparison](bench/rival.json)

## Check claims against code

```sh
backchannel review --resume candidate.pdf --posting job.txt --repo ./inbox --out runs/review
```

This separate check uses Git and the Claude CLI. In the [original test](bench/PLAN.md), one investigator accepted 209 of 216 true claims and flagged 216 of 216 false claims. Reading only the README confirmed 8 of 216 true claims. The panel had a 2.1-point lead over one investigator at the same budget. The interval included zero.

## Replay without model calls

```sh
python -m pytest -q
python -m bench.duties
python -m bench.robust
python -m bench.mixed
python -m bench.calibrate
python -m bench.whole
python -m bench.rival
```

Replay uses saved predictions. Shared writing styles and model errors limit what these tests can tell us. The code uses the MIT license.

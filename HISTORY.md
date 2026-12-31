# Earlier tests

The first word rules found both the intended role and lead project on 2.9% of 240 pages. The next reader got the role right on 65.0% of 280 pages. Its parser dropped useful work.

Reading the whole page raised average accuracy across eight roles to 95.8% on the easy test. The two readers agreed on 304 of 320 invented pages. Most had one main project. AI research came first on 15 of 19 agreed research pages. The reader refused 15 of 19.

On the first 60 posts, role agreement was 80.0% by employer. The hand-ranked picker got 29.8% of the vote. A direct read got 66.2%. See the [old results](bench/whole_results) and [protocol](PLAN.md).

## Mixed resumes

The next test used 160 invented pages. On 100 mixed pages the readers agreed on 74.0%. Backchannel matched at least one on 78.0%. Names alone got 79.0%. Calibration error was 8.8 points. Machine learning wrongly passed 10.1% of other or weak pages. Data science came first on 1 of 9 agreed pages.

On 60 posts from 37 employers, role accuracy was 81.9% by employer. One read failed. The picker won 78.0% of the vote against direct Luna and TF-IDF. Across 40 invented libraries it raised target share by 10.1 points over direct Luna. See the [mixed results](bench/mixed_results/summary.json).

## Strict answers

All 100 posts returned a profile and the right level. Ten profiles had no verified duties. Role accuracy was 81.5% by employer, 8.5 points below the goal. On 120 new mixed pages, Backchannel matched at least one reader on 95.0%. Backchannel beat Luna with role names alone on mixed pages. Calibration error was 14.3 points overall, 8.3 above the limit. Readers agreed more often on this test. Machine learning wrongly passed 2.1% of other agreed pages. Data science came first on 24 of 24. The picker kept 35 of 40 sets. Astra gave the target 81.4 points on average. See the [same-input comparisons](bench/robust_results/summary.json).

## Duties and project choices

We tried five prompts with Luna and Terra on the earlier 100 posts. Terra with names alone tied the one-third rule. We kept the shorter prompt.

All 50 new student posts returned a profile. Astra and Opus agreed on 48 roles. Terra matched 47 of 48 (97.9%). Luna matched 31 of 48 (64.6%). The level was right on 49 of 50. We verified at least three duties in 49 of 50. A separate check found no eligibility conditions in 697 needs. The quote check dropped 17 items.

On 24 invented libraries, both pickers averaged 80.2 target points. The new picker had 3 wins, 33 ties and 12 losses. The difference was -18.8 points. The 95% interval ran from -37.5 to 0.0. The previous picker won more votes.

We refitted confidence on 220 mixed pages already used. This fit has no new test. See the [results](bench/duty_results/summary.json) and [misses](bench/duty_results/errors.json).

## A fairer comparison

Later we gave Terra only the role names on the same final posts and pages. It matched 47 of 48 posts, the same as Backchannel. On mixed pages it got 90.0% against 95.0%. The 5.0-point lead ran from 0.0 to 10.8, so it counts as a tie. The larger model explains the earlier lead over Luna. See the [answers](bench/rival.json).

We also fixed name removal for short names, dropped fewer honest lines, kept clear field picks in order and turned off the connected apps in the CLI.

## Claim checks

One investigator accepted 209 of 216 true claims and flagged 216 of 216 false claims. The README alone confirmed 8 of 216 true claims. The panel had a 2.1-point lead at equal cost. Its interval included zero.

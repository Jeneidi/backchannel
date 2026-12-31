# Field screening test | frozen before opening the final boards

## One primary question

If a candidate knows the field but has no particular job in mind, how well do ten suggestions anticipate the needs in a new company's posting? This measures agreement with a fixed extraction rule. It cannot validate that rule against actual hiring decisions. The old reviewer had no field ranking. Its separate one-investigator claim score was 98.4 on the saved grades.

Use the supplied Dec 31, 2026 public board snapshot. Sort the 77 filenames and shuffle with Python Random(42) before reading any posts. Last 45 for design and training, middle nine for development checks, first 23 unopened until this commit. Reject overlap. No post dates used for prediction. No refit on the check or final boards. Within each company keep the first qualifying post per first 3,000 stripped body characters. Exclude empty bodies and unmatched titles. The title rule is a proxy for field. Strip exact title echoes from text. Related phrases may remain.

## Endpoints

1. Primary, 100 times NDCG@10. The field is given. Rank concepts by the average within-company share in that field, weighting required 1, preferred 0.5 and other mentions 0.65. The same extractor and gains define the target. Discount by log2(rank + 1). A suggestion must be a subset of a target's alternatives. Credit the best matching remaining target once. Zero for an empty target. Average within company then across contributing companies. Compare with one pooled profile built the same way, plain within-field post counts, equal-company unweighted frequency and per-field count times inverse document frequency. Separate fields win over pooling only if the paired lower bound exceeds zero. Claim an advantage over simple field counts only if it clears every such rival. Show the highest simple score even on a loss.
2. Secondary, title-stripped field accuracy. Compare rate ratios with smoothing 0.06, top-ten keyword overlap, majority class and word TF-IDF cosine to field centroids. Also report TF-IDF plus 0.008 times summed log ratios, chosen on development. This is a diagnostic, separate from ranking.
3. With Random(187), choose one post uniformly per final company with nonempty needs, in company order. Draw a synthetic field history and an extra line from fixed pools. Judge every extracted need, including alternatives, in sorted order. No employer text or personal resumes sent. Shared templates limit inference. Evaluate exact evidence grades (absent, listed, used, measured) and whether work is demonstrated (last two grades). Compare rules, synonym-aware keywords (hit means used), and one plain gpt-6-luna prompt. Two independent readers, gpt-6.3-astra and claude-opus-5-6, see only shuffled synthetic texts and needs. Resolve all disagreements by reading the cases without viewing predictions. Save reasons. No code evidence in these pairs.
4. Planted controls use eight skill histories with ten states each. Exact grade per state, including base, removal, list, repetition, hidden text, formatting, name, school and two years gates. Hidden content is already separated by the parser. Rivals see the same visible text. Gate keyword checks for years. Group by history. These small constructed checks do not estimate field accuracy.

For each method and paired difference report 95% percentile intervals from 10,000 unit resamples with replacement, seed 2026. Use company means except planted controls. No claims of causality or of independent repetitions of model calls. Secondary comparisons are descriptive. Development check was 70.34 vs 57.82 pooled and 69.94 balanced frequency on 123 posts across eight contributing boards.

## Stop rule

Commit this plan and the executable protocol first. Run python -m bench.transfer POSTS EMPTY_OUTPUT once. Save predictions before labeling. Never tune to that test. Recompute summaries from saved records only. Each model gets one no-tool question via its logged-in CLI. One development Luna call already made. Cap Claude at $8 list price, serial, one turn. GPT budget one final batch per model with at most one format-only repair per failed batch, no paid API. Record tokens and list costs. Invalid output is missing until repaired, never a correct judgment. No production model calls for screen.

## 2. Eight-role revision, prospective protocol

Baseline 01842bc on two pipe headers found 0/2 projects, despite 30 passing tests.
The spent post test above does not measure resumes. Primary outcome now is the
fraction of nonweak in-scope people with BOTH the brief's role first and its intended
lead first in that role. Compare on identical pages with v1, post TF-IDF and a plain
Haiku prompt. Use paired person bootstrap 95% intervals (seed 71, 2000 draws).
An absent prediction counts as a miss. Report role alone separately against
independent page labels, including co-correct labels and label coverage. Keep
weak and out-of-scope cases in strict-pass testing. No hiring inference.

Split by normalized employer before looking at student content. Hold out hash
bucket 0 of 7, except legacy employers and use no sealed employer for training.
The 44 sealed boards are for a secondary post transfer check. No tuning on either
holdout. Do not distribute employer data. Keep separate student (intern, new grad,
early career or explicit minimum <=1 year) and experienced profiles. Mark borrowing.

Develop with at least 12 distinct people per role, split into three independent
writing briefs, holding out all people and variants of one writer brief together.
Freeze before reading any final page. Use distinct final writing briefs and layouts,
30 average/strong per role, 40 unrelated, 40 weak. Blind page readers Astra and
Opus, resolve disagreement from the page before seeing predictions. Score a
second label only for substantive dual evidence. Evaluate three PDF layouts as
paired parser checks, never as independent people.

Select by lowest grouped out-of-fold multiclass natural log loss, then highest
macro F1, then fewest components. Compare multinomial TF-IDF, role evidence,
posting text, role-guided and plain Haiku and combinations including leave-one-out.
Fit probability temperature from development only. Report multiclass Brier,
10-bin expected calibration error, confusion, precision, recall and F1 with
person intervals. Choose the lowest positive per-role strict threshold meeting
<=5% false passes among other roles, unrelated and weak development pages,
requiring actual work evidence. Report missed true pages too. Recheck all
methods on the same final people once. Treat missing comparisons as incomplete.

| Role | First | Lead | Need agreement | Reject traps | False passes max |
|---|---:|---:|---:|---:|---:|
| AI programs and automation |95%|90%|90%|95%|5%|
| Data science |95%|90%|90%|95%|5%|
| AI engineering |95%|90%|90%|95%|5%|
| Machine learning |95%|90%|90%|95%|5%|
| Data analytics |95%|90%|90%|95%|5%|
| Security |95%|90%|90%|95%|5%|
| Data engineering |95%|90%|90%|95%|5%|
| AI research |95%|90%|90%|95%|5%|

90% first is a hard floor. Require joint performance at least as good as
both main simple rivals in each role. Record every error. Track repeated model
runs, exact citations, identity invariance, time and cost. Total list price limit
$25 including earlier work, of which at most $8 Opus. Luna for bulk extraction
and synthetic case preparation, Claude Haiku 5.5 for screening.

### Revision 2 execution details before unlocking holdouts

Keep the one person as the paired unit. Generation may write unopened packs
during development. Do not inspect their pages, labels or evaluation results
until the method commit. The writer receives only fictional briefs. Three
development styles and three fresh styles use one writer model. Use the
same text as a paired layout check in three PDF renderings.
The third development pass ends tuning even on a miss. The winning subset by
development log loss uses TF-IDF, post training, folder evidence and plain
Haiku. Report local separately. Batch Haiku on anonymized blocks for cost.
Final strict tests use deterministic evidence only. Report assisted evidence
separately, since a batch role label cannot confirm a work citation.
The TF-IDF classifier is trained on development pages. For lead selection
compare projects with the role's extracted action names. Score primary lead
conditional on the intended role. v1 has no AI programs or none class.

For classification, compare both independent readers on every page. Use
agreed primary labels, and on conflicts prefer the label shared with the
other reader's secondary choice. Otherwise use the first reader as a fixed
reference and flag unresolved disagreements. Credit a second label only
with independent support from both. Report canonical confusion separately.
The original brief controls first plus lead even on reader disagreement.
Weak pages enter rejection analysis separately. Use 2,000 paired percentile
resamples. Zero-denominator precision, recall and F1 count as zero.
Intervals are descriptive given shared synthetic writing and repeated role topics.

Use all held student jobs. Two strong readers see the title and first 1,550
normalized characters, blinded to order. For each qualifying job draw two
development work samples per role and present the same clipped summaries
to plain Haiku and TF-IDF. Use full blocks for the picker. Randomize and
judge three lineups, splitting votes on identical orders. Compare rendered
text pages for the chosen lineup and a lineup optimized for a different
low-weight profile. Cluster by employer. Disclose truncated views and
asymmetric inputs. Check sealed board hashes before title-transfer diagnostics.
No final changes to profiles, thresholds, scoring or prompts.

## 3. Whole-page development decision (before new comparisons)

Treat all prior pages and posts as spent. On the 320 pages use the 295
agreed primary labels, including none. Read mistakes starting with the weakest
role. Use the actual generation brief (pack index modulo three), not the
intended layout in the key, to hold writers apart. Compare one short Luna
read, two with reversed order, Luna plus Haiku and a second look with the
top two or three guides only for uncertainty (confidence under 90, ambiguous
trial or weak evidence flagged by reader). For paired reads take the higher
confidence on conflict, first on ties. Prefer the most specialties at 93%
then highest macro recall across eight, then accuracy including none, then
fewer calls. Estimate first-choice reliability by confidence band on the
other briefs, pool sparse bands, report out-of-fold error. Refit the winner
only on agreed development labels. Never turn a reader disagreement into truth.

### Revision 3 final protocol, fixed before collection

No tuning on final pages, jobs, reader labels or votes. After selection freeze
the implementation before inference. Run one prospective test, with at most
one format-only retry per invalid response. Save and report failures. Use
the same full sanitized input across all arms. Budget this round $20 at
list price including failed attempts and development, Opus at most $8.
Use about eight independent no-tool calls at once, fewer for expensive batches.

* Generate 320 fresh fictional students with Haiku, never Luna. Use 30 ordinary
  or strong per specialty, 40 out of scope and five weak per specialty.
  Four new briefs rotate across batches: a lab notebook converted to an
  application, a heading-free apprenticeship narrative, a volunteer handover
  record, and a compact maker fair exhibit CV. Vary order, domains and detail.
  Give each person three named pieces of work and record one intended lead
  before reading. Use no rubric or example pages. Validate IDs and titles.
* Two independent blind readers, Astra and Opus, get only whole pages and role
  names. Primary truth is their agreement. Report each disagreement separately,
  never break ties using the writer. Compare our selected arm, Luna and Haiku
  with names only, and multinomial logistic regression on word TF-IDF trained
  on agreed development pages. Use one label per page. Count missing predictions
  as misses. First place >=90% for each agreed specialty including weak cases,
  unweighted mean across eight >=95%. Report pooled accuracy including none.
  Ten equal-width confidence bins, weighted absolute accuracy gap <=5 points.
* Lead >=85% per agreed specialty on its nonweak pages with intended lead
  matching the brief's specialty. Match a whole title in the first verified
  project for that role. Wrong pass <=5% per role among agreed other roles,
  none and weak pages. Refusal <=25% per role among nonweak average or strong
  agreed positives. Pass requires two verified duties and primary or between
  membership. A specific posting also requires half its required needs covered.
* Fetch unseen public boards excluding normalized employer identities in
  all previous snapshots and the student file. Select 60 distinct student
  postings by internship or new graduate title and relevant department or
  title, in deterministic order, at most five per employer. Exclude duplicates.
  Compare main role to Astra and Opus agreement (>=90%, including none).
  For each post use 12 distinct projects from development, four slots.
  Show full job and library to each method and both blind judges. Compare
  our choice, one direct Luna choice and TF-IDF cosine. The direct answer
  also competes in our final rerank. Randomize order, share votes on identical
  orders. Win means higher mean vote share than direct Luna. Report uncertainty
  separately. Use employer means. Include unrelated jobs as diagnostic picks.
* Bootstrap people or employers with replacement, 2000 draws, seed 71,
  percentile 95% intervals. List errors by anonymous ID with observed
  failure mode. Keep raw pages, posts and names out of git. Report shortfalls
  in percentage points. Any missing evaluation stays unmeasured.

### Additional job coverage, after two extraction failures

Keep the first 60 as the primary analysis including every failure. Before
opening any votes, add all 14 remaining eligible postings in selection order
as a supplemental cohort so that at least 60 complete comparisons are possible.
No replacements, tuning, changed prompts or extra retries. Give separate
denominators for the primary and expanded sets. On a failed extraction, retain
the direct and TF-IDF choices and score the missing lineup as a loss.

## 4. Mixed pages. Prospective protocol

Everything previously evaluated is development only. Do not open or generate
final inputs until this protocol is committed. Freeze inference before scoring.
No changes to prompts, selection, calibration or cutoffs based on final results.
Use no tools in model reads. Allow two retries for invalid post results and
one for broken proposals. Format repairs may repeat missing or malformed rows
only. Record costs including failed calls. Stop at $15, including $6 for Opus.
Use up to eight simultaneous calls. Count incomplete tests as unmeasured.

* Compare low and medium Luna and Terra, Haiku, and the mean of Luna low
  and medium shares. Use the same development sample of 48 remixed student
  pages and 16 prior pages, with Astra and Opus blind labels. Rank by fraction
  matching either reader. Within one percentage point take lowest metered
  cost. Calibrate by top share and margin on development only. Compare one
  proposal from each maker/model and three shuffled Luna proposals joined by
  position votes on previous posts. Select by blind preference on development,
  cheapest on ties. No hand scores. A second model question proposes substitutions
  and the most focused alternative. Compare shares on proposed sets only.
* Generate 160 unseen students with a writer distinct from the selected
  page reader. Rotate new briefs (campus placement form, scholarship CV,
  part-time employment record and student consultancy portfolio). Shuffle
  roles and order. Specify 100 mixed briefs with two or three specialties,
  35 to 65 points of main work, one or two jobs and three or four projects.
  Include 40 clear briefs (at least 20 research) and 20 weak or unrelated.
  Keep assigned strata even if readers disagree. Report observed mixtures too.
* Astra and Opus separately read the entire anonymous page without brief,
  predictions or other labels. Each assigns 100 points and a best slug.
  Success means matching both on agreement and either on disagreement.
  Compare against reader agreement minus 3 points overall and on mixed briefs.
  Also give consensus-only results by agreed role (85% for n >=15).
  Compare names-only Luna, word TF-IDF trained on earlier agreed labels
  and the previous 2037462 classifier on identical input. Share distance is
  half the sum of absolute point differences from mean reader shares. Report
  reader-to-reader distance too. Calibrate against a random strong reader
  (half credit for matching one of two), ten equal bins, weighted absolute
  gap <=6 points over all pages. Also report either-reader error.
  Require two verified duties and a leading role. Research refusal <=30%
  of agreed nonweak research pages. Wrong pass <=5% per field on agreed
  other pages and weak pages. Report disagreement separately.
* Generate 40 new people with 10 to 14 projects each. Rotate targets evenly.
  Hold library fixed. Compare four projects selected for the target, direct
  Luna for the target and the picker for a different field. Have both blind
  readers score shuffled anonymous pages without the target. Report mean
  target shares, paired gains and fraction improved, splitting identical
  pages equally. A positive mean difference denotes a gain.
* Take 60 distinct complete public posts from employers absent from all
  earlier final cohorts. Normalize employer names and remove duplicate bodies.
  Prefer student posts, then related technical roles if needed. Take in rounds
  across employers. No outcome-based filtering. Compare against agreement of
  both readers (90% employer mean). Give the complete post and same full
  library to all methods. Shuffle choices independently by reader. Split
  each reader's vote among identical orders. Compare against direct Luna and
  TF-IDF. Win if the paired 95% lower bound against direct exceeds zero,
  tie if at least -5 points. Otherwise the bar is missed. Missing orders
  receive no votes. Keep out-of-scope posts as diagnostic comparisons.
* Use one resampling unit per person or employer, 2,000 paired bootstrap
  draws with seed 71 and percentile 95% intervals. Retain anonymous results,
  errors with likely causes and disagreements. Keep raw posts local. Report
  missed bars in points. Intervals do not cover writer or model variation.

Development selected Terra low for shares (59/64) and single Terra for
proposals (75% of split votes on 12 previous posts). Use Luna for extraction,
duty checks and names only. Use Terra for the short follow-up. Pool margins
over ten points due to sparse bands. Add one success and one failure per
band before dividing. Mark mixed below 70 points, show fields with at least
20 points, allow strict passes for the winner or a displayed role within
five points. A separate research read supplements the broad duty read when
research appears in the leading group or is requested. Score all proposals
including the focus alternative. Use the highest measured share for a
field-only request. A post keeps its original ordered proposal. Run in
batches for cost, including blind labels. Use the same filtered libraries
for all arms. One generated project failed the input safety filter.

## Robustness trial, frozen before sampling

Use 02ea52f as the previous version. Its pages and posts are now development
data. Keep the classifier, picker, low effort and retry limits. Test the new
borders on old mixed briefs. Compare the old confidence table with top share
(through 40, through 55, higher) and margin (through 10, through 30, higher)
by leave-one-person-out squared error against a random reader. Smooth with
one success and one failure per bin. Pool adjacent rates if out of order.
Fit only on the 100 mixed development briefs. For fields exceeding 5% wrong
passes on development, compare winner only, a positive lead, a lead above
five and four verified duties. Prefer the most true passes subject to 5%,
then fewer wrong passes. Compare strict Luna and Terra on the first 24
previous posts with agreed roles. Pick the cheaper within one point of
best role accuracy. Freeze settings before scoring. Never fit on new cases.

* Sample 100 complete real posts. Exclude prior evaluation employers by
  normalized name, sealed boards and the earlier student holdout bucket.
  Exclude direct guide sources by employer. Older aggregate vocabulary
  counts may include student employers. Take 50 distinct student employers
  with explicit titles first, then Greenhouse or Ashby technical postings
  from other employers in rounds, at most five per employer. If public
  boards run short use additional eligible student employers. Deduplicate
  normalized bodies. Use seed 931. No replacement after a label or prediction.
  Keep text and identities private. Give full posts to independent Astra
  and Opus readers without predictions or guides. Score role and level
  separately where they agree, averaging within employer first. Also give
  pooled accuracy, reader agreement and failures. Student means internship,
  student, new graduate, entry or explicit minimum up to one year. Otherwise
  experienced. Require 90% role, 95% level and 100% successful full reads.
* Haiku writes 120 mixed and 20 clear fictional student pages. Plan 30
  mixed leads each for data science and machine learning, ten per other
  field. Give the lead 40 to 65 points and split the rest across two
  fields. Rotate settings and formats, shuffle with seed 931. Keep original
  groups. Astra and Opus each see whole pages without briefs, guides or
  other answers. Use the mixed trial scoring rules above, including 95%
  intervals, 85% per agreed role with at least 15 examples, 5% wrong passes,
  30% research refusal, 6 points calibration error overall and agreement
  within three points of the readers overall and on mixed briefs.
* Compare names only (Luna) and the previous version on identical pages.
  Give paired differences. Call a tie if the interval includes zero.
  Also compare role reads on identical posts. Preserve the old prompts
  and parsing for the previous version. Run in batches as before, with
  the same CLI isolation. No fixing or dropping model failures.
* Repeat the prior 40 field picks with the same filtered libraries and
  targets. Compare unordered sets. Have Astra score the chosen pages blind
  to targets. No new preference test. List mistakes and plausible causes.
  Reuse the mixed trial bootstrap by person or employer, 2,000 draws,
  seed 71. Report point estimates against bars. Stop before exceeding
  12 dollars in model calls including at most 5 dollars for Opus.

### Frozen settings before scoring

Luna and Terra each matched 20 of 24 agreed development posts. Keep Luna.
Use the three margin bands, with estimated probabilities 34.5/54, 33.5/41
and 9.5/11. Require first place for machine learning, data engineering
and data science. For a tie among pass rules use the first listed rule.
Keep the previous two-duty and near-lead rule elsewhere. Evaluate job
extraction one post at a time. Batch page predictions in twenties and
picker proposals in tens. Use previous prompts without output constraints
for the previous version. Names only predicts the role without a guide.
Do not feed blind readers any prediction, target, brief or guide.

### Employer alias sensitivity check

After the first 100 reads, a prefix check found two possible guide-source
aliases (IDs 11 and 88) missed by the exact normalization rule. Preserve
the frozen sample and all outcomes. Also report a sensitivity analysis on
100 posts using two additional student employers in the original shuffled
order, skipping prefix matches to older employers. Run both readers and
all post methods unchanged. These extra reads are separate from the primary
test. This check cannot rule out every trade name or common parent.

## Duties and project shares | prospective test

Freeze this plan before development runs. Compare with e530197. No changes
based on final labels, predictions or errors. Keep raw inputs private.

* Development only. Use the first 100 robustness posts. Run Luna low and
  Terra low in batches on role names, names with a title emphasis, names
  with none allowed only below a third of the work, short page definitions
  and the existing post guidance. Use the same share format. Score top
  role on agreed cases, averaging within employer first. Keep the first
  variant listed within one percentage point of the best. Prefer Luna
  when both qualify for that variant. Extract work separately.
* Refit the same three margin bands on both previous mixed sets using the
  current page predictions and average individual reader agreement. Add
  one success and one failure per band. This is a fit on used data only.
* Take 50 new employers, one post each, at least 30 explicit student titles.
  Shuffle with seed 932. Exclude prior test and guide employers by normalized
  name and prefix, duplicate bodies and previous held buckets. Use student
  titles first. Fill remaining places with other unused employers if needed.
  Keep all selected posts. Freeze the code before scoring. Independent
  gpt-6.3-astra and claude-opus-5-6 read full posts blind. Compare top role
  with names alone on agreed roles (previous goal 90%). Report completion
  and agreed levels (100% and 95%). Require three distinct source-verified
  duties on at least 95% of posts. Check every retained need for eligibility
  with a separate read. Limit zero. Count missing predictions as misses.
* Invent 24 eight-project libraries, three per role. In twelve, give only
  two or three projects the target as their primary work. In the rest
  give at least four. Shuffle projects. Pick four by field with both versions.
  Batch independent cases. Astra assigns shares to shuffled anonymous pages
  without targets. Both readers separately choose the better ordered page
  for each target or tie, blind to version, with randomized sides. Identical
  orders tie. Compare mean target points and preference (win +1, tie 0,
  loss -1, average within library). Each must win or tie. A paired interval
  crossing zero is inconclusive and counts as a tie. Show each reader too.
* Report 95% intervals, paired for differences, using 2,000 percentile
  resamples of employers or libraries with seed 71. List all errors by ID.
  Allow format repairs only, up to two, and rerun transport failures within
  budget. Stop at 75 minutes or $6 total including at most $2 for Opus.

### Settings locked for the new employers and libraries

Names with Terra low tied the one-third rule at 98.1% in development.
Use the shorter names prompt and retain its shares. Luna low extracts
work separately. Compare with the previous names-only Luna prompt that
returns just a slug. Batch up to 20 role requests, five extractions and
25 blind post reads. A separate Terra read checks every remaining need
and quote for eligibility. Use 50 student titles from 50 employers.

Use Terra for both pickers. Read project pages in twenties. Rank a new
candidate by target share, breaking ties with additional supported work.
For field selection compare whole-page share first, then proof. Report
the best observed proposal only. No exhaustive search. Use invented
briefs to define the two library groups. Both versions see identical
projects and targets. Deduplicate identical pages before blind scoring.

### Terra with role names, added after the results

This comparison was not planned. Both final sets had already been used. Give
gpt-6.1-terra at low effort only the role names, on the same 50 filtered posts
(one label each, as in the Luna baseline) and the same 140 pages (shares, with
the names-only prompt). Keep batches of 20, the schemas, retries and scoring.
Both arms ran with the global AGENTS.md loaded. Call a tie if the paired
interval includes zero.

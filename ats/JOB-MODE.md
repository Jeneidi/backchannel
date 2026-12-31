# Application workflow, JSON v1

Use Python 3.11 or newer. These commands send text to a signed-in model CLI.
Codex uses gpt-6.1-terra for role shares, proposals and project proof. It uses gpt-6-luna to extract the work and check page evidence. Both run at low effort. Use --model after the
input arguments for Claude with claude-haiku-5-5. Model names live in
_shared/models.json. Codex CLI 0.174.0 is tested. Version 0.154.0 fails.
The program never signs in or switches providers on failure.
Use a new output name for each application. Never publish your run directory.

## Understand the posting

    backchannel job JOB.txt --out job.json

Put the title first. Use a separate Application log heading for tracking notes. The reader stops there. Check the saved source for missed sections, especially after company and benefits headings. The other lines are untrusted text. Keep section headings
and put one requirement on each line. The result contains version, title, role,
shares, weights, level, duties, required, preferred, tools, gates and stress. Weights sum to one
unless role is none, in which case they are zero. A second positive weight
indicates overlapping work. Review the distribution before picking projects.

Each need has need, options (one suffices), kind and a checked quote. Each
gate has type and quote. The source field preserves the cleaned post. Stress
lists the first five needs, starting with duties, then requirements and preferences.
Duties list up to eight distinct actions in source order. Check dates,
location, enrolment, degree, grades and permission to work in gates.
Old profiles without duties still load with an empty list. Each invalid citation drops only its own need. See dropped for the count. Invalid responses get two retries. An invalid third answer stops with an error. The shares field includes none. Weights normalize the supported share for compatibility. Check that the model separated alternatives correctly.
Internships, entry roles and explicit minima up to one year are student roles.

## Select projects

    backchannel pick --job job.json --library blocks.json --slots 4 --out pick.json

Supply an array like the following with at least as many distinct groups as slots.

    [{"id":"trial-a","group":"trial","title":"Reminder study",
      "tools":["Python","SQL"],
      "bullets":["Estimated a treatment effect with confidence intervals."]}]

Use 3 or 4 slots. Entries sharing a group are mutually exclusive.
Supply at least one visible bullet for each project. The reader sees the full
post, role guide and library. Each reason cites an actual bullet by index.
A short second read suggests swaps, unproved needs and the most focused
alternative. The page reader measures role shares on the proposed orders.

Lineups retain score, ids and projects. Score is the role share out of 100.
Lead is the share difference from the next proposal. It can be negative.
Each project is a short page. The cache under .backchannel/cache/library
beside the output stores its shares by title, bullets and reader settings.
Reuse the output directory across jobs. Changes to IDs or order alone
do not cause another read. A separate check links needs to literal quotes
in each project's bullets.

The picker also builds another order by target share. New proof breaks ties.
It scores the whole page for each order. For a job, it compares counts of
proven duties, then requirements, then target share and finally preferences.
See covered for the matches. The higher_share field shows a stronger
alternative or the share-based order when it beats the original on share.
A gap reports role, best_share and duties without proof if the target gets
less than half the points, too few groups lead with it, or any job duty
lacks proof. The best share is the highest seen among proposals.
Swaps have no score. Each reason cites an actual bullet.

    backchannel pick --field data-analytics --library blocks.json --slots 4 --out pick.json

A first proposal with 70 or more points for the role stays first, for a job
or a field. Below that, a field alone puts the highest measured share first.
A pick can change between fresh runs. For a post outside
the eight fields, the picker still compares orders against the full text.
It returns a warning. The none share measures unrelated work. A screen
cannot pass for that post.

## Screen the page

    backchannel screen RESUME.pdf --field data-analytics --library blocks.json --out screen.json
    backchannel screen RESUME.pdf --job job.json --out screen.json
    backchannel screen RESUME.pdf --job job.json --library blocks.json --model --out assisted.json

Exit 0 means pass, 1 means below the bar, 2 means invalid inputs or an unreadable
file or unavailable model. Convert scans with OCR first. The first stage
removes likely contact lines, links and hidden PDF text. It prints a warning
and adds to issues when no name is found, and for each line left out because it
reads as an order to the reader. Add --name if yours was missed. Review the
text before continuing. Files over 200 KB (10 MB for a PDF) are refused. The full remaining page and any library can still identify you.
The model identifies titles and sections even without headings. The first
read uses roles-short.md. Research gets a separate duty check when requested or among the leading roles. A role
read and a separate posting read each check individual duties. Content hashes
key model answers under .backchannel/cache beside the output.

The result contains version, pass, classifier (role, probabilities, between,
method), fields, issues, gates, job_score, duties, required, preferred (each with met, weak, missing), fixes
and, if projects exist with a job, selection. The classifier includes shares, role, clarity and confidence.
Shares sum to 100 across all roles and none. A top share under 70 is mixed.
Between shows fields with at least 20 points on mixed pages. Confidence is
the estimated chance that one reader agrees with the best role. It uses the gap between the top two shares. We refitted it on both earlier mixed sets. It has no fresh test. Only that
probability was calibrated. The remaining probability is spread in proportion
to the other shares, or equally if there are none. A requested field or job
adds target with share, pass, pulls, other_shares, drop, move_up, swaps and
order. A swap uses a supplied library project. Review the advice before editing.

Each field has score, work count, threshold, pass, why, rows, missing,
missing_tool, strongest, idea, borrowed and selection. Historical posting
counts have no scoring weight. Rows show possible points and earned points,
a grade and proof (line, id, quote, match, grade) or null. See
_shared/evidence.md. A pass requires two demonstrated duties. Machine learning, data engineering and data science must come first. Other fields can also pass when displayed within five points of first place. A job also requires a pass in its main role and proof of at least half
its duties and half its required needs when present. A bare tool requirement,
such as Use Python, is met when a skills list or project heading names the tool.
That entry has listed set to true and earns no job_score. Strong Python still
needs proof from work. The checks field lists what decided a job pass. For job_score, a duty
has weight three, a requirement two and a preference one. Claims without
evidence earn no points. Review eligibility yourself. Suggested changes can
reorder existing work, swap a library entry or surface existing evidence.
A gap means evidence is missing. Unmeasured gains are null.

## Inspect or resume

    backchannel screen RESUME.pdf --job job.json --run audit --stop-after 1 --out screen.json
    backchannel screen RESUME.pdf --job job.json --run audit --resume-from 2 --out screen.json

Read CONTEXT.md for filenames. Edit only completed stage files. Keep the input
hash and original files unchanged. Each stage reloads its predecessors.
An intentional early stop returns 0 without a pass decision. The default
run directory is .backchannel/<content hash> beside the output. A full run
also writes report.html (or the custom output stem with .html). Keep all
resume, posting, model and library files outside version control.

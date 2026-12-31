# Read → find evidence → score → pick projects → report

| Stage | File to inspect in the run |
|---|---|
| 01_read-resume | 01_read-resume.json |
| 02_find-evidence | 02_find-evidence.json |
| 03_score | 03_score.json |
| 04_pick-projects | 04_pick-projects.json |
| 05_report | 05_report.json |

Each stage has a CONTEXT.md in stages/. Stop after N, edit its JSON and
resume from N+1 with the same inputs. A missing or invalid predecessor stops the run.
Use the latest consecutive verified files in this directory as the record.

# Data engineering

Data engineering moves and shapes data through reliable pipelines, warehouses, schemas, checks, backfills, and orchestration. It produces dependable tables and pipelines others can use.

A typical week might start with a table request or late load. The engineer checks the source, clarifies fields and timing, changes an ingestion job or SQL model, then checks keys, duplicates, nulls, freshness, or totals. They review and run the change, and explain what is ready or delayed. For a student project, public data and a reviewer can stand in for production users. A simulated failure and tested recovery can show proof without months of adoption metrics.

## Close neighbors

Decide by the work, its output, and how it was judged. Titles, courses, clubs, and tool lists do not establish fit.

- **Data analytics.** Was the output a report, dashboard, or metric, or a reusable dataset? *Hypothetical:* Defining sales metrics and explaining a monthly drop in a dashboard is analytics. Building tested SQL models behind several dashboards is analytics engineering and may also support data engineering.
- **Data science.** Did the work answer a decision question through analysis, experiments, or modeling, including uncertainty where relevant? *Hypothetical:* Building a reliable claims table is engineering. Estimating the effect of two pricing plans and reporting uncertainty is data science.
- **Machine learning.** Did the person train, tune, or serve a fitted model? *Hypothetical:* Preparing clickstream tables is engineering. Training a ranking model and monitoring inference speed is machine learning.
- **AI engineering.** Was the output a working application around an existing model or its tests? *Hypothetical:* Retrieval and tool calling over a curated document table is AI engineering. Reliable ingestion of that table is engineering.
- **AI programs.** Did existing AI change a team’s process through a pilot, training, automation, adoption, or measured time saved? *Hypothetical:* Comparing writing assistants on correction tasks and recommending rollout using quality and time measures is AI programs. A digitized approval form without AI is not.
- **Security.** Did the work find, prevent, or respond to attacks, or build threat controls? *Hypothetical:* Table permissions can be engineering and security work. Routine delivery alerts are reliability work. Testing prompt injection and hardening agent permissions is security when attack and defense are central.
- **AI research.** Did the work test an open question about models or learning using a hypothesis, baselines, ablations, or reproduction? *Hypothetical:* Supplying a research group with a pipeline is engineering. A controlled comparison of retrieval methods that produces evidence about them is research.
- **Backend, platform, or database administration.** Was the output an application or service, shared infrastructure, or database operations, rather than pipelines and usable tables? *Hypothetical:* An API reading a table is backend work. Provisioning shared compute is platform work. Managing backups and access is administration. Loading and checking the table is engineering. Roles can overlap.
- **None of these.** Does the work belong elsewhere or lack enough detail to establish fit? *Hypothetical:* A finished mobile app can be strong software proof without being data engineering. A focused unfinished study can show a real attempt. A course name alone cannot. Role fit and completion are separate.

## Student evidence and manager doubts

*Hypothetical weak evidence:* “Used Python, SQL, and cloud tools on a data project.” No output or personal contribution is clear.

*Hypothetical average evidence:* “Loaded three monthly files, cleaned dates, and made a report.” It names a task but not table design, checks, or recovery.

*Hypothetical strong evidence:* “Loaded three changing public files into documented tables, defined grain and keys, added duplicate and schema checks, and backfilled two missed months. I simulated a late file, verified the alert, and showed the reviewer the recovered run.” This names the work, output, checks, and proof without claiming production adoption.

Managers may ask what one row means, how keys and duplicates were handled, which source was trusted, and what happened when data arrived late. Modeling includes grain, keys, facts and dimensions, and how changing records are represented. Incremental loads, change data capture, and partitioning matter when used, not as universal junior requirements. Juniors should explain one pipeline end to end. On-call ownership is not required.

Privacy, secrets, retention, and cost matter. Reviewers may ask how credentials stayed out of code, whether sensitive fields were needed, and how repeated full loads were avoided. A common trap is describing a pipeline without checks, deployment, failure handling, or a user. A one-time cleaned file can be useful proof but does not establish reliable delivery.

## Proof projects and tools

A focused project could load changing public files into documented warehouse tables, define grain and keys, add schema and freshness checks, and demonstrate a backfill after simulated failure. Another could reconcile a published metric against a new transformation and explain the mismatch. Streaming is optional and advanced.

Tools help when tied to work. SQL shapes and reconciles tables. Python loads files and tests transformations. dbt organizes SQL models and checks. Airflow schedules and retries tasks. Snowflake stores shared warehouse tables. Spark processes large datasets. Git and CI make changes reviewable. No tool is a non-signal by itself, but naming one without showing what ran, what it produced, and what was checked is weak evidence. Managers can verify relevant skills with a short SQL or Python task.

Sample included 30 complete student postings, including adjacent work. Examples are fictional.

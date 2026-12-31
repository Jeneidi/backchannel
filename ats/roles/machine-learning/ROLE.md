# Machine learning

Machine learning work produces a model the student trained or tuned for a user. Product teams use its predictions. Models might predict demand, rank products, recognize objects, or guide robots. The proof is a model and a clear account of its behavior, limits, and use. Serving an existing model alone belongs to AI engineering.

## A realistic week

A student defines a target and checks the data for label quality, missing values, privacy, consent, leakage, and fit with future use. They build a baseline, choose a split that respects time or groups, train a candidate, and inspect errors. They choose metrics based on the cost of mistakes, then compare useful data slices and, where practical, seeds or folds.

They may review failures with domain users, revise features or training, and record the next experiment. Deployment work can include speed, monitoring, retraining, and handoff. Results should inform decisions without claiming the model alone caused every outcome.

Users might be clinicians, shoppers, traders, engineers, or software systems. The output is a trained model, its evaluation, and documentation explaining when it is useful.

## Close neighbors

**AI engineering.** Did the student train or materially adapt a model, or build software around an existing one? A hypothetical student connecting a hosted language model to company documents, adding retrieval, and testing answer quality is doing AI engineering. A student fine-tuning a pretrained model and evaluating held-out examples is doing machine learning. Prompts or retrieval alone usually do not make it ML.

**Data science.** Is the main output a model, or an estimate that answers a decision question? A hypothetical student training a churn model for weekly outreach is doing ML. One estimating whether an outreach policy reduced churn with a comparison group and uncertainty intervals is doing data science. Classify by the main deliverable.

**Data analytics.** Is the student describing events through reports and measures, or evaluating a fitted model? A hypothetical student reconciling sales totals and building a dashboard with recommendations is doing analytics. One forecasting next week’s demand and evaluating held-out weeks is doing ML.

**Data engineering.** Is reliable, reusable data flow the main result? A hypothetical scheduled pipeline with checks, backfills, and warehouse tables is data engineering. A pipeline feeding a fraud model can support ML when training and evaluation remain central.

**AI programs.** Is the student helping a team adopt existing AI and measuring changes to work? A hypothetical student comparing writing assistants with staff, running a controlled pilot, training colleagues, and measuring task time is doing AI programs. The output is a changed process, adoption evidence, and time saved. A service built around an assistant belongs to AI engineering.

**Security.** Is the main contribution threat defense, or model performance for a product decision? A hypothetical student training an account-abuse detector for product decisions is doing ML. One simulating prompt injection and hardening an agent against attacks is doing security. Classify by the main contribution.

**AI research.** Is the student testing a claim about models or learning methods? A hypothetical reproduction counts as research when it tests or extends a claim with baselines and ablations. Training the strongest practical model for a product task is ML.

**None.** Is the work outside these areas, or is there no relevant completed or focused work? A hypothetical mobile app using ordinary backend logic is general software. A focused unfinished study can show relevant work, but a course name or vague intention alone cannot. Role fit and proof of completion are separate.

## Evidence and manager doubts

A weak hypothetical example says the student used Python and a neural network on images, without explaining the split or reviewing errors. An average one states the target, baseline, validation split, metric, and one improvement. A strong one shows data checks, leakage controls, metrics tied to error costs, error slices, reproducible runs, and relevant deployment or monitoring plans. The student explains failures and what did not improve. Clear methods and evidence make negative results count.

Managers can ask what decision or user depended on the output, what the student did, what the baseline achieved, and why the split reflects real use. They can ask which errors matter, whether gains hold across groups or rare cases, and how results vary across seeds or folds. Address privacy, consent, and fairness when relevant. For deployed models, ask about latency, drift, and retraining. Ask what evidence would make the student reject their model.

Common traps include reporting training accuracy, tuning on the test set, leaking future information, and hiding weak segments in an average. A polished title or long tool list proves little. Not every project needs deployment, monitoring, or every technique listed here.

## Projects and tools

Hypothetical proof projects include a time-aware energy forecast, a calibrated risk model using public data, an offline-evaluated recommender, or a vision model tested on rare field conditions. Online tests and private clinical data are unnecessary when access is unavailable. State the limits of the data and evaluation.

Tools matter when tied to decisions. PyTorch matters when the student explains the training loop, loss, and evaluation. SQL matters when it builds the right cohort without leakage. MLflow matters when tracked runs support reproducible comparisons. Framework, cloud, and model lists without choices, measurements, and results prove little.

Sample included 30 complete student postings, including adjacent work. Examples are fictional.

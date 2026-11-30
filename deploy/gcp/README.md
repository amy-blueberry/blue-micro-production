# Bumpp Intelligence — Google Cloud pilot

Dedicated project: `bumpp-intelligence-prod`. Region/zone: `us-east1` / `us-east1-b`.
Requested hostname: `intelligence.bumpp.gg`.

## Deployment design

- Single `e2-small` Compute Engine VM (`intelligence-1`), Debian 12; systemd restarts the app on failure.
- Separate 20 GB persistent data disk (`intelligence-data`), not auto-deleted with the VM. SQLite remains single-server; do not scale multiple writers against copies.
- HTTPS Application Load Balancer and Google-managed certificate. DNS A record: `intelligence` → `136.82.7.249`, DNS only.
- Google-managed IAP sign-in, initial authorized user `devops@houseofblueberry.com`. Additional users require explicit IAM grants. Organization membership alone does not grant app access.
- App validates signed IAP assertions, audience, issuer and identity on every application request. Health endpoint returns only an OK status. Host/origin and CSRF protection remain enforced.
- Network ingress permits only IAP SSH and Google load-balancer/health-check ranges. The VM has no service account. Its public address is for outbound provider requests, not direct app access.
- App runs as non-login `bumpp`, with a read-only system filesystem and writes restricted to its data directory. Runtime credentials are not part of the code archive or Git.
- Daily source-retention cleanup. Research is manually initiated; interrupted jobs remain visible and require explicit retry, avoiding duplicate provider charges.

This is a single-instance pilot, not high availability. There is no autoscaling, automatic application release, or cross-region recovery. Provisioned compute, disks, load balancing and IP addresses incur charges even with no research requests. Provider usage is billed separately.

## Release

Build an allowlisted archive containing `intelligence/` (excluding tests/caches), `deploy/gcp/`, and only these registry files under `docs/production-engine/`: `authority_panel.json`, `agent_watchlist.json`, `intelligence_feeds.json`. Never archive the repository root or `.runtime` wholesale.

Upload code through `gcloud compute scp --tunnel-through-iap`. Run `install.sh` as root with `RELEASE_DIR` set to the uploaded archive directory and `IAP_AUDIENCE` set to `/projects/736625392869/global/backendServices/3928542396117919800`. The uploaded application archive must be named `application.tgz`.

The user explicitly approved migration on November 24, 2026. The existing database and private connection files were copied through IAP SSH after checking that no research job was active. Integrity checks and counts matched: 97 candidates, 4 finding versions, 5 research runs. Saved credentials have mode 0600 and belong to the service user. No private runtime files were committed.

Daily data-disk snapshots are scheduled for 04:00 UTC with seven-day retention. They are crash-consistent disk snapshots, not a tested full disaster-recovery procedure. Restoring a backup must include database integrity checks and the purge command before reopening access, so expired source records are not reintroduced. Backups also contain private connection settings and require restricted project access.

Before subsequent releases, check that no research run is active, preserve a consistent SQLite backup, stage the new code, restart the service, and check health/authentication and retained record counts. Never overwrite an existing database with a seed or older snapshot. Keep a previous code release for rollback; schema changes need a separate migration/rollback plan.

## Operations and verification

Use explicit `--project=bumpp-intelligence-prod --account=devops@houseofblueberry.com` on cloud commands. Do not change existing Bumpp projects.

- `gcloud compute backend-services get-health intelligence --global`: healthy application backend.
- `gcloud compute ssl-certificates describe intelligence --global`: certificate ACTIVE after DNS propagation.
- `gcloud compute ssh intelligence-1 --zone=us-east1-b --tunnel-through-iap`: operator access.
- On VM: `sudo systemctl status bumpp-intelligence`; `curl http://127.0.0.1:8080/healthz`.
- Unsigned requests to app routes must return 401, including a forged identity header.
- Public HTTPS without a session must redirect to Google sign-in. Authorized browser session must load the application.
- Verify persistent DB and service survive restart. Never infer provider connectivity from a saved key; validate with an authorized small research run.

Google guidance: [Enable IAP for Compute Engine](https://docs.cloud.google.com/iap/docs/enabling-compute-howto).

## Launch verification (November 24, 2026)

Server active; backend HEALTHY; persistent disk mounted; application restart verified; missing and forged IAP tokens rejected with 401. 57 Python tests and voice interaction tests passed. Hostname DNS is correct; Google-managed HTTPS certificate was still provisioning at the last check. Browser sign-in and a successful cloud provider research run are not yet verified. Provider credentials being present does not prove API credit or model access.

## Sign-in repair and browser verification

The initial deployment omitted the cryptography dependency needed for ES256 IAP tokens. Added `cryptography==46.0.3` and a deployment-venv regression test that exercises real signatures, wrong audiences, expired tokens, invalid issuers and forged tokens. The installer now runs that test before starting the service. After installing the dependency and restarting, the authenticated Chrome session successfully loaded the live Findings dashboard with 4 briefs and 85 pending leads. HTTPS and browser sign-in are now verified. This does not establish successful provider research calls.

## Cloud pilot request limits

Hosted configuration now sets `BUMPP_RESEARCH_DAILY_CALLS=25` and `BUMPP_SOURCE_DAILY_PAGES=25`. Existing usage counters are preserved. Both allowances reset at midnight UTC. These are request ceilings, not currency budgets. The Findings dashboard shows both remaining counts. Whole batches are checked before queue creation; workers check again before retrieving a page. Failed provider attempts still consume an attempt. Local defaults remain five model calls and ten pages unless configured.

New research requests now provide numbered, verbatim source passages. The model selects passage IDs; the server inserts the original source text into the citation. Invalid IDs are rejected, and legacy quote responses still require an exact match. This validates source provenance, not whether a claim is logically supported; editorial review remains necessary.


## Scorecard release — November 28, 2026

Application commit `794d4cf` deployed as `scorecards-20261128`. The current application path is now a symlink to `/opt/bumpp-intelligence/releases/scorecards-20261128`; the previous code is retained at `/opt/bumpp-intelligence/releases/pre-scorecards-20261128`.

Pre-release checks passed:

- All 78 regression tests on the local machine and on the deployment runtime; JavaScript scorecard/voice checks passed locally.
- Real ES256 signature verification and two distinct synthetic reviewer identities through the HTTP boundary, including peer-label blindness, identity attribution and feature-disable preservation. These are isolated integration tests, not two real teammates signing in.
- Consistent production SQLite backup restored into a disposable staging directory, additive migration applied twice, original table rows fingerprinted unchanged, integrity and foreign-key checks passed before and after retention cleanup.
- A final backup was made with the application stopped and no active jobs. All existing research tables and private connection settings remained unchanged after migration.

Seven current brief versions received review groups; one requires two reviewers. The policy selects one position per five-record block, so a partial block need not itself show exactly 20% coverage. No synthetic reviewer labels were inserted into production.

The service and health endpoint are active; the load balancer reports HEALTHY. Public browser navigation redirects to Google sign-in. The IAP policy still grants `domain:houseofblueberry.com` access. A fresh authenticated production scorecard walkthrough by teammates and real microphone transcription remain team-pilot checks; the automation browser did not have an authenticated session. No paid provider call was used for release verification.

Private rollback data is at `/var/lib/bumpp-intelligence/backups/scorecards-20261128-final/`, including the SQLite backup and previous service settings. Treat it as restricted runtime data, not a Git artifact. Keep only for the rollback window and remove after seven days, alongside the disposable staging restore and redundant preflight snapshot. Existing scheduled disk snapshots remain unchanged.

For a feature-only rollback set `BUMPP_SCORECARDS_ENABLED=0` in the private service environment and restart the service; labels remain stored. For code rollback, stop the service, repoint `current` to the retained previous release, and restart. The schema is additive, so do not restore the older database over newer team work. Full database restore is a separate recovery action that must account for any writes after the backup.

## Unified title workspace release — November 28, 2026

Application commit `e6f7c88` is deployed as `workspace-r1-20261128-ready`. The current symlink points to `/opt/bumpp-intelligence/releases/workspace-r1-20261128-ready`; rollback code is retained at `/opt/bumpp-intelligence/releases/workspace-r1-20261128-final`.

This is a code-only release: no published scorecards, labels, research records or private settings were rewritten. A consistent SQLite backup was compared across every table before activation, with no active collection or research jobs. Restricted rollback data is at `/var/lib/bumpp-intelligence/backups/workspace-r1-20261128-ready/`; retain for the rollback window and remove after seven days. Never copy this directory into Git or replace newer team work with the backup as part of a routine code rollback.

All 79 regression tests and both signed-identity tests passed on the deployment runtime before activation. JavaScript checks and isolated desktop/mobile browser exercises passed locally, including a synthetic paired review, draft recovery, explicit voice assignment and shared title links. Browser verification used synthetic data and typed voice transcripts; live microphone accuracy and authenticated team usability still require the team pilot. No paid research requests were made for deployment verification.

Final browser checks also covered older whole-brief comments remaining visible, same-tab shared-title navigation, and delayed loading of the workspace module. The final startup-only patch changed two browser files; package hashes confirmed the backend was identical to the release that passed all 79 regression and two signed-identity checks on the server. Final service health is OK, load-balancer health is HEALTHY, and public HTTPS redirects to Google sign-in. Prior code-only release checkpoints and their restricted backups remain available for the seven-day rollback window; do not restore older data over newer team work.

## Background flashing fix — November 28, 2026

Application commit `5c76277` is active as `workspace-refresh-20261128`. Rollback code remains at `/opt/bumpp-intelligence/releases/workspace-r1-20261128-ready`; a verified consistent backup is at `/var/lib/bumpp-intelligence/backups/workspace-refresh-20261128/` with the same seven-day restricted rollback window.

Polling previously compared SQLite 0/1 flags against context booleans, mistaking unchanged review state for an update every ten seconds. The workspace now compares normalized status fields and never rebuilds the reading view from a timer. Genuine changes show a stable **Load updates** button; explicit loading first saves any unfinished draft. The duplicate active-research polling timer is disabled while in the title workspace.

A regression test reproduced the integer/boolean mismatch before the fix and passes afterward. Browser checks verified unchanged DOM nodes, expanded evidence, title selector and scroll position over two polling cycles, and no replacement after a simulated real team update. Existing scorecard and voice checks passed. Package hashes confirmed backend code was unchanged; no database or private setting was rewritten and no provider request was made.

## Guided review navigation — November 28, 2026

Application commit `8a15655` is deployed as `guided-review-20261128`. The title workspace now uses Read brief → Review questions → Check and submit. Brief sections are individually selectable; review shows one question with its evidence, a question picker and persistent Previous/Next controls. Drafts resume at the first incomplete answer. The final check links to missing answers, comments or tags. Submitted reviews show Results and next steps, the paired-review wait where applicable, and a next-title action. Corrections retain their required reason and recommendation controls; revision controls stay out of the correction flow.

This release changes browser presentation only. Package hashes confirm all backend files match the previously verified release. No schema, scorecard definition, research record, label or private setting was rewritten. Activation checked for active jobs, stopped the service briefly, and verified a consistent backup across all database tables. Restricted rollback backup: `/var/lib/bumpp-intelligence/backups/guided-review-20261128/`; previous code: `/opt/bumpp-intelligence/releases/workspace-refresh-20261128`. Retain the backup for the seven-day rollback window; code rollback must not overwrite newer team data.

JavaScript scorecard, voice and polling regression checks passed. Browser exercises used synthetic local data and covered 13-question submission, No comments and tags, gate skipping, correction reasons and recommendation editing, draft reload, typed voice-note assignment, next-title navigation, desktop/mobile rendering and stable DOM/scroll over two polling cycles. Mocked local context responses covered waiting for a second reviewer and viewing completed team reviews without an own submission. Browser console had no errors. Actual microphone recognition and a fresh authenticated production team walkthrough remain pilot checks; no paid research call was used. The activated service health passed, public HTTPS redirects to sign-in, and the Google Cloud backend reports healthy.


## Quality and learning release — November 28, 2026

Application commit `a3f92c8` is live. The quality dashboard now connects recurring review issues, original lesson proposals with explicit approval/retirement, and filtered quality measures. Model/instruction filters and exports share the completed-review scope. Revised briefs offer an eight-section before/after comparison and recorded-input provenance. Reports are downloaded on demand; there is no new schedule, model training or automatic lesson approval.

All 84 Python regressions and two signed-identity checks passed on the deployment runtime. Four JavaScript suites passed locally. Synthetic browser checks verified comparison (including legacy briefs), issue-linked proposals, explicit approval, retirement persistence, model filtering, desktop/mobile layout and an error-free console. The final comparison-only patch was verified against the staged package; backend files were unchanged from the passing server tests.

Deployment preserved existing team data and settings. Service and traffic-routing checks passed, and public HTTPS returns the expected sign-in redirect. Real team usability, microphone recognition and a provider-backed revision remain pilot checks. No paid research call was used for release verification. Automatic reviewer scheduling, recurring report delivery and the fixed-evidence regression experiment remain separate planned work.


## Review layout alignment — November 28, 2026

Application commit `2fa8f66` adds a persistent title queue and adjacent brief/scorecard panels on wide desktop screens. Reviewers can switch between **Guided review** and **All questions** without replacing their draft. Progress, save state and the current next action sit above the panels. Small screens use the same three-step flow with a collapsible title list. Existing validation, independent-review visibility and versioned labels are unchanged.

Verification passed: 96 application tests, three signed-identity tests, five JavaScript verification suites, and isolated desktop/mobile browser checks. Browser checks covered mode switching, draft recovery after reload, preserved scroll and expanded evidence, required No explanations, suitability skips, submission, correction, the revision handoff, title search and navigation out of the workspace. No paid research request or real team label was used for verification. A consistent backup and restore rehearsal passed before activation; service, database and review-worker checks passed afterward. Public HTTPS continues to redirect unauthenticated visitors to sign-in.

This update covers the title review screen. Further visual alignment of the quality dashboard and scorecard editor remains separate work. Authenticated teammate usability and real microphone transcription still need the team pilot.


## Quality overview and scorecard editor — November 28, 2026

Application commit `6be3a67` simplifies the quality dashboard and scorecard editor. The dashboard opens with compact measures, reviewer shortcuts, searchable submitted reviews, individual answer details, and question-level counts and reason tags. The selected scorecard version is visible in the filter summary. Issues and approved editorial lessons remain separate views; measurement definitions, eligible denominators and paired-review visibility are preserved. Empty selections show unavailable rates rather than fabricated zero-percent results.

The scorecard editor now has a version rail, compact expandable questions, and separate Questions, Definitions, Decisions and Reason tags sections. Save and Publish controls stay visible while scrolling. Tab changes retain unsaved entries, and published versions remain locked. Reordering, draft saving, publication and concurrent-edit validation keep the existing backend rules. No scorecard definition or research record was changed by this deployment.

Verification passed: 96 application tests, three signed-identity checks, all five JavaScript suites including new metric-display regressions, and isolated desktop/mobile browser exercises. Browser checks covered reviewer/version filters, table search and review details, empty and populated dashboards, cross-tab draft persistence, reload, reordering, unsaved-navigation protection, publication and old-version preservation, validation recovery and persistent save controls. The production backup/restore rehearsal, service health, database integrity and review-worker checks passed. No synthetic labels or scorecard versions were imported into production, and no paid research request was used for verification. Authenticated teammate usability and real microphone transcription remain pilot checks.

## Reviewer consistency release — November 28, 2026

Application commit `cc86b1f` adds **Quality dashboard → Reviewer consistency**: question-focused comparison of completed independent reviews, original comments beside each other, separate recommendation differences and a direct path back to the brief for reconciliation. Advanced agreement details keep scorecard versions, questions and reviewer pairs separate, and explicitly withhold kappa for insufficient or constant-answer samples.

Verification: 105 Python tests passed locally and on the staged server; three signed-identity checks, five JavaScript suites and isolated desktop/mobile walkthroughs passed. The database restore rehearsal preserved existing tables and settings. After activation, the application and database checks passed, the review worker and load balancer were healthy, and public HTTPS returned the sign-in redirect. No synthetic reviews were imported and no paid research requests were made. Real team feedback is still needed to assess usability and reviewer consistency.

## Research follow-ups release — November 29, 2026

Application commit `f0b7823` adds follow-up planning from completed brief reviews and **Team & reports → Research follow-ups**. Plans have an evidence question, owner, editable date, outcome and attributed history. The queue supports due/personal/closed filters, rescheduling, completion, cancellation and reopening; mobile rows become readable cards. Scheduling never starts collection or model calls.

The additive schema was rehearsed twice on a private restore and applied after a verified backup, preserving existing research and settings. Validation passed: 113 Python regressions locally and on the server, three signed-identity checks, five JavaScript suites, and isolated desktop/mobile workflow checks. After activation, application/database checks, the review worker and load balancer were healthy; public HTTPS returned the sign-in redirect. No synthetic plans or reviews were imported into production and no paid research was run.


## Reference titles and discovery coverage release — November 29, 2026

Application commit `e4245e8` adds **Quality dashboard → Discovery coverage**. Teams can curate independent reference titles, freeze a feed/date window, review exact and alternate-URL matches, confirm missing titles and finalize reference-set recall. Checks retain a fixed denominator and distinguish unchecked or expired evidence from confirmed misses. Copying a list supports another period without changing the earlier result. Collection and model requests are not started by this workflow.

The additive schema passed a fresh production restore rehearsal and repeated initialization, preserving all 47 pre-existing tables and settings. A verified backup preceded activation. Validation passed: 124 application tests locally and on the server, three signed-identity checks, six JavaScript suites and isolated desktop/mobile browser checks. Post-release service, database, review-worker and load-balancer checks passed; public HTTPS returned the expected Google sign-in redirect. Existing research was preserved, and no synthetic references, reviews or paid research were added to production. Actual team curation and usability testing remain the next step.


## Title research spending decisions release — November 29, 2026

Application commit `4d13dd7` adds explicit, reversible spending decisions in the title workspace and alongside completed scorecards. A saved hold blocks paid title research, revisions and comparison generation before requests are consumed. Reasons, authenticated actors, review context and changes remain visible; unfinished reviews stay private. Allowing internal reference research does not start a run or approve audience-facing use. General source collection remains separate. Automatic suitability rules still require an agreed rubric.

Validation passed: 133 application tests locally and on the staged server, three signed-identity checks, six JavaScript suites and isolated desktop/mobile browser checks. A fresh restore rehearsal preserved all 50 existing tables and settings through repeated initialization, with retention integrity verified. A verified backup preceded activation. The application, database, review worker and load balancer are healthy; unauthenticated HTTPS returns the expected sign-in redirect. No synthetic production records or paid research requests were created.


## Deeper evidence collection release — November 29, 2026

Application commit `97c4c37` is deployed as `evidence-20261129`. **Title workspace → Research deeper** and the small-batch depth selector collect bounded supporting evidence for A24 and WEBTOON title briefs. Trend evidence shows a validated fourteen-day English Wikipedia article-attention series when the work matches. Story angle adds cited scene moments, creative interpretations, original research applications, alternative explanations and disconfirming tests from public scene reports or a supplied transcript excerpt. Source URLs, retrieval times, coverage and missing data remain visible. No audiovisual inspection, demographic validation, automatic research schedule, lesson approval or production authorization is implied.

Deep-brief revisions repeat bounded deeper collection. Supplied transcript inputs are stored privately outside run-status responses and removed after completion, failure or restart; collected evidence follows existing retention. Spending holds, unfinished-review guards and shared daily limits remain enforced. The additive `research_inputs` table passed a fresh restore rehearsal and repeat initialization, preserving all 52 pre-existing tables and settings. Activation made and verified a private backup at `/var/lib/bumpp-intelligence/backups/evidence-20261129`; previous code remains `spending-20261129`. Preserve newer team work during any rollback.

Validation passed: 145 application tests locally and on the server, three signed-identity checks, seven JavaScript suites, and isolated desktop/mobile browser exercises. Browser checks covered dated measurements, source passages, scene notes, transcript form submission/error recovery, batch-depth selection, and pending-review protection. A bounded live OpenAI/Firecrawl/Wikimedia check on a public title completed with four page requests, two searches, one attention request and one model call, charged against existing live daily limits. It returned measured attention, two scene reports and two cited scene insights. No test title, brief or label was inserted into production; the disposable private result was removed afterward. Inspection found compound claims exceeding their selected passage, prompting stricter atomic-claim and attribution instructions. Semantic support and creative usefulness still require the team’s scorecard review; this is a pipeline verification, not an evaluation pass rate.

The final post-test changes were browser wording/eligibility display and the research instruction clarification; backend hashes matched the passing staged tests. Application, database and review-worker checks passed after activation. Existing 97 candidates, 10 brief versions and the published scorecard were preserved. Public HTTPS redirects to Google sign-in.


## Scene specificity and watched-show direction — November 29, 2026

Application commit `2c816bd` is live as `scene-feedback-20261129`. The research instruction now asks for one documented scene beat with participants, desire, turn and unresolved consequence (or explicit missing information), applications to watched serialized shows rather than branching games, and a proposed viewer comparison with a genuinely disconfirming outcome. Creative-reference value, dated attention and demonstrated audience demand remain separate judgments.

This is an instruction/documentation update. Hash checks confirmed backend and browser files match the previously verified release; 35 targeted researcher and evidence tests passed. Activation preserved existing records after a verified private backup. Service, database, review worker and load balancer checks passed; public HTTPS redirects to sign-in. The previous release is `evidence-20261129`, with the new restricted backup at `/var/lib/bumpp-intelligence/backups/scene-feedback-20261129`.

An explicitly requested production research run completed using the saved provider connections and ordinary limits, saving a new cited draft with collected attention, three scene notes and a pinned scorecard requiring two independent reviewers. No review labels or approvals were created. Inspection still found unsupported suitability reasoning, clauses outside selected citations, incomplete scene specificity and a supporting outcome mislabeled as disconfirming. These are quality limitations for human review, not an evaluation pass; assistant QA comments accompany the draft. The instruction change does not establish a measured improvement or retrain the model.


## Citation, suitability and research-test checks — November 30, 2026

Application commit `b898307` is live as `quality-gate6-20261130`. Deeper research selects factual observations and scene moments from indexed source excerpts; the server supplies the source wording and provenance. Creative interpretations remain hypotheses. Suitability stays unverified without an approved rubric and sufficient inspection. Each proposed viewer comparison has explicit A/B conditions and consistent continuation-interest measures, supporting outcomes and weakening outcomes.

A separate model audit checks citations, suitability, scene specificity, show fit and test direction. It requires coverage of every claim and proposed test, allows one bounded correction, and rejects incomplete or failing results before saving a brief. Strict response schemas and deterministic excerpt binding address failures that instruction-only and initial model audits missed during direct QA. These checks are not human approval or a measured evaluation pass rate. Research uses ordinary shared budgets; it does not retrain the model or approve production.

Unstarted review versions can be explicitly withdrawn with attributed reasons while retaining briefs and feedback. Versions with assignments, drafts or submissions cannot be withdrawn this way. An internal retry can reuse matching deep evidence collected within 24 hours, preserving its original timestamps and all model-spending guards. No collection limit was reset. The requested production rerun completed, saving a new AI draft with two source-grounded scene insights, conservative suitability and explicit tests. Earlier drafts and assistant QA comments remain available; no team reviews or approvals were fabricated.

Validation passed: 160 application tests locally and on the staged server, three signed-identity checks and seven JavaScript suites. A restore rehearsal and repeated initialization preserved all 54 existing tables and settings. A fresh verified backup preceded activation at `/var/lib/bumpp-intelligence/backups/quality-gate6-20261130`. Service, database and review-worker checks passed. Temporary private model diagnostic copies were removed after inspection; durable run checks and saved research remain. Team review still needs to assess creative usefulness, evidence limitations and the practical design of proposed viewer tests.


## Interface alignment — November 30, 2026

Application commit `e48592a` is live as `interface-alignment-20261130`. Navigation now exposes Discovery inbox (the unified title workspace), Evals and Scorecards, with advanced team and collection tools grouped separately. The desktop title queue, compact brief and scorecard are adjacent; research/spending/history controls are expandable. All questions is the wide-screen default for new visitors, with remembered layout choices and guided mobile review. Published decision labels and meanings appear as selectable cards; disabled submission explains missing requirements. Long saved text, citations, measurements, scene insights and research tests remain accessible through explicit expanders. This does not rewrite prior briefs to a fixed word count, change evaluation denominators or implement an automatic suitability spending policy.

Verification passed: 160 application regressions and three signed-identity checks on the staged server, seven JavaScript suites locally, and isolated browser checks of desktop/mobile navigation, No feedback and gate skips, saved-draft reload, decision requirements, submission, voice-feedback entry, editor tabs and Evals layout. No browser console errors or horizontal page overflow were found in those checks. Actual microphone transcription was not exercised. A restore rehearsal preserved all 54 tables; a fresh verified backup preceded activation at `/var/lib/bumpp-intelligence/backups/interface-alignment-20261130`. All 98 titles and 13 brief versions were preserved; no synthetic reviews were imported or paid research launched. The previous application release is `quality-gate6-20261130`.

# Intelligence implementation status

Updated November 28, 2026 from repository inspection. The [workbench](../../intelligence/README.md) now contains title research, versioned findings, team-hosting support and editorial feedback. This is a code-capability inventory, not a fresh check of production availability or connected-provider health. Episode production remains inactive.

| Capability | Status | Boundary |
| --- | --- | --- |
| Synthetic demo and browser review desk | Implemented | Fixture data is not research evidence |
| SQLite observations, notes, decisions and findings | Implemented | Runtime data excluded from Git; live records have retention and deletion rules |
| Editable feeds and sources, framework separation | Implemented | Saving a source does not activate a collector |
| F02 / F04 / F07 YouTube adapter | Implemented | Connection health and canonical account IDs require runtime verification |
| Website capture and A24 / WEBTOON title extraction | Implemented | Bounded page text and listings; no audiovisual or episode inspection |
| Automatic title research | Implemented | Claude/OpenAI, single-title or bounded batch, cited drafts, usage limits and explicit retries |
| Citation validation | Implemented | Referenced passages must exist in retrieved evidence; this does not prove claims are true or entailed |
| Versioned briefs, accept/dismiss and revision | Implemented | Immutable versions and stale-edit checks; accepting does not launch production |
| Section feedback and whole-brief voice comments | Implemented | Browser dictation support varies; users review proposed assignments before saving |
| Lasting editorial lessons | Implemented | Approved feed-scoped lessons enter research context; no automatic fine-tuning or framework replacement |
| Structured research scorecards and Evals | Deployed November 28 | Version-pinned labels, completed-group metrics, filtered CSV; deployed for team pilot |
| Research follow-up plans | Deployed November 29 | Manual evidence question, owner and recheck date after completed reviews; no paid schedule |
| Modular scorecard builder | Deployed November 28 | All authenticated team members may publish immutable versions; stale edits rejected |
| Two-reviewer evaluation | Deployed November 28 | One selected brief per block of five requires two distinct reviewers; self-claim, verified hosted identity, blind pending labels |
| Daily / weekly Markdown digests | Implemented | Separate from per-title research briefs and the proposed evaluation dashboard |
| Foreground daily worker | Implemented | Runnable process does not establish an active hosted schedule |
| Dedicated Google Cloud deployment support | Implemented | IAP verification and deployment scripts exist; current server health not rechecked in this update |
| Background research queue | Implemented with limits | Persisted run state, in-process worker, interrupted-job recovery; no automatic paid restart |
| Other platform collectors and first-party performance ingestion | Incomplete / planned | Current title-page collection does not establish all-feed coverage |
| A3–A7 creative / production / release capabilities | Planned, inactive | No automated episodes, production assets, publishing or audience tests |

## How this relates to the existing specs

The static feed registry, authority panel and agent contracts remain design documents. Their initial connector labels are not a live connection inventory. Use runtime settings and run history to establish collection state. Miro shows the target workflow; this document distinguishes implemented code from planned work.

The [research scorecard plan](RESEARCH_SCORECARD_PLAN.md) describes the research-quality release. Its first local implementation adds compact cited briefs, shared labels, editable scorecards and evaluation metrics while reusing existing comments and revisions. It separates research quality from the creative selection of a title. The older three opportunity assessments are not substitutes for this research-quality evaluation.

The earlier design's velocity and metric-derived trend scoring are **disabled for standard YouTube API data**. The prototype stores and displays dated source counters; it does not compute derived growth metrics. Independent editorial assessments require usable evidence and human judgment. A reviewer checkbox does not itself establish data rights. New ranking capability requires an appropriate source/access basis before implementation. Details and [official policy sources](https://developers.google.com/youtube/terms/developer-policies) are linked in the workbench README.

The proposed 16–19 target and five behavioral cohorts remain strategic hypotheses. Neither synthetic demo results nor AI review constitute audience validation. TEST and DEVELOP_PILOT are recorded recommendations, with execution_authorized=false. Rights, age safety, production budgets and explicit development authorization remain separate gates.

## Verification and team pilot

The November 28 implementation adds the scorecard schema, compact brief renderer, Review briefs, Evals and Scorecards screens, and explicit revisions using submitted labels. Existing findings remain authoritative. Application commit `794d4cf` was deployed to the dedicated production server after a restored-database rehearsal; existing research and settings were preserved.

Validation: 78 Python tests pass, including concurrent publishing/submission, blind paired reviews, a hand-counted metrics fixture, correction history, retention cascades and revision provenance. JavaScript scorecard and existing voice interaction checks pass. An isolated browser walkthrough verified gate validation, draft persistence, publication/version pinning, corrections, Evals and whole-brief comment assignment. Desktop and mobile layouts were checked; actual microphone recognition still requires a user/device test.

Deployment checks passed on November 28: restored database migrated twice without changing existing research; 78 tests passed on the server runtime; signed synthetic identities verified paired review and feature rollback; service and load balancer are healthy. Public access redirects to Google sign-in, and domain-wide team access remains enabled. See [release record](../../deploy/gcp/README.md#scorecard-release--november-28-2026).

The team pilot should now verify two real Google accounts reviewing a paired brief, microphone dictation on the team's browsers, and one explicit provider-backed revision within the existing budget. Release tests used synthetic identities/provider responses; no paid research call or real two-person production review was performed.

The team-operations release below adds reviewer-roster allocation, in-app weekly summaries and a frozen 20-packet comparison runner. Automated suitability-based spending rules remain unimplemented. Evals already expose model/prompt provenance on returned rows; they do not establish causal improvement or audience appeal. Approved editorial lessons remain a separate human decision, not automatic model training.

## Quality and learning stage — November 28, 2026

The quality dashboard now connects three views: **Review findings → Improve future briefs → Measure quality**. Completed scorecards produce the top three tagged issues, ranked by distinct affected brief versions, with exact reviewer comments and links to the evaluated version. The default seven-day summary can be filtered and downloaded on demand; it is not a scheduled delivery. Pending paired reviews remain hidden from aggregate reports.

Model and research-instruction filters apply consistently to counts, examples and CSV export. Cohorts show provider/model, prompt hash, brief and submission counts, and discussion-readiness denominators. Different title/evidence/reviewer groups are observational comparisons, not controlled improvement claims.

An issue can seed an original, feed-scoped lesson proposal with its source scorecard IDs, intended effect, success check and author. Explicit approval and retirement record reasons and history. Only the existing bounded approved-lesson context reaches subsequent research; proposals do not change prompts, creative frameworks or old briefs. Lesson cards show recorded use in retained brief versions. Before/after comparison shows exact wording by section, original citations and whether evidence records match; the brief also shows recorded feedback, lesson and instruction inputs.

No new schema or paid calls are required. Verification: 84 Python regressions, two signed-identity checks, four JavaScript suites, and isolated desktop/mobile browser checks of comparison, filtered cohorts, proposal, approval, retirement and persistence. All browser data was synthetic. Real team sign-in, microphone recognition and a provider-backed revision remain pilot checks. The subsequent team-operations release below covers the comparison runner, reviewer allocation and recurring in-app reports. Outbound report delivery is not enabled.


## Team operations and comparison stage — November 28, 2026

Deployed for team testing: **Team & reports** with active/paused roster, balanced empty-place assignment, per-person workload caps, due/overdue queue, optional automatic allocation and optional weekly in-app aggregate summaries. Existing claims and the 20% paired-review selection are preserved. Reports link to retained submissions, expire with them and can be downloaded. Settings and worker status are visible; no emails or paid work are scheduled.

**Improvement tests** adds frozen-evidence current/proposed instruction comparisons. A 1–20 title rehearsal cannot change production instructions. A decision test freezes 20 distinct title packets, model/provider, context, scorecard, target and acceptance criteria before generation. Five hidden holdouts and per-title randomized A/B outputs support independent labels. Generation is explicit, one pair at a time, within the existing shared request allowance. The author cannot label a decision test, and the two outputs for each title need different reviewers. Failed attempts retain their usage/provenance; no automatic retry occurs.

After all 40 reviews, results disclose Yes counts and eligible denominators. Adoption requires the predeclared target gain and no regression on any mapped metric overall or in the holdout. It is explicit, feed-scoped, reversible and blocked if the production baseline/model changed. Comparison outputs remain separate from normal findings and evaluations. Source expiry deletes linked context, outputs and review text. Original instruction history is retained separately from source evidence.

Verification: 96 Python regressions, three signed-identity checks, five JavaScript suites, and isolated browser checks of roster, reports, comparison setup, draft persistence, immutable submission and desktop/mobile layout. These use synthetic data/provider responses. No real reviews or paid comparison outputs were created. Application commit `c579abc` was activated after a restored-database rehearsal preserved every existing table and setting. The same 96 regressions and three signed-identity checks passed on the server runtime. Service health, public Google sign-in redirect and load-balancer health passed after activation. Automatic allocation and weekly reports remain off until configured; no test fixtures were imported into production.

The remaining team pilot covers actual Google accounts, microphone recognition and an explicitly requested provider-backed revision or rehearsal. Broader source monitoring, scene-level inspection, audience validation and content production are not delivered by this release. The maturity rubric and any future suitability-based spending rule still need an editorial decision.

## Reviewer consistency — November 28, 2026

Adds a focused Quality dashboard view for differences between completed independent reviewers: question filtering, paginated brief list, original answers/comments side by side, and links to the exact brief for reconciliation or to the scorecard editor for clearer guidance. Recommendations remain separate from research-quality answers. No labels or editorial lessons change automatically.

Agreement follows the same version/feed/date/model/reviewer filters as Evals. Both submissions must be included. Incomplete, non-independent and invalid pairs are counted separately; N/A/skipped comparisons are excluded from Yes/No measures. Optional kappa details require the same two identified reviewers, the same question/version, 20 comparable labels and nonconstant answer distributions. The minimum alone does not establish reliability. Recall still requires a maintained reference set and a defined discovery-coverage denominator.

Verification: 105 Python regressions and five JavaScript suites passed. Isolated desktop/mobile checks covered original comments, question/reviewer filters, empty/small-sample states, reconciliation links and the editor link. No paid model requests or synthetic production reviews were created. Actual team calibration remains a pilot activity.

## Research follow-ups — November 29, 2026

Adds a manual follow-up plan after completed reviews and a focused **Team & reports → Research follow-ups** queue. Plans retain the original brief version, evidence question, owner, UTC due date and attributed change history. Due/personal/closed filters, rescheduling, completion, cancellation and explicit reopening are supported. A newer brief is linked separately; it never replaces the plan's original context.

This addresses revisiting promising research without activating paid monitoring. The suggested 14-day interval is editable and bounded by evidence retention. One open plan per title, request replay protection, stale-edit rejection, authenticated attribution and deletion cascades are enforced on the server. Paired reviews must finish before a plan can be created. No automatic research eligibility or suitability-based spending rule is introduced.

Validation: 113 Python regressions and five JavaScript suites passed, including concurrent creation, required outcomes, idempotency, privacy, owner restrictions, original-version linkage and retention. Isolated desktop/mobile checks covered scheduling, due filters, rescheduling across reload, history, completion, cancellation, reopening and brief navigation. The prototype's reference-set/recall workflow, deeper evidence collection and real-team usability pilot remain outstanding.

## Reference titles and discovery coverage — November 29, 2026

Adds **Quality dashboard → Discovery coverage** with independently curated reference lists, inclusion/provenance notes, one-feed completed UTC windows, draft editing and frozen checks. Exact title URLs match automatically; aliases require a linked discovery observation and explanation. One-to-one matching, confirmed misses and unchecked titles are separate. Finalization requires all titles checked and an explicit collection-coverage note. The denominator is the entire frozen reference list; partial checks and empty collections never produce a measured zero.

Results show counts, recall and a searchable/paginated missing-title list. Final checks are immutable and can be copied for another period. Evidence deletion/expiry invalidates the whole result and removes derived annotations while retaining the original curated definition. The feature uses retained records only, with no paid requests or automatic configuration changes. It measures retrospective reference-set coverage, not market-wide or unbiased recall. The team still needs to assemble a real independent shortlist and confirm source coverage.

Validation: 124 Python regressions, six JavaScript suites and three signed-identity checks pass. A disposable local restore preserved all 47 pre-existing tables through repeated initialization and passed retention-integrity checks. Isolated desktop/mobile browser checks covered list creation, exact and manual matches, confirmed misses, the hand-counted 2/3 result, reload persistence, copying, filters and mobile forms. No real reference titles, paid research or synthetic production data were created. Application commit `e4245e8` is deployed. A fresh production restore rehearsal preserved all existing tables and settings; the 124 application tests and three signed-identity checks also passed on the server runtime. After activation, service, database, review-worker and load-balancer checks passed, and public HTTPS returned the expected sign-in redirect. No synthetic records were imported into production.

## Title research spending decisions — November 29, 2026

Adds explicit **Pause paid research** / **Allow internal reference research** controls in the title workspace and beside completed reviews. The dialog shows completed gate-failure counts without revealing incomplete peer labels, requires an original reason and records the authenticated actor, time and brief-version context. Pause status is visible in the queue, has a dedicated filter and disables selection in the research batch picker. It does not prevent reading or reviewing an existing brief.

Normal research, revisions and frozen-evidence comparisons enforce holds before paid work, with worker rechecks. A mixed research batch fails preflight as a whole. Active batches and unfinished reviews block changes to spending decisions; stale observation/brief/revision tokens are rejected. Records cascade with the retained observation and candidate. No mature-label classifier, automatic gate-to-blacklist rule, collector shutdown or production authorization is introduced. Automatic suitability-based spending still awaits the team's maturity rubric; general source discovery remains separate.

Validation: 133 Python regressions, six JavaScript suites and three signed-identity checks passed. Synthetic browser checks covered unfinished-review privacy, completed gate context, pause/save/reload, paused filters, disabled batch selection and revision, reversing a pause and attributed history. Desktop and mobile forms were inspected; browser console reported no errors. No paid requests or production test records were created. Application commit `4d13dd7` is deployed. A fresh production restore rehearsal preserved all 50 pre-existing tables and settings; 133 application tests and three signed-identity checks also passed on the server. A verified backup preceded activation. Service, database, review-worker and load-balancer checks passed, and public HTTPS returned the expected sign-in redirect. Existing records were preserved; no synthetic decisions or paid research were added to production.

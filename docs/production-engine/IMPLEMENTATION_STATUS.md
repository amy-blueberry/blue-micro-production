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

Remaining planned work: automatic reviewer-roster allocation, scheduled weekly improvement summaries, a frozen 20-packet regression runner, and any automated suitability-based spending rule. Evals already expose model/prompt provenance on returned rows; they do not establish causal improvement or audience appeal. Approved editorial lessons remain a separate human decision, not automatic model training.

## Quality and learning stage — November 28, 2026

The quality dashboard now connects three views: **Review findings → Improve future briefs → Measure quality**. Completed scorecards produce the top three tagged issues, ranked by distinct affected brief versions, with exact reviewer comments and links to the evaluated version. The default seven-day summary can be filtered and downloaded on demand; it is not a scheduled delivery. Pending paired reviews remain hidden from aggregate reports.

Model and research-instruction filters apply consistently to counts, examples and CSV export. Cohorts show provider/model, prompt hash, brief and submission counts, and discussion-readiness denominators. Different title/evidence/reviewer groups are observational comparisons, not controlled improvement claims.

An issue can seed an original, feed-scoped lesson proposal with its source scorecard IDs, intended effect, success check and author. Explicit approval and retirement record reasons and history. Only the existing bounded approved-lesson context reaches subsequent research; proposals do not change prompts, creative frameworks or old briefs. Lesson cards show recorded use in retained brief versions. Before/after comparison shows exact wording by section, original citations and whether evidence records match; the brief also shows recorded feedback, lesson and instruction inputs.

No new schema or paid calls are required. Verification: 84 Python regressions, two signed-identity checks, four JavaScript suites, and isolated desktop/mobile browser checks of comparison, filtered cohorts, proposal, approval, retirement and persistence. All browser data was synthetic. Real team sign-in, microphone recognition and a provider-backed revision remain pilot checks. The frozen 20-packet baseline/candidate runner, automatic reviewer scheduling and recurring report delivery remain separate planned work.

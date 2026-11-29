# Research scorecard implementation plan

November 28, 2026. Design baseline. The first implementation is deployed for team testing; see [implementation status](IMPLEMENTATION_STATUS.md) for delivered scope and remaining rollout work. This document retains the broader target, including items not yet built.

The next release should turn the team's review of research briefs into consistent, measurable feedback. A reviewer reads a short cited brief, answers a shared scorecard, adds written or voice notes where needed, and submits. The agent can then revise that exact brief; recurring errors can inform separately reviewed changes to research instructions and editorial memory.

The creative objective stays central: identify a specific story mechanism worth investigating for Bumpp, explain the evidence, and state what would need testing. Research quality, creative promise and demonstrated audience response are different outcomes. A scorecard measures the first two as human judgments; it cannot establish the third.

## Confirmed choices and proposed refinements

The user confirmed these release choices on November 28:

- Two different reviewers evaluate 20% of eligible briefs from launch.
- Anyone admitted to the team application may create and publish scorecard versions. There is no additional scorecard-admin role.

Other implementation choices below are recommendations, with changes from the supplied specification called out explicitly.

| Topic | Implementation decision | Why |
| --- | --- | --- |
| Review surfaces | Compact brief and scorecard in Discovery; separate Evals and Scorecards tabs | Keep reading and labelling together; keep measurement and configuration accessible |
| Existing feedback | Retain section comments, whole-brief voice and revision history | Free-form creative direction complements comparable labels |
| Question set | Start with the supplied 13-question research brief v2; preserve its stable question identities | Includes specificity of the story angle, which was absent from the 12-question version |
| Research quality versus selection | Report Q13 as **ready for greenlight discussion**, not general research accuracy; show pursue/promising/drop separately | Correctly rejecting a weak title can be good research |
| Evidence availability | Use `observed`, `searched_not_found`, `not_collected`, `access_blocked` or `not_applicable`, with coverage | “None found” must not imply a search that never happened |
| Short brief | Aim for roughly 150 narrative words, with evidence and detailed notes expandable | Do not truncate provenance or hide contradictory evidence to meet a word target |
| Number of claims | Target 3–5 supported claims; allow fewer with an explicit insufficient-evidence state | A minimum must never cause fabricated filler |
| Corrections after submission | Submitted labels immutable; corrections append an attributed replacement, preserving the prior submission | Protect measurement history while allowing mistakes to be corrected |
| Revision trigger | Enable a deliberate “Revise using labels” after required reviews; no paid revision on every submit | Preserve bounded spending and independent second reviews |
| Suitability | Distinguish reference research from a proposed audience-facing adaptation | A mature reference is not automatically an inappropriate subject of internal research |
| Lasting learning | Propose, evaluate and explicitly approve changes; do not train or rewrite frameworks automatically | A reviewer preference is not an established creative principle |

## What the repository already supports

Code inspected November 28; these are implementation observations, not a new production health check.

| Existing component | Reuse | Work still needed |
| --- | --- | --- |
| `findings.py` | Append-only `finding_versions`, stale-edit checks, agent provenance | Versioned six-block payload and compatibility renderer |
| `research_agent.py` | Claude/OpenAI selection, bounded queue, citations tied to retrieved passages, usage and prompt hashes | Structured brief schema, scorecard feedback input, research eligibility check |
| `editorial.py` | Version-bound comments and approved feed-scoped editorial lessons | Links from submissions to revisions and lesson proposals |
| `static/voice.js` and `static/app.js` | Whole-brief dictation, review of proposed section assignments, save-and-revise | Optional question assignment; reviewed structured labels alongside free-form notes |
| `cloud_auth.py` and `server.py` | Verified hosted identity | Use verified identity for every evaluation and publication; stop relying on typed author names for new evaluation records |
| `store.py` | SQLite transactions, budgets, deletion and live-data expiry | Scorecard tables, assignment records, migrations and retention handling |
| Existing frontend | Discovery, Findings, connections and history | Scorecard panel, Evals, builder, assignment filters and permissions-aware state responses |

Keep Python, SQLite and the current frontend for this release. No new agent framework or model training service is required. The exported prototypes are design references: their sample data and in-page state do not implement persistence, authenticated reviewers, server validation or measured results.

## Brief and reviewer experience

The new brief has a header and six blocks. Every block retains its evidence coverage; title-page inspection must not be presented as watching an episode.

| Block | Required behavior |
| --- | --- |
| Header | Title, publisher, feed, source link, retrieved time, provider/model, confidence, brief version and inspection scope. Missing metadata is explicit, never generated to fill a required field. |
| Suitability | Separate source rating and cited content descriptors from the agent's clear/adaptable/unsuitable/unverified judgment. No rating does not mean suitable. |
| Recommendation | Pursue, promising or drop, plus a reason of at most 25 words. These are research/editorial recommendations, not production authorization. |
| Claims | Numbered factual claims, each linked to an evidence record and server-validated passage. Distinguish publisher assertions from independent verification. |
| Trend evidence | Dated search, video and discussion observations only where actually collected. Include source, units, observation window and availability status. Static catalog inclusion is not trend growth. |
| Story angle | Four short lines: mechanism, possible Bumpp application, alternative angle and what remains unverified. Label creative inference explicitly. |
| Evidence gaps | The specific missing evidence that could change the recommendation. |

The story-angle instructions should ask for a character's desire, a relationship conflict, an escalating choice or reveal, and a reason to return. Require an observed scene or passage before claiming that a mechanism is present. When only a synopsis exists, propose a mechanism to investigate rather than claiming it caused engagement. An original hypothetical application can describe Roblox-relevant stakes without drafting an episode or copying a reference plot.

Place the scorecard beside the brief at widths of at least 1280px and below it on smaller screens. Show the brief version, scorecard version, signed-in reviewer, required reviews and progress. Definitions remain available without leaving the brief. Each question has answer chips, a comment control and optional dictation. A No requires a meaningful comment and at least one allowed error tag. The submit control explains what is missing.

Use stable semantic decision keys `PURSUE`, `PROMISING`, `DROP`; labels and definitions can be edited. A gate explicitly targets `DROP`, rather than whichever option happens to be last after a UI edit. Gate No makes later questions skipped on the server, excludes them from required progress, and preserves the distinction between skipped, unanswered and N/A. Clearing that gate clears its downstream skipped state and requires fresh answers; hidden earlier answers must not silently submit.

Existing action values remain intact. A compatibility renderer may describe `INVESTIGATE` as pursue further research, `WATCH` as promising and `REJECT` as drop, but must retain the original action and rationale. `PROPOSE_TEST` stays a separately identified test proposal; it is not silently collapsed into a production decision. New labels record the new recommendation keys alongside, rather than rewriting, historical actions.

The standard question groups cover suitability, source quality, cited claims, recommendation, story relevance and format, writer-ready specificity, evidence gaps and discussion readiness. Only questions configured for N/A allow that answer. Do not add a numeric composite “viral score.”

**Voice flow:** talk through the brief → review proposed question/section assignments → choose or confirm answer chips and tags → save labels. Voice text may suggest assignments, but must not silently choose a negative label or approve a factual claim. Preserve the original reviewed wording in the submitted comment; do not retain raw audio by default. Keep existing whole-brief comments for notes that do not fit a question.

With two assigned reviewers, hide the other reviewer's answers and comments until both submit. This includes legacy comments exposed elsewhere in app state, not just the scorecard panel. Reviewers can inspect the same source evidence. If a reviewer already authored a revision or saw prior feedback, record that exposure and exclude the pair from the independent-agreement cohort.

After the last required review, show agreement and differences. Agreeing comments can support a new brief version; conflicting directions require an explicit reconciliation note. A first reviewer can save feedback immediately but cannot trigger a revision that replaces the assigned brief before the second reviewer finishes. An explicit skip/reassignment remains an audited exception.

## Editable scorecards and version rules

Build the Scorecards tab as a form editor for questions, sections, helper text, definitions, answer options, gates, metric mappings, decision labels and root-cause tags. Users can add, remove and reorder questions without editing code. Preserve stable keys when changing display copy; retired keys remain readable in history.

Allow at most one draft and one live version per scorecard. Publishing atomically retires the previous live version and activates the draft. Live and retired content is immutable. Concurrent draft edits use a revision token; concurrent publish attempts cannot leave two live versions. Record the verified publisher, time and change note. Reverting means publishing a new version cloned from an earlier one.

For initial unassigned reviews, pin the live scorecard on opening. For assigned reviews, pin one scorecard version when the assignment group is created, so both reviewers assess the same questions. Publishing a new scorecard does not replace an open or assigned review. A superseded brief remains readable and labelable under its assignment; new versions receive new assignments.

Publish validation checks required text, valid answer options, unique question keys and metric keys, valid tags and a valid gate decision. If a metric question is removed, display that metric as unavailable for the new version. Never silently redirect it by question position. Metrics use keys such as `claims_supported`, `story_relevance`, `story_format`, `suitability_label` and `overall_pass`; presentation language need not expose those keys to reviewers.

## Data and API changes

Extend the existing finding version as the canonical evaluated brief. The existing `briefs` table stores daily/weekly digests and must not be repurposed for per-title evaluation.

| Record | Fields and invariants |
| --- | --- |
| Finding payload | Add `schema_version`, six structured blocks and evidence references. Retain current ID, candidate ID, version, provenance and original payload history. |
| Scorecard | ID, name, applies-to, creator and timestamps. Only discovery briefs in the first release. |
| Scorecard version | Parent ID, version number, state, revision token, definitions, decisions, tags, publication identity/time and change note. |
| Question | Version ID, stable key, order, section, wording, helper, answer options, gate target and optional metric key. |
| Assignment group | Exact finding ID, pinned scorecard version, required reviewer count, sampling policy/seed, eligibility cohort and state. |
| Assignment | Group ID, verified reviewer ID, assignment time, exposure flag, replacement/cancellation history. Different identities for paired reviews. |
| Submission | Assignment, exact finding ID, scorecard version, verified reviewer, decision, gate state, derived readiness result and timestamp. One current submission per reviewer/finding, with immutable supersession history. |
| Answer | Submission and question IDs, yes/no/na/skipped, comment and permitted tag IDs. Complete canonical answers computed server-side. |
| Revision link | Input submission IDs, reconciliation note, base finding ID, revision run and resulting finding ID. |
| Audit event | Publication, reassignment, replacement, eligibility override and learning-change decisions with actor and time. |

Use server-derived identity; a client-supplied email cannot act for another reviewer. In local development, explicitly marked fixture identities can test multi-reviewer behavior but cannot contribute to live metrics. Any authenticated team member can publish; unauthenticated requests cannot. Do not expand access beyond the currently admitted team as part of this feature.

Proposed routes, following the existing API style:

- `GET /api/scorecards` and `POST /api/scorecards/create`, `/draft`, `/publish` for definitions and immutable versions.
- `GET /api/evaluations/context?finding_id=…` to return the caller's assignment, pinned questions, permitted evidence and own saved draft.
- `POST /api/evaluations/draft`, `/submit`, `/correct`, `/reassign` for reviewed labels and audited changes.
- `GET /api/evals` and `/api/evals/export` for filtered aggregate results and authorized detail.
- `POST /api/evaluations/revise` to snapshot completed labels and explicitly enqueue one revision, using the existing worker.

Draft labels autosave per reviewer and finding; refresh must not lose work. Submit validates all rules in a single transaction and accepts an idempotency key. Incorrect versions, unknown tags, forged skips or another reviewer's assignment are rejected. Two simultaneous submissions or double-clicks must not create duplicate labels or paid model calls.

Saving valid labels must succeed even if a model budget is exhausted. For “Save and revise,” commit labels first, then attempt the idempotent revision request. If preflight fails, show “Labels saved; revision not started” with the reason and a retry action. This deliberately differs from the existing all-or-nothing free-form comment/revision action and avoids losing completed evaluations when a provider is unavailable.

## Double review and measurement

Use deterministic random selection within blocks of five newly eligible brief versions: one gets two distinct reviewers and four get one. Persist selection before labels exist. Across complete blocks this is exactly 20%; display actual coverage for partial blocks and small feed samples rather than claiming every slice is 20%. Do not pick pairs based on favorable results. Assign from the active team roster, rotate workload and show an awaiting-reviewer state if two eligible people are unavailable.

Keep scorecard version mandatory in Evals. Filter by feed, reviewer and submission date; also expose model and prompt version for improvement comparisons. Show counts and denominators, not just percentages. Exclude superseded submissions from the current view but retain a historical view. Brief revisions are separate evaluation units and should not be mistaken for additional unique titles.

| Dashboard measure | Calculation and interpretation |
| --- | --- |
| Submissions / briefs / titles | Separate submission count, distinct finding-version count and distinct candidate count. Double review must not inflate the last two. |
| Ready for discussion | Q13 Yes / submissions that answered Q13 yes or no. Gate-skipped Q13 is not a research-quality failure. Show gated submissions separately. |
| Creative fit | Both relevance and format Yes / submissions answering both questions yes or no. This is reviewer-assessed fit, not measured market precision. |
| Supported-claims rate | Yes on the claims question / submissions answering that question yes or no. This is a brief-level judgment, not a count of individually verified claims. |
| Suitability disagreement with brief | No on the suitability-label question / submissions answering it yes or no. Includes mislabelling in either direction; not a measured harmful-content miss rate. |
| Gate and recommendation outcomes | Count/rate of reached gate failures and pursue/promising/drop, separately from research quality. |
| Question distributions | Yes, no, N/A, skipped and pending counts with appropriate eligible denominators. |
| Error tags | Failed-answer occurrences and distinct affected briefs per tag. Use affected briefs to prioritize recurring issues without overweighting verbose reviewers. |
| Reviewer agreement | Equal answers / comparable jointly answered questions within independent paired reviews of the same finding and scorecard versions. Exclude skipped answers; show both-N/A and eligibility counts separately. |

For multiple reviewers, present submission-level metrics explicitly and an adjudicated brief-level view where available; do not count two agreeing labels as two independent content discoveries. When a reviewer filter is applied, show that it affects individual ratings, while agreement requires complete eligible pairs. Specify date filtering for agreement as both submissions within the chosen period; report excluded incomplete pairs.

Do not automatically replace percent agreement with Cohen's kappa at 20 pairs. Keep agreement visible; introduce a separate kappa view only for a valid same-question, same-version, identifiable-rater cohort with enough paired labels and nondegenerate marginal distributions. A count threshold alone does not prove reliability. Defer recall until a maintained gold set and discovery coverage denominator exist.

CSV uses the same filters and one row per answer, with brief version, scorecard version, reviewer, answer, tags and comments. Escape spreadsheet formulas and preserve Unicode and multiline comments. Preview exactly which records will be exported.

## How labels improve subsequent research

1. **Brief revision:** gather all required labels, resolve contradictory directions, and revise the same evidence-bound brief into a new version. Preserve the old brief, labels and revision rationale. The new brief returns to the labelling queue.
2. **Recurring error review:** produce a weekly report of the three most frequent error categories, example failures, affected-brief counts and proposed prompt, retrieval or editorial-memory changes. This report does not automatically change production behavior.
3. **Versioned improvement:** record the proposed change, intended effect, owner and source labels. Keep factual corrections attached to their evidence. Preferences and hypotheses enter existing editorial memory only after explicit approval; persistent frameworks remain separately versioned.
4. **Regression evaluation:** compare a baseline and candidate change on the same fixed 20 eligible evidence packets, with a frozen scorecard and independent human labels. Keep a separate holdout from examples used to tune the change. Record provider/model, prompt hash, evidence hash, lesson IDs, failures, usage and cost. Do not compare changing live pages as though only the prompt changed.
5. **Release or reject:** accept a change only if its targeted errors improve without unacceptable regressions. Predeclare the criteria before running. Show which lessons and prompt version influenced each later brief. Keep rollback available.

A 20-case baseline plus a 20-case candidate requires 40 model calls, before retries or source refreshes. Preflight against the actual configured allowances; use retained, eligible evidence or explicitly schedule across budget resets. Never silently raise spending limits or reuse expired source text to make an evaluation fit.

A suitability gate failure on an adaptation does not by itself justify a permanent title blacklist. Save a scoped, reversible research-eligibility decision. Before new paid collection, explain whether the title is deferred, blocked for the proposed use or eligible for internal reference research. If evidence is missing, keep suitability unverified. The audience-rating rubric and decision owner must be documented before enabling automatic spend blocking.

## Build sequence and acceptance

| Order | Deliverable | Responsible role | Release evidence |
| --- | --- | --- | --- |
| 1 | Identity, additive migrations, immutable scorecards, builder and publishing | Engineer; team publishers | Two publishes cannot create two live versions; nonengineer edits all supported fields; old labels retain their wording |
| 2 | Six-block brief schema, compatibility renderer and side-by-side scorecard | Engineer + research/editorial lead | Supported claims open exact passages; unavailable metrics stay explicit; old briefs and voice/comments remain readable |
| 3 | Assignments, 20% paired review, blind review, drafts and submission rules | Engineer + review coordinator | Distinct authenticated reviewers; assignment survives reload; no peer-answer leakage; gate/No/idempotency rules enforced server-side |
| 4 | Evals, drill-down and CSV | Engineer + measurement lead | Hand-counted synthetic 10-submission fixture matches every metric/filter, including skips and superseded labels |
| 5 | Structured-feedback revisions and proposed learning changes | Engineer + editorial lead | One revision from explicit action; provenance links to labels; disagreement visible; no unapproved framework changes |
| 6 | Staging migration and pilot release | Engineer + team reviewers | Restored database trial, two-account review, mobile/desktop walkthrough, budget failure path and rollback demonstrated |

Orders 1–4 form the first complete usable release; order 5 closes the improvement loop. This is an implementation sequence, not a calendar promise. No episode production, automatic model judge or fine-tuning is included.

Required regression scenarios include publishing during an open review, concurrent draft edits, answering No without a reason, forged tags, clearing a gate, revising a brief while it is assigned, duplicate submit, reviewer reassignment, review disagreement, interrupted revision, exhausted budgets, failed citations and source expiry. UI checks include keyboard operation, 1280px split layout, narrow-screen stacking and dictated comments reviewed before saving. Functional tests must include API-level peer-review privacy, not only hidden UI controls.

## Migration and release boundaries

Apply additive, numbered migrations inside transactions; take and test a database backup first. Do not overwrite existing findings, feed IDs, references, comments, keys or source history. Old findings retain their original payload and render through a compatibility view; missing six-block values stay unavailable. Do not bulk regenerate historical briefs as part of migration.

Existing live findings and evidence follow a 29-day retention lifecycle. Initially, dependent assignments and submissions follow that lifecycle too; purge tests must verify cascading deletion and dashboard denominators. Scorecard definitions and original approved editorial lessons can remain separately durable. Longer-lived evaluation history requires a separate retention design for de-identified measurements and permitted regression fixtures; neither raw source passages nor reviewer free text should silently become permanent training data.

Release behind a scorecards feature switch after staging checks. Keep the legacy brief renderer available for rollback. Disabling the feature must not delete labels. The current `finding_versions` record remains authoritative throughout; there is no second competing brief database.

Before rollout, nominate an initial reviewer roster and coordinator, settle the maturity rubric, and define an appeal/reconciliation owner. These do not block schema and UI work. A “promising” recheck interval remains configurable and unscheduled initially; a suggested 14-day value is not an active collector.

## Source review and implementation handoff

This is an original integration plan informed by the supplied November 27 engineering specification, the three-page prototype and the earlier single-page prototype, alongside the repository code inspected November 28. Both full-project ZIPs contain identical member files despite different ZIP hashes. The three-page prototype covers Discovery, Evals and Scorecards; metric mapping and editable error tags require additional implementation beyond its UI.

The single-page Discovery export differs from the full project's Discovery page only in runtime script paths. The Discovery sample has 13 questions, while the Evals sample still calculates against 12-question v1 arrays. Do not copy those positional calculations into production; load questions and metric keys from the submitted version. Prototype definitions also describe automatic concept drafting and a 14-day recheck. Those are reference copy, not authorization to resume production or activate a paid schedule.

The supplied PDF, exported prototypes, sample briefs, fonts and runtime bundles remain outside this repository. Prototype samples are not research results or evaluation baselines. The source spec's claims about feedback not reaching the agent are a diagnosis to test: the current code already loads approved feed-scoped lessons. “No lessons used” alone does not establish a broken feedback path.

The initial local slice now includes immutable definitions, publishing, authenticated reviewer attribution, structured submissions, compact rendering, Evals and explicit revisions. The restored-database rehearsal passed; the next step is the real two-account team pilot. See [implementation status](IMPLEMENTATION_STATUS.md) for what is already present and [build backlog](BUILD_BACKLOG.md) for the surrounding program.

## Release 1 — unified title workspace (November 28, 2026)

Implementation replaces the separate Findings and Review briefs navigation with **Title workspace**. Discovery inbox remains the collection entry point; each discovered research title opens this same workspace. The sidebar's Evals destination is now labelled **Quality dashboard**.

The team flow is visible in the application:

1. Choose a title; filter by research needed, ready for review, your unfinished reviews, waiting for the team, complete reviews, or research errors.
2. Read the six-part brief. Original wording, source passages, dates, creative notes, revision explanations and earlier brief versions remain accessible. Older briefs use a compatibility presentation; they are not rewritten or given invented evidence.
3. Select **Start my review**. Read each question's guidance and expand **Evidence for this question**. A No requires a comment and reason tag; progress and missing requirements stay visible. Draft answers save automatically.
4. Optionally use **Talk through all feedback**. Review the transcript, assign every note to a question or explicitly omit it, then insert the comments. Voice does not infer answers or tags. Unassigned, blank, skipped-question and oversized notes cannot silently disappear during insertion.
5. Submit the scorecard. A paired review explicitly waits for the other reviewer. Peer answers remain hidden until both submit. Team progress is checked every ten seconds. Genuine changes show a **Load updates** notice; background checks never replace the reading workspace, even when no input is focused. Equivalent server boolean/integer flags do not count as changes.
6. Read the completed reviews, reconcile differences and revise from the labels. Earlier versions remain readable; only the latest version can be revised. The next brief's explanation and count of contributing scorecards appear with its original/development notes.

Title and optional brief-version links survive refresh and can be shared with authorized teammates. On desktop the brief stays beside the questions; on phones, direct brief/scorecard jump buttons and question-local evidence reduce scrolling. The title chooser collapses on small screens.

Published scorecards, the two-reviewer sampling rule, stored research, labels and approved editorial memory are unchanged. UI help uses a published helper when present; fallback guidance matches exact original question wording and does not edit the published version. Scorecard configuration edits now warn before navigation or reload, show unsaved state, and require a publication confirmation explaining which future reviews change.

Verification: 79 Python regression tests, two signed-identity integration checks, JavaScript gate/status/voice tests, and isolated desktop/mobile browser checks. Browser checks covered assigned voice text surviving reload, required No reasons, submission, blind paired review, automatic peer completion, editor draft preservation and title-link persistence. All browser records were synthetic; real microphone accuracy and a real team's usability experience remain pilot checks. No paid research was run for verification.

The subsequent quality-and-learning stage implements issue-linked lesson proposals, intended effects and success checks, explicit approval history, lesson-use provenance, model/prompt filters, on-demand quality reports and exact before/after brief comparisons. Reviewer scheduling/reminders, recurring report delivery and a fixed-evidence baseline/candidate evaluation runner remain separate follow-on work. This release does not retrain a model or automatically change creative frameworks.


## Team operations implementation — November 28, 2026

The follow-on implementation includes optional balanced roster assignment, due/overdue in-app reminders, weekly aggregate snapshots and a controlled 20-title comparison runner. The runner tests original research-instruction changes with one pinned provider/model, frozen evidence/context and a published scorecard; model-vs-model experiments are not implemented. Rehearsals cannot be adopted. Decision tests require 40 independent output reviews, target gain, no mapped-metric regressions overall or in five hidden holdouts, and explicit adoption/rollback. No model training, source collection, paid generation or external messaging is scheduled by these features.

Weekly summaries contain aggregate metrics and the top three tags. Exact comments/examples and learning proposals remain in the existing Quality dashboard; the scheduled snapshot does not generate proposed changes. Reports retain references to source submissions and expire with them. See [implementation status](IMPLEMENTATION_STATUS.md) and the [workbench guide](../../intelligence/README.md#team-operations-and-controlled-improvement-tests) for current behavior and limits.

### Recall delivery update — November 29, 2026

The previously deferred reference-set prerequisite is now implemented as **Quality dashboard → Discovery coverage**. Team-authored expected titles are stored separately from discovery, with explicit inclusion criteria, feed and date window. Freezing snapshots retained live title observations; exact URLs can match automatically, while aliases/misses require human verification. Recall is finalized only after every reference and collection coverage are checked. The fixed denominator, expired-result handling and limitations are documented in [the application guide](../../intelligence/README.md#reference-titles-and-discovery-recall). This does not supply an independent market gold set automatically; real curation remains necessary.

### Suitability-to-spending delivery update — November 29, 2026

The scoped, reversible eligibility-decision layer is implemented in **Title workspace → Research spending**. Completed scorecards inform an explicit team choice to pause paid title research or allow a stated internal reference use. Holds are enforced for research, revisions and comparison generation, with attributed history and unchanged budget controls. Gate failures and mature source labels do not automatically create holds. Defining an audience-rating rubric and decision ownership remains necessary before enabling an automatic rule. See [the application guide](../../intelligence/README.md#research-spending-decisions).

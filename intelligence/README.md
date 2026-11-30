# Admin source library update — November 23, 2026

The browser admin now opens **Sources** in the real research workspace. Demo fixtures remain available only through the CLI for software testing; they are not shown as research.

Use **Sources → Add source** to save a name, HTTPS link, type, feed and research notes. Nine previously supplied creative references are preloaded once; duplicates are rejected. The Sources page separately displays all ten feed definitions (nine external plus one internal), ten authority-panel candidates, discovery queries, Reddit community candidates and supporting research surfaces from the existing specification. These definitions do not imply connected collectors or verified accounts. Use **Edit source** to update or archive a reference. Saved references persist privately in SQLite and are independent of collected candidates. Saving does not verify a source or start monitoring. The existing collector still uses private query/panel configuration; automatic collection from the new source library is a subsequent integration step.

The ten-feed list under Connections describes implementation coverage, not the source-entry form. API keys still belong in private configuration, never source notes.

The earlier demo walkthrough below documents the CLI test fixture workflow; the browser dataset selector no longer exposes demo mode.

# Secret Sauce intelligence workbench

Local pilot, November 23, 2026. Python 3.9+ on macOS/Linux; standard library only. No LangChain, package installation, cloud account or model key is needed for demo mode. This is a single-user desk, not a team deployment.

## Start in five minutes

From this repository's root, run:

```bash
python3 -m intelligence init
python3 -m intelligence demo
python3 -m intelligence serve --port 8765
```

Open **http://127.0.0.1:8765** on the same computer. Stop the server with Ctrl-C. Restarting preserves saved records. `localhost` is deliberately not accepted: use the exact address printed above.

1. Keep **Demo · synthetic** selected. Six synthetic candidates demonstrate the workflow without implying real market findings.
2. Select a candidate and add an evidence note. For this walkthrough, explicitly write that it is a synthetic test. Enter inspection coverage and access basis.
3. Allow analysis only for notes you may send to a model provider. With models off, **Run evidence check** performs a deterministic readiness check, not AI interpretation.
4. Record a decision. Leave scores blank when unsupported. TEST and DEVELOP_PILOT require a primary behavioral cohort but remain recommendations; they never dispatch production.
5. Open **Editorial briefs** and build the daily brief. Download Markdown. Daily briefs include at most five reviewed candidates; weekly shortlists include at most three eligible opportunities.
6. Switch to **Live · YouTube**. It starts empty. Synthetic records cannot enter this workspace.

Brief membership and the decision version are frozen when created, even if empty. Review first, then build. Subsequent source metadata refreshes are reflected; expired/deleted evidence disappears. Previously included candidates are not recycled into later briefs of the same kind. This is a reviewed shortlist, not an automated breakout ranking.

## What runs where

```mermaid
flowchart LR
  Q[Private queries and verified channel IDs] --> C[Python YouTube collector]
  C --> D[(Local SQLite observations)]
  D --> U[Browser review desk]
  U --> N[Reviewer evidence notes]
  N --> M[Optional Claude draft or rules check]
  M --> H[Human editorial decision]
  H --> B[Daily or weekly Markdown brief]
  B --> Q
```

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| Collection / A1 subset | `youtube.py`, fixed read-only API endpoints | Discover candidates, deduplicate, refresh source counters, record failures |
| Evidence review / A2 subset | `agents.py`, `prompts/reviewer.txt` | Validate note references and optional model drafts; never infer verified demographics |
| Editorial planning / A8 subset | `store.py` and the review desk | Save a person's recommendations and assemble bounded briefs |
| Persistence | SQLite, schema in `store.py` | Observations, notes, analyses, decision versions, briefs, runs, budget counters, daily slots |
| Interface | `server.py`, plain HTML/CSS/JavaScript | Local inbox, evidence/decision forms, source snapshots, run history, connections |
| Scheduling | Explicit foreground `worker` command | At most one collection attempt per UTC day; no installed background service |

These are bounded workflow functions, not eight deployed autonomous agents. No agent framework is needed to operate this first version. A durable job service, authentication and PostgreSQL are later deployment work.

## Connect YouTube

Owner: engineer with access to the organization's Google Cloud project; research lead owns source/query selection.

1. Enable YouTube Data API v3 in your Google Cloud project and obtain an appropriately restricted API key using the [official getting-started instructions](https://developers.google.com/youtube/v3/getting-started). Check available quota in that project.
2. Provide `YOUTUBE_API_KEY` through your local environment or secret manager. Do not paste it in chat, the review desk, a tracked config file or shell history. The application does not load `.env` automatically.
3. Edit **`.runtime/intelligence/config.json`**, created by `init`: set `live_collection_enabled` to `true`; review query lists and the request caps. The example config in this directory is public and contains no credentials.
4. Run `python3 -m intelligence doctor` to check configuration presence without printing secrets.
5. Run `python3 -m intelligence collect` once. Inspect **Run history** and verify returned sources manually before using findings.
6. Restart the web server from the environment containing the key. Switch the desk to Live.

F02 discovers scripted-series candidates; F04 gaming candidates; F07 queries verified authority channel IDs for Roblox-relevant uploads. Search is a bounded recent-results sample, not a census. Default: 14-day lookback, 10 results/query, 30 search attempts and 60 total request attempts per UTC day, up to 100 items requested for refresh per run. These are application caps, **not Google quota-unit calculations**. New discoveries get priority; older records outside the refresh cap eventually expire. Missing counters remain unavailable, never zero-filled.

The ten-person panel is not verified automatically. Add up to ten entries to private `authority_channels` with `channel_id` (exact UC identifier), `name`, `verification_note`, ISO `verified_at`, and `cadence` (`daily` or `three_times_weekly`, Monday/Wednesday/Friday UTC). Use the existing panel document as a list of candidates to verify. With no configured panel, collection reports PARTIAL and explicitly identifies F07 as skipped. F04 excludes verified panel channels to keep amplification separate from grassroots discovery.

Series grouping, episode order and audiovisual inspection remain manual. No video, audio, transcript, comment text, profile or viewer data is downloaded by this collector.

## Optional Claude drafts

Owner: engineer configures access and spend controls; research lead approves eligible notes; editor reviews every draft.

Set `ANTHROPIC_API_KEY` privately, then set `model.enabled=true` and an exact available `model.name` in the private config. The adapter uses the [Claude Messages API](https://platform.claude.com/docs/en/api/messages/create), with configurable API version (example: `2026-10-21`). Restart the server after changing environment variables. No paid call is made automatically by collection or briefing.

Only notes explicitly marked analysis-permitted are submitted: ID, text, evidence type, coverage and access basis. Source API metadata, counters and other local files are excluded. Reviewers must not circumvent this separation by copying restricted API data or identifiable youth data into notes. The default allowance is five calls/day, at most 1,200 output tokens/call and a 24 KB notes packet. **These are request/input/output caps, not a dollar spending cap.** Configure the provider account's spending controls separately.

The model must return JSON with summary, optional cohort hypothesis, at most four hypotheses, limitations and a WATCH/INVESTIGATE/RIGHTS_REVIEW recommendation. Each hypothesis cites an existing note and an exact excerpt. Invalid citations, invalid JSON and incomplete responses are rejected; failed attempts still consume the call allowance. No automatic paid retries. Exact quotation checks establish traceability, not factual truth or causal support. No model output is automatically human-approved or used to authorize production.

## Daily operation and roles

| Step | Owner | Action / exit condition |
| --- | --- | --- |
| Source setup | Research lead + engineer | Verified channel identities, approved access, bounded queries, private credentials |
| Collection | Collector | Record COMPLETED, PARTIAL or FAILED; inspect any gaps before interpreting coverage |
| Evidence review | Research analyst | Actually inspect the material; record observation versus interpretation and coverage |
| Optional draft | Reviewer + Claude adapter | Submit only permitted notes; reject unsupported conclusions |
| Editorial decision | Producer / showrunner | Assign route and relevant cohort; separate viral, story/IP and execution assessments |
| Brief | Editor | Build after review; five daily findings / three weekly opportunities maximum |
| Learning | Research lead | Compare reviewer corrections and usefulness; adjust queries and source coverage |

To run collection continuously in a foreground terminal:

```bash
python3 -m intelligence worker
```

It checks every 60 seconds, attempts collection once per UTC day, and persists the daily slot across restarts. A failed scheduled attempt is not automatically retried that day. Inspect its error before manually running `collect`; persistent budgets still apply. `worker --once` makes one scheduled attempt and exits. Overlapping workers are blocked by a process lock. After a crash, the next lock-owning collector marks unfinished runs INTERRUPTED. The worker does not generate model drafts, make decisions, create briefs, send messages or publish anything. It only runs while the process and computer are active; no cron, launch agent or hosted scheduler has been installed.

## Storage and source constraints

Private runtime defaults to `.runtime/intelligence`, ignored by Git. Select another location using `BUMPP_DATA_DIR` or `python3 -m intelligence --data-dir /absolute/private/path COMMAND`. Database/config files are local, not encrypted by the app. Directory permissions restrict local access, but there is no login or identity verification; reviewer names are self-entered.

Live observations and related annotations older than 29 days are deleted during access, collection or `python3 -m intelligence purge`. If the application is not running, deletion cannot run: arrange a reliable cleanup service before ongoing live operation, or delete the dataset when shutting it down for an extended period. Unavailable videos are removed when their IDs are refreshed. Deletion cascades through notes, decisions, analyses and brief membership. Exports, OS backups and provider retention are outside this cleanup; manage those separately. No local delete changes YouTube itself.

**Implementation departure from the earlier design:** standard YouTube API data is not used to calculate growth, velocity, composite ratings or automatic trend scores. Editorial ratings must rely on independently usable evidence and are prominently distinguished from YouTube counters. Earlier desired metric-ranking fields in design documents are conditional future capabilities, not enabled features. This conservative choice follows the [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies), especially III.E.4 and the special permissions in section L; it is not a claim that this prototype has passed a platform audit.

## Validation and next release

```bash
python3 -m unittest discover -s intelligence/tests -v
node --check intelligence/static/app.js
```

The unit/integration suite covers dataset separation, budgets, deduplication, missing values, expiration/deletion, locks, failed scheduling, evidence citations, model input isolation, version-bound briefs and local HTTP protections. Network services are mocked; passing tests does not establish successful live credentials, coverage or model quality. Browser QA uses synthetic records only.

Next: one real collector run with configured access; analyst review of its coverage; a small rubric-based evaluation of model drafts; then authenticated shared hosting, durable scheduling and additional feeds. Video generation, Roblox production, first-party performance ingestion and automatic experiment execution are not implemented. See [implementation status](../docs/production-engine/IMPLEMENTATION_STATUS.md).

## Manage feeds in the admin

Open **Sources → Platform & learning feeds → Add feed**, or use **Edit feed** on an existing card. Research definitions are initialized from Amy’s existing ten-feed specification once, then persisted privately in SQLite. Updates do not modify the public reference JSON. You can edit the name, internal/external kind, priority, discovery scope, relevance criteria, desired cadence, HTTPS starting links, searches/hashtags and community list. New feed IDs are allocated automatically; stale concurrent edits are rejected rather than overwriting newer changes.

Uncheck **Available for source assignment** to archive; recheck to restore. Existing sources retain their assignment and remain editable, but new assignments to archived feeds are blocked. **Add source to feed** preselects the correct feed. Custom feeds appear in the source dropdown. Archiving changes the research definition only: the existing independently configured collector is unaffected. Cadence and queries here are desired research settings, not an installed schedule or activated connector.


All sources now appear within their assigned feed, including supporting research tools and authority-panel candidates. TikTok Creative Center and Google Trends are editable supporting sources initially assigned to F03; reassign them as needed. Ten panel candidates are editable F07 sources with missing account links explicitly shown. Source URLs can remain empty until verified. The source role describes how it is used; it does not create a separate uneditable list. The redundant workspace selector has been removed.

## V2 import and intelligence separation

`python3 -m intelligence import-v2 /absolute/private/specification.json` previews an upsert against an in-memory copy of the initialized registry. Add `--apply` to apply it transactionally. A private SQLite backup and JSON report are written in the runtime directory. The exact same file hash is a no-op on repeat, preserving subsequent local edits. Raw supplied specifications, backups and reports must not be committed. Manage backup retention separately from automatic live-data expiration.

The importer matches feeds by stable ID and sources within a feed by canonical URL or normalized name (including typographic apostrophes). It preserves existing types, IDs, archived status, URLs when differing, and all unrelated creative references and research history. Prior changed records are saved in `registry_history`. Ambiguous matches are reported without duplication; incompatible F11 assignments and unmapped enums stop the transaction. One URL may legitimately occur in different feeds. F11 is reserved by this import for the supplied A24 feed; it does not repurpose an existing unrelated F11.

Mapping: feed name → `name`; discovery brief → `universe`; inclusion/exclusion → `relevance_filter`; frequency → `cadence_proposed`; starting links → `entry_points`; searches → `seed_queries`; communities → `candidate_community_allowlist`. Arrays remain arrays and are edited as newline-separated inputs. Full supplied briefs and objectives support 30,000 characters. Source learning objective → `notes`; `Reference` maps explicitly to the existing `Creative reference` type for new records; matched types are preserved. `External research` maps to `external`; the existing F10 kind is retained for the supplied `Internal analytics` label. The existing cohort labels `The Lobby` and `The Crossover` correspond to supplied `Lobby` and `Crossover`. These are schema mappings, not demographic validation.

Verification and connector requirements remain metadata. Search-result URLs are labeled as discovery links, never verified accounts. A supplied `verification_required=false` does not prove independent verification. F10's empty public discovery fields and missing private endpoints remain empty. Braced query templates are stored but not executed; no runtime resolver is installed. Source-library definitions still do not control the legacy private collector configuration. Requested YouTube-derived metrics stay disabled.

Three intelligence classes are distinguished:

- **Persistent frameworks:** append-only `framework_versions`, with separate `framework_approvals`. Imported explicitly labeled framework/lens passages become draft proposals with provenance. The Frameworks screen displays full versions and approval history; revisions create drafts and do not overwrite prior approved lenses. Quarterly editorial review is the operating policy, not an installed scheduler. Approval requires a named reviewer, rationale and evidence/scope, but this local app cannot authenticate reviewer identity or independently validate the submitted evidence.
- **Live cultural intelligence:** dated observations and editorial research records remain separate. Feed specifications can describe desired live pulls; those descriptions are not observations, evidence of success, or activated connections. Collectors and model review have no framework-write or approval path.
- **First-party performance intelligence:** F10 is separately labeled and a dedicated `first_party_outcomes` table reserves storage independently of public observations. No analytics connector or outcome ingestion/validation workflow is implemented in this release. No performance claims are imported or fabricated.

Read the **V2 import & mapping report** at the top of Sources for mappings and unresolved URLs, templates, permissions and connector requirements. The original supplied text remains intact in the editable research briefs/objectives; separately extracted framework drafts are the only versioned lens proposals, and none are automatically approved or selected for creative generation.

## Small-batch website collection

**Sources → Test collection** previews up to three exact saved public website URLs through Firecrawl's [v2 scrape endpoint](https://docs.firecrawl.dev/api-reference/endpoint/scrape). This pilot supports `a24films.com`, `mydramalist.com`, `webtoons.com`, `reelshort.com` and `dramabox.com` (including `www`). These are adapter scope limits, not claims that each site has been successfully collected or grants content reuse. Login/account links, query-bearing URLs, archived feeds/sources, internal analytics and other domains are blocked. Platform-specific adapters remain separate.

1. Open **Connections → Connect Firecrawl**, enter the API key in the local password field, and save. Alternatively run `python3 -m intelligence connect-firecrawl` from the project terminal and use the hidden prompt. An existing `FIRECRAWL_API_KEY` environment variable takes precedence over the private file; remove it before replacing the file-based key. Credentials are never returned in responses; do not paste them into source notes or chat. The local key file is plaintext, mode 0600, inside the ignored runtime directory; this is not a multi-user secrets vault.
2. Choose one to three supported sources in **Test collection**. One scrape call per selected URL; no recursive crawl, retries, model extraction or scheduler. Ten attempted page requests per UTC day, shared across restarts. Provider credits may be used; the request ceiling is not a dollar-spend guarantee.
3. Inspect each result's original link, capture time, title, text and errors. Content may be incomplete or a consent wall even when the provider reports success. The preview is capped at 100,000 characters per page and labeled if truncated. Page text is untrusted evidence, never instructions to agents.
4. Select successful captures to **Save selected to inbox**. Each candidate retains its feed, source registry ID, original/final URL and observation time. A missing publication date or audience metric stays missing. Stable feed + URL identities prevent repeated saves from duplicating candidates. No framework revisions or automated AI analysis occur.

Previews can be reopened from **Run history** for 24 hours; accepted live observations use the existing 29-day retention. Cleanup runs on app access/purge, not as an installed background task. Raw page text and credentials stay in private runtime storage and must not be committed. Firecrawl receives only selected URLs and the credential; research objectives and framework text are not sent. YouTube refreshes ignore website candidates. Synthetic automated checks cover preview isolation, partial failures, deduplication, access checks, budgets and expiration. A live provider run still requires a working key and inspection of actual results.

## Title discovery from catalog captures

A24 and WEBTOON captures now produce individual title leads when saved from a collection preview. Existing captures have **Extract research titles**, which can run without network requests or model calls. Other websites remain page captures until a site-specific extraction rule is implemented. The inbox separates **Titles & videos** from **Captured pages**, and its review counts exclude page snapshots.

The deterministic catalog parser accepts title links, deduplicates by feed and canonical title URL, excludes shop/navigation links, and retains the discovery-page URL, observation time, parent record, parser version and per-listing text. A24 film/TV paths supply the work type; WEBTOON URL categories supply the genre. Displayed positions are preserved with their page section, without treating ambiguous combined Trending/Popular sections as an unambiguous ranking. Rounded view labels remain exact source strings, not unique viewers or comparable cross-platform metrics. Explicit mature labels are flagged; their absence never establishes suitability. Research-value text is a template hypothesis, not content analysis or validated audience fit.

Original captures, notes and reviews are preserved. Repeat extraction of the same snapshot is idempotent. Title detail pages and episodes are not automatically fetched or inspected. Listings without recognized complete title cards are omitted; this parser is not an exhaustive catalog or trend detector. Inspect the title's original page next and add evidence notes before making editorial judgments. Website title records are excluded from YouTube refreshes.

New captures retain up to 100,000 characters (within the existing bounded response size); larger captures are labeled incomplete. Older truncated captures stay incomplete and need a new collection to recover missing text. Previews and accepted observations retain their existing expiry policies. No raw source content is published to GitHub.

## Findings & decisions

The default admin landing page separates discovered title leads from evidence-backed editorial drafts. It summarizes the next supported decisions, highlights explicit mature labels for suitability review, and presents completed drafts by their recommendation, rationale and owner. Alphabetical research examples are labeled as such; no popularity ranking or inferred audience fit is generated.

Title detail now leads with either a researched brief or a clear **Unresearched lead** state. Generic research-value templates and empty scores are no longer presented as findings. **Record researched finding** collects the researcher's name, exact inspected source and coverage, observation, Bumpp interpretation, recommendation/rationale, confidence, gaps, next action and owner. A proposed test additionally requires its design, success measure and disconfirming result. Saving requires the researcher's inspection attestation, not independent validation by the software. These remain editorial drafts; tests, production and framework changes are not activated.

Briefs use append-only `finding_versions` with stale-edit protection, candidate-linked deletion and 29-day live retention. Previous notes and decisions are preserved and accessible. The feature supports researcher-authored briefs, including explicitly identified agent-assisted research; it does not automatically inspect episodes or generate substantive conclusions from catalog metadata. Private worked examples and captured material remain local, excluded from this public repository.

## Automatic title research agent

Click **Research this title** on an extracted A24/WEBTOON title, or **Findings → Run research batch** for up to three titles. The background worker retrieves the exact public title page with Firecrawl, sends up to 30,000 characters plus the feed's live research questions/relevance scope and latest approved framework to Claude, validates exact supporting passages, and saves a versioned **AI_DRAFT**. Draft framework prose is excluded from the context. The agent does not inspect episodes, audiovisual material or infer why a title succeeds. All recommendations are low-confidence title-page research suggestions: investigate, watch, or deprioritize.

**Connections → Configure research agent** accepts a private Claude key and model ID. The default model is `claude-sonnet-5-5`; access must be verified with the user's account. `ANTHROPIC_API_KEY` takes precedence over the private runtime configuration. Credentials never appear in the state response or logs. Model calls use the documented [Messages API authentication](https://platform.claude.com/docs/en/api/overview) and API version `2026-10-21`; model IDs can be changed according to the [model catalog](https://platform.claude.com/docs/en/models/overview). The existing note-review model configuration remains separate.

The limits are three titles per batch, five research model requests per UTC day, 3,200 output tokens per request, and the shared Firecrawl ceiling of ten requests per day. These are request/token ceilings, not dollar guarantees. There are no automatic paid retries, recursive crawls, tools inside the model call or background schedules. Only one batch can run at a time. Per-title progress and errors persist; successful members of a partial batch retain their briefs. Restarted running batches are marked interrupted, not silently resumed. Connection failures and rejected citations do not produce generic replacement findings.

Citations are bound to the fetched page URL, retrieval time and exact text. This check verifies passage existence, not semantic entailment or the truth of a publisher claim; admin review remains necessary. Input/prompt hashes, model usage, framework version, evidence snapshot and batch ID are retained privately for audit. The worker cannot overwrite a newer edited brief: it records a failure if the base version changes. Agent drafts do not claim human inspection. **Accept** and **Dismiss** record review of that exact version, **Revise** opens the populated brief for corrections, and **Research again** creates a new draft. Dismissed drafts disappear from the active recommendation list but remain in title history. Accepting never starts tests, production, publication or framework updates.

Research runs/evidence and their candidate-linked draft/review history follow the local live-data retention/deletion lifecycle. No raw captured material or credentials are committed. Local execution uses the existing Python/SQLite app, an in-process background worker and a bounded workflow; no LangChain dependency is needed. Automated checks use synthetic provider responses, including failures, partial completion, exact-quote rejection, stale edits, restart recovery and approved-framework isolation. Successful tests are not proof of live provider access or research quality.

### Feedback, revisions and editorial memory

Each current brief has section-specific **Comment** controls. Feedback is classified as a factual correction, creative preference or untested hypothesis and is attached to the exact version. **Revise using feedback** snapshots the latest brief and up to twelve current-version comments, retrieves the title page again, and creates a new cited draft. The previous brief remains intact. The agent must explain its response to feedback; the UI shows before/after changes in the main brief fields. This explanation is model-authored, not proof that feedback was correctly resolved. Existing stale-version protection and shared collection/model budgets apply. A revision uses provider credits. Feedback is sent only when a revision is requested.

**Propose lasting lesson** creates a separate draft, scoped to an existing feed. Only explicitly approved preferences or hypotheses enter future research (at most eight, newest first). Source-specific factual corrections cannot be promoted through this path. Each run records which lessons it used. **Editorial memory** supports proposing, approving, retiring, and inspecting decision history. To change a lesson, retire it and propose a replacement. This is contextual memory, not model fine-tuning. It never changes approved creative frameworks or establishes audience validation. The local app records reviewer names but does not authenticate individual identity.

Comments cascade with their source brief. Original editorial lessons and their approval history persist separately from the 29-day source lifecycle; the UI requires confirmation that they contain no copied source passages or personal data. Keep durable lessons concise and original. Retiring excludes a lesson from subsequent research, while preserving the audit record and historical briefs.

New model output requests writer, director and producer notes, an original Bumpp opportunity hypothesis, and a proposed smallest useful test. Current evidence coverage remains title-page text. This release does not inspect episodes, download videos, measure audience response, or implement automated scene analysis. The directing and performance sections must identify missing scene evidence rather than inventing it. Richer evidence intake, audience/performance connectors and an editorial benchmark remain later increments. The response cap is now 5,000 tokens; the existing five-call daily limit remains a call limit rather than a currency spending cap.

### Voice comments

The section feedback form offers **Dictate comment → Stop dictation → Add transcript to comment → Save comment**. English dictation uses the browser's SpeechRecognition service, when available. Audio may be processed by the browser vendor's service; the form discloses this before recording. The Intelligence Desk does not record or store audio. Only explicitly saved text enters the existing feedback workflow. Microphone permission is requested by the browser on user initiation; there is no automatic recording or submission.

Final transcript text is staged separately from the existing comment. Saving is disabled while listening or while a transcript awaits insertion/discard. Interim words are not saved. Comments retain the 2,000-character limit without silent truncation. Dictation stops after 60 seconds and is aborted when the dialog closes or is replaced. Unsupported browsers, denied permissions, network failures and absent microphones show a fallback to device keyboard dictation or typed input. API availability does not guarantee the browser's remote recognition service works; test with a real microphone in the deployment browser. Reference: [MDN SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition).

Run synthetic interaction checks with `node intelligence/tests/test_voice.cjs`; these exercise transcript staging, interim text, length limits, permission errors, cleanup and unsupported browsers without accessing a microphone.

### Whole-brief voice feedback

**Give feedback on the whole brief** opens English dictation and an editable transcript. After inserting the transcript, **Review section assignments** splits sentences/lines into up to twelve editable comments. Assignment suggestions are conservative local keyword rules, not model analysis; ambiguous/no-match text stays under **Whole brief**. The original transcript remains visible during review. Users can change each section and feedback type, edit wording, or omit a comment. The 12,000-character total and 2,000-character per-comment bounds reject oversized input without silent truncation. Going back explicitly returns to the original transcript; assignment edits are not merged back.

**Save all and revise** validates the current brief version and commits all selected comments plus one queued revision in a single SQLite transaction. Stale briefs, active research batches, invalid comments and missing credentials do not partially save feedback. A request token prevents duplicate saves on retry; a worker claim prevents duplicate model dispatch. Revision failures preserve the comments and prior brief for retry. General comments are visible with the revision controls. The original raw transcript is not stored; only reviewed comments are persisted. A revision may use up to twelve latest comments, including the newly submitted batch. No automatic lesson approval occurs. Dictation still depends on browser support and microphone permission; actual audio transcription requires a live user test.

### Switching research providers

**Research connection** now selects Claude (Anthropic) or OpenAI and an exact model ID. Keys and models are retained independently; a blank key reuses only the selected provider's key. Existing single-provider settings are interpreted as Claude settings and migrated on save. Corresponding environment keys take precedence. Public app state includes only configuration booleans and model IDs, never credentials. Existing Claude selection is preserved until you explicitly save a different provider.

OpenAI uses the [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) with JSON output, a 5,000-output-token cap and `store:false`; this is not a blanket zero-retention guarantee. The initial editable model is [GPT-4.1](https://developers.openai.com/api/docs/models/gpt-4.1). Both providers pass through the same local schema/citation checks, budgets, revision handling and approved-memory scope. Incomplete, refused or malformed responses fail without a draft or automatic provider fallback. Each queued run pins provider/model, and each generated brief records them. Switching affects subsequent runs only. Saving configuration does not validate key, credit or model access; run one title to verify. Browser voice transcription and the legacy evidence-note analyzer are separate and are not switched by this setting.


## Research scorecards and measured feedback (deployed for team testing, November 28)

Open **Title workspace**, select a brief version and choose **Start my review**. The guided flow separates reading, individual questions, and final submission. Drafts save automatically and can also be saved explicitly. A No requires a comment and a root-cause tag. A failed suitability gate locks Drop and skips later questions. Whole-brief dictation or typed notes can be reviewed and assigned to questions before insertion; answers and tags are never inferred from speech.

One predetermined random position in each block of five new assignment groups requires two different reviewers. A partial block may not yet show exactly 20% coverage. Reviewers can self-claim open places, or a coordinator can use Team & reports to allocate empty places from an active roster. Optional automatic allocation balances unfinished workload, respects each person’s cap and preserves existing claims. Hosted identities come from verified IAP accounts. Local identities are fixtures and excluded from live Evals. Pending peer labels and legacy brief feedback are hidden until all required submissions exist. Existing/revised briefs are excluded from independent-agreement statistics. Unsubmitted assignments can be released with an audited reason. Submitted corrections preserve prior answers and require a reason; corrections made after peer exposure are excluded from independent agreement.

**Scorecards** lets any authenticated teammate clone, edit and publish questions, definitions, tags, answer options, gate behavior and supported metric mappings. Publications are immutable. Existing review groups retain their original version. Concurrent edits and duplicate submissions are checked on the server.

**Evals** requires one scorecard version and supports feed, reviewer and date filters plus CSV export. Only completed groups enter headline measures. Counts distinguish submissions, brief versions and unique titles. Skipped and N/A answers are excluded from Yes/No denominators. Agreement uses comparable answers from independent completed pairs. Review corrections and tag counts remain inspectable. These measurements describe human judgments, not validated audience response.

After all reviews finish, **Revise using these labels** sends the exact structured submissions to the existing research worker. Disagreement requires explicit revision direction. Prior briefs and labels remain saved if provider configuration or budgets prevent a revision. Successful revisions record the submission IDs used. Evaluated examples can support a separately proposed and approved editorial lesson; no automatic fine-tuning or framework replacement occurs.

The additive schema is initialized by the app and pinned at `scorecards_schema=1`. Dependent reviews follow existing brief deletion/retention cascades; published definitions remain. `BUMPP_SCORECARDS_ENABLED=0` hides the feature and blocks its routes without deleting stored labels. Back up and restore-test production data before rollout. Application commit `794d4cf` was deployed November 28 after the restore rehearsal and server tests. See the deployment release record for verification boundaries and rollback.

Validation commands: `python3 -m unittest discover -s intelligence/tests -q`, `node intelligence/tests/test_scorecards_ui.cjs`, and `node intelligence/tests/test_voice.cjs`. The local build passed 78 Python tests and the JavaScript checks, with a synthetic browser walkthrough at desktop/mobile widths. Browser microphone recognition itself still needs a real-device check. Scheduled improvement summaries and the fixed-20 regression runner remain follow-up work; model/prompt filters are now included in Quality & learning.

### Unified title workspace

Start in **Title workspace**. Choose a title and use **Read brief** to move through its six sections without scrolling through the entire document. Source dates, coverage and confidence remain available under the source details. Select **Start my review** to enter **Review questions**: one question at a time, with relevant evidence open and Previous/Next navigation. Jump to any question or return to the brief without losing comments. A reopened draft resumes at the first incomplete answer. **Check and submit** lists incomplete questions, requires a recommendation, and checks every No for a comment and reason tag. After submission, **Results and next steps** explains the second-reviewer wait or shows completed labels and revision controls; **Next title to review** opens another available title. Drafts save automatically; **Submit scorecard** completes your review. If a second reviewer is required, the page explains who needs to act next and checks team progress in the background. When something changes, select **Load updates**; the page does not replace the brief while you are reading or editing.

**Talk through all feedback** accepts dictated or typed notes. Assign each note to a question or explicitly omit it before insertion; select answers and reason tags yourself. Once all required reviews are complete, reconcile differences and use **Revise using these labels**. Existing versions and reviews remain in the same title workspace. Share the title URL to send a teammate directly to that title; a selected historical version is included in the link.

The **Quality dashboard** retains the versioned evaluation metrics. **Scorecards** retains the modular editor, with unsaved-change protection and a confirmation before publishing a new version. Research and review statuses are distinct from an earlier editorial Accept/Dismiss decision; those earlier records remain available under the title's history.


### Quality & learning

Open **Quality dashboard** to review recurring tagged problems, propose and approve lessons for future briefs, or inspect quality measurements. The default window is the last seven UTC dates; filters select scorecard version, feed, reviewer, model, instruction hash and dates. The downloadable Markdown summary and CSV use the same completed-review scope. An unfinished paired review contributes neither peer comments nor aggregate counts.

**Propose a lesson from this issue** links matching completed scorecards to an original editorial instruction. Record the intended effect and how to check it, then explicitly approve the proposal. Approval/retirement history is attributed to the signed-in identity on hosted deployments. Duplicate proposal requests are idempotent; stale approval decisions are rejected. Original instructions remain separate from expiring source evidence. Approved matching lessons use the existing eight-lesson bound; their appearance in a later brief's input record is not evidence of improvement.

In a revised title, **What changed in this version?** compares one section at a time with a retained earlier brief. **What informed this brief?** exposes the recorded labels, comments, lessons, model and instruction version. Original evidence and earlier wording remain intact. Reports, comparisons and lesson decisions make no model calls. These are not automated model training, scheduled reports or the fixed-evidence regression experiment.

Additional verification: `node intelligence/tests/test_improvements_ui.cjs` and `node intelligence/tests/test_workspace_refresh.cjs`. Full current regression count: 84 Python tests, plus two signed-identity integration checks on the deployment runtime.


## Team operations and controlled improvement tests

**Team & reports** separates the review queue, roster/settings and weekly reports into tabs. Add active team emails, set a workload cap and due interval, then assign waiting reviews. The existing independently paired 20% selection is unchanged. Pausing a person stops new assignments; it does not remove existing drafts or submissions. Due/overdue reminders appear in the app only. Adding a roster member does not grant sign-in access.

Automatic allocation and weekly summaries are disabled initially. When enabled, the server checks settings about once a minute. Weekly reports cover the last completed Monday–Sunday UTC week and contain aggregate results for the active scorecard version; incomplete paired groups are excluded. “Prepare last 7 days now” refreshes that period’s snapshot without duplicates. Reports and downloads expire with their linked reviews or after 29 days. The worker’s last check is visible in settings. No emails, collection jobs or provider requests are scheduled.

**Improvement tests** compares proposed research instructions against the current instruction, with the same provider/model, frozen title evidence, approved framework context, editorial lessons and published scorecard. Choose a target measure, minimum additional Yes answers and an original proposed instruction before generating anything.

- A rehearsal uses 1–20 distinct retained title packets. It exercises the flow and cannot be adopted.
- A decision test requires 20 distinct titles not used to write/tune the instruction; five become a randomly selected hidden holdout. It produces 40 outputs, started explicitly one pair at a time. The existing shared research allowance applies, with no automatic retry or limit increase.
- Each title’s versions are randomly named A/B. Different teammates review the two versions; the comparison author cannot label a decision test. Peer answers, arm mapping and holdout membership remain hidden until all outputs have submitted reviews.
- Reviews use the frozen scorecard, one question at a time. Save a draft or use Save and next. Submitted comparison labels are immutable. Test outputs and labels do not enter ordinary title findings or quality metrics.
- Adoption requires the declared target gain and no decrease in Yes counts on any mapped measure, both overall and within the holdout. Skipped/N/A answers are not passes; eligible denominators are displayed. This is an operational acceptance check, not a claim of statistical significance or audience demand.
- Explicit adoption changes only future research in that feed. A changed production model, base prompt or active tested instruction blocks stale adoption. The previous instruction can be restored with a recorded reason. Existing briefs and persistent creative frameworks are unchanged.
- Attempts record usage, provider/model and input/evidence/prompt hashes, including failed citation checks. Currency cost is not returned by the provider endpoint. Source-linked outputs, frozen context and review text are deleted when the evidence expires; original instruction/decision history remains.

These features complete the current research review/measurement workflow. Source coverage, actual episode/scene inspection and production automation remain separate work. Real team reviews are required before claiming any quality improvement.

### Reviewer consistency

In **Quality dashboard → Reviewer consistency**, compare completed independent reviews of the same brief. The list shows different question answers and separate recommendation differences. Filter to a question, compare the original comments side by side, then open the exact brief version to record reconciliation/revision direction. Unclear guidance can be edited by publishing a new scorecard version. This view does not select a winning reviewer, change labels or create lessons automatically.

All dashboard filters apply to both submissions. A one-reviewer filter or date range that excludes one submission removes that pair from agreement; exclusions are counted. Incomplete reviews remain private. Historical, revised, exposed or corrected groups marked non-independent are excluded. N/A/skipped answers stay visible in differences but never enter Yes/No agreement.

Advanced details show Cohen's kappa separately per question, scorecard version and fixed pair of identified reviewers. It is displayed only with at least 20 comparable Yes/No pairs and variation in both reviewers' answers. This is a conservative display minimum, not proof of statistical reliability. The formula is `(observed - expected) / (1 - expected)`, where expected agreement uses each reviewer's marginal answer frequencies ([formula reference](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.cohen_kappa_score.html)). No pooled cross-question kappa, automatic quality threshold, confidence interval or causal claim is made. Raw counts and observed agreement remain available.

### Research follow-ups

After all required reviews finish, use **Plan or view follow-up** in the brief's completed reviews. Save the evidence question, an owner (yourself or an active roster member), and a recheck date. Fourteen days is an editable suggestion, capped by the linked research's retention deadline. Saving a plan does not schedule collection, spend credits, change labels or block future research.

**Team & reports → Research follow-ups** shows open, due, personal and closed plans. Open a plan to inspect its original brief, see a newer brief when available, reschedule with a reason, complete with an outcome or cancel. Closed plans can be explicitly reopened. Only one open plan per title is allowed; changes preserve attributed history, and stale edits are rejected. A new brief does not silently complete or retarget an earlier plan.

Plans and their event history are removed with the linked candidate or brief. Recheck dates must be today or later and before the earlier of the brief/observation retention deadlines; the form shows the deadline. This is an in-app reminder queue, not an automatic monitoring service. No emails are sent. Suitability-based spending policies and a permanent reference set remain separate work.

### Reference titles and discovery recall

Open **Quality dashboard → Discovery coverage**. This view measures coverage of a team-curated reference list, independently of scorecard and reviewer filters.

1. Create a list for one feed and completed UTC date range within the last 28 days. Record inclusion criteria and how the list was assembled outside the discovery results. Add each expected title's public title URL and an original relevance explanation (up to 100 titles).
2. Save and inspect the draft, then **Freeze list and check discovery**. This snapshots existing live title observations in that feed/window. It does not collect pages, generate briefs or spend model credits. Website-homepage captures and demo records are excluded; repeated title URLs count once.
3. Exact title URLs match automatically. Use **Review unmatched titles** to inspect aliases and alternate URLs. A manual found match must identify a frozen discovery observation and explain why it is the same work. Each discovery title can match only one reference. Otherwise confirm a miss with a note describing the checks made. Unchecked titles remain separate from misses.
4. Check collection history and document missing days, failed collectors or other coverage limits. Once all references are checked, finalize the result. **Recall = found reference titles / all titles in the frozen reference list.** Filter by **Confirmed missing** to see the gaps. An empty collection or partial check does not display a recall percentage.
5. Final results are locked. Copy a list to change its entries or period and run another check. Deleting a list/check preserves discovery records.

This is retrospective reference-set coverage, not market-wide recall, audience relevance or an unbiased benchmark. A list assembled from the discovery inbox itself cannot assess unseen gaps. New observations do not silently enter a frozen check. If any frozen discovery evidence is deleted or expires under the existing 29-day retention policy, the entire result becomes unavailable and its labels, match notes and coverage note are removed. Original human-curated title definitions remain available to copy. There is no automatic collector change, model training or research launch.

### Research spending decisions

Open a title and choose **Review spending decision**, or use **Review research spending** beside its completed scorecards. Choose **Pause paid research** or **Allow internal reference research**, then record the reason and intended use. Saving never launches a research job. The decision history records the signed-in teammate, time, and completed-review context.

A pause is enforced before title-page research, revisions and comparison calls, including server-side batch preflight and worker checks. A mixed batch containing a paused title is rejected before any of its work starts. Paused titles are disabled in the small-batch picker and can be found using **Work to do → Paid research paused**. Existing briefs remain readable and reviewable. A later explicit allow decision restores the normal research/budget rules; it is not approval for audience-facing use.

Decisions cannot change while a research/comparison batch is active or while the title has unfinished scorecard reviews. Partial peer answers are not disclosed. Reasons are required, concurrent/stale edits are rejected, and decision/history records expire with the discovery observation they reference. General source discovery is separate from these per-title controls.

A mature source label or a failed review gate does not automatically pause spending. The feature implements an attributed, reversible editorial decision; an automatic age-rating policy still requires the team's audience rubric and ownership decision.


### Deeper evidence collection

In **Title workspace**, open an eligible A24 or WEBTOON title and choose **Research deeper → Collect evidence and create brief**. Finish any outstanding scorecard reviews first. The small-batch picker also offers deeper research. A paused title stays blocked. Each run creates a new reviewable brief; nothing is accepted or put into production automatically.

The brief keeps its six sections. **Trend evidence** adds fourteen complete daily English Wikipedia article-pageview counts, compares two seven-day totals, and links the original measurement response. The window ends two days before collection to avoid an incomplete current day. This is worldwide article attention, not search volume, show views, target-audience demand or causal retention. Series-level attention may cover other seasons and news. Missing days, ambiguous work matches and unavailable sources remain unavailable, never zero. A zero baseline has no percentage change.

**Story angle → Scene mechanics to investigate** names a documented moment, creative interpretation, original Bumpp research direction, alternative explanation and disconfirming test. Each note links an exact source passage. Up to two matching public editorial pages can supply second-hand scene reports. The agent does not watch or hear the work. Optionally attach or paste a `.txt`, `.srt` or `.vtt` transcript excerpt (18,000 characters maximum), identify its episode/original source and confirm its use. Original timecodes remain source text; transcript analysis does not establish performance, cinematography or audiovisual inspection. A confirmed English Wikipedia work link can resolve ambiguous automatic matches.

The collection ledger in **Evidence gaps** records source kind, URL, collection time, truncation and failed retrievals. Claim and suitability citations use their actual source, not the original catalog URL. Creative interpretations remain draft hypotheses. Existing scorecards, comments, editorial lessons and frozen-evidence improvement comparisons work with this evidence. Revisions of deep briefs repeat bounded deeper collection; supplied transcript attachments are not reused, and a fresh attachment can be supplied through Research deeper. Earlier versions remain preserved.

Each title uses at most two Firecrawl searches, four page requests (including the title page and article identity check), one Wikimedia request and one model call. Existing page/model limits remain unchanged. New defaults are six search requests and ten attention requests per UTC day (`BUMPP_RESEARCH_DAILY_SEARCHES`, `BUMPP_ATTENTION_DAILY_REQUESTS`). Whole-batch preflight checks worst-case capacity, so a three-title deep batch may require reducing its size. There are no retries or new schedules. Partial enrichment failures can still produce a cited title brief with explicit gaps. Saving a source still does not activate collection.

Pending transcript inputs are private, absent from run-status responses and deleted after completion, failure or restart; captured evidence follows the existing 29-day retention and deletion rules. Transcript text is sent to the selected research provider. It is never placed in the public repository. Public source retrieval is limited to an explicit editorial-host list and rejects identity changes, access walls and non-content destinations.

Connector references: [Firecrawl search](https://docs.firecrawl.dev/api-reference/endpoint/search) and [Wikimedia page metrics](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/examples/page-metrics.html). Google Trends, trailer analytics, discussion-volume series and full audiovisual inspection remain separate future connectors.


### Editorial direction for scene insights

Research instructions incorporate the November 29 editorial feedback: identify a precise documented encounter and its participants, desire, turn and unresolved consequence; acknowledge missing details instead of inventing a scene; keep applications focused on watched serialized Roblox-native shows and microdramas; and separate creative hypotheses from actual audience evidence. Proposed comparisons name a viewer outcome and disconfirming result. A useful creative reference, current attention opportunity and audience-supported show direction are distinct conclusions. This instruction update affects future briefs and leaves earlier versions, scorecards and creative frameworks intact.


### Pre-publication checks for deeper research

Deep briefs now require a separate model review of every cited observation and scene against its selected passage. The check also examines suitability wording, scene specificity, show relevance, and proposed test direction. No approved target-audience rubric or full content inspection is currently available, so these briefs must keep suitability unverified. Scene tests separately record conditions A/B, the viewer outcome, supporting results, and weakening results. They remain research proposals.

Each title uses two model calls normally, at most four with one correction and recheck. Every call uses the shared daily budget. Missing checks, unsupported claims, invalid output, or repeated failures prevent a new brief from being saved. Run history retains audit issues and reported usage. A machine pass is not a human scorecard or proof of causal audience appeal. Quick title-page briefs and frozen comparison experiments retain their existing checks; they are not labelled as having passed this deeper-research gate.

An explicit maintenance action can withdraw an unstarted latest brief before replacement. It records actor, date and reason, preserves the original brief and comments, and removes only an empty review assignment group. It refuses if anyone has claimed, drafted or submitted a review. Withdrawn versions remain readable in history and cannot be reassigned automatically.

Detailed quality reviews must explain each claim and test verdict, including test wording in next steps and creative notes. Missing revision explanations enter the bounded correction pass. An internal retry can reuse matching evidence collected within the past day, preserving its original timestamps and consuming only model requests; it never resets collection budgets or implies fresh retrieval. Normal title, review, spending, version and expiry guards still apply.

OpenAI deeper research and quality checks use strict structured-output schemas so scene test fields, revision responses and detailed audit rows cannot silently disappear. Server validation still checks limits, citation binding, completeness, and verdicts; the separate semantic audit remains necessary. Incomplete responses, refusals, and provider errors fail closed. API reference: https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses

The final gate requires deeper-research observations and documented scene moments to be exact contiguous excerpts from their selected source passage. Creative interpretation stays separate. Every comparison uses A with the proposed mechanism and a matched B without it; the system supplies the continuation-interest measure and logically consistent support/weakening outcomes. Main next-step and smallest-test text are derived from that single design, eliminating contradictory free-form restatements. This does not establish causal validity or audience fit; humans still evaluate the proposed comparison and evidence.

The model selects prepared excerpt IDs rather than copying or paraphrasing factual text. The server supplies the selected original words and passage citation, and rejects invented IDs. This avoids source transcription changes while retaining separate creative hypotheses. Scene selection is limited to two supported excerpts; no scene quota is filled with unsupported narration.


### Interface alignment — November 30, 2026

**Discovery inbox** is the title research/review workspace (previously labelled Title workspace). **Evals** is the quality dashboard. **Team & tools** holds allocation, improvement tests, raw source captures, editorial briefs, run history and connections. Existing title/version links continue to work. Source captures retains the earlier collection view, including videos and homepage records that are not reviewable title briefs.

On wide desktop screens, the title list, six-part brief and scorecard sit side by side. New visitors see All questions; Guided review remains available and explicit layout preferences are remembered. Mobile starts in Guided review unless a preference was previously saved. Research and spending controls move into Research & history for titles with briefs. A spending pause and failed-run notices remain visible. Start review and submission progress remain above the panels; the disabled submit action explains missing answers, comments, tags or the decision.

Source metadata is visible in the brief header. Long saved passages have an ellipsis and Read full text; original text is preserved without rewriting or deleting evidence. Trend measurements, scene insights, proposed tests and collection details expand within their relevant section. This is presentation compaction, not a guaranteed 150-word rewrite of old briefs. Definitions are accessible at the top of the scorecard, and decisions use the published three-option labels and meanings. The editor uses tighter question rows and persistent save/publish controls. Evaluation formulas, scorecard definitions, permissions, suitability policy and research behavior are unchanged.

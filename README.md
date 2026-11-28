# Blue Micro Production

Audience research and creative development for Blueberry / Bumpp's Roblox-native storytelling.

**Current stage: audience discovery. Episode development is on hold.** The first milestone is an evidence-supported audience brief and a set of testable story hypotheses. No audience study has yet been run, and no demographic majority has been established for the reference shows.

## Run the intelligence workbench

A local, single-user intelligence pilot is now implemented. Start with the [workbench quickstart](intelligence/README.md) and [implementation status](docs/production-engine/IMPLEMENTATION_STATUS.md). It includes synthetic demo data, a YouTube collector, optional Claude-assisted evidence review, editorial decisions and Markdown briefs. Live collection and model calls are off by default. A dedicated Google Cloud pilot is being deployed; see the [deployment runbook](deploy/gcp/README.md) for its access model and launch requirements. Automatic episode production remains inactive.

## Start here

| Document | Purpose |
| --- | --- |
| [Research scorecard implementation plan](docs/production-engine/RESEARCH_SCORECARD_PLAN.md) | Local implementation: compact briefs, team labelling, editable scorecards, Evals and measured feedback; rollout pending |
| [Bumpp audience bible](docs/research/07-microdrama-audience-playbook.md) | Primary audience reference for show development and finished-show review, with five cohort profiles |
| [Research overview](docs/research/README.md) | Scope, provenance, completed work and limitations |
| [Supplied Bumpp documents](docs/bumpp-reference/README.md) | Audience bible, story framework, ten-show script volume and Roblox theater spec |
| [Detailed industry report and Claude Design handoff](docs/research/industry-report-2026-11-22/README.md) | Market and company analysis, dated statistics, 36-slide brief and chart-ready data |
| [Top 10 micro-drama companies](docs/research/micro-drama-market/README.md) | Company profiles, ownership, monetization, dated metrics and sources |
| [Operating structure and Miro maps](docs/production-engine/README.md) | Start here for the four-stage system, linked diagrams and specification hierarchy |
| [Live feed registry](docs/production-engine/intelligence_feeds.json) | Nine external feeds plus Bumpp first-party learning; bounded universes and inactive connector states |
| [Authority panel](docs/production-engine/authority_panel.json) | Ten supplied creator candidates for amplification, with account verification still pending |
| [Intelligence templates](docs/production-engine/INTELLIGENCE_TEMPLATES.md) | Daily findings, story decoding, weekly opportunities and first-party learning records |
| [Content intelligence playbook](docs/production-engine/CONTENT_INTELLIGENCE_PLAYBOOK.md) | Ten dynamic feeds, story decoding, three independent scores, daily intelligence and weekly editorial decisions |
| [Agent operating model](docs/production-engine/AGENT_OPERATING_MODEL.md) | Eight agent roles mapped to the 18 steps, continuous research, data access and implementation gates |
| [Production-engine blueprint](docs/production-engine/ENGINE_BLUEPRINT.md) | How AI shows are made; proposed Bumpp pipeline, tools, roles, quality gates and build backlog |
| [AI versus conventional production](docs/research/micro-drama-market/AI_VS_TRADITIONAL.md) | Generated footage, human filming, AI assistance and evidence limits |
| [Audience evidence](docs/research/01-audience-evidence.md) | Public market research and candidate audience segments |
| [Reference mechanics](docs/research/02-reference-mechanics.md) | Timestamped Walden analysis and comparisons |
| [Story and format hypotheses](docs/research/03-story-and-format-hypotheses.md) | Six candidate arcs and nine additional creative variables |
| [Validation playbook](docs/research/04-validation-playbook.md) | Recruitment design, evidence gates, roles and iterative workflow |
| [Hypothesis register](docs/research/05-hypothesis-register.json) | Fifteen untested hypotheses with explicit status |
| [Comment observations](docs/research/06-walden-comment-observations.json) | Twenty bounded qualitative observations; no demographic inference |

## Micro-drama market findings

The November 21, 2026 market comparison covers ten apps/operators selected by Q1 2026 estimated worldwide app purchase revenue. The production comparison distinguishes disclosed AI-generated releases, mixed catalogs, conventional filming and parent-level AI capability. Sources, dates and uncertainty sit beside the claims. These adult-market business benchmarks do not establish the audience or story preferences for Bumpp.

## Supplied creative and product context

Four [user-supplied documents](docs/bumpp-reference/README.md) are preserved as November 21, 2026 snapshots. Together they define a proposed 16–19 core design target, five audience cohorts, a story-development framework, ten scripted launch drops and a Roblox theater destination. Their strategic choices, reported scores and platform assertions retain their source status; this import is not an independent audience validation or authorization to produce episodes. The reference index connects them to the next company-analysis and agentic-loop pass.

## What we are trying to learn

1. Which viewing behaviors distinguish Roblox drama audiences from Roblox players generally?
2. Which age groups, viewing occasions and motivations should guide the creative brief?
3. Which relationships and story territories warrant development?
4. What evidence would change our assumptions before production begins?

The original “16-year-old girl in Los Angeles” was a supplied review persona, not a research finding. The working audience hypothesis is behavioral: viewers interested in serialized Roblox roleplay and character relationships. Age, gender, geography and active playing remain separate research questions.

## Workflow

Select an unresolved hypothesis → state supporting and disconfirming evidence → select a research method → collect actual observations → document scope and limitations → update the register → review the audience brief.

See the [validation playbook](docs/research/04-validation-playbook.md) for the decision gates. Passing a research gate does not authorize episode production; resuming development requires an explicit project decision.

## Repository boundaries

This repository contains research, references and a local intelligence application; it has a dedicated cloud pilot deployment in progress and no released episode. It contains original analysis, links to public sources, proposed procedures and the four explicitly authorized Bumpp documents, including supplied script drafts and a product spec. Their original labels are preserved. The separate unpublished internal-document collection, participant contact information and raw third-party transcripts are not included.

Source inspection date: November 21, 2026. Findings are date-bounded. Reference creators' production methods, audience demographics and causal success drivers must not be inferred from their popularity.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Preserve the distinction between evidence, interpretation and proposed creative choices. No license grant for third-party works is implied by linking to them.

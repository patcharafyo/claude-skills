---
name: architecture-diagram
description: Create or update architecture diagrams, service and data flows, editable draw.io files, and offline interactive HTML architecture guides. Use for complete engineering handoffs, resource groups and database zones, functional flows, deployment environments and approval gates, animated scenario or Q&A trace playback, version comparisons, and architecture cost estimates.
metadata:
  version: "3.1.0"
---

# Architecture Diagram

Start with what a reader needs to understand. An existing drawing, user format, language or design brief takes priority over the defaults here. Paths below are relative to this skill directory. Run Python 3.10+ helpers by absolute path when working elsewhere.

## Choose a deliverable

- **Interactive or editable** — use [the model guide](reference/model.md), [worked JSON](examples/library.json) and `scripts/architecture.py`. Build diagrams, the connection table, scenario playback, evidence and editable costs from one reviewed JSON file. Provide the requested outputs. Preserve the model for updates.
- **Classic single-page document** — use [classic layout](reference/classic.md), [geometry](reference/primitives.md), `template.html` and `scripts/svgkit.py` for a carefully composed overview, legend, numbered table and detailed zoom-ins. Use `page(..., artifact=False)` for an ordinary file. Keep existing classic pages compatible. Pick this for bespoke geometry or a script-free static diagram.
- **Repository or deployment review** — [evidence guide](reference/evidence.md) covers offline discovery, snapshot comparison, drift and change reporting. Treat discovery as leads. Read the files behind each architectural claim.
- **Delivery** — [checks and publishing](reference/delivery.md) covers validation, local HTML, embedded readers, private Sites and draw.io. Build locally unless publication is requested. A generic example belongs in a public skill. Keep real traces, pricing ledgers, infrastructure names and private deployment records inside their intended audience.

## Keep the classic look

Start with the whole system, a one-sentence request path, a caption and the numbered connection table. Use black and white with muted neutral grays, a restrained professional blue accent, two-tone service boxes and blue underlines. Default to blue on new work and on refreshed documents unless a requested brand or palette takes precedence. Set `accent` to `blue` when upgrading older orange models. Keep official service icons in their original colors. Keep neutral rounded deployment zones, centered component boxes, top-right icon tiles, dark circular numbers, orthogonal arrows and an in-diagram legend. Use solid lines for runtime, dashed lines for deployment or startup and one accent for the main path. Include only the relevant legend keys. Preserve the dot grid in the interactive view. During replay each moving dot shows how far a call has progressed in its recorded or simulated interval.

## Build the full architecture

When asked for full architecture or a multi-team review, use [the engineering guide](reference/engineering.md) and [complete example](examples/engineering.json). Keep the concise overview first. Add separate diagrams for the following questions, with matching HTML and editable draw.io pages.

- **Infrastructure** — Which environment, account, resource group, region, availability zone, network and subnet contain each component? Show shared and external boundaries and the links across them.
- **Data** — Which service owns each database, schema and storage location? Show writers, readers, identities, retention, backup and recovery.
- **Development** — What does each function do in sequence? Include the triggering actor, inputs, decision points, data changes, outputs and failure or retry paths.
- **DevOps** — Which branch and artifact reach each environment? Show build, tests, gates, approver roles, decisions, configuration, validation and rollback. Separate service test jobs from test deployments. Distinguish what ran, what is configured and what remains proposed or unknown.

## Prepare a developer handoff

For a developer audience, default to one editable multi-page draw.io document and the matching offline HTML. Give the first page a high-level purpose and the following pages one technical question each. Highlight one to three services per view. Reuse the same IDs and numbers. See [model and developer handoff](reference/model.md) for service names, hardware, scale, identity, access, ports and icon rules. Include the generated service inventory and connection register. Check the file in a local editor or viewer when possible. Make a separate shareable model without restricted traces or pricing when the audiences differ.

## Design from evidence

1. Identify the environment, audience and date. For code, record the revision and inspect that tree, e.g. `git show REV:path`. Note relevant uncommitted differences. A design, a checked-in setting, an observed deployment and a successful end-to-end run are different evidence. Give claims a source and mark proposals or unknowns.
2. Trace a request in order. For every connection capture caller, destination, protocol, identity, payload and constraints. Describe credential ownership without values. Separate direct calls from a shared library, scheduled work from user actions, and failures from happy paths. Preserve stable IDs when updating.
3. Choose views that answer distinct questions. An executive overview can show a small critical path. Deployment, data flow, access, and recovery views can reuse its IDs. Split crowded diagrams. Keep explanations in the reader's language and technical identifiers intact. Use the supplied service icons or neutral glyphs. Respect light and dark modes.
4. For a playback request, use real timestamps when provided. Include what each call asked and returned, evidence and outcome. Compare alternatives on the same clock. Label simulations clearly. Never describe simulated sequences as measured runs. Keep the distinction between benchmark dates and current deployments.
5. For estimates, label quantities, units, price dates, rate sources and exclusions. Split one-time work from monthly usage, platform from model calls, OCR, embeddings, ranking and training. Leave missing rates unpriced. Distinguish incremental cost from the complete bill.
6. Check the requested outputs and identify limitations. Deliver usable paths or links. Report the source snapshot, assumptions, material omissions and what was actually tested.

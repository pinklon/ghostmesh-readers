# GhostMesh Readers repository authority

For every Reader or Scout publication, fetch current GitHub main and read this file and the [release runbook](docs/READER_RELEASE_RUNBOOK.md). For a Reader, use the [one-pass checklist](docs/NEXT_READER.md). For Scout, follow [research and corrections](docs/SCOUT_RESEARCH_CONTRIBUTING.md) and [release events and feeds](docs/SCOUT_AND_FEED.md). Do not rely on an old checkout, prior agent memory, historical deployment receipt or legacy PR instructions.

Every new Reader (#76 onward) must satisfy the [mandatory complete-edition contract](docs/NEXT_READER.md#mandatory-complete-edition-reader-76-onward) before review: Folio, Thinking, both relationship planes, Sources/Evidence, original article share artwork and meaningful supporting graphics. Do not wait for the owner to restate these requirements.

## Sole publication destination (effective November 28, 2026 Pacific)

- Canonical: https://readers.ghostmesh.ai/
- Cloudflare Pages project: ghostmesh-readers; production branch: main.
- Build from the exact qualified checkout: python3 -m scripts.build_public_site --canonical-output /absolute/path/to/new-output (new path outside site/).
- The runbook governs the qualified preview, existing review, exact-head owner publication authority, protected merge, Cloudflare deployment and live readback.
- https://youtube.shareplane.malott.ai/ is a permanent 301 compatibility redirect, not a publication destination.
- Netlify is retired as a publisher. Do not deploy there, request a build hook, use its previews or claim its deploy as success. On Cloudflare failure, HOLD; never fall back to Netlify. An old project is retained only for separately authorized rollback custody.
- Existing public/source privacy, editorial, review and evidence boundaries remain unchanged. No second publisher, automatic provider fallback or new approval layer.

The [Cloudflare transition](docs/READER_RELEASE_RUNBOOK.md#cloudflare-destination-transition-reader-76-onward) supersedes historical Netlify build, preview and refresh references, including in the README. The search reconciliation workflow observes only. Verify the search inputs in the approved canonical build.

## Prepare and check once

1. Identify the publication and its current authority, audience, reviewed source and last good revision. Honor any active freeze or explicit hold. Preserve [bounded Scout authority](docs/SCOUT_RESEARCH_CONTRIBUTING.md#bounded-scout-authority-owner-approved-november-17-2026-utc) within its stated limits.
2. Keep the private source outside this public repository. Complete the editorial, evidence, artwork and relationship decisions together. For a new Reader, use the existing [Makefile](Makefile). Run `make reader-prepare` once in the isolated candidate to regenerate and check projections. For an already generated tree, run `python3 scripts/generate_site.py --check` and `make reader-check`. These local checks cannot qualify a release.
3. Bring the exact head, CI, independent editorial and privacy findings, and desktop and phone preview together for one owner decision where required. Keep private reviews private. Reuse unchanged evidence and requalify changes under the runbook. Source preparation and merge alone cannot establish delivery.
4. Confirm the served article and source disclosures, artwork, both relationship sections, canonical URL, catalog, search, feed and knowledge links as applicable. Record the deployed revision, checks, time and independent result. Report a missing discovery update separately. Never repeat a release to repair an index.

## Corrections, withdrawal and recovery

Keep the original ID, reason, prior evidence and approved replacement or withdrawal scope. Use the same publisher. Check direct and discovery routes, related links, downloads and media as applicable. Preserve prior Scout release events and the citation review required by the [knowledge contract](ARCHITECTURE.md). Removing a listing alone does not remove a file.

If the response is lost, stop writes. Reconcile the live deployment and canonical content against the qualified output. If rollback is needed, verify the prior immutable output, current authorization and affected scope first. Verify again after recovery. Hold on missing evidence or provider failure. Keep [historical validation](docs/VALIDATION.md), [prior reviews](docs/REVIEW.md) and [inactive adapters](INTEGRATION_PLAN.md) separate from the current result.

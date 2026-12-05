# GhostMesh Readers repository authority

For every Reader or Scout publication, fetch current GitHub main and read this file, docs/READER_RELEASE_RUNBOOK.md and docs/NEXT_READER.md (Scout: docs/SCOUT_RESEARCH_CONTRIBUTING.md). Do not rely on an old checkout, prior agent memory, historical deployment receipt or legacy PR instructions.

Every new Reader (#76 onward) must satisfy the [mandatory complete-edition contract](docs/NEXT_READER.md#mandatory-complete-edition-reader-76-onward) before review: Folio, Thinking, both relationship planes, Sources/Evidence, original article share artwork and meaningful supporting graphics. Do not wait for the owner to restate these requirements.

## Sole publication destination (effective November 28, 2026 Pacific)

- Canonical: https://readers.ghostmesh.ai/
- Cloudflare Pages project: ghostmesh-readers; production branch: main.
- Build from the exact qualified checkout: python3 -m scripts.build_public_site --canonical-output /absolute/path/to/new-output (new path outside site/).
- The runbook governs the qualified preview, existing review, exact-head owner publication authority, protected merge, Cloudflare deployment and live readback.
- https://youtube.shareplane.malott.ai/ is a permanent 301 compatibility redirect, not a publication destination.
- Netlify is retired as a publisher. Do not deploy there, request a build hook, use its previews or claim its deploy as success. On Cloudflare failure, HOLD; never fall back to Netlify. An old project is retained only for separately authorized rollback custody.
- Existing public/source privacy, editorial, review and evidence boundaries remain unchanged. No second publisher, automatic provider fallback or new approval layer.

Historical Netlify references describe completed past work, not live instructions.

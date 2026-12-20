# GhostMesh Readers

The public, video-first companion to [SharePlane](https://shareplane.malott.ai/). The Readers site is deliberately separate from SharePlane Production and private ReasonPack processing.

**Live canonical collection:** https://readers.ghostmesh.ai/ (Cloudflare Pages, verified November 28, 2026). **Legacy continuity:** https://youtube.shareplane.malott.ai/ permanently redirects to the canonical hostname, preserving path and query. Reader #76 and later publish exclusively through the Cloudflare release runbook.

**Publication authority:** Cloudflare Pages project `ghostmesh-readers`, branch `main`. The old Netlify project is rollback custody only, not an active publication or preview destination. See [AGENTS.md](AGENTS.md).

## Provider-neutral preview build

Run `python3 -m scripts.build_public_site` from the repository root and serve the resulting `site/` directory. For a hosted preview or release, use the canonical-output build below. The output contains only public static files; no hosting credential is required. A Cloudflare preview must preserve canonical URLs, response headers, feed content type, search coverage, and the existing public evidence boundary. Cloudflare is the sole production destination; Netlify builds are prohibited. No DNS or provider refresh-hook change is made by this build.

The local Cloudflare Pages compatibility check uses `npx wrangler@4.121.0 pages dev site --compatibility-date=2026-08-11 --ip 127.0.0.1`. Verify canonical routes, decoded response bytes and security headers against the generated directory, plus the RSS content type and unknown-route 404. A hosted preview and DNS cutover remain separate from this local check.

## Canonical Reader destination

For a new Cloudflare candidate, run `python3 -m scripts.build_public_site --canonical-output /path/to/new-directory`. The directory must not exist. The command uses the same verified static search build, then projects delivery URLs to `https://readers.ghostmesh.ai` in the separate output directory. It does not change authored Readers, historical release events, original receipts, selected artwork, or the authored `site/` files. The raw directory is not the canonical deployment artifact.

The projection changes only known local URL attributes, discovery routes, Reader search URLs and derived page-hash bindings. The existing knowledge manifest is regenerated against the served projection; its source/schema hashes and semantic IDs stay intact. The generated `/.well-known/ghostmesh-origin-migration.json` binds the exact original and projected bytes for every changed file. Unexpected legacy hostname occurrences or mismatched prior page digests fail the build. Preview and exact-head production activation remain distinct decisions. The old-domain redirect is already active.

## Small page and asset corrections

For isolated text, HTML, CSS, JavaScript, image, or metadata corrections, edit only the affected source or published `site/` members and any demonstrated deterministic dependents. Inspect the changed-file diff and run focused existing checks for that scope; reuse passing evidence when inputs have not changed. Do not regenerate unrelated Readers, trigger a full content refresh, add a second publication path, or invent another validation or approval layer for a small correction. Use the authorized Cloudflare release path in the runbook for the canonical collection; the provider may process the site directory, so do not claim verified member-only upload without provider evidence. Shared template or generator changes justify their actual broader dependent outputs. Preserve the existing owner publication decision, source/privacy boundaries, and required release checks.

## Add a Reader

Use the [Reader release runbook](docs/READER_RELEASE_RUNBOOK.md) for the single-owner queue, review handoff, normal Git/Cloudflare path, denial handling, and production receipt. The content contract below remains the authoring standard.

For the next candidate, use the [one-pass checklist and creative design contract](docs/NEXT_READER.md) and run `make reader-prepare` once after the complete source-qualified manuscript, catalog entry and review inputs are staged. The target invokes the existing generators and local checks; hosted CI and owner publication authorization remain separate. `make reader-check` reruns the same deterministic checks without regenerating files.

The [Scout and RSS source contract](docs/SCOUT_AND_FEED.md) describes the separate public-safe review input and stable release events used by the generated `/scout/` page and `/feed.xml`. Scanner watchlists and private source artifacts are never direct site inputs.

1. Select any published, owner-accepted Reader as the baseline best suited to this source (including #65 or #66); note the choice in the PR. Adapt its structure without copying source-specific claims or evidence. Choose the [editorial length](docs/READER_RELEASE_RUNBOOK.md#video-reader-template-and-length). Use the existing player with a direct source fallback and timestamps where the source supports seeking.
2. Put the three-part [Reader brief](#canonical-reader-brief) near the top, before the long analysis: what the video is about, why the intended reader should care, and what GhostMesh takes away. Follow it with a verdict that says who should watch, what to watch or skip, what to verify, and what to do next. Ground the call in this video's strongest and weakest evidence. Distinguish a speaker's experience from a measured result and GhostMesh's inference from either.
3. Publish original editorial analysis, source-video timestamps, and a sanitized machine-readable `receipt.json` with claim-level provenance and evidence hashes. Keep copied media, source captions, and transcripts in access-controlled private custody, with hashes and an honest account of what was actually inspected. A verified private ReasonPack can establish custody, but is not required for every source-qualified Reader. Do not call loose retained files a verified pack. Never copy or commit third-party transcript, caption, or media files into `site/`, even if no page links to them. Receipt metadata must omit signed stream URLs, credentials, private paths, and nonpublic details.
4. Update `content/catalog.json` and the Reader template, then run `python3 scripts/generate_site.py`; keep all existing slugs.
5. Run the [draft preflight](docs/READER_RELEASE_RUNBOOK.md#draft-preflight) and inspect desktop and narrow-screen layouts before requesting editorial acceptance. The existing GitHub workflow runs the structural tests before the authenticated release check.
6. Review the proposed change, merge into `main` only after checking the private source-custody record, exact public claims, independent editorial/privacy review, and site checks, then deploy the qualified canonical build and check Cloudflare production. Confirm the source video, editorial analysis, and receipt load while private transcript and caption URLs remain unavailable.

## Source custody and publication

Reader publication qualifies the **specific public analysis**, not the ReasonPack acquisition system. A candidate may use a verified private ReasonPack or a private, hash-identified capture set with a truthful source identity, coverage, acquisition method, and limitations. The public receipt must say which it is. Automatic captions, sampled frames, and partial audio may support bounded, attributed criticism; they do not verify exact unheard speech, an unseen demonstration, third-party consent, completed transactions, or outcomes. Check those points directly when the proposed claim depends on them, or narrow the claim. An independent editor checks the exact public copy and its evidence before owner-authorized release.

Canonical ReasonPack production readiness, Gmail/runtime commissioning, cross-site graph admission, and publishing-provider migration are separate workstreams. None is a universal prerequisite for a reviewed Reader on this static site. This policy grants no permission to retry a denied source or runtime operation. Public media/caption privacy, source honesty, generated-site validation, and the owner's release decision still apply.

## Canonical Reader brief

Every future publication must answer these three questions plainly and visibly near the top of the Reader, before the source route, evidence ledger, or detailed critique. Use the questions as headings or equally clear labels; do not make readers infer the answers from a thesis or claim audit.

1. **What is the video about?** Give a short, accessible overview of its subject, speaker, main argument or demonstration, and what happens in the video. State the video's story before evaluating it.
2. **Why should a reader care?** Name the audience and the practical decision, risk, opportunity, or useful idea the video raises. Say when it is worth watching and when a reader can reasonably skip it.
3. **What does GhostMesh take away?** State GhostMesh's own conclusion and its practical consequence: an action, bounded experiment, design rule, or reason to hold judgment. Tie it to the source evidence and label inference. A generic recap or a restatement of the speaker's pitch does not satisfy this item.

The near-top verdict should turn the brief into a recommendation: useful source timestamps, sections to skip or verify, and a next step. Keep claim-level scrutiny and custody details below this reader orientation. Include matching `overview`, `whyItMatters`, and `ghostMeshTakeaway` fields in the sanitized receipt so the public editorial intent is inspectable alongside the claim map. `scripts/check_site.py` enforces the visible brief and matching receipt fields for every Reader, including migrated editions. During review, read the brief on its own; a reader should understand the video, its relevance, and GhostMesh's conclusion without needing the evidence ledger.

## Hosting separation

The public site is immutable, static Git content. Mac Studio, Hyperion and the GhostMesh VPS can propose new content but none is required to keep the site available. Each production deployment must be traceable to a Git commit. Do not publish private media packs, email addresses, credentials, machine paths, private agent histories, or nonpublic SharePlane Works.

## Hosting connection

The canonical destination is Cloudflare Pages `ghostmesh-readers`, branch `main`, at `readers.ghostmesh.ai`. The generated `site/` directory is the source for the separate canonical-output projection. The legacy hostname redirects at Cloudflare; the old Netlify project is retained only as rollback custody. Use the existing provider-neutral build; the legacy refresh hook is retired. Any future automatic Cloudflare refresh requires separate commissioning. Do not change DNS or provider settings during a routine Reader release.

## Recovery

Restore a previous verified Cloudflare Pages deployment only under separate rollback authority, or revert a publication commit under the existing repository policy. Retain the prior Netlify deployment as rollback custody only until separately retired; never publish new bytes to it. Do not force push or delete the public history as a routine rollback.

## Public evidence boundary

The site and repository are public. No third-party video, audio, full transcript, subtitle, or caption artifact belongs in their current source trees, including unlinked files. Publish source links, bounded quotations when warranted, independently authored criticism, and sanitized receipts instead. Keep source artifacts private and hash-verifiable. Deleting a file from the current tree does **not** erase it from Git history or historical Netlify deploy URLs; address historical exposure separately, without force-pushing or destroying private evidence.

## Normalized publishing contract (Issue 23)

For low-risk Reader editorial decisions, `content/editorial-depth/<slug>.json`
may retain Tony's explicit conversational acceptance alongside the exact authored
article and evidence-revision SHA-256 values. This is a transparent editorial
declaration, **not** cryptographic authentication of the conversation. The
existing native GitHub comment route remains supported. For Reader #48 onward, an explicit owner decision to **publish** the reviewed
candidate may cover draft readiness, protected merge, and the canonical Cloudflare
Production deployment in one approval, provided the exact head and required
checks remain valid. Editorial-only acceptance never implies publication.
See the [v2 release contract](docs/READER_RELEASE_RUNBOOK.md#reader-release-contract-v2-owner-approved-november-9-2026).
This changes no source evidence or privacy boundary and never permits an agent
to invent approval. See Reader #45 for the first approved use of this proportionate rule.

All 13 existing Readers and future editions now use the same structural gate. There are no grandfather exceptions. `content/catalog.json` is the authoring authority for identity, brief, classification, source metadata, claim inventory, references, relationships, editorial ordering, theme variant and revision history. `content/readers/<slug>.html` retains the original analysis and source controls, with bounded generation slots. Edit these inputs, then run:

```sh
python3 scripts/generate_site.py
python3 scripts/check_site.py
python3 -m unittest discover -s tests -v
```

Commit both inputs and generated `site/` files. Hosting serves the canonical-output projection of `site/` with no runtime package installation. The build verifies the public unified search projection alongside the generated static Reader site. CI rejects drift. The declarative schema is `content/catalog.schema.json`; the standard-library checker additionally enforces cross-record identities, references, timestamps, privacy, all existing routes, sitemap, bounded homepage and the complete non-JavaScript archive.

Each Reader now records a dated `relationshipReview` against the full catalog, its exact directed targets, and a substantive rationale. A Reader can have zero connections when the review explains why no local comparison qualifies. The release gate rejects missing, stale or inconsistent assessments. `/map/relationships.json` projects the catalog's reviewed local editorial routes for machines; `/map/`, each Reader's related section and its receipt project the same canonical edges. A topic route is navigation, not independent corroboration or SharePlane graph admission.

The homepage has one manifest-selected feature and six compact cards. `/readers/` provides text search, category and tag intersection, latest-first, title and authored editorial-order sorting. Six static category routes work without JavaScript. Empty categories explicitly say that no Reader is classified there. No graph admission into SharePlane, Tony Brain or Library Atlas is implied by these local public reading routes.

Reader source players share one generated aspect contract. `source.mediaAspect` records the intrinsic shape: `16:9`, `9:16`, `1:1`, or `unknown`. The current 12 landscape videos and one portrait Reel were checked against read-only public metadata in [the aspect evidence table](docs/PLAYER_ASPECT_EVIDENCE.md). The generator refuses to embed a source with an unknown aspect; that source stays link-only until dimensions are checked. The visual frame is wide by default, while a portrait or square frame has a centered width limit. All embeds remain opt-in, with external source links and original timestamp controls. `tests/player_regressions.cjs` renders all 13 pages at desktop/mobile widths plus synthetic landscape, portrait and square fixtures using local Chrome; no media download is needed.

`/knowledge/` is a versioned public projection. The Reader directory, counts and separate claim-register JSON come from `content/catalog.json` and the generated published pages. After `python3 scripts/generate_site.py`, run `python3 scripts/knowledge_contract.py`; it refreshes Reader identities and page hashes in `knowledge/v0.1/readers.source.json` and regenerates eight deterministic static outputs. Both generators' `--check` modes reject stale committed outputs in CI. The narrower v0.1 citation graph still admits a Claim-to-EvidenceSource link only after an editor adds its exact statement, anchor and source URL to the knowledge source; the validator checks that provenance against the published page. If a cited Reader page changes, the existing citation hash remains pinned and the generator fails until an editor reviews the passage and explicitly rebinds it. New Readers and claim assessments appear in the directory automatically when the publisher runs the existing generators, but citations are not inferred and no status is upgraded by code. The [canonical build](docs/READER_RELEASE_RUNBOOK.md#cloudflare-destination-transition-reader-76-onward) verifies the public search inputs for Cloudflare Pages. The reconciliation workflow is read-only. Verify search at release and hold any separate refresh until authorized. Run the site checker and all tests before publication. `ARCHITECTURE.md` and `INTEGRATION_PLAN.md` describe the contract and inactive downstream adapters.

Every Reader carries the three-question brief before its source player, explicit recommendation and proposed architecture impact, dated corroboration/counterevidence register, sanitized receipt and qualified related-thinking disposition. Historical analysis and source-custody statements retain their original scope. A new receipt for an older page does not assert a fresh private-pack verification. An unverified claim is not silently promoted because another paragraph has a source. Vendor primary documentation supports documented statements, not independent performance confirmation. Reference dates distinguish publication, last file update and unknown measurement dates; sources sharing an evidence family are not independent replications.

**Canonical Reader presentation, owner-approved November 10, 2026:** Nate Herk Reader #50, *When Every AI Website Looks Good, What Makes One Actually Work?*, at PR #148 commit `b02a148443b4401d324463e1c80591669a724862`, is the visual reference for every future Reader. Its composition adapts to the content and media format, but the hierarchy, responsive rules, source navigation, evidence dossier, editorial routes, source ledger and publication-status treatment are required defaults. The earlier *The Second Brain Still Needs a Judgment* remains the design precursor. Specifically, use: a quiet **Corroboration & counterevidence** dossier with a sticky context column beside expandable, source-linked claim entries and explicitly stated evidence limits, followed by **Related thinking** as numbered, directed editorial relationship cards in a two-column desktop rhythm. Collapse both grids to a single readable column on narrow screens. The source-video timestamp navigator must keep its own deliberate typography, spacing, and touch targets rather than inheriting unstyled essay links; the handoff into article prose needs clear separation. Keep secondary SharePlane Work routes separate and labeled as compact editorial comparison cards, followed by a numbered source-custody ledger and a distinct publication-status notice. Keep this back matter subordinate to the essay, not raw bulleted manuscript copy. This is an owner-approved canonical visual pattern, not permission to invent corroboration, promote a relationship, alter locked prose, add runtime dependencies, or retrofit historical Readers without review. Nate Herk Reader #50 is the first draft-stage adaptation; maintain its source-limited posture until independent editorial qualification.

Preserve claim IDs when revising a proposition and record the reason and time in `revisionHistory`. Material conclusion changes need source-backed editorial revision. Recheck mutable incident and product claims before operational use. Do not infer current service state from historical GhostMesh operational descriptions. No recurring crawling or paid service is enabled. Automated checks cannot certify citation entailment, independence, reputation, completeness or currency: independent editorial review remains required.

No U+2014 character is allowed in authored rendered prose, metadata, public receipt display strings or generated text. The generator rejects it in catalog strings; the checker decodes HTML entities and checks rendered text and metadata. If an exact attributed quotation needs the character, do not silently rewrite it: revise the publication design or obtain an explicit, reviewable exception. This migration found no such quoted-character exception to retain. Historical before-state audit data is preserved separately from rendered publication copy.

Themes open in the established dark GhostMesh appearance and offer local `system`, `light` and `dark` preferences, with no external service. No-JavaScript Reader pages follow the system scheme; the homepage keeps its dark visual grammar. Three scoped visual variants (`fieldnotes`, `dossier`, `essay`) and three adaptive accent palettes keep the evidence hierarchy consistent while varying composition and typography. `tones.css` maps legacy colors; `knowledge.css` isolates new components. Validate at 390px and desktop in both schemes, with keyboard, reduced motion, blocked local storage, no-JavaScript and opt-in playback checks whenever changing theme or source controls.

Historical normalization PR (previous provider): the original tranche authorized an automatic Netlify preview only. That past authorization is not a current publishing route; all new previews and production releases follow the Cloudflare runbook. Review source and evidence before any separate promotion decision.

The owner-approved canonical visual pattern has a forward-only code gate in `scripts/reader_canonical.py`. Readers dated November 11, 2026 or later must retain the shared evidence dossier, Related Thinking, secondary Work cards, source ledger and publication-status panel, with source chapter navigation when applicable. The Nate Herk reference itself is checked. `tests/test_reader_canonical.py` verifies that dropping required components fails. This structural check complements, but cannot replace, visual QA and independent editorial/source acceptance. Historical Readers remain unchanged.

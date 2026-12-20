# Integration plan: designed adapters, inactive

The designs below remain inactive. Use the [release runbook](docs/READER_RELEASE_RUNBOOK.md) for the accepted static build. Keep data imports, automatic refresh and additional writers outside that process.

## Source custody and no duplicate writer

The Readers generator is a local static compiler from checked-in Reader HTML and a reviewed projection source file. It writes only generated files under this repository's `site/`. It does not invoke SharePlane, Control Tower, Tony Brain, Library Atlas, Netlify, Cloudflare, or a database.

SharePlane Platform #1471 names #929 as the governed edge admission lane and #409/#1403 as reader projection lanes. Draft graph/publication work exists there. The Readers `cites` link is a local transcription of the public evidence ledger, not a Work-to-Work relationship. Do not map it into `control/kos` automatically or advance a SharePlane census/publication counter. The active SharePlane writer and graph inventory must be reconciled afresh before any adapter implementation.

Tony Brain `80-private/` was not read. Its `AGENTS.md` makes that compartment deny by default. Library Atlas ADR-0001 places corpus truth in the owner control plane and source systems. A public adapter must consume an explicitly public, owner-authorized export, never query broad private indexes and filter after retrieval.

## Adapter designs

### SharePlane public Work consumer

1. **Input:** an existing immutable, already public SharePlane Work representation and its canonical Work/relationship admission receipts; do not infer admission from a public URL or a source-declared link.
2. **Identity:** retain canonical SharePlane Work and relationship IDs as external references; use a projection-local ID only for the transport record. Never mint a second canonical Work ID.
3. **Claims:** accept only claim-level public evidence with exact immutable source/version hash, source locator, explicit epistemic posture, classification and owner release decision.
4. **Output:** a versioned read-only JSON/JSON-LD/HTML projection and deterministic manifest from the qualified public snapshot. No callback, import, registration, graph write or publication event.
5. **Gate:** source owner verifies that #929 admission, #409/#1403 reader behavior, #948 public census, disclosure policy, exact current head, writer claim and immutable public release agree. Privacy and graph review precede any implementation PR. Production/public release remains separate.

### Library Atlas / Tony Brain public evidence bridge

1. **Input:** a separately approved, public-safe export from the authoritative Atlas control plane or Tony Brain source owner. The export must carry object ID, exact source SHA-256, version, sensitivity, rights, provenance and an explicit public disclosure decision.
2. **Processing:** read-only; verify source hashes and audience before extraction, following Atlas `CONTENT_PROJECTION_BOUNDARY.md`. No direct `80-private/` read, protected retrieval, embeddings, personal summaries, model inference or database write.
3. **Output:** a bounded public projection with external owner-controlled IDs retained as references, uncertainty preserved, and no promotion of model interpretation into source truth.
4. **Gate:** Atlas/Tony Brain owners decide export scope, current source authority, rights, privacy classification, revocation and rollback. A synthetic fixture alone cannot qualify real corpus disclosure.

### Control Tower

Only observes source/build/test/PR state under its existing contracts if separately enrolled. It is not a knowledge store, semantic admission service, or duplicate publisher for this contract. No Control Tower code or runtime is added here.

## Dependencies and held boundaries

| Dependency or decision | Current disposition |
|---|---|
| Readers issue #11, existing published page and clean isolated branch | Available for source-only implementation |
| Current SharePlane #929 admission and #1471 workstream claims | HOLD for adapter; no new graph edge |
| SharePlane public/private census and immutable release identity | HOLD for adapter; #1471 says private count remains unknown |
| Atlas/Tony Brain public export, privacy and rights authority | HOLD; no real-corpus bridge |
| External report whole-content hash | Unknown; retained as `null` |
| Historical Netlify deployment and live readback | No action was taken under this plan. The retired deployment is retained for rollback custody only. |

## Risk, blast radius and rollback

The projection affects one static repository. Review the knowledge page, machine files, sitemap entry and homepage link in the exact generated output. A misclassified source could leak data to the public and persist in Git history. The generator fails closed. The private-data scan cannot replace source-owner review.

Before merge, a rejected draft can be closed. For current releases and recovery, follow the [Cloudflare release runbook](docs/READER_RELEASE_RUNBOOK.md#cloudflare-destination-transition-reader-76-onward) and [recovery checks](AGENTS.md#corrections-withdrawal-and-recovery). Never switch publishers on failure. No database migration or cross-repository cleanup is needed because no adapter is active.

## Next owner decision

Review the exact source-only projection and decide whether the new public machine surface may proceed through the Readers repository's owner UAT and separate merge/publication gates. Decide any SharePlane or Atlas/Tony Brain adapter scope in those systems' own governing work items; this plan grants none.

# Independent review evidence

This is a proposed control. It has no release authority. Keep the existing
review, protection and owner publication requirements in force.

Use the same independent review of the complete edition and its original art.
For a control change, cover the affected behavior in that review. Authenticate
the reviewer and inspect the private evidence and provenance before recording
its digest. The receipt author is accountable for that inspection. The check
can verify the account, revisions, state and digest encoding. It cannot verify
the private review itself or grant permission to publish.

## Binding

The offline formatter accepts the full lowercase PR head, its current main
base and the SHA-256 of the independent receipt. It prints a description
without credentials, network access or a status write.

```sh
python3 -I scripts/check_art_review.py --description HEAD BASE SHA256
```

For the existing owner-recorded `editorial/original-art` status on that head,
the v2 description contains both full commit IDs and the entire digest as
unpadded base64url. Keep private evidence out of the status. A changed base or
head requires fresh evidence. An older head-only receipt, a newer hold or
revocation, or a missing matching status cannot grant success. Never reuse a
prior green result after revision drift.

The trusted workflow reads only main code and GitHub metadata. It checks both
sides of a rename and requires a complete, distinct change list. Content,
generated pages, images, generators, workflows, the review logic and unknown
files all require a receipt. Ordinary notes and tests plus named non-rendering
release helpers are exempt only from this receipt. Changing the publishing
workflow still needs independent control review. No separate artwork decision
is needed for an unchanged edition.

## Qualification remains separate

Before relying on `editorial/review`, separately authorize installation and
verify the effective main rules require the exact result from the trusted
producer alongside `verify`, with the branch up to date. Prove with an inert
change that missing, revoked and stale receipts block merging, the correct
receipt unblocks only this check, and the PR cannot supply the trusted result.
Confirm the latest receipt and both current revisions again at the protected
merge boundary. A green test run, workflow presence, or status name alone
cannot establish enforcement. On drift or uncertain evidence, hold the release.

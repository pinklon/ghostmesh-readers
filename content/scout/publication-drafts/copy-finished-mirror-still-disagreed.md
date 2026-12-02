# The Copy Finished. The Mirror Still Disagreed.

A migration can end without an error and still leave the destination with an older copy of a file. That matters when a team is about to switch over to a new server: a green transfer log is useful, but it answers what the tool did, not whether the destination is ready to take over. What should the operator demand before calling the two sides a mirror?

GhostMesh’s recommendation: verify two things separately. First, the destination must have the expected set of paths, including the intentional absences. Second, the files that are supposed to exist must contain the expected bytes. Don’t let a clean deletion list stand in for the second check. And don’t turn every routine sync into a full checksum scan just to get a better-looking log.

## An exit code can be right and the mirror still wrong

The [rsync manual](https://download.samba.org/pub/rsync/rsync.1) describes its default quick check: size and modification time decide whether a regular file needs to be copied. It also distinguishes this decision from the checksum used to verify reconstruction of files that actually transfer. Those are two different checks. The checksum of a transferred file does nothing for an older copy the tool never selected. The [OpenBSD openrsync manual](https://man.openbsd.org/openrsync) documents the same size-and-time shortcut and separately describes destination deletion.

We tested that distinction with three names in two disposable local folders. One file was identical. One had different four-byte contents but the same modification time. A third existed only at the destination. On the tested macOS openrsync binary (protocol 29, rsync 2.6.9 compatible), the ordinary itemized dry run reported the destination-only file but missed the replacement. With checksum comparison enabled, the dry run reported both. The ordinary run then exited zero, removed the extra file and left the older four-byte copy behind. A separate checksum comparison and copy, with deletion off, corrected that file. Independent SHA-256 comparisons confirmed both the final names and contents in the fixture.

## Use the cheap check for copying, not for signing off

The strongest objection is cost. Reading both sides in full can dominate a migration window. If the expected corpus is well defined and the migration reliably preserves provenance, start with all paths and the files known to have changed. Reuse a trustworthy checksum ledger from that same frozen source rather than rereading bytes just to rebuild it. If those checks only cover samples, report sampled parity and leave complete byte parity unclaimed. For a true cutover, bind the comparison to a fixed source view; a moving source can invalidate yesterday’s dry run even with checksums.

A useful rehearsal is to add a same-size, same-time replacement and one known destination-only file to a disposable test pair. Ask the operator to point to the evidence for each before doing any deletion. Then keep the two findings in the same transfer receipt. That is enough to catch the failure shown here without adding a new migration system.

This was a local synthetic test. It did not measure remote I/O, run against a live array, qualify metadata such as ACLs or extended attributes, or test recovery from an interrupted transfer. No live data or production settings were involved.

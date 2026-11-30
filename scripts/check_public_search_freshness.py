#!/usr/bin/env python3
"""Determine whether the published Reader index lags the public Works corpus.

Exit codes: 0 = current, 10 = verified source changed, 1 = invalid source.
A failed source check never triggers a deployment.
"""
import argparse
import json
import sys
from urllib.parse import urlparse
from urllib.error import HTTPError

from .build_unified_search_index import SCHEMA, validate_unique, work_records
from .build_public_site import MIN_WORKS
from .refresh_unified_public_search import fetch_public_bytes, fetch_work_corpus


def needs_refresh(corpus_url, catalog_url, deployed_index_url):
    corpus, source_sha = fetch_work_corpus(corpus_url, catalog_url)
    expected = work_records(corpus, MIN_WORKS, source_sha)
    validate_unique(expected)
    # Fetch only same-origin Readers static output, not an arbitrary endpoint.
    parsed = urlparse(deployed_index_url)
    if parsed.scheme != "https" or parsed.netloc != "readers.ghostmesh.ai":
        raise ValueError("Unexpected deployed Reader index host")
    try:
        deployed = json.loads(fetch_public_bytes(deployed_index_url, parsed.netloc))
    except HTTPError as error:
        if error.code == 404:
            return True
        raise
    except json.JSONDecodeError:
        # Some static hosts serve the HTML fallback at an absent JSON route.
        return True
    if not isinstance(deployed, dict) or deployed.get("schema") != SCHEMA:
        return True
    sources = deployed.get("sources")
    metadata = sources.get("SharePlane") if isinstance(sources, dict) else None
    if (not isinstance(metadata, dict) or metadata.get("sourceCatalogSha256") != source_sha
            or metadata.get("count") != len(expected)):
        return True
    records = deployed.get("records")
    if not isinstance(records, list) or not all(isinstance(row, dict) for row in records):
        return True
    actual = [row for row in records if row.get("source") == "SharePlane"]
    return actual != sorted(expected, key=lambda row: row["title"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-url", required=True)
    parser.add_argument("--catalog-url", default="https://shareplane.malott.ai/native/v3/assets/catalog.js")
    parser.add_argument("--index-url", default="https://readers.ghostmesh.ai/readers/unified-search-index.json")
    args = parser.parse_args()
    try:
        changed = needs_refresh(args.corpus_url, args.catalog_url, args.index_url)
    except Exception as error:
        print(f"BLOCK source reconciliation: {error}", file=sys.stderr)
        return 1
    if changed:
        print("NEEDS_REFRESH verified published Works source differs")
        return 10
    print("CURRENT published unified search matches Works source")
    return 0


if __name__ == "__main__":
    sys.exit(main())

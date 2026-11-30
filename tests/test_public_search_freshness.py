import hashlib
import json
import unittest
from unittest.mock import patch

from scripts.build_unified_search_index import work_records

from scripts.check_public_search_freshness import needs_refresh


def sources():
    catalog = b"current public catalog"
    digest = hashlib.sha256(catalog).hexdigest()
    records = [
        {"id": f"artifact:work-{i}", "title": f"Work {i}",
         "canonicalUrl": f"https://shareplane.malott.ai/artifacts/work-{i}/",
         "publiclyAccessible": True, "text": f"Public text {i}"}
        for i in range(119)
    ]
    corpus = {"schemaVersion": "shareplane.reader-public-works-snapshot.v1",
              "sourceCatalogSha256": digest, "records": records,
              "publicWorkCount": 119, "verifiedPublicRouteCount": 119}
    return catalog, json.dumps(corpus).encode(), digest


class FreshnessTests(unittest.TestCase):
    def compare(self, deployed):
        catalog, corpus, _ = sources()
        with patch("scripts.refresh_unified_public_search.fetch_shareplane_bytes",
                   side_effect=[catalog, corpus]), patch(
                       "scripts.check_public_search_freshness.fetch_public_bytes",
                       return_value=json.dumps(deployed).encode()):
            return needs_refresh("https://shareplane.malott.ai/corpus.json",
                                 "https://shareplane.malott.ai/catalog.js",
                                 "https://readers.ghostmesh.ai/readers/unified-search-index.json")

    def deployed(self):
        _, corpus, digest = sources()
        rows = work_records(json.loads(corpus), 119, digest)
        return {"schema": "ghostmesh-unified-search-v1",
                "records": sorted(rows, key=lambda row: row["title"]),
                "sources": {"SharePlane": {"sourceCatalogSha256": digest, "count": 119}}}

    def test_current_does_not_request_deploy(self):
        self.assertFalse(self.compare(self.deployed()))

    def test_current_header_cannot_hide_missing_duplicate_or_changed_work(self):
        deployed = self.deployed()
        records = deployed["records"]
        for label, altered in [
            ("missing inventory", []),
            ("missing Work", records[:-1]),
            ("duplicate Work", [records[1], *records[1:]]),
            ("wrong URL", [dict(records[0], url=records[1]["url"]), *records[1:]]),
            ("stale text", [dict(records[0], text="Old text"), *records[1:]]),
        ]:
            with self.subTest(label=label):
                self.assertTrue(self.compare(dict(deployed, records=altered)))

    def test_new_or_missing_source_reports_refresh(self):
        self.assertTrue(self.compare({
            "schema": "ghostmesh-unified-search-v1",
            "sources": {"SharePlane": {"sourceCatalogSha256": "0" * 64, "count": 119}}}))
        self.assertTrue(self.compare({"schema": "not-yet-unified"}))

    def test_retired_hostname_cannot_be_a_production_witness(self):
        catalog, corpus, _ = sources()
        with patch("scripts.refresh_unified_public_search.fetch_shareplane_bytes",
                   side_effect=[catalog, corpus]), patch("scripts.check_public_search_freshness.fetch_public_bytes") as fetch:
            with self.assertRaisesRegex(ValueError, "Unexpected deployed Reader index host"):
                needs_refresh("https://shareplane.malott.ai/corpus.json",
                              "https://shareplane.malott.ai/catalog.js",
                              "https://youtube.shareplane.malott.ai/readers/unified-search-index.json")
            fetch.assert_not_called()

    def test_rejects_unqualified_corpus(self):
        catalog, corpus, _ = sources()
        data = json.loads(corpus)
        data["records"][0]["publiclyAccessible"] = False
        with patch("scripts.refresh_unified_public_search.fetch_shareplane_bytes",
                   side_effect=[catalog, json.dumps(data).encode()]):
            with self.assertRaisesRegex(ValueError, "unverified public routes"):
                needs_refresh("https://shareplane.malott.ai/corpus.json",
                              "https://shareplane.malott.ai/catalog.js",
                              "https://readers.ghostmesh.ai/readers/unified-search-index.json")


if __name__ == "__main__":
    unittest.main()

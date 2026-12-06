import unittest
from collections import Counter
from scripts.suggest_related import rank, suggest, tokens


class RelatedShortlistTests(unittest.TestCase):
    def test_recent_reuse_is_a_penalty_not_a_ban(self):
        rows = [{'id': 'reader:a', 'slug': 'a', 'title': 'Credential containment security'},
                {'id': 'reader:b', 'slug': 'b', 'title': 'Credential containment security'},
                {'id': 'reader:c', 'slug': 'c', 'title': 'Unrelated cooking'}]
        out = rank(tokens('credential containment security'), rows, Counter({'reader:a': 3}))
        self.assertEqual([x['id'] for x in out], ['reader:b', 'reader:a', 'reader:c'])
        self.assertEqual(out[1]['recentUses'], 3)
        self.assertGreater(out[1]['rankScore'], out[2]['rankScore'])
        self.assertTrue(all(x['disposition'] == 'PROPOSE_ONLY_VERIFY_REVISION' for x in out))

    def test_full_corpus_proposal_and_no_mutation(self):
        r = {'id': 'reader:a', 'slug': 'a', 'title': 'Identity defense', 'editorialOrder': 1}
        c = {'id': 'reader:b', 'slug': 'b', 'title': 'Identity security', 'editorialOrder': 2}
        w = {'id': 'artifact:one', 'title': 'Identity security', 'canonicalUrl': 'https://shareplane.malott.ai/artifacts/one/', 'publiclyAccessible': True}
        catalog = {'readers': [r, c]}
        corpus = {'schemaVersion': 'shareplane.reader-public-works-snapshot.v1', 'publicWorkCount': 1, 'verifiedPublicRouteCount': 1, 'sourceCatalogSha256': 'a'*64, 'records': [w]}
        out = suggest(catalog, corpus, 'b')
        self.assertEqual((out['readerCountScreened'], out['workCountScreened']), (1, 1))
        self.assertEqual(out['readerCandidates'][0]['id'], 'reader:a')
        self.assertNotIn('relationships', c)
        with self.assertRaises(ValueError):
            suggest(catalog, {**corpus, 'verifiedPublicRouteCount': 0}, 'b')

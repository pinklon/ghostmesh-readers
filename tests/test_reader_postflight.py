import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.reader_postflight import STATIC_PATHS, emit, observe


class ReaderPostflight(unittest.TestCase):
    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        slug = 'sample'
        files = {slug + '/index.html': b'<article>sample</article>',
                 slug + '/receipt.json': b'{"id":"reader:sample"}',
                 'social/originals/' + slug + '-link.jpg': b'link-jpeg',
                 'social/originals/' + slug + '-wide.jpg': b'wide-jpeg'}
        files.update({path: ('fixture:' + path).encode() for path in STATIC_PATHS})
        for path, body in files.items():
            destination = root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(body)
        return root, files, {'id':'reader:sample','main':'a'*40,'tree':'b'*64}

    def test_exact_fixed_routes_match_the_qualified_tree(self):
        root, files, scope = self.fixture()
        calls = []
        def get(path, length):
            calls.append((path, length))
            return files[path]
        receipt = observe(root, scope, get)
        self.assertEqual(receipt['upload'], 'command-succeeded')
        self.assertEqual(receipt['postflight'], 'verified')
        self.assertEqual([path for path, _ in calls],
                         ['sample/index.html','sample/receipt.json',
                          'social/originals/sample-link.jpg','social/originals/sample-wide.jpg',
                          *STATIC_PATHS])
        self.assertEqual(receipt['checks'][0]['sha256'], hashlib.sha256(files['sample/index.html']).hexdigest())

    def test_mismatch_is_unverified_and_never_falls_back(self):
        root, files, scope = self.fixture()
        def get(path, length):
            return b'x' * length if path == 'catalog.json' else files[path]
        receipt = observe(root, scope, get)
        self.assertEqual(receipt['postflight'], 'partial')
        self.assertEqual(receipt['reason'], 'Public projection mismatch: catalog.json')
        self.assertEqual([check['path'] for check in receipt['checks']],
                         ['/sample/index.html','/sample/receipt.json',
                          '/social/originals/sample-link.jpg','/social/originals/sample-wide.jpg'])

    def test_missing_qualified_projection_is_unverified_before_fetch(self):
        root, files, scope = self.fixture()
        (root / 'sitemap.xml').unlink()
        receipt = observe(root, scope, lambda *_: self.fail('must not fetch'))
        self.assertEqual(receipt['postflight'], 'unverified')
        self.assertEqual(receipt['reason'], 'Required public projection missing: sitemap.xml')

    def test_receipt_appends_to_an_existing_job_summary(self):
        root, files, scope = self.fixture()
        receipt = observe(root, scope, lambda path, _: files[path])
        summary = root / 'summary.md'
        summary.write_text('existing summary\\n', encoding='utf-8')
        emit(receipt, {'GITHUB_STEP_SUMMARY': str(summary)})
        rendered = summary.read_text(encoding='utf-8')
        self.assertTrue(rendered.startswith('existing summary\\n'))
        self.assertIn('"postflight":"verified"', rendered)


if __name__ == '__main__':
    unittest.main()

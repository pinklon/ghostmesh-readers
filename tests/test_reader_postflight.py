import hashlib
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from scripts.reader_postflight import STATIC_PATHS, emit, observe, verify


NOW = datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc)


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
        return root, files, {'id':'reader:sample','main':'a'*40,'tree':'b'*64,
                             'html':hashlib.sha256(files[slug + '/index.html']).hexdigest()}

    def test_exact_fixed_routes_match_the_qualified_tree(self):
        root, files, scope = self.fixture()
        paths = {'/sample/': 'sample/index.html',
                 '/sample/receipt.json': 'sample/receipt.json',
                 '/social/originals/sample-link.jpg': 'social/originals/sample-link.jpg',
                 '/social/originals/sample-wide.jpg': 'social/originals/sample-wide.jpg',
                 **{'/' + path: path for path in STATIC_PATHS}}
        calls = []
        def get(route, length):
            calls.append((route, length))
            return files[paths[route]]
        receipt = observe(root, scope, get, now=NOW)
        self.assertEqual(receipt['upload'], 'command-succeeded')
        self.assertEqual(receipt['observed_at'], '2026-12-20T15:00:00Z')
        self.assertEqual(receipt['postflight'], 'verified')
        self.assertEqual([route for route, _ in calls],
                         ['/sample/','/sample/receipt.json',
                          '/social/originals/sample-link.jpg','/social/originals/sample-wide.jpg',
                          *['/' + path for path in STATIC_PATHS]])
        self.assertEqual(receipt['checks'][0]['sha256'], scope['html'])

    def test_changed_routes_use_the_canonical_location_once(self):
        root, files, scope = self.fixture()
        extra = ('index.html', 'readers/index.html', 'readers/categories/2/index.html',
                 'map/index.html', 'reader77/og.png', 'feed.xml', 'catalog.json')
        for path in extra:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            if path not in files:
                (root / path).write_bytes(b'projection')
        def read(route, _):
            return (root / route[1:] / 'index.html' if route.endswith('/') else root / route[1:]).read_bytes()
        log = observe(root, scope, read, projections=extra)
        checks = [row['path'] for row in log['checks']]
        self.assertEqual(log['postflight'], 'verified')
        self.assertEqual(len(checks), len(set(checks)))
        self.assertTrue({'/', '/readers/', '/readers/categories/2/', '/map/',
                         '/reader77/og.png', '/feed.xml'} <= set(checks))
        log = observe(root, scope, lambda route, n: b'bad' if route == '/' else read(route, n),
                      projections=extra)
        self.assertEqual((log['postflight'], log['failed_projection']), ('partial', '/'))
        for path in ('../other', '//other', 'assets/reader-search.js', 'reader77/extra.py'):
            log = observe(root, scope, self.fail, projections=[path])
            self.assertEqual(log['reason_code'], 'INVALID_PROJECTION_ROUTE')

    def test_mismatch_is_partial_with_stable_first_failure(self):
        root, files, scope = self.fixture()
        paths = {'/sample/': 'sample/index.html',
                 '/sample/receipt.json': 'sample/receipt.json',
                 '/social/originals/sample-link.jpg': 'social/originals/sample-link.jpg',
                 '/social/originals/sample-wide.jpg': 'social/originals/sample-wide.jpg',
                 **{'/' + path: path for path in STATIC_PATHS}}
        def get(route, length):
            return b'x' * length if route == '/catalog.json' else files[paths[route]]
        receipt = observe(root, scope, get, now=NOW)
        self.assertEqual(receipt['postflight'], 'partial')
        self.assertEqual(receipt['reason_code'], 'BODY_MISMATCH')
        self.assertEqual(receipt['failed_projection'], '/catalog.json')
        self.assertNotIn('reason', receipt)
        self.assertEqual([check['path'] for check in receipt['checks']],
                         ['/sample/','/sample/receipt.json',
                          '/social/originals/sample-link.jpg','/social/originals/sample-wide.jpg'])

    def test_invalid_identity_is_unverified_without_a_raw_exception(self):
        root, _, scope = self.fixture()
        scope['id'] = 'reader:bad/identity'
        receipt = observe(root, scope, lambda *_: self.fail('must not fetch'), now=NOW)
        self.assertEqual(receipt['postflight'], 'unverified')
        self.assertEqual(receipt['reason_code'], 'INVALID_READER_ID')
        self.assertIsNone(receipt['failed_projection'])

    def test_verified_scope_must_match_the_candidate_html(self):
        root, _, scope = self.fixture()
        (root / 'sample/index.html').write_bytes(b'changed after approval')
        receipt = observe(root, scope, lambda *_: self.fail('must not fetch'), now=NOW)
        self.assertEqual(receipt['postflight'], 'unverified')
        self.assertEqual(receipt['reason_code'], 'HTML_SCOPE_MISMATCH')
        self.assertEqual(receipt['failed_projection'], '/sample/')

    def test_protected_postflight_emits_then_fails_closed(self):
        root, files, scope = self.fixture()
        paths = {'/sample/': 'sample/index.html',
                 '/sample/receipt.json': 'sample/receipt.json',
                 '/social/originals/sample-link.jpg': 'social/originals/sample-link.jpg',
                 '/social/originals/sample-wide.jpg': 'social/originals/sample-wide.jpg',
                 **{'/' + path: path for path in STATIC_PATHS}}
        with self.assertRaisesRegex(ValueError, 'PRODUCTION_UNVERIFIED'):
            verify(root, scope, {}, get=lambda route, length:
                   b'x' * length if route == '/catalog.json' else files[paths[route]], now=NOW)

    def test_receipt_appends_to_an_existing_job_summary(self):
        root, files, scope = self.fixture()
        paths = {'/sample/': 'sample/index.html',
                 '/sample/receipt.json': 'sample/receipt.json',
                 '/social/originals/sample-link.jpg': 'social/originals/sample-link.jpg',
                 '/social/originals/sample-wide.jpg': 'social/originals/sample-wide.jpg',
                 **{'/' + path: path for path in STATIC_PATHS}}
        receipt = observe(root, scope, lambda route, _: files[paths[route]], now=NOW)
        summary = root / 'summary.md'
        summary.write_text('existing summary\n', encoding='utf-8')
        emit(receipt, {'GITHUB_STEP_SUMMARY': str(summary)})
        rendered = summary.read_text(encoding='utf-8')
        self.assertTrue(rendered.startswith('existing summary\n'))
        self.assertIn('"postflight":"verified"', rendered)


if __name__ == '__main__':
    unittest.main()

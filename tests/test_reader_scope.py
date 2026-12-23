"""Small offline examples. No signing keys, credentials, provider or delivery."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import reader_scope as scope
from scripts.library_readiness import inventory


class Scope(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.old, self.new = self.repo / 'old', self.repo / 'new'
        self.row = {'slug': 'new', 'id': 'reader:new', 'editorialOrder': 1, 'category': 'A',
                    'title': 'A new title', 'overview': 'A summary', 'tags': ['science'],
                    'published': '2026-01-01'}
        self.verified = {'main': 'a'*40, 'deploymentSha256': scope.digest(b'retained'),
                         'project': scope.PROJECT}
        self.added = {'new/index.html', 'new/receipt.json'}
        for root, names in ((self.old, ['prior']), (self.new, ['new', 'prior'])):
            rows = [dict(self.row, rank=1) if s == 'new' else dict(self.row, id='reader:'+s, slug=s,
                                                                   editorialOrder=0, rank=0) for s in names]
            meta = {'canonicalOrigin': scope.HOST, 'addressedAssets': [], 'files': []}
            content = {name: {} for name in scope.GENERATED}
            content.update({'catalog.json': {'host': scope.HOST, 'categories': ['A'], 'schemaVersion': 1,
                                             'revision': '2026-01-01T00:00:00Z',
                                             'readers': rows, 'featuredId': rows[0]['id']},
                            scope.SOCIAL: {s: {'title': s} for s in names},
                            scope.LOCAL: {'readers': rows},
                            scope.SEARCH: {'records': rows, 'sources': {'SharePlane': {}}},
                            scope.MAP: {'nodes': rows, 'edges': [], 'sharePlaneEdges': []},
                            scope.KNOWLEDGE+'readers.json': {'nodes': [], 'relationships': []},
                            scope.KNOWLEDGE+'readers.jsonld': {'@graph': []},
                            scope.KNOWLEDGE+'claim-register.json': {'claims': []}})
            for slug in names:
                content[slug + '/index.html'] = slug
                content[slug + '/receipt.json'] = {'slug': slug}
            for name, data in content.items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(json.dumps(data))
            meta['files'].append({'path': scope.SEARCH,
                                  'projectedSha256': scope.digest((root / scope.SEARCH).read_bytes())})
            (root / scope.ORIGIN).write_text(json.dumps(meta))
        shutil.copytree(self.new, self.repo / 'site')
        self.verified['tree'] = inventory(self.old)
        self.basis = scope.retained(self.old, self.verified)
        self.catalog = scope.digest((self.old/'catalog.json').read_bytes())

    def compare(self):
        with patch.object(scope, 'title_files', return_value=self.added):
            return scope.isolate(self.new, self.row['id'], self.basis, inventory(self.new),
                                 self.catalog, repo=self.repo)

    def test_editorial_and_projected_rows_are_distinct(self):
        self.row['legacyReceipt'] = {'source': 'editorial only'}
        self.compare()
        catalog = self.new / 'catalog.json'
        data = json.loads(catalog.read_text())
        for rows in (data['readers'][1:], data['readers'] + data['readers'][:1]):
            catalog.write_text(json.dumps(dict(data, readers=rows)))
            with self.assertRaisesRegex(ValueError, 'public identity'):
                self.compare()
        data['readers'][0]['rank'] = 0
        catalog.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'unexpected catalog'):
            self.compare()

    def proposed_catalog(self, *, row=None, envelope=None, size=None):
        # Rebuild both copies and the expected inventory so the metadata check
        # has to catch the error independently of the existing file bindings.
        data = json.loads((self.new / 'catalog.json').read_bytes())
        data['readers'][0] = dict(self.row, rank=1)
        data['readers'][0].update(row or {})
        data.update(envelope or {})
        raw = json.dumps(data, ensure_ascii=False).encode()
        if size:
            raw = raw.ljust(size)
        for parent in (self.new, self.repo / 'site'):
            (parent / 'catalog.json').write_bytes(raw)
        return self.compare()

    def test_library_row_limits_follow_browser_length_and_real_dates(self):
        self.proposed_catalog(row={'title':'😀'*300, 'overview':'a'*5000,
                                   'tags':['😀'*150]*100, 'published':'2028-02-29'})
        for field, invalid in (
            ('title', [' ', 'x'*601, '😀'*300+'x', None]),
            ('overview', ['', 'a'*5001, 1]),
            ('tags', ['topic', [None], ['\ufeff '], ['x'*301], ['😀'*150+'x'], ['t']*101]),
            ('published', ['2026-02-29', '2026-02-31', '2026-W05-2', '20260101', None])
        ):
            for value in invalid:
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'Library.*'+field):
                    self.proposed_catalog(row={field:value})

    def test_library_catalog_size_and_revision(self):
        self.proposed_catalog(size=8*1024*1024)
        with self.assertRaisesRegex(ValueError, 'Library.*size'):
            self.proposed_catalog(size=8*1024*1024+1)
        with self.assertRaisesRegex(ValueError, 'Library.*schema'):
            self.proposed_catalog(envelope={'schemaVersion':True})
        self.proposed_catalog(envelope={'schemaVersion':1})
        with self.assertRaisesRegex(ValueError, 'Library.*slug'):
            self.proposed_catalog(row={'slug':'s'*181})
        for revision in ('', '2026-02-31T00:00:00Z', '2026-W05-2', '2026-02-01T00:00+02:60', None):
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, 'Library.*revision'):
                self.proposed_catalog(envelope={'revision':revision})

    def test_unused_number_must_still_be_valid_public_json(self):
        from scripts.project_public_origin import encoded
        # The static generator also runs as a standalone script.
        scripts = str(Path(__file__).resolve().parents[1] / 'scripts')
        with patch.object(sys, 'path', [scripts, *sys.path]):
            from scripts.generate_site import dump

        self.proposed_catalog(row={'extra': {'reading': 1.5, 'label': 'NaN'}})
        for value in (float('nan'), float('inf'), float('-inf')):
            row = {'extra': {'reading': value}}
            for encode in (dump, encoded, lambda data: encoded(data, compact=True)):
                with self.subTest(value=value, encode=encode), self.assertRaises(ValueError):
                    encode(row)
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'Library catalog JSON'):
                self.proposed_catalog(row=row)

    def test_only_one_title(self):
        changed = self.compare()
        self.assertTrue(self.added < set(changed))
        self.assertTrue(set(changed) - self.added <= set(scope.GENERATED))
        self.assertEqual(scope.addition([{'id':'a'}], [{'id':'a'}, self.row]), self.row)
        with self.assertRaises(ValueError):
            scope.addition([{'id':'a'}], [{'id':'a', 'also':'changed'}, self.row])

    def test_unrelated_bytes_fail_even_with_a_fresh_candidate_digest(self):
        for name in ('prior/index.html', 'prior/receipt.json', '_headers', '_redirects',
                     'extra.js', 'reader2/extra.jpg', 'index.html', 'readers/categories/1/index.html'):
            with self.subTest(name=name):
                file = self.new/name
                original = file.read_bytes() if file.exists() else None
                file.parent.mkdir(exist_ok=True)
                file.write_bytes(b'drift')
                with self.assertRaises(ValueError):
                    self.compare()
                if original is None:
                    file.unlink()
                else:
                    file.write_bytes(original)
        (self.new/'prior/receipt.json').unlink()
        with self.assertRaisesRegex(ValueError, 'unrelated path'):
            self.compare()

    def test_no_unrelated_feature_switch(self):
        path = self.new / 'catalog.json'
        data = json.loads(path.read_text())
        data['featuredId'] = 'reader:prior'
        for parent in (self.new, self.repo / 'site'):
            (parent / 'catalog.json').write_text(json.dumps(data))
        self.compare()
        data['featuredId'] = 'reader:different'
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'unexpected catalog'):
            self.compare()

    def test_unrelated_metadata_fails_even_if_regenerated(self):
        for root in (self.new, self.repo/'site'):
            path = root / scope.MAP
            data = json.loads(path.read_text())
            data['nodes'][-1]['title'] = 'Also edited'
            path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'unrelated discovery'):
            self.compare()

    def test_retained_tree_and_catalog_are_independent_pins(self):
        self.catalog = '0'*64
        with self.assertRaisesRegex(ValueError, 'catalog'):
            self.compare()
        (self.old/'prior/index.html').write_bytes(b'drift')
        with self.assertRaisesRegex(ValueError, 'retained directory'):
            scope.retained(self.old, self.verified)
        with self.assertRaises(ValueError):
            scope.retained(self.new, dict(self.verified, project='other'))

    def test_only_title_inputs_and_site(self):
        inputs = ['content/catalog.json', 'content/readers/new.html', 'site/catalog.json',
                  'content/reader-artwork/reader2-hero-original.png',
                  'content/reader-artwork/reader2-art-manifest.json',
                  'content/editorial-depth/new.json', 'content/editorial-reviews/new.json',
                  'content/source-maps/new.json', 'knowledge/v0.1/readers.source.json']
        inputs = [('M' if name in ('content/catalog.json', 'knowledge/v0.1/readers.source.json')
                   else 'A', name) for name in inputs]
        scope.article_sources(inputs, self.row)
        for change in [('D', 'site/previous/index.html'), ('M', 'content/readers/new.html'),
                       ('T', 'site/catalog.json'), ('M', 'content/reader-artwork/reader2-hero-original.png')]:
            with self.assertRaisesRegex(ValueError, 'separate publisher'):
                scope.article_sources(inputs + [change], self.row)
        for extra in ('wrangler.toml', '.env', 'functions/index.js', 'scripts/check_site.py',
                      'tools/config.json', '.github/workflows/build.yml', scope.RECORD,
                      'content/production-verifications.json', 'content/editorial-depth/legacy-policy.json',
                      'content/readers/prior.html', 'content/reader-artwork/reader1-hero-original.png'):
            with self.subTest(path=extra), self.assertRaisesRegex(ValueError, 'separate publisher'):
                scope.article_sources(inputs + [('A', extra)], self.row)

    def test_candidate_cannot_supply_own_baseline(self):
        base = 'c'*40
        with patch.object(scope.subprocess, 'check_output', side_effect=[b'M\0content/catalog.json\0', b'?? functions/']):
            with self.assertRaisesRegex(ValueError, 'clean checkout'):
                scope.trusted(base, self.row)
        with patch.object(scope.subprocess, 'check_output', return_value=b'A\0scripts/changed.py\0'):
            with self.assertRaisesRegex(ValueError, 'separate publisher'):
                scope.trusted(base, self.row)
        with patch.object(scope.subprocess, 'check_output',
                          side_effect=[b'M\0content/catalog.json\0', b'', json.dumps(self.basis).encode(), b'']) as git:
            self.assertEqual(scope.trusted(base, self.row), self.basis)
            self.assertIn(base+':'+scope.RECORD, git.call_args_list[2].args[0])
        with patch.object(scope.subprocess, 'check_output', side_effect=[b'M\0content/catalog.json\0', b'', b'{}']):
            with self.assertRaises(ValueError):
                scope.trusted(base, self.row)

    def test_record_only_closeout_uses_existing_pr_check(self):
        from scripts import library_readiness as readiness
        base = 'b' * 40
        name = scope.RECORD.encode() + b'\0'
        record = (json.dumps(self.basis, sort_keys=True, indent=2) + '\n').encode()
        catalog = (self.old / 'catalog.json').read_bytes()

        def run(paths=name, mode=b'100644 blob ', raw=record, tree=b'a\na\n'):
            with (patch.object(scope.subprocess, 'check_output',
                               side_effect=[catalog, paths, mode, raw, b'', tree]) as git,
                  patch.object(Path, 'read_bytes', return_value=catalog),
                  patch('scripts.build_public_site.main') as build):
                readiness.main(base, 'c' * 40)
                build.assert_not_called()
                return [c.args[0] for c in git.call_args_list]

        self.assertEqual(len(run(paths=b'docs/guide.md\0')), 2)
        calls = run()
        self.assertIn(['git', 'merge-base', '--is-ancestor', self.basis['main'], base], calls)
        self.assertIn(['git', 'rev-parse', self.basis['main'] + ':site', base + ':site'], calls)
        for extra in ('site/feed.xml', 'content/production-verifications.json',
                      'scripts/publish.py', 'site/card.jpg', '.github/workflows/publish.yml'):
            with self.subTest(path=extra), self.assertRaisesRegex(ValueError, 'record only'):
                run(paths=name + extra.encode() + b'\0')
        for mode in (b'', b'120000 blob ', b'100755 blob '):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                run(mode=mode)
        for raw in (b'{}', b'{"project":"extra",' + record[1:], record + b' '*8192,
                    json.dumps(dict(self.basis, account='unexpected')).encode()):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                run(raw=raw)
        with self.assertRaisesRegex(ValueError, 'different site'):
            run(tree=b'a\nb\n')

    @patch('scripts.reader_scope.http.client.HTTPSConnection')
    def test_updated_provider_is_a_hold_even_with_the_same_catalog(self, connection):
        env = {'CLOUDFLARE_ACCOUNT_ID': 'f'*32, 'CLOUDFLARE_API_TOKEN': 'fake'}
        deployment = {'id': 'retained', 'environment': 'production', 'is_skipped': False,
                      'latest_stage': {'status': 'success'},
                      'deployment_trigger': {'metadata': {'branch':'main', 'commit_hash':'a'*40}}}
        project = {'production_branch': 'main', 'name': scope.PROJECT, 'canonical_deployment': deployment}
        client = connection.return_value
        response = client.getresponse.return_value
        response.status = 200
        def serve():
            response.read.return_value = json.dumps({'success': True, 'result': project}).encode()
            scope.require_serving(self.basis, env)
        serve()
        connection.assert_called_with('api.cloudflare.com', timeout=10)
        self.assertEqual(client.request.call_args.args, ('GET', '/client/v4/accounts/' +
                         'f'*32 + '/pages/projects/ghostmesh-readers'))
        for obj, change in [(project, {'name':'other'}), (deployment, {'id':'different'}),
                            (deployment, {'environment':'preview'}), (deployment, {'is_skipped':True}),
                            (deployment, {'latest_stage':{'status':'failed'}}),
                            (deployment['deployment_trigger']['metadata'], {'commit_hash':'b'*40})]:
            with patch.dict(obj, change), self.assertRaisesRegex(ValueError, 'unverified'):
                serve()
        for status in (302, 403, 503):
            response.status = status
            with self.assertRaisesRegex(ValueError, 'unverified'):
                serve()
        self.assertEqual(client.close.call_count, client.request.call_count)

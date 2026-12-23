"""Read-only preparation with retained local files and inert public responses."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import Mock, call, patch

from scripts import deploy_readers as deploy


def catalog(*slugs):
    return json.dumps({'host': 'https://readers.ghostmesh.ai',
                       'readers': [{'slug': s, 'id': 'reader:' + s} for s in slugs]}).encode()


class Preparation(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'canonical'
        self.page = self.root / 'new/index.html'
        self.page.parent.mkdir(parents=True)
        self.page.write_bytes(b'reviewed')
        proof = self.root / '.well-known/ghostmesh-origin-migration.json'
        proof.parent.mkdir()
        proof.write_text(json.dumps({'schema': 'ghostmesh-public-origin-projection-v1',
            'canonicalOrigin': 'https://readers.ghostmesh.ai',
            'files': [{'path': 'new/index.html',
                       'projectedSha256': hashlib.sha256(self.page.read_bytes()).hexdigest()}]}))
        self.previous = catalog('old')
        self.prior_root = self.root.parent / 'retained'
        self.prior_root.mkdir()
        (self.prior_root / 'catalog.json').write_bytes(self.previous)
        self.basis = {'tree': deploy.inventory(self.prior_root)}
        previous = patch('scripts.reader_scope.previous', return_value=self.basis)
        isolate = patch('scripts.reader_scope.isolate', return_value=[])
        self.addCleanup(previous.stop)
        self.addCleanup(isolate.stop)
        self.previous_read = previous.start()
        self.isolation = isolate.start()
        self.after = catalog('old', 'new')
        (self.root / 'catalog.json').write_bytes(self.after)
        self.retained = deploy.preview(deploy.catalog(self.previous), deploy.catalog(self.after),
                                       self.root, 'a' * 40, 'b' * 40)
        self.pr = dict(number=9, merged=True, state='closed', merge_commit_sha='c' * 40,
                       base=dict(ref='main', repo=dict(full_name=deploy.REPOSITORY)),
                       head=dict(sha='a' * 40, repo=dict(full_name=deploy.REPOSITORY)))
        self.main = dict(ref='refs/heads/main', object=dict(type='commit', sha='c' * 40))
        self.expected = {'status': 'NON_AUTHORIZING', 'inputs': {
            'approved_main': 'c' * 40, 'approved_tree': self.retained['tree'],
            'live_catalog': hashlib.sha256(self.previous).hexdigest()}}

    def prepare(self, prior=None, pr=None, main=None, current=None, receipt=None):
        read = Mock(side_effect=[pr or self.pr, main or self.main])
        result = deploy.prepare('9', self.root, receipt or self.retained, prior or self.previous,
                                prior_root=self.prior_root, current=current or (lambda: self.previous), read=read)
        self.assertEqual(read.call_args_list, [call('pulls/9'), call('git/ref/heads/main')])
        return result

    def test_three_fields_from_preview_and_exact_merged_main(self):
        self.assertEqual(self.prepare(), self.expected)
        self.previous_read.assert_called_once_with('c' * 40)
        self.isolation.assert_called_once()
        (self.prior_root / 'other').write_text('unexpected')
        with self.assertRaisesRegex(ValueError, 'Verified retained'):
            self.prepare()

    def test_preview_and_prior_drift(self):
        for key, value in [('result', 'VERIFIED'), ('readers', []), ('tree', '0' * 64)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.prepare(receipt={**self.retained, key: value})
        with self.assertRaisesRegex(ValueError, 'Live predecessor'):
            self.prepare(current=lambda: self.previous + b' ')
        with self.assertRaisesRegex(ValueError, 'Withdrawal'):
            self.prepare(prior=catalog('absent'))
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            self.prepare(prior=self.after)
        (self.root / 'catalog.json').write_bytes(catalog('old', 'new', 'extra'))
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            self.prepare(receipt=dict(self.retained, tree=deploy.inventory(self.root)))

    def test_head_base_repository_and_merge(self):
        for key, value in [('number', 10), ('state', 'open'), ('merged', False),
                           ('merge_commit_sha', None), ('merge_commit_sha', 'a' * 40),
                           ('base.ref', 'topic'), ('head.sha', 'd' * 40),
                           ('head.repo.full_name', 'other/project'),
                           ('base.repo.full_name', 'other/project')]:
            pr = copy.deepcopy(self.pr)
            target = pr
            parts = key.split('.')
            for field in parts[:-1]:
                target = target[field]
            target[parts[-1]] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.prepare(pr=pr)
        for delta in [dict(ref='refs/heads/topic'), dict(object=dict(type='tag', sha='c' * 40)),
                      dict(object=dict(type='commit', sha='d' * 40))]:
            with self.assertRaisesRegex(ValueError, 'Main drift'):
                self.prepare(main={**self.main, **delta})

    def test_tree_changes_while_checking_the_live_predecessor(self):
        def mutate():
            self.page.write_bytes(b'drift')
            return self.previous
        with self.assertRaisesRegex(ValueError, 'during preparation'):
            self.prepare(current=mutate)

    def test_read_only_cli_and_unknown_arguments_never_start_a_release(self):
        prior = self.root.parent / 'prior.json'
        prior.write_bytes(self.previous)
        retained = self.root.parent / 'preview.json'
        retained.write_text(json.dumps(self.retained))
        args = ['--prepare', '9', str(self.root), str(retained), str(prior)]
        with patch.object(deploy, 'main') as production, patch.object(deploy, 'prepare',
                return_value=self.expected) as prepare, contextlib.redirect_stdout(io.StringIO()) as log:
            deploy.cli(args)
            self.assertEqual(json.loads(log.getvalue()), self.expected)
            prepare.assert_called_once_with('9', self.root, self.retained, self.previous, prior_root=prior.parent)
            for bad in (args[:-1], ['--digest'], ['--prepar'], args + ['--publish']):
                with self.assertRaises(SystemExit):
                    deploy.cli(bad)
            production.assert_not_called()

    @patch('scripts.deploy_readers.http.client.HTTPSConnection')
    def test_fixed_read_only_metadata_and_incomplete_responses(self, connect):
        c = connect.return_value
        response = c.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{}'
        self.assertEqual(deploy.public_metadata('pulls/9'), {})
        connect.assert_called_once_with('api.github.com', timeout=10)
        method, path = c.request.call_args.args
        self.assertEqual((method, path), ('GET', '/repos/pinklon/ghostmesh-readers/pulls/9'))
        self.assertEqual(set(c.request.call_args.kwargs['headers']), {'Cache-Control', 'User-Agent'})
        c.close.assert_called_once()
        for status, data in [(302, b'{}'), (403, b'{}'), (200, b' ' * 1_048_577)]:
            response.status, response.read.return_value = status, data
            with self.assertRaisesRegex(ValueError, 'metadata'):
                deploy.public_metadata('git/ref/heads/main')

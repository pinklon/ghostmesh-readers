import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from unittest.mock import patch

from scripts.deploy_readers import inventory, main, release
from scripts.reader_postflight import verify
from scripts.library_readiness import commitment


def make(*slugs):
    return json.dumps({'host':'https://readers.ghostmesh.ai',
                       'readers':[{'slug':s,'id':'reader:'+s} for s in slugs]}).encode()


class Deployment(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.page = self.root / 'sample/index.html'
        self.page.parent.mkdir()
        self.page.write_bytes(b'canonical HTML')
        self.catalog = self.root / 'catalog.json'
        self.catalog.write_bytes(make('prior','sample'))
        self.prior = make('prior')
        self.tree = inventory(self.root)
        self.uploads = []
        self.key = commitment('reader:sample',self.page.read_bytes(),self.tree)

        self.claims = {}
        self.lock = Lock()

    def claim(self, scope):
        with self.lock:
            if scope['approval'] in self.claims:
                return False
            self.claims[scope['approval']] = dict(scope)
            return True

    def run_gate(self, lookup, current=None, claim=None, upload=None):
        return release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),
                       upload or self.uploads.append,current or (lambda:self.prior),lookup,
                       admitted_sha='a'*40,claim=self.claim if claim is None else claim)

    def good(self,key):
        self.assertEqual(self.key,key)
        return (f'library-ready-v3 {key} '+'a'*64+' '+'b'*64+'\n').encode()

    def test_mixed_correction_is_not_an_addition(self):
        mixed = json.loads(self.catalog.read_bytes())
        mixed['readers'][0]['title'] = 'Also edited'
        self.catalog.write_text(json.dumps(mixed))
        self.tree = inventory(self.root)
        with self.assertRaisesRegex(ValueError, 'prior catalog readers changed'):
            self.run_gate(self.good)
        self.assertFalse(self.claims or self.uploads)

    def test_qualified_same_directory(self):
        scope = self.run_gate(self.good)
        self.assertEqual([self.root],self.uploads)
        self.assertEqual(scope['id'], 'reader:sample')
        self.assertEqual(scope['html'], hashlib.sha256(self.page.read_bytes()).hexdigest())

    def test_green_ci_then_revoke(self):
        self.good(self.key)
        for bad in [b'',b'library-ready-v1 other\n']:
            with self.assertRaises(ValueError):
                self.run_gate(lambda key:bad)
        with self.assertRaises(TimeoutError):
            self.run_gate(lambda key:(_ for _ in ()).throw(TimeoutError()))
        self.assertFalse(self.uploads)

    def test_drift_before_and_during_lookup(self):
        with self.assertRaises(ValueError):
            self.run_gate(self.good,lambda:make('prior','sample'))
        def mutate(key):
            self.page.write_bytes(b'changed')
            return self.good(key)
        with self.assertRaises(ValueError):
            self.run_gate(mutate)
        with self.assertRaises(ValueError):
            self.run_gate(self.good)
        self.assertFalse(self.uploads)

    def test_omission_withdrawal_and_duplicate(self):
        for slugs in [('prior',),('sample',),('prior','sample','sample')]:
            self.catalog.write_bytes(make(*slugs))
            self.tree = inventory(self.root)
            with self.assertRaises(ValueError):
                self.run_gate(self.good)
        self.assertFalse(self.uploads)

    def test_required_claim_and_retry(self):
        with self.assertRaises(ValueError):
            release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),self.uploads.append,lambda:self.prior,self.good,admitted_sha='a'*40)
        for bad in (False,None):
            with self.assertRaises(ValueError):
                self.run_gate(self.good,claim=lambda _:bad)
        with self.assertRaises(OSError):
            self.run_gate(self.good,claim=lambda _:(_ for _ in ()).throw(OSError('uncertain')))
        self.assertFalse(self.uploads)
        self.run_gate(self.good)
        with self.assertRaises(ValueError):
            self.run_gate(self.good)
        self.assertEqual(len(self.uploads),1)

    def test_postflight_failure_after_upload_cannot_unspend_claim(self):
        scope = self.run_gate(self.good)
        with self.assertRaisesRegex(ValueError, 'PRODUCTION_UNVERIFIED'):
            verify(self.root, scope, {}, get=lambda *_: self.fail('candidate failure precedes fetch'))
        self.assertEqual(len(self.uploads), 1)
        self.assertEqual(len(self.claims),1)
        with self.assertRaises(ValueError):
            self.run_gate(self.good)

    def test_tree_is_rechecked_after_upload(self):
        def mutate_after_upload(root):
            self.uploads.append(root)
            (root / 'sample/index.html').write_bytes(b'changed after upload')
        with patch('scripts.reader_postflight.http.client.HTTPSConnection') as network, \
             patch('scripts.reader_postflight.emit') as emit:
            with self.assertRaisesRegex(ValueError, 'PRODUCTION_UNVERIFIED'):
                self.run_gate(self.good, upload=mutate_after_upload)
            network.assert_not_called()
            emit.assert_called_once()
            receipt = emit.call_args.args[0]
            self.assertEqual(receipt['upload'], 'command-succeeded')
            self.assertEqual(receipt['postflight'], 'unverified')
            self.assertEqual(receipt['reason_code'], 'POST_UPLOAD_TREE_DRIFT')
            self.assertIsNone(receipt['failed_projection'])
            self.assertEqual(receipt['checks'], [])
            self.assertEqual(receipt['tree'], self.tree)
        self.page.write_bytes(b'canonical HTML')
        with self.assertRaisesRegex(ValueError, 'ALREADY_SPENT_OR_UNKNOWN'):
            self.run_gate(self.good)
        self.assertEqual(self.uploads, [self.root])
        self.assertEqual(len(self.claims), 1)

    def test_unreadable_post_upload_tree_reports_only_stable_code(self):
        def invalid_member(root):
            (root / 'post-upload-link').symlink_to(self.page)
        with patch('scripts.reader_postflight.http.client.HTTPSConnection') as network, \
             patch('scripts.reader_postflight.emit') as emit:
            with self.assertRaisesRegex(ValueError, 'PRODUCTION_UNVERIFIED'):
                self.run_gate(self.good, upload=invalid_member)
            network.assert_not_called()
            emit.assert_called_once()
            receipt = emit.call_args.args[0]
            self.assertEqual(receipt['reason_code'], 'POST_UPLOAD_TREE_UNREADABLE')
            self.assertNotIn(str(self.root), json.dumps(receipt))

    def test_protected_main_always_runs_postflight_after_release(self):
        sha = 'a' * 40
        env = {'GITHUB_SHA': sha, 'GITHUB_REPOSITORY': 'pinklon/ghostmesh-readers',
               'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
               'APPROVED_MAIN': sha, 'APPROVED_TREE': 'b' * 64, 'LIVE_CATALOG': 'c' * 64,
               'CLOUDFLARE_API_TOKEN': 'test', 'CLOUDFLARE_ACCOUNT_ID': 'test',
               'RUNNER_TEMP': str(self.root), 'READERS_CLAIM_CLIENT_ENABLED': 'true',
               'GITHUB_ACTOR': 'pinklon', 'GITHUB_TRIGGERING_ACTOR': 'pinklon',
               'READERS_CLAIM_POLICY': 'owner-controlled-v4'}
        scope = {'id': 'reader:sample', 'html': 'd' * 64}
        observed = {}
        def reject(output, received_scope, job_env, *, projections):
            observed.update(output=output, scope=received_scope,
                            policy=job_env['READERS_CLAIM_POLICY'])
            raise ValueError('PRODUCTION_UNVERIFIED')
        with patch.dict(os.environ, env, clear=True), \
             patch('scripts.deploy_readers.subprocess.check_output', return_value=sha + '\n'), \
             patch('scripts.reader_scope.previous', return_value={}), \
             patch('scripts.deploy_readers.release', return_value=scope) as release_call, \
             patch('scripts.deploy_readers.verify_postflight', side_effect=reject) as verify_call:
            with self.assertRaisesRegex(ValueError, 'PRODUCTION_UNVERIFIED'):
                main()
        release_call.assert_called_once()
        verify_call.assert_called_once()
        self.assertEqual(observed, {'output': self.root / 'canonical', 'scope': scope,
                                    'policy': 'owner-controlled-v4'})

    def test_concurrent_and_interrupted_upload(self):
        def attempt(_):
            try:
                self.run_gate(self.good,upload=lambda _:(_ for _ in ()).throw(OSError('uncertain upload')))
            except (ValueError,OSError) as error:
                return type(error).__name__
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(attempt,range(12)))
        self.assertEqual(results.count('OSError'),1)
        self.assertEqual(results.count('ValueError'),11)
        self.assertEqual(len(self.claims),1)
        self.assertFalse(self.uploads)

    def test_exact_admitted_sha_and_postclaim_rechecks(self):
        for bad in (None,'not-a-sha'):
            with self.assertRaises(ValueError):
                release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),
                        self.uploads.append,lambda:self.prior,self.good,admitted_sha=bad,claim=self.claim)
        self.assertFalse(self.claims)
        calls=0
        def current():
            nonlocal calls
            calls+=1
            return self.prior if calls==1 else make('prior','other')
        with self.assertRaises(ValueError):
            self.run_gate(self.good,current)
        self.assertTrue(self.claims)
        with self.assertRaises(ValueError):
            self.run_gate(self.good)
        self.assertFalse(self.uploads)

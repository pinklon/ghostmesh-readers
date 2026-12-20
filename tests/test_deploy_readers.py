import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from scripts.deploy_readers import inventory, release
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
        release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),
                upload or self.uploads.append,current or (lambda:self.prior),lookup,
                admitted_sha='a'*40,claim=self.claim if claim is None else claim,
                postflight=lambda _, scope:{'postflight':'verified','reader':scope['id']})

    def good(self,key):
        self.assertEqual(self.key,key)
        return (f'library-ready-v3 {key} '+'a'*64+' '+'b'*64+'\n').encode()

    def test_qualified_same_directory(self):
        self.run_gate(self.good)
        self.assertEqual([self.root],self.uploads)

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

    def test_postflight_is_required_and_cannot_unspend_claim(self):
        with self.assertRaisesRegex(ValueError, 'POSTFLIGHT_REQUIRED'):
            release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),self.uploads.append,
                    lambda:self.prior,self.good,admitted_sha='a'*40,claim=self.claim)
        self.assertFalse(self.claims)
        with self.assertRaisesRegex(ValueError, 'PRODUCTION_UNVERIFIED'):
            release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),self.uploads.append,
                    lambda:self.prior,self.good,admitted_sha='a'*40,claim=self.claim,
                    postflight=lambda *_:{'postflight':'partial'})
        self.assertEqual(len(self.claims),1)
        with self.assertRaises(ValueError):
            self.run_gate(self.good)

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

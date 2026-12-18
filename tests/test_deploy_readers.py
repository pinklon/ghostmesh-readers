import hashlib
import json
from pathlib import Path
import tempfile
import unittest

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
        self.key = commitment('reader:sample',self.page.read_bytes())

    def run_gate(self, lookup, current=None):
        release(self.root,self.tree,hashlib.sha256(self.prior).hexdigest(),
                self.uploads.append,current or (lambda:self.prior),lookup)

    def good(self,key):
        self.assertEqual(self.key,key)
        return f'library-ready-v1 {key}\n'.encode()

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

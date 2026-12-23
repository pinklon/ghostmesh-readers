"""Provider-free qualification only; SQLite is NOT a production claim backend."""
from contextlib import closing
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts.deploy_readers import inventory, release
from scripts.library_readiness import commitment


def fixture_catalog(*slugs):
    return json.dumps({'host': 'https://readers.ghostmesh.ai',
                       'readers': [{'slug': s, 'id': 'reader:' + s} for s in slugs]}).encode()


def attempt(root, db, mode, start):
    root = Path(root)
    prior = fixture_catalog('prior')
    tree = inventory(root)
    key = commitment('reader:sample', (root / 'sample/index.html').read_bytes(), tree)

    def claim(scope):
        raw = json.dumps(scope, sort_keys=True, separators=(',', ':')).encode()
        with closing(sqlite3.connect(db, timeout=10)) as conn, conn:
            conn.execute('PRAGMA synchronous=FULL')
            try:
                conn.execute('INSERT INTO claims VALUES (?,?)', (scope['approval'], raw))
                conn.commit()
            except sqlite3.IntegrityError:
                return False
        if mode == 'crash':
            os._exit(42)
        if mode == 'ambiguous':
            raise OSError('commit response lost')
        with closing(sqlite3.connect(db)) as conn:
            row = conn.execute('SELECT body FROM claims WHERE approval=?', (scope['approval'],)).fetchone()
        return mode != 'readback-mismatch' and row == (raw,)

    def upload(_):
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute('INSERT INTO uploads VALUES (?)', (key,))
        if mode == 'upload-crash':
            os._exit(43)

    def witness(wanted):
        if wanted != key:
            raise ValueError('commitment mismatch')
        return ('library-ready-v3 ' + key + ' ' + 'a'*64 + ' ' + 'b'*64 + '\n').encode()

    start.wait(15)
    try:
        release(root, tree, hashlib.sha256(prior).hexdigest(), upload,
                lambda: prior, witness, admitted_sha='c'*40, claim=claim)
    except (OSError, ValueError):
        raise SystemExit(10)


class DurableClaim(unittest.TestCase):
    def setup_fixture(self, tmp):
        root = Path(tmp) / 'tree'
        (root / 'sample').mkdir(parents=True)
        (root / 'sample/index.html').write_bytes(b'fixture')
        (root / 'catalog.json').write_bytes(fixture_catalog('prior', 'sample'))
        db = str(Path(tmp) / 'claim.sqlite')
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.executescript('CREATE TABLE claims(approval TEXT PRIMARY KEY, body BLOB NOT NULL);'
                               'CREATE TABLE uploads(key TEXT NOT NULL);')
        return root, db

    def processes(self, root, db, modes):
        ctx = mp.get_context('spawn')
        start = ctx.Event()
        jobs = [ctx.Process(target=attempt, args=(root, db, mode, start)) for mode in modes]
        try:
            for p in jobs:
                p.start()
            start.set()
            for p in jobs:
                p.join(20)
                self.assertIsNotNone(p.exitcode, 'fixture timed out')
            return [p.exitcode for p in jobs]
        finally:
            for p in jobs:
                if p.is_alive():
                    p.terminate()
                    p.join()

    def count(self, db):
        with closing(sqlite3.connect(db)) as conn:
            return tuple(conn.execute('SELECT count(*) FROM '+table).fetchone()[0]
                         for table in ('claims', 'uploads'))

    def test_two_processes_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, db = self.setup_fixture(tmp)
            self.assertCountEqual(self.processes(root, db, ['normal']*8), [0]+[10]*7)
            self.assertEqual(self.processes(root, db, ['normal']), [10])
            self.assertEqual(self.count(db), (1, 1))

    def test_durable_spent_after_failure(self):
        for mode, code, uploads in [('crash',42,0), ('ambiguous',10,0),
                                    ('readback-mismatch',10,0), ('upload-crash',43,1)]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root, db = self.setup_fixture(tmp)
                self.assertEqual(self.processes(root, db, [mode]), [code])
                self.assertEqual(self.processes(root, db, ['normal']), [10])
                self.assertEqual(self.count(db), (1, uploads))

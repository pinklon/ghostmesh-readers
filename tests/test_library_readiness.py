import tempfile
import unittest
from pathlib import Path
from scripts.library_readiness import check, commitment


class LibraryReadiness(unittest.TestCase):
    def test_exact_only(self):
        rows = [{'slug': 'sample', 'id': 'reader:sample'}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / 'sample/index.html'
            page.parent.mkdir()
            page.write_bytes(b'original')
            key = commitment('reader:sample', b'original')
            valid = f'library-ready-v1 {key}\n'.encode()
            check([], rows, root, lambda _: valid)
            check(rows, rows, root, lambda _: self.fail('historical lookup'))
            for bad in (b'', valid+b'x', b'<html>'):
                with self.assertRaises(ValueError):
                    check([], rows, root, lambda _: bad)
            page.write_bytes(b'edited')
            with self.assertRaises(ValueError):
                check([], rows, root, lambda _: valid)
            with self.assertRaises(TimeoutError):
                check([], rows, root, lambda _: self.timeout())

    def timeout(self):
        raise TimeoutError()

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.library_readiness import check, commitment, inventory, preview


class LibraryReadiness(unittest.TestCase):
    def test_preview_is_not_a_production_witness(self):
        rows = [{'slug': 'sample', 'id': 'reader:sample'}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / 'sample/index.html'
            page.parent.mkdir()
            page.write_bytes(b'canonical')
            receipt = root / '.well-known/ghostmesh-origin-migration.json'
            receipt.parent.mkdir()
            receipt.write_text(json.dumps({'schema': 'ghostmesh-public-origin-projection-v1',
                'canonicalOrigin': 'https://readers.ghostmesh.ai', 'files': [{'path': 'sample/index.html',
                'projectedSha256': hashlib.sha256(page.read_bytes()).hexdigest()}]}))
            result = preview([], rows, root, 'a'*40, 'b'*40)
            self.assertEqual(result['result'], 'NON_AUTHORIZING_PREVIEW_ONLY')
            self.assertEqual(result['tree'], inventory(root))
            with self.assertRaises(ValueError):
                check([], rows, root, lambda _: json.dumps(result).encode(), version='v4')
            page.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'receipt member mismatch'):
                preview([], rows, root, 'a'*40, 'b'*40)

    def test_exact_only(self):
        rows = [{'slug': 'sample', 'id': 'reader:sample'}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / 'sample/index.html'
            page.parent.mkdir()
            page.write_bytes(b'original')
            key = commitment('reader:sample', b'original', inventory(root))
            valid = f'library-ready-v3 {key} '+ 'a'*64+' '+'b'*64+'\n'
            check([], rows, root, lambda _: valid.encode())
            check(rows, rows, root, lambda _: self.fail('historical lookup'))
            for bad in (b'', valid.encode()+b'x', b'<html>'):
                with self.assertRaises(ValueError):
                    check([], rows, root, lambda _: bad)
            page.write_bytes(b'edited')
            with self.assertRaises(ValueError):
                check([], rows, root, lambda _: valid.encode())
            with self.assertRaises(TimeoutError):
                check([], rows, root, lambda _: self.timeout())

    def timeout(self):
        raise TimeoutError()

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reader_artwork import forward_artwork_pins
import check_site


def reader(slug: str) -> dict:
    rows = json.loads((ROOT / "content/catalog.json").read_text())["readers"]
    return next(row for row in rows if row["slug"] == slug)


class ReaderArtworkTest(unittest.TestCase):
    def test_reviewed_layouts_reproduce_all_existing_pins(self):
        for slug, count in [('what-did-we-approve', 9), ('who-got-tuesday-back', 7),
                            ('where-does-the-truck-go-on-your-day-off', 7)]:
            pins = forward_artwork_pins(ROOT/'site', reader(slug), ROOT)
            self.assertEqual(len(pins), count)
            self.assertEqual(pins, {path: check_site.PUBLIC_PINNED_TEXT_ASSETS[path] for path in pins})

    def test_no_validator_edit_for_forward_images(self):
        # Replay three consecutive layouts with the exact previous static pins.
        rows = [reader(slug) for slug in ('what-did-we-approve', 'who-got-tuesday-back',
                                          'where-does-the-truck-go-on-your-day-off')]
        for candidate in rows:
            order = candidate['editorialOrder']
            extra = {name for row in rows if row['editorialOrder'] >= order
                     for name in forward_artwork_pins(ROOT/'site', row, ROOT)}
            pins = check_site.PUBLIC_PINNED_TEXT_ASSETS
            prior = {name: sha for name, sha in pins.items() if name not in extra}
            with patch.object(check_site, 'PUBLIC_PINNED_TEXT_ASSETS', prior):
                actual = check_site.public_asset_pins(ROOT/'site', [candidate], ROOT)
                self.assertEqual(actual, {**prior, **forward_artwork_pins(ROOT/'site', candidate, ROOT)})
                self.assertTrue(actual.items() <= pins.items())

    def test_forward_pins_cannot_replace_a_historical_entry(self):
        old = check_site.PUBLIC_PINNED_TEXT_ASSETS.copy()
        first = next(iter(old))
        row = {'editorialOrder':89}
        with patch('reader_artwork.forward_artwork_pins', return_value={first:'a'*64}):
            with self.assertRaisesRegex(ValueError, 'collides'):
                check_site.public_asset_pins(ROOT/'site', [row], ROOT)
        self.assertEqual(check_site.PUBLIC_PINNED_TEXT_ASSETS, old)

    def test_extra_role_cross_title_path_and_symlink_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "content/reader-artwork").mkdir(parents=True)
            (root / "site/social/originals").mkdir(parents=True)
            shutil.copy2(ROOT / "content/catalog.json", root / "content/catalog.json")
            for name in ("reader88-art-manifest.json", "reader88-hero-original.png"):
                shutil.copy2(ROOT / "content/reader-artwork" / name, root / "content/reader-artwork" / name)
            shutil.copytree(ROOT / "site/reader88", root / "site/reader88")
            shutil.copy2(ROOT / "site/social/originals/index.json", root / "site/social/originals/index.json")
            for name in ("who-got-tuesday-back-link.jpg", "who-got-tuesday-back-wide.jpg"):
                shutil.copy2(ROOT / "site/social/originals" / name, root / "site/social/originals" / name)
            candidate = reader("who-got-tuesday-back")
            self.assertEqual(len(forward_artwork_pins(root / "site", candidate, root)), 7)
            manifest = root / "content/reader-artwork/reader88-art-manifest.json"
            extra = root / "site/reader88/other.jpg"
            extra.write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "unexpected"):
                forward_artwork_pins(root / "site", candidate, root)
            extra.unlink()
            original = manifest.read_bytes()
            manifest.write_bytes(original.replace(b'"published":', b'"published": {}, "published":'))
            with self.assertRaisesRegex(ValueError, "duplicate"):
                forward_artwork_pins(root / "site", candidate, root)
            manifest.write_bytes(original)
            wrong = dict(candidate, id="reader:different")
            with self.assertRaises(ValueError):
                forward_artwork_pins(root / "site", wrong, root)
            wide = root / "site/social/originals/who-got-tuesday-back-wide.jpg"
            body = wide.read_bytes()
            wide.write_bytes(body[:-2])
            with self.assertRaisesRegex(ValueError, "changed"):
                forward_artwork_pins(root / "site", candidate, root)
            wide.write_bytes(body)
            data = json.loads(manifest.read_text())
            data["published"]["extra"] = dict(data["published"]["og"], url="/reader88/extra.png")
            manifest.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "unbound"):
                forward_artwork_pins(root / "site", candidate, root)
            data["published"].pop("extra")
            data["published"]["og"]["url"] = "/reader89/og.png"
            manifest.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "role-bound"):
                forward_artwork_pins(root / "site", candidate, root)
            data["published"]["og"]["url"] = "/reader88/og.png"
            manifest.write_text(json.dumps(data))
            image = root / "site/reader88/og.png"
            saved = root / "original.png"
            image.rename(saved)
            os.symlink(saved, image)
            with self.assertRaisesRegex(ValueError, "symlink"):
                forward_artwork_pins(root / "site", candidate, root)


if __name__ == "__main__":
    unittest.main()

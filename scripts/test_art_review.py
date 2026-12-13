import unittest
from check_art_review import CONTEXT, accepted, sensitive


class ArtReview(unittest.TestCase):
    def test_paths(self):
        for path in ("site/a/a.JPG", "editions/a.json", "content/catalog.json",
                     "site/social/originals/a", "site/library/art/a", "site/assets/cards/a"):
            self.assertTrue(sensitive(path))
        self.assertFalse(sensitive("docs/notes.md"))

    def test_receipt(self):
        head = "a" * 40
        ok = dict(context=CONTEXT, state="success",
                  creator={"login": "pinklon"}, description=head + " sha256:" + "b" * 64)
        self.assertTrue(accepted([ok], head))
        self.assertFalse(accepted([], head))
        for patch in (dict(description="c" * 40 + " sha256:" + "b" * 64), dict(state="pending"), dict(state="failure"),
                      dict(creator={"login": "other"}), dict(description="approved")):
            self.assertFalse(accepted([{**ok, **patch}, ok], head))
        self.assertFalse(accepted([{**ok, "context": "other"}], head))


if __name__ == "__main__":
    unittest.main()

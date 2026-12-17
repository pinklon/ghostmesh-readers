import unittest
from unittest.mock import patch
from check_art_review import evaluate
from check_art_review import CONTEXT, accepted, sensitive


class ArtReview(unittest.TestCase):
    def test_paths(self):
        for path in ("site/a/a.JPG", "editions/a.json", "content/catalog.json",
                     "site/social/originals/a", "site/library/art/a", "site/assets/cards/a"):
            self.assertTrue(sensitive(path))
        self.assertFalse(sensitive("docs/notes.md"))

    @patch("check_art_review.api")
    def test_decision(self, api):
        head = "a" * 40
        pr = dict(state="open", head=dict(sha=head), base=dict(ref="main", sha="b"*40),
                  changed_files=1)
        for name, previous, expected in (("README.md", "", "success"),
                                         ("README.md", "site/art.png", "pending"),
                                         (".github/workflows/art-review.yml", "", "pending"),
                                         ("editions/a.json", "", "pending")):
            responses = [pr, [dict(filename=name, previous_filename=previous)]]
            if expected == "pending":
                responses.append([])
            api.side_effect = responses + [pr, {}]
            evaluate(1, head)
            self.assertEqual(api.call_args.args[1]["state"], expected)
        api.side_effect = [pr, [], pr, {}]
        evaluate(1, head)
        self.assertEqual(api.call_args.args[1]["state"], "failure")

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

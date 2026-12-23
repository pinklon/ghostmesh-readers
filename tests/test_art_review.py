import contextlib
import io
import json
import unittest
from unittest.mock import call, patch

from scripts import check_art_review as review


HEAD, BASE, DIGEST = "a" * 40, "b" * 40, "f" * 64
PR = dict(state="open", head=dict(sha=HEAD), base=dict(ref="main", sha=BASE),
          changed_files=1)
OK = dict(context=review.CONTEXT, state="success", creator={"login": "pinklon"},
          description=review.receipt(HEAD, BASE, DIGEST))


class ArtReview(unittest.TestCase):
    def test_generators_inputs_outputs_and_checker(self):
        paths = ("scripts/original_cards.py", "scripts/social_cards.py",
                 "scripts/generate_site.py", "scripts/build_public_site.py",
                 "scripts/project_public_origin.py", "scripts/catalog_design.py",
                 "scripts/new_renderer.py", "Makefile", ".github/actions/render/action.yml",
                 "scripts/check_art_review.py", ".github/workflows/art-review.yml",
                 "tests/test_art_review.py", "content/readers/one.html",
                 "content/reader-artwork/reader1-art-manifest.json",
                 "content/social-artwork/x", "content/social-approval.json",
                 "content/catalog.json", "content/scout-research.json",
                 "knowledge/v0.1/readers.source.json", "editions/a.json",
                 "site/a/index.html", "site/readers/theme.css", "site/assets/cards/x",
                 "site/social/originals/index.json", "site/library/art/x",
                 "docs/artwork/review.md", "docs/chart.JPG", "future/source.data",
                 "content/scout/publication-drafts/entry.md", "site/scout/research/index.html",
                 "content/editorial-depth/one.json", "content/source-maps/one.json",
                 "scripts/scout_research.py", "scripts/check_site.py")
        for name in paths:
            self.assertTrue(review.sensitive(name), name)
        for name in ("docs/notes.md", "README.md", "tests/test_something_else.py",
                     "scripts/reader_postflight.py", "scripts/reader_claim.py",
                     "tools/reader-uploader/package-lock.json"):
            self.assertFalse(review.sensitive(name), name)

    def test_exact_receipt(self):
        self.assertLessEqual(len(OK["description"]), 140)
        self.assertTrue(review.accepted([OK], HEAD, BASE))
        self.assertFalse(review.accepted([], HEAD, BASE))
        self.assertFalse(review.accepted([OK], HEAD, "c" * 40))
        self.assertFalse(review.accepted([OK], "c" * 40, BASE))
        self.assertFalse(review.accepted([OK], BASE, HEAD))
        for args in [(HEAD.upper(), BASE, DIGEST), (HEAD, BASE[:8], DIGEST),
                     (HEAD, BASE, DIGEST[:-1]), (HEAD, BASE, "g" * 64)]:
            with self.assertRaises(ValueError):
                review.receipt(*args)

    def test_latest_matching_status_only(self):
        unrelated = dict(OK, context="other")
        self.assertTrue(review.accepted([unrelated, OK], HEAD, BASE))
        self.assertFalse(review.accepted([unrelated], HEAD, BASE))
        for delta in (dict(state="pending", context=review.CONTEXT.upper()),
                      dict(state="failure"), dict(creator={"login": "other"}),
                      dict(creator=None), dict(description=None),
                      dict(description=HEAD + " sha256:" + DIGEST),
                      dict(description=OK["description"][:-1] + "_"),
                      dict(description=OK["description"] + "="),
                      dict(description=OK["description"][:-1]),
                      dict(description="approved")):
            self.assertFalse(review.accepted([{**OK, **delta}, OK], HEAD, BASE), delta)

    @patch("scripts.check_art_review.api")
    def test_offline_format_does_not_read_event_or_send(self, api):
        buf = io.StringIO()
        with patch("sys.argv", ["check", "--description", HEAD, BASE, DIGEST]), \
                patch.dict("os.environ", {}, clear=True), contextlib.redirect_stdout(buf):
            review.main()
        self.assertEqual(buf.getvalue(), OK["description"] + "\n")
        api.assert_not_called()

    def check(self, replies, state):
        with patch.object(review, "api", side_effect=replies + [{}]) as api, \
                contextlib.redirect_stdout(io.StringIO()):
            review.evaluate(1, HEAD, BASE)
        if state is None:
            self.assertEqual(api.call_count, len(replies))
            self.assertTrue(all(len(c.args) == 1 for c in api.call_args_list))
        else:
            self.assertEqual(api.call_count, len(replies) + 1)
            path, result = api.call_args.args
            self.assertEqual((path, result["context"], result["state"]),
                             (f"statuses/{HEAD}", "editorial/review", state))
        return api.call_args_list

    def test_script_only_rename_and_docs_only(self):
        self.check([PR, [dict(filename="README.md")], PR], "success")
        for file in (dict(filename="scripts/original_cards.py"),
                     dict(filename="unclassified/x"),
                     dict(filename="content/readers/one.html", status="removed"),
                     dict(filename="README.md", previous_filename="content/x", status="renamed"),
                     dict(filename="site/art.jpg", previous_filename="README.md", status="renamed")):
            self.check([PR, [file], [], PR], "pending")
            self.check([PR, [file], [OK], PR], "success")
            self.check([PR, [file], [dict(OK, state="failure"), OK], PR], "pending")

    def test_incomplete_file_evidence(self):
        for count in (0, 3001):
            pr = dict(PR, changed_files=count)
            self.check([pr, pr], "failure")
        for data in ([], [dict(filename="")], [dict(filename="README.md", status="renamed")]):
            self.check([PR, data, PR], "failure")
        pr = dict(PR, changed_files=2)
        self.check([pr, [dict(filename="docs/x")] * 2, pr], "failure")

    def test_second_page_requires_review(self):
        pr = dict(PR, changed_files=101)
        docs = [dict(filename=f"docs/{n}.md") for n in range(100)]
        calls = self.check([pr, docs, [dict(filename="scripts/original_cards.py")],
                            [], pr], "pending")
        self.assertEqual(calls[2], call("pulls/1/files?per_page=100&page=2"))
        self.check([pr, docs, [], pr], "failure")

    def test_base_and_head_drift(self):
        moved = dict(PR, base=dict(ref="main", sha="c" * 40))
        changed = dict(PR, head=dict(sha="d" * 40))
        other = dict(PR, base=dict(ref="topic", sha=BASE))
        closed = dict(PR, state="closed")
        self.check([moved, moved], "failure")
        files = [dict(filename="scripts/original_cards.py")]
        for after in (moved, other, dict(PR, changed_files=2)):
            self.check([PR, files, [OK], after], "failure")
        for after in (changed, closed):
            self.check([PR, files, [OK], after], None)
        for before in (changed, closed, other):
            self.check([before], None)

    def test_status_rechecks_only_matching_open_revision(self):
        event = dict(context=review.CONTEXT.upper(), sha=HEAD)
        rows = [dict(PR, number=1), dict(PR, number=2, state="closed"),
                dict(PR, number=3, head=dict(sha="f" * 40))]
        with patch("sys.argv", ["check"]), patch.object(review, "api", return_value=rows), \
                patch.object(review, "evaluate") as evaluate, \
                patch("pathlib.Path.read_text", return_value=json.dumps(event)), \
                patch("subprocess.check_output", return_value=BASE + "\n"), \
                patch.dict("os.environ", GITHUB_EVENT_PATH="fixture", GITHUB_EVENT_NAME="status"):
            review.main()
        evaluate.assert_called_once_with(1, HEAD, BASE)


if __name__ == "__main__":
    unittest.main()

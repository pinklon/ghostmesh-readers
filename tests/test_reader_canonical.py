"""Forward visual and graph presentation checks for Reader #56 and later."""

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from reader_canonical import errors  # noqa: E402
from generate_site import governed_reader_connections, evidence  # noqa: E402


class CanonicalReaderContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        catalog = json.loads((ROOT / "content/catalog.json").read_text())
        cls.byid = {r["id"]: r for r in catalog["readers"]}
        cls.reference = next(r for r in catalog["readers"] if r["slug"] == "replacing-cowork-is-a-test-not-a-title")
        cls.html = (ROOT / "site" / cls.reference["slug"] / "index.html").read_text()
        cls.authored = (ROOT / "content/readers" / (cls.reference["slug"] + ".html")).read_text()

    def future(self, **extra):
        return {**self.reference, "slug": "future-reader-56", "published": "2026-11-12",
                "editorialOrder": 55, **extra}

    def test_approved_reference_satisfies_contract(self):
        self.assertEqual([], errors(self.reference, self.html))

    def test_future_reader_cannot_drop_back_matter(self):
        damaged = self.html.replace('class="gm-source-list"', 'class="plain-list"', 1)
        self.assertIn("class=gm-source-list", " ".join(errors(self.future(), damaged)))

    def test_missing_reader_work_section_cannot_silently_pass(self):
        damaged = self.html.replace('id="shareplane-thinking"', 'id="missing-shareplane-thinking"', 1)
        self.assertIn("id=shareplane-thinking", " ".join(errors(self.future(), damaged)))
        damaged = self.html.replace('id="related-thinking"', 'id="missing-related-thinking"', 1)
        self.assertIn("id=related-thinking", " ".join(errors(self.future(), damaged)))

    def test_admitted_edge_must_render_and_match_catalog(self):
        damaged = self.html.replace('class="gm-related-copy"', 'class="missing-reader-copy"', 1)
        self.assertIn("catalog-matched Reader connection card count", " ".join(errors(self.future(), damaged)))
        damaged = self.html.replace('class="gm-work-kind"', 'class="missing-work-kind"', 1)
        self.assertIn("catalog-matched SharePlane Work connection count", " ".join(errors(self.future(), damaged)))

    def test_reviewed_zero_stays_valid_but_visible(self):
        r = self.future(relationships=[], sharePlaneRelationships=[])
        page = governed_reader_connections(self.authored, r, self.byid).replace("<!--GM_EVIDENCE-->", evidence(r))
        self.assertIn('class="gm-route-empty"', page)
        self.assertEqual([], errors(r, page))
        damaged = page.replace('class="gm-route-empty"', 'class="missing-empty-receipt"', 1)
        self.assertIn("explicit reviewed-zero connection disposition", " ".join(errors(r, damaged)))

    def test_one_layer_can_be_empty_while_other_links(self):
        r = self.future(sharePlaneRelationships=[])
        page = governed_reader_connections(self.authored, r, self.byid).replace("<!--GM_EVIDENCE-->", evidence(r))
        self.assertEqual([], errors(r, page))
        self.assertIn("No SharePlane Work connection admitted", page)

    def test_paper_independent_study_with_zero_reader_edges_survives_projection(self):
        extra = {**self.reference['references'][0],
                 "id": "paper-independent-study", "title": "Independent Study",
                 "url": "https://example.org/independent-study",
                 "independence": "Separate study, not a Reader graph edge.",
                 "sourceType": "independent-different-construct-study"}
        paper = self.future(source={"kind": "paper"}, relationships=[],
                            references=[*self.reference["references"], extra])
        page = governed_reader_connections(self.authored, paper, self.byid).replace(
            "<!--GM_EVIDENCE-->", evidence(paper))
        self.assertIn('No directed Reader connection admitted', page)
        self.assertIn('Independent Study', page)
        self.assertEqual([], errors(paper, page))

    def test_nonvideo_provenance_can_still_render_both_graph_planes(self):
        article = self.authored.replace('id="reasonpack-provenance"', 'id="paper-provenance"', 1)
        paper = self.future(source={"kind": "paper"})
        rendered = governed_reader_connections(article, paper, self.byid)
        self.assertIn('id="shareplane-thinking"', rendered)
        self.assertIn('id="paper-provenance"', rendered)

    def test_future_reader_needs_exactly_three_styled_brief_moves(self):
        self.assertEqual([], errors(self.future(), self.html))
        damaged = self.html.replace('class="gm-brief-point"', 'class="plain-brief-point"', 1)
        self.assertIn("exactly three styled brief moves", " ".join(errors(self.future(), damaged)))

    def test_future_reader_rejects_unstyled_table(self):
        plain = self.html.replace('</article>', '<table><tr><td>A</td><td>B</td><td>C</td></tr></table></article>', 1)
        self.assertIn("unstyled table", " ".join(errors(self.future(), plain)))
        styled = plain.replace('<table>', '<table class="comparison">', 1)
        self.assertIn("unstyled table", " ".join(errors(self.future(), styled)))
        wrapped = self.html.replace('</article>', '<div class="table-wrap"><table class="comparison">'
                                    '<tr><td>A</td><td>B</td><td>C</td></tr></table></div></article>', 1)
        self.assertEqual([], errors(self.future(), wrapped))

    def test_reader72_shared_shell_is_singleton(self):
        current = self.future(editorialOrder=71)
        self.assertEqual([], errors(current, self.html))
        duplicated = self.html.replace("</body>", '<footer class="gm-reader-footer">extra</footer></body>', 1)
        self.assertIn("exactly one shared site footer", " ".join(errors(current, duplicated)))
        removed = self.html.replace('class="gm-site-header"', 'class="custom-header"', 1)
        self.assertIn("exactly one shared site header", " ".join(errors(current, removed)))
        # This is forward only. Earlier published pages retain their receipts.
        self.assertNotIn("exactly one shared site footer", " ".join(errors(self.reference, duplicated)))

    def test_reader76_requires_folio_thinking_and_captioned_figure(self):
        future = self.future(editorialOrder=75)
        problems = " ".join(errors(future, self.html))
        self.assertIn("visible editorial section reader-folio", problems)
        self.assertIn("captioned thesis-specific editorial figure", problems)
        complete = self.html.replace("</article>", '<section id="reader-folio"><h2>Folio</h2></section><section id="ghostmesh-verdict"><h2>Thinking</h2></section><figure class="gm-editorial-figure"><svg></svg><figcaption>Source-specific mechanism</figcaption></figure></article>', 1)
        self.assertEqual([], errors(future, complete))
        self.assertIn("captioned thesis-specific editorial figure", " ".join(errors(future, complete.replace("<figcaption>", "<div>").replace("</figcaption>", "</div>"))))
        self.assertEqual([], errors(self.future(editorialOrder=74), self.html))

    def test_historical_reader_is_not_retroactively_blocked(self):
        old = self.future(slug="historical-reader", published="2026-11-09", editorialOrder=30)
        self.assertEqual([], errors(old, "<html></html>"))


if __name__ == "__main__":
    unittest.main()

import json
import html
import copy
import re
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class VisualContractTest(unittest.TestCase):
    def test_reader84_onward_has_explicit_ghostmesh_editorial_identity(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        for reader in catalog['readers']:
            if reader['editorialOrder'] < 83:
                continue
            slug = reader['slug']
            for page in (ROOT / 'content/readers' / f'{slug}.html',
                         ROOT / 'site' / slug / 'index.html'):
                with self.subTest(slug=slug, page=page):
                    raw = page.read_text()
                    for anchor, heading in (('assessment', 'GhostMesh Assessment'),
                                            ('ghostmesh-verdict', 'GhostMesh Verdict')):
                        match = re.search(r'<section\b[^>]*\bid="' + anchor + r'"[^>]*>(.*?)</section>', raw, re.S)
                        self.assertIsNotNone(match, anchor)
                        self.assertRegex(match.group(1), r'(?i)<h2\b[^>]*>\s*' + heading + r'\s*</h2>')
                    self.assertLess(raw.index('id="assessment"'), raw.index('id="reader-folio"'))
                    self.assertLess(raw.index('id="reader-folio"'), raw.index('id="ghostmesh-verdict"'))
                    self.assertLess(raw.index('id="ghostmesh-verdict"'), raw.index('id="sources-and-evidence"'))

    def test_reader66_generated_share_and_footer_are_styled(self):
        page = (ROOT / 'site/uncensored-private-or-sovereign/index.html').read_text()
        self.assertIn('data-layout-family="annotated-editorial"', page)
        self.assertIn('data-style-scope="reader66-generated-chrome"', page)
        self.assertIn('grid-template-columns:minmax(0,1fr) minmax(0,740px) minmax(0,1fr)', page)
        self.assertIn('.gm-related .gm-cards .gm-related-copy h3{font:750 clamp(17px,1.8vw,21px)/1.3 var(--sans);letter-spacing:-.025em;text-transform:none', page)
        for selector in ('.gm-sharebar{', '.gm-share-actions{',
                         '.gm-share-button,', '.gm-reader-footer-inner{',
                         '.gm-footer-links{', '.gm-work-routes{',
                         '.gm-work-grid{', '.gm-claim-appendix{',
                         '.gm-related .gm-cards{'):
            self.assertIn('html[data-layout-family="annotated-editorial"] ' + selector, page)

    def test_reader72_onward_reading_follows_provenance_and_claim_register(self):
        slug = 'when-code-gets-cheap-ambition-becomes-the-test'
        authored = (ROOT / 'content/readers' / f'{slug}.html').read_text()
        generated = (ROOT / 'site' / slug / 'index.html').read_text()
        # The publisher owns one related section; the generator owns the two
        # catalog-backed relationship panels. They are endmatter, not evidence.
        self.assertLess(authored.index('<!--GM_EVIDENCE-->'),
                        authored.index('id="reasonpack-provenance"'))
        self.assertLess(authored.index('id="reasonpack-provenance"'),
                        authored.index('id="related-thinking"'))
        indexes = [generated.index(value) for value in (
            'id="external-evidence"',
            'id="reasonpack-provenance"',
            'id="related-thinking"',
            'id="shareplane-thinking"',
            'class="gm-sharebar"',
            '</main>',
        )]
        self.assertEqual(indexes, sorted(indexes))
        for name in ('reasonpack-provenance', 'related-thinking', 'shareplane-thinking'):
            self.assertEqual(generated.count(f'id="{name}"'), 1)
        self.assertEqual(generated.count('class="gm-related-copy"'), 2)
        self.assertEqual(generated.count('class="gm-work-kind"'), 2)

    def test_player_and_related_projection_preserve_mobile_review_surface(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        by_id = {reader['id']: reader for reader in catalog['readers']}
        css = (ROOT / 'site/assets/reader-refresh.css').read_text()
        self.assertIn('.gm-media-frame.player:has(.launch)>img', css)
        self.assertIn('aspect-ratio:var(--gm-media-ratio);object-fit:contain;opacity:1', css)
        self.assertIn('@media(max-width:760px){.gm-related .gm-cards{grid-template-columns:1fr}', css)
        for reader in catalog['readers']:
            with self.subTest(slug=reader['slug']):
                page = (ROOT / 'site' / reader['slug'] / 'index.html').read_text()
                if 'class="player gm-media-frame"' in page:
                    if reader['slug'] == 'uncensored-private-or-sovereign':
                        # Approved annotated-editorial player uses its own opt-in
                        # trigger; it still must not load an iframe on arrival.
                        self.assertIn('id="play-source"', page)
                        self.assertIn('id="video-frame"', page)
                    else:
                        self.assertIn('id="launch"', page)
                    if reader['slug'] == 'a-model-that-says-yes-is-not-necessarily-a-model-that-knows':
                        # The shared .launch rule removes the video box's aspect ratio.
                        self.assertIn('class="source-launch" type="button" id="launch"', page)
                        self.assertNotIn('class="launch source-launch"', page)
                    self.assertIn(f'data-gm-aspect="{reader["source"]["mediaAspect"]}"', page)
                    self.assertNotIn('<iframe', page)
                    if reader['source'].get('title'):
                        self.assertIn(html.escape(reader['source']['title']), page)
                for edge in reader['relationships']:
                    target = by_id[edge['target']]
                    # Newer Readers publish reviewed relationships on the map;
                    # older Reader pages retain their original inline projections.
                    surface = ((ROOT / 'site/map/index.html').read_text()
                               if reader['editorialOrder'] >= 40 else page)
                    self.assertIn(f'<a href="/{target["slug"]}/">', surface)
                    self.assertIn(html.escape(edge['reason']), surface)

    def test_approved_home_hero_and_distinct_destinations(self):
        home = (ROOT / 'site/index.html').read_text()
        self.assertIn('THE ALGORITHM GOT YOUR ATTENTION.</span> <span class="gm-hero-question">DID THE ARGUMENT EARN IT?', home)
        self.assertIn('<title>The algorithm got your attention. Did the argument earn it? | GhostMesh Readers</title>', home)
        for name, url in (
            ('ghostmesh', 'https://ghostmesh.ai/'),
            ('malott', 'https://malott.ai/'),
            ('shareplane', 'https://shareplane.malott.ai/'),
        ):
            self.assertIn(f'class="gm-destination gm-destination-{name}" href="{url}"', home)
        self.assertEqual(home.count('class="gm-destination gm-destination-'), 3)
        self.assertIn('Context, evidence and continuity <span>Conceptual illustration · Human authority</span>', home)
        self.assertNotIn('GM / CONCEPTUAL SIGNAL ARCHITECTURE', home)

    def test_single_shared_shell_and_full_archive(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        routes = ['index.html', 'readers/index.html', 'knowledge/index.html'] + [
            f'{r["slug"]}/index.html' for r in catalog['readers']
        ]
        for route in routes:
            with self.subTest(route=route):
                parsed = Tags()
                parsed.feed((ROOT / 'site' / route).read_text())
                self.assertEqual(sum(tag == 'header' and 'gm-site-header' in a.get('class', '').split()
                                     for tag, a in parsed.tags), 1)
                self.assertEqual(sum('data-theme-toggle' in a for _, a in parsed.tags), 1)
                self.assertEqual(sum(tag == 'h1' for tag, _ in parsed.tags), 1)
                self.assertIn('<p class="gm-site-tagline">Context endures. Possibility evolves.</p>',
                              (ROOT / 'site' / route).read_text())
                if route not in {'index.html', 'readers/index.html', 'knowledge/index.html'}:
                    self.assertEqual(sum('data-gm-share' in a for _, a in parsed.tags), 1)
                    self.assertEqual(sum('gm-reader-footer' in a.get('class', '').split()
                                         for _, a in parsed.tags), 1)
        archive = (ROOT / 'site/readers/index.html').read_text()
        for reader in catalog['readers']:
            self.assertIn(f'href="/{reader["slug"]}/"', archive)

    def test_home_posters_are_source_typed_and_playback_is_opt_in(self):
        home = (ROOT / 'site/index.html').read_text()
        parsed = Tags()
        parsed.feed(home)
        panels = [a for _, a in parsed.tags if 'data-home-player' in a]
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        by_id = {reader['id']: reader for reader in catalog['readers']}
        recent = sorted(catalog['readers'], key=lambda reader: (reader['published'], reader['slug']), reverse=True)
        selected = [by_id[catalog['featuredId']]] + [reader for reader in recent if reader['id'] != catalog['featuredId']][:6]
        written_count = sum(reader['source'].get('kind') in {'paper', 'article', 'repository'} for reader in selected)
        playable = [reader for reader in selected
                    if reader['source'].get('kind') not in {'paper', 'article', 'repository'}
                    and (reader['source']['mediaAspect'] != 'unknown' or reader['source'].get('unknownAspectPlayerApproved'))]
        self.assertEqual(len(panels), len(playable))
        self.assertCountEqual([a.get('data-source-platform') for a in panels],
                              [reader['source']['platform'] for reader in playable])
        self.assertEqual(sum('gm-home-paper' in a.get('class', '').split() for _, a in parsed.tags), written_count)
        self.assertEqual(sum(tag == 'iframe' for tag, _ in parsed.tags), 0)
        self.assertEqual(home.count('class="gm-home-open"'), 7)
        self.assertEqual(home.count('class="gm-home-source"'), 7)
        script = (ROOT / 'site/assets/home-player.js').read_text()
        self.assertIn('button.addEventListener', script)
        self.assertNotIn('autoplay=1', script)
        self.assertNotIn('download', script)

    def test_written_reader_covers_reuse_admitted_artwork(self):
        from scripts.generate_site import home_card
        from scripts.catalog_design import card
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        written = [r for r in catalog['readers'] if r['editorialOrder'] >= 75
                   and r['source'].get('kind') in {'article', 'repository', 'paper'}]
        self.assertTrue(written)
        archive = (ROOT / 'site/readers/index.html').read_text()
        for reader in written:
            number = reader['editorialOrder'] + 1
            route = f'/reader{number}/og.png'
            with self.subTest(reader=number):
                self.assertTrue((ROOT / 'site' / route.lstrip('/')).is_file())
                reader = {**reader, 'rank': reader['editorialOrder']}
                for markup in (home_card(reader, 2), card(reader)):
                    self.assertIn(f'src="{route}"', markup)
                    self.assertIn('class="gm-reader-cover"', markup)
                    self.assertIn(html.escape(reader['source']['url'], quote=True), markup)
                    self.assertNotIn('data-home-player', markup)
                    self.assertNotIn('<iframe', markup)
                self.assertIn(f'src="{route}"', archive)
                category = catalog['categories'].index(reader['category'])
                category_page = (ROOT / f'site/readers/categories/{category}/index.html').read_text()
                self.assertIn(f'src="{route}"', category_page)
        video = next(r for r in catalog['readers'] if r['editorialOrder'] == 82)
        video = {**video, 'rank': video['editorialOrder']}
        for markup in (home_card(video, 3), card(video)):
            self.assertIn('data-home-player', markup)
            self.assertIn('https://i.ytimg.com/vi/VwKJVavqmqA/hqdefault.jpg', markup)
            self.assertNotIn('gm-reader-cover', markup)

    def test_visible_deconstruction_numbers_are_unique(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        numbers = []
        for reader in catalog['readers']:
            page = (ROOT / 'site' / reader['slug'] / 'index.html').read_text()
            label = re.search(r'Video Deconstruction\s+(\d+)', page, re.I)
            if label:
                numbers.append(int(label.group(1)))
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_complete_readers_load_the_shared_header_and_footer_styles(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        for reader in catalog['readers']:
            if reader['editorialOrder'] < 75:
                continue
            with self.subTest(reader=reader['slug']):
                page = (ROOT / 'site' / reader['slug'] / 'index.html').read_text()
                parsed = Tags()
                parsed.feed(page)
                styles = [attrs['href'] for tag, attrs in parsed.tags
                          if tag == 'link' and attrs.get('rel') == 'stylesheet'
                          and attrs.get('href') == '/assets/knowledge.css']
                self.assertEqual(styles, ['/assets/knowledge.css'])

    def test_light_signal_has_distinct_theme_tokens(self):
        css = (ROOT / 'site/assets/knowledge.css').read_text()
        svg = (ROOT / 'content/home-signal.svg').read_text()
        for token in ('signal-face-top', 'signal-logo-white', 'signal-flow'):
            self.assertIn(token, svg)
            self.assertRegex(css, rf'\.{re.escape(token)}')
        self.assertIn('html[data-theme="light"] body#home{--signal-grid:', css)

    def test_local_map_matches_catalog_relationship_inventory(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        page = (ROOT / 'site/map/index.html').read_text()
        parsed = Tags()
        parsed.feed(page)
        entries = [a for _, a in parsed.tags if 'gm-atlas-entry' in a.get('class', '').split()]
        links = [a for _, a in parsed.tags if 'gm-atlas-link' in a.get('class', '').split()
                 and 'gm-atlas-external' not in a.get('class', '').split()]
        graph = json.loads((ROOT / 'site/map/relationships.json').read_text())
        self.assertEqual(len(entries), len(catalog['readers']))
        self.assertEqual(len(links), sum(len(r['relationships']) for r in catalog['readers']))
        self.assertEqual((len(catalog['readers']), len(catalog['readers']), len(links)),
                         (graph['readerCount'], graph['assessmentCount'], graph['relationshipCount']))
        self.assertEqual({(r['id'], e['target'], e['reason']) for r in catalog['readers'] for e in r['relationships']},
                         {(e['from'], e['to'], e['reason']) for e in graph['edges']})
        self.assertIn('/map/relationships.json', page)
        self.assertIn('Its named editorial links help you navigate and do not prove a claim.',
                      (ROOT / 'site/knowledge/index.html').read_text())
        self.assertIn('not independent corroboration or agreement', page)
        for reader in catalog['readers']:
            self.assertIn(f'id="map-reader-{reader["editorialOrder"] + 1:02d}"', page)
            for edge in reader['relationships']:
                target = next(r for r in catalog['readers'] if r['id'] == edge['target'])
                self.assertIn(f'href="/{target["slug"]}/"', page)
        self.assertIn('Both Readers examine the Amap fleet', page)
        self.assertIn('Wilson considers services designed for agent customers', page)
        self.assertIn('The physics benchmark reports 49 of 50 bounded calculations', page)
        self.assertIn('This paper grades open-ended research contributions', page)
        self.assertIn('limited inference from Anthropic emotion-representation', page)

    def test_catalog_aspect_and_share_source_are_explicit(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        archive = (ROOT / 'site/readers/index.html').read_text()
        parsed = Tags()
        parsed.feed(archive)
        frames = [a for _, a in parsed.tags if 'gm-library-frame' in a.get('class', '').split()]
        media = [r for r in catalog['readers'] if r['source'].get('kind') not in {'paper', 'article', 'repository'}]
        playable = [reader for reader in media if reader['source']['mediaAspect'] != 'unknown' or reader['source'].get('unknownAspectPlayerApproved')]
        self.assertEqual(len(frames), len(playable))
        self.assertCountEqual([a['data-gm-aspect'] for a in frames],
                              [r['source']['mediaAspect'] for r in playable])
        self.assertEqual(archive.count('Source shape unverified. Open the Reader for the original link.'),
                         len(media) - len(playable))
        self.assertIn('class="gm-paper-cover"', archive)
        self.assertIn('LLM<br>personas', archive)
        self.assertIn('TabPFN<br>distribution', archive)
        self.assertIn('TWO RESEARCH QUESTIONS', archive)
        self.assertEqual(sum(tag == 'iframe' for tag, _ in parsed.tags), 0)
        self.assertIn('Search covers this published Reader library only.', archive)
        home = (ROOT / 'site/index.html').read_text()
        self.assertIn('action="/readers/" method="get"', home)
        for reader in catalog['readers']:
            generated = (ROOT / 'site' / reader['slug'] / 'index.html').read_text()
            self.assertIn(f'name="gm-share-description" content="{html.escape(reader["overview"], quote=True)}"', generated)
        share = (ROOT / 'site/assets/reader-share.js').read_text()
        self.assertIn('navigator.share({title, text:description, url:canonical})', share)

    def test_theme_icon_control_has_named_keyboard_action(self):
        home = (ROOT / 'site/index.html').read_text()
        self.assertIn('data-theme-toggle type="button" aria-label="Light appearance" aria-pressed="false"', home)
        self.assertIn('class="gm-theme-sun"', home)
        self.assertIn('class="gm-theme-moon"', home)
        script = (ROOT / 'site/assets/theme.js').read_text()
        self.assertIn("control.addEventListener('click'", script)
        self.assertIn("localStorage.setItem('gm-appearance', choice)", script)

    def test_unknown_aspect_stays_direct_link_only_in_browse_surfaces(self):
        from scripts.generate_site import card, home_card
        reader = copy.deepcopy(json.loads((ROOT / 'content/catalog.json').read_text())['readers'][0])
        reader['rank'] = 1
        reader['source']['mediaAspect'] = 'unknown'
        reader['source'].pop('unknownAspectPlayerApproved', None)
        for rendered in (card(reader), home_card(reader, 1)):
            self.assertNotIn('data-home-player', rendered)
            self.assertNotIn('data-home-play', rendered)
            self.assertNotIn('<iframe', rendered)
            self.assertIn('Source shape unverified', rendered)
            self.assertIn(html.escape(reader['source']['url'], quote=True), rendered)

    def test_kimi_unknown_shape_uses_approved_opt_in_viewers_without_claiming_aspect(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        reader = next(r for r in catalog['readers'] if r['slug'] == 'the-model-is-not-the-demonstration')
        self.assertEqual(reader['source']['mediaAspect'], 'unknown')
        self.assertTrue(reader['source']['unknownAspectPlayerApproved'])
        home = (ROOT / 'site/index.html').read_text()
        archive = (ROOT / 'site/readers/index.html').read_text()
        article = (ROOT / 'site/the-model-is-not-the-demonstration/index.html').read_text()
        # Home is a limited recent/featured selection; older Readers can rotate out.
        for page in (archive, article):
            self.assertIn('data-gm-aspect="unknown"', page)
            self.assertIn('RHMsAm4ODDU', page)
        if 'data-source-id="RHMsAm4ODDU"' in home:
            self.assertIn('data-gm-aspect="unknown"', home)
            self.assertIn('SOURCE SHAPE UNVERIFIED / OPT-IN PLAYER', home)
        self.assertIn('Source shape unverified / opt-in player', archive)
        self.assertIn('id="play" hidden', article)
        self.assertIn('youtube-nocookie.com/embed/RHMsAm4ODDU', article)
        self.assertIn('Source aspect and upload date are unconfirmed.', article)
        self.assertNotIn('<iframe', article)

    def test_youtube_readers_keep_article_and_browse_players_together(self):
        catalog = json.loads((ROOT / 'content/catalog.json').read_text())
        readers = catalog['readers']
        recent = sorted(readers, key=lambda reader: (reader['published'], reader['slug']), reverse=True)
        selected = [next(reader for reader in readers if reader['id'] == catalog['featuredId'])]
        selected += [reader for reader in recent if reader['id'] != catalog['featuredId']][:6]
        home = (ROOT / 'site/index.html').read_text()
        archive = (ROOT / 'site/readers/index.html').read_text()
        for reader in readers:
            source = reader['source']
            if source.get('platform') != 'YouTube':
                continue
            with self.subTest(slug=reader['slug']):
                video_id = source['videoId']
                self.assertTrue(source['mediaAspect'] != 'unknown' or
                                source.get('unknownAspectPlayerApproved'),
                                'YouTube Reader needs a verified aspect or explicit unknown-aspect player approval')
                article = (ROOT / 'site' / reader['slug'] / 'index.html').read_text()
                self.assertIn('gm-media-frame', article)
                self.assertIn('youtube-nocookie.com/embed/', article)
                self.assertIn(video_id, article)
                self.assertIn(f'data-source-id="{video_id}"', archive)
                if reader in selected:
                    self.assertIn(f'data-source-id="{video_id}"', home)

    def test_kimi_thumbnail_failure_preserves_play_control(self):
        subprocess.run(['node', str(ROOT / 'tests/reader_thumbnail_fallback.cjs')],
                       check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()

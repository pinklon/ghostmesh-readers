"""Original art in the canonical projection only. Keep historical input and receipts intact."""
import hashlib
import json
import re
from html import escape
from pathlib import Path

HOST = 'https://readers.ghostmesh.ai'
THUMB = re.compile(r'https://i\.ytimg\.com/vi/([\w-]+)/[\w-]+\.jpg')
META = re.compile(r'<meta\b[^>]*\b(?:property|name)\s*=\s*["\'](?:og:|twitter:)[^"\']+["\'][^>]*>', re.I)


class OriginalCards:
    def __init__(self, root: Path, catalog):
        records = json.loads((root / 'social/originals/index.json').read_text())
        self.routes = {}
        self.thumbs = {}
        self.verified = set()
        def verify(slug, title, description, article=True):
            if not re.fullmatch('[a-z0-9-]+', slug):
                raise ValueError('Invalid Reader key')
            entry = records.get(slug, {})
            if entry.get('title') != title or not re.fullmatch('[0-9a-f]{64}', entry.get('input', '')):
                raise ValueError('Missing original art or stale Reader title: ' + slug)
            urls = []
            for layout in ('link', 'wide'):
                rel = 'social/originals/' + slug + '-' + layout + '.jpg'
                data = (root / rel).read_bytes()
                sha = hashlib.sha256(data).hexdigest()
                if sha != entry[layout] or sha in self.verified or not data.startswith(b'\xff\xd8\xff'):
                    raise ValueError('Changed or repeated original card: ' + rel)
                self.verified.add(sha)
                urls.append('/' + rel + '?v=' + sha[:12])
            return title, description, urls, article
        main = verify('readers', 'GhostMesh Readers', 'Independent readings, original illustrations and the evidence behind each argument.', False)
        self.routes.update({'index.html':main, 'readers/index.html':main})
        for row in catalog['readers']:
            slug = row['slug']
            card = verify(slug, row['title'], row['overview'])
            self.routes[slug + '/index.html'] = card
            video = row['source'].get('videoId')
            if video:
                self.thumbs.setdefault(video, card[2][1])

    def apply(self, rel, data):
        html = data.decode()
        card = self.routes.get(rel)
        if card:
            title, description, urls, article = card
            head, sep, body = html.partition('</head>')
            if not sep:
                raise ValueError('Missing HTML head: ' + rel)
            alt = 'GhostMesh Readers original artwork for ' + title
            tags = {'og:title': title, 'og:description':description, 'og:site_name':'GhostMesh Readers',
                    'og:type':'article' if article else 'website', 'og:url':HOST + '/' + rel[:-10],
                    'og:image':HOST + urls[0], 'og:image:type':'image/jpeg', 'og:image:width':'1200',
                    'og:image:height':'630', 'og:image:alt':alt, 'twitter:card':'summary_large_image',
                    'twitter:title':title, 'twitter:description':description, 'twitter:image':HOST + urls[1],
                    'twitter:image:alt':alt}
            meta = ''.join('<meta ' + ('property' if k.startswith('og:') else 'name') +
                           '="' + k + '" content="' + escape(v, quote=True) + '">' for k, v in tags.items())
            html = META.sub('',head) + meta + sep + body
        # Only poster image sources. No video identity, evidence, or player link changes.
        def image(match):
            src = match[0]
            return THUMB.sub(lambda m: card[2][1] if card and card[3] else self.thumbs[m[1]], src)
        html = re.sub(r'<img\b[^>]*>', image, html, flags=re.I)
        html = re.sub(r"url\(['\"]https://i\.ytimg\.com/[^)]+\)", image, html, flags=re.I)
        if 'ytimg.com' in html.lower():
            raise ValueError('Unprojected thumbnail in ' + rel)
        return html.encode()

#!/usr/bin/env python3
"""Read-only editorial shortlist across existing Reader and public Work catalogs.

Relevance is lexical evidence, not semantic truth or publication authority.
Recent reuse is a bounded penalty, never a prohibition. No edges are written.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

STOP = set('a an and are as at be been but by can could do does for from had has have how i in into is it its may more not of on one or our so than that the their them then there these they this those to up use was we were what when where which who will with would you your'.split())


def tokens(value):
    words = re.findall(r'[a-z0-9]+', str(value).lower())
    return {w[:-1] if len(w) > 4 and w.endswith('s') and not w.endswith('ss') else w
            for w in words if len(w) > 2 and w not in STOP}


def fields(row, work=False):
    if work:
        return [(3, row.get('title', '')), (3, row.get('thesis', '')),
                (2, row.get('abstract', '')), (2, ' '.join(row.get('topics') or [])),
                (0.35, row.get('text', ''))]
    return [(3, row.get('title', '')), (3, row.get('overview', '')),
            (2, row.get('whyItMatters', '')), (2, row.get('ghostMeshTakeaway', '')),
            (2, ' '.join(row.get('tags') or []))]


def rank(query, candidates, recent, work=False):
    if not query:
        raise ValueError('Empty editorial query')
    feature_rows = [(r, [(weight, tokens(v)) for weight, v in fields(r, work)]) for r in candidates]
    df = Counter(t for _, fs in feature_rows for t in set().union(*(v for _, v in fs)))
    idf = {t: 1 + math.log((1 + len(candidates)) / (1 + df[t])) for t in query}
    out = []
    for row, fs in feature_rows:
        matches = set().union(*(query & terms for _, terms in fs))
        raw = sum(idf[t] * max(weight for weight, terms in fs if t in terms) for t in matches)
        ident = row['canonicalUrl'] if work else row['id']
        uses = recent[ident]
        # At most 24% penalty; a clearly better match can still win.
        score = raw * (1 - min(uses, 3) * .08)
        out.append({'id': row['id'], 'title': row['title'], 'url': ident if work else '/' + row['slug'] + '/',
                    'relevance': round(raw, 4), 'recentUses': uses, 'rankScore': round(score, 4),
                    'matchedTerms': sorted(matches), 'disposition': 'PROPOSE_ONLY_VERIFY_REVISION'})
    return sorted(out, key=lambda x: (-x['rankScore'], -x['relevance'], x['id']))


def suggest(catalog, corpus, slug, focus=(), limit=12):
    readers = catalog['readers']
    if len({r['id'] for r in readers}) != len(readers):
        raise ValueError('Duplicate Reader identity')
    current = next(r for r in readers if r['slug'] == slug)
    works = corpus['records']
    if (corpus.get('schemaVersion') != 'shareplane.reader-public-works-snapshot.v1'
            or corpus.get('publicWorkCount') != len(works)
            or corpus.get('verifiedPublicRouteCount') != len(works)
            or not re.fullmatch('[a-fA-F0-9]{64}', corpus.get('sourceCatalogSha256', ''))
            or len({w['id'] for w in works}) != len(works)
            or len({w['canonicalUrl'] for w in works}) != len(works)
            or any(w.get('publiclyAccessible') is not True for w in works)):
        raise ValueError('Public Work snapshot incomplete or unqualified')
    prior = [r for r in readers if r['editorialOrder'] < current['editorialOrder']]
    recent = sorted(prior, key=lambda r: (r['editorialOrder'], r['slug']))[-6:]
    rr = Counter(e['target'] for r in recent for e in r.get('relationships', []))
    wr = Counter(e['url'] for r in recent for e in r.get('sharePlaneRelationships', []))
    query = set().union(*(tokens(v) for _, v in fields(current)), *(tokens(v) for v in focus))
    return {'status': 'PROPOSALS_ONLY', 'reader': current['id'], 'readerCountScreened': len(prior),
            'workCountScreened': len(works), 'sourceCatalogSha256': corpus['sourceCatalogSha256'],
            'recentWindow': [r['id'] for r in recent], 'queryTerms': sorted(query),
            'readerCandidates': rank(query, prior, rr)[:limit],
            'workCandidates': rank(query, works, wr, work=True)[:limit],
            'admission': 'Read actual candidates, document distinct rationale, verify current served revision against approved evidence. Repeat only for material relevance. No automatic admission.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reader-slug', required=True)
    p.add_argument('--works-corpus', required=True, type=Path)
    p.add_argument('--catalog', type=Path, default=Path('content/catalog.json'))
    p.add_argument('--focus', action='append', default=[])
    p.add_argument('--limit', type=int, default=12)
    a = p.parse_args()
    if a.limit < 1:
        p.error('limit must be positive')
    rb, wb = a.catalog.read_bytes(), a.works_corpus.read_bytes()
    out = suggest(json.loads(rb), json.loads(wb), a.reader_slug, a.focus, a.limit)
    out['inputSha256'] = {'readers': hashlib.sha256(rb).hexdigest(), 'works': hashlib.sha256(wb).hexdigest()}
    print(json.dumps(out, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()

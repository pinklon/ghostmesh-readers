"""Read only the fixed public Reader projections after a successful upload.

This is deliberately a verification boundary, not a release, retry or recovery
adapter.  It never accepts a predecessor as proof of the successor.
"""
import hashlib
import http.client
import json
from pathlib import Path


HOST = 'readers.ghostmesh.ai'
BASE = 'https://' + HOST
STATIC_PATHS = ('catalog.json', 'map/relationships.json', 'sitemap.xml',
                'knowledge/v0.1/claim-register.json', 'social/originals/index.json',
                'readers/unified-search-index.json')


def _expected(output, reader_id):
    if not isinstance(reader_id, str) or not reader_id.startswith('reader:'):
        raise ValueError('Reader identity missing')
    slug = reader_id.removeprefix('reader:')
    # The public originals index and the Reader-specific link/wide JPEGs are
    # independently pinned candidate outputs. Do not substitute Site cards or
    # infer artistic provenance from a route response.
    paths = (slug + '/index.html', slug + '/receipt.json',
             'social/originals/' + slug + '-link.jpg',
             'social/originals/' + slug + '-wide.jpg', *STATIC_PATHS)
    result = []
    for path in paths:
        member = output / path
        if not member.is_file() or member.is_symlink():
            raise ValueError('Required public projection missing: ' + path)
        body = member.read_bytes()
        if not body:
            raise ValueError('Required public projection missing: ' + path)
        result.append((path, body))
    return result


def fetch(path, length):
    """Fetch one exact canonical route with revalidation requested and no redirect."""
    if not isinstance(path, str) or path.startswith('/') or '..' in path.split('/'):
        raise ValueError('Invalid postflight path')
    connection = http.client.HTTPSConnection(HOST, timeout=15)
    try:
        connection.request('GET', '/' + path, headers={'Cache-Control': 'no-cache'})
        response = connection.getresponse()
        body = response.read(length + 1)
        if response.status != 200 or len(body) != length:
            raise ValueError('Public projection mismatch: ' + path)
        return body
    finally:
        connection.close()


def observe(output, scope, get=fetch):
    """Return a public-safe receipt.  An observation failure never throws a retry."""
    tree = scope.get('tree') if isinstance(scope, dict) else None
    main = scope.get('main') if isinstance(scope, dict) else None
    reader_id = scope.get('id') if isinstance(scope, dict) else None
    receipt = {'schema': 'ghostmesh-reader-postflight-v1',
               'upload': 'command-succeeded',
               'reader': reader_id, 'main': main, 'tree': tree,
               'checks': [], 'postflight': 'unverified'}
    try:
        for path, expected in _expected(Path(output), reader_id):
            actual = get(path, len(expected))
            if actual != expected:
                raise ValueError('Public projection mismatch: ' + path)
            receipt['checks'].append({'path': '/' + path,
                                      'sha256': hashlib.sha256(expected).hexdigest()})
    except Exception as error:
        receipt['postflight'] = 'partial' if receipt['checks'] else 'unverified'
        receipt['reason'] = str(error)
        return receipt
    receipt['postflight'] = 'verified'
    return receipt


def emit(receipt, env):
    """Emit a durable log receipt and, when available, a job-summary line."""
    encoded = json.dumps(receipt, sort_keys=True, separators=(',', ':'))
    print('READER_POSTFLIGHT_RECEIPT ' + encoded)
    summary = env.get('GITHUB_STEP_SUMMARY')
    if summary:
        with Path(summary).open('a', encoding='utf-8') as handle:
            handle.write('## Reader postflight\n\n```json\n' + encoded + '\n```\n')

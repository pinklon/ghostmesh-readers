"""Read only fixed public Reader projections after a successful upload."""
import hashlib
import http.client
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .library_readiness import inventory
from .reader_scope import GENERATED

HOST = 'readers.ghostmesh.ai'
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
STATIC_PATHS = ('catalog.json', 'map/relationships.json', 'sitemap.xml',
                'knowledge/v0.1/claim-register.json', 'social/originals/index.json',
                'readers/unified-search-index.json')


class PostflightFailure(Exception):
    def __init__(self, code, projection=None):
        self.code = code
        self.projection = projection


def _identity(scope):
    reader_id = scope.get('id') if isinstance(scope, dict) else None
    if not isinstance(reader_id, str) or not reader_id.startswith('reader:'):
        raise PostflightFailure('INVALID_READER_ID')
    slug = reader_id.removeprefix('reader:')
    if not SLUG.fullmatch(slug):
        raise PostflightFailure('INVALID_READER_ID')
    return reader_id, slug


def _expected(output, scope, changes=()):
    """Return (canonical route, candidate body) pairs from one fixed tree."""
    _, slug = _identity(scope)
    html = scope.get('html')
    if not isinstance(html, str) or not re.fullmatch('[a-f0-9]{64}', html):
        raise PostflightFailure('INVALID_SCOPE_HTML_HASH', '/' + slug + '/')
    projections = (('/' + slug + '/', slug + '/index.html'),
                   ('/' + slug + '/receipt.json', slug + '/receipt.json'),
                   ('/social/originals/' + slug + '-link.jpg',
                    'social/originals/' + slug + '-link.jpg'),
                   ('/social/originals/' + slug + '-wide.jpg',
                    'social/originals/' + slug + '-wide.jpg'),
                   *(('/' + path, path) for path in STATIC_PATHS))
    required = {p for _, p in projections}
    extra = []
    for path in sorted(set(changes) - required):
        if path not in GENERATED and path != 'feed.xml' and not re.fullmatch(
                r'reader[1-9][0-9]*/[a-z0-9][a-z0-9._-]*\.(?:jpg|jpeg|png|webp)', path):
            raise PostflightFailure('INVALID_PROJECTION_ROUTE')
        route = '/' + path.removesuffix('index.html')
        extra.append((route, path))
    result = []
    for route, path in (*projections, *extra):
        member = output / path
        if not member.is_file() or member.is_symlink():
            raise PostflightFailure('MISSING_CANDIDATE_PROJECTION', route)
        try:
            body = member.read_bytes()
        except OSError:
            raise PostflightFailure('CANDIDATE_READ_FAILED', route) from None
        if not body:
            raise PostflightFailure('EMPTY_CANDIDATE_PROJECTION', route)
        if path == slug + '/index.html' and hashlib.sha256(body).hexdigest() != html:
            raise PostflightFailure('HTML_SCOPE_MISMATCH', route)
        result.append((route, body))
    return result


def fetch(route, length):
    """Fetch one exact canonical route with revalidation requested; no redirect."""
    if not isinstance(route, str) or not route.startswith('/') or '..' in route.split('/'):
        raise PostflightFailure('INVALID_PROJECTION_ROUTE')
    connection = http.client.HTTPSConnection(HOST, timeout=15)
    try:
        connection.request('GET', route, headers={'Cache-Control': 'no-cache'})
        response = connection.getresponse()
        body = response.read(length + 1)
        if response.status != 200:
            raise PostflightFailure('HTTP_STATUS', route)
        if len(body) != length:
            raise PostflightFailure('HTTP_LENGTH_MISMATCH', route)
        return body
    finally:
        connection.close()


def _timestamp(now):
    value = now if now is not None else datetime.now(timezone.utc)
    if value.tzinfo is None:
        raise ValueError('Postflight clock requires timezone')
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def _receipt(scope, now):
    tree = scope.get('tree') if isinstance(scope, dict) else None
    main = scope.get('main') if isinstance(scope, dict) else None
    reader_id = scope.get('id') if isinstance(scope, dict) else None
    return {'schema': 'ghostmesh-reader-postflight-v1',
            'observed_at': _timestamp(now), 'upload': 'command-succeeded',
            'reader': reader_id, 'main': main, 'tree': tree,
            'checks': [], 'postflight': 'unverified'}


def verify_uploaded_tree(output, scope, env):
    """A successful uploader return requires a receipt even if the local tree changed."""
    try:
        if inventory(output) == scope['tree']:
            return
        code = 'POST_UPLOAD_TREE_DRIFT'
    except (OSError, ValueError):
        code = 'POST_UPLOAD_TREE_UNREADABLE'
    receipt = _receipt(scope, None)
    receipt.update(reason_code=code, failed_projection=None)
    emit(receipt, env)
    raise ValueError('PRODUCTION_UNVERIFIED')


def observe(output, scope, get=fetch, *, now=None, projections=()):
    """Compare the fixed and changed projections after the protected job verifies the uploaded tree."""
    receipt = _receipt(scope, now)
    try:
        for route, expected in _expected(Path(output), scope, projections):
            try:
                actual = get(route, len(expected))
            except PostflightFailure:
                raise
            except Exception:
                raise PostflightFailure('FETCH_FAILED', route) from None
            if actual != expected:
                raise PostflightFailure('BODY_MISMATCH', route)
            receipt['checks'].append({'path': route,
                                      'sha256': hashlib.sha256(expected).hexdigest()})
    except PostflightFailure as error:
        receipt['postflight'] = 'partial' if receipt['checks'] else 'unverified'
        receipt['reason_code'] = error.code
        receipt['failed_projection'] = error.projection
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


def verify(output, scope, env, *, get=fetch, now=None, projections=()):
    """Emit the post-upload receipt and fail closed unless every route matched."""
    receipt = observe(output, scope, get, now=now, projections=projections)
    emit(receipt, env)
    if receipt['postflight'] != 'verified':
        raise ValueError('PRODUCTION_UNVERIFIED')
    return receipt

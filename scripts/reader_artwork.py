"""Exact Reader image paths from reviewed title data. No release authority."""
import hashlib
import json
from pathlib import Path
import re
import struct

SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
HEX = re.compile(r'[a-f0-9]{64}')


def _fail(message):
    raise ValueError('Reader artwork: ' + message)


def read(root, name):
    path = Path(root)
    if path.is_symlink() or name.startswith('/'):
        _fail('invalid art root')
    for part in name.split('/'):
        path /= part
        if part in ('', '.', '..') or path.is_symlink():
            _fail('symlink or invalid artwork path')
    if not path.is_file():
        _fail('missing artwork input')
    return path.read_bytes()


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        _fail('duplicate artwork entry')
    return result


def _jpeg_size(data: bytes) -> tuple[int, int]:
    if len(data) < 4 or data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
        _fail("expected complete JPEG")
    offset = 2
    sof = set(range(0xC0, 0xC4)) | set(range(0xC5, 0xC8)) | set(range(0xC9, 0xCC)) | set(range(0xCD, 0xD0))
    while offset < len(data):
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            break
        marker = data[offset]
        offset += 1
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > len(data):
            break
        length = struct.unpack(">H", data[offset:offset + 2])[0]
        if length < 2 or offset + length > len(data):
            break
        if marker in sof:
            if length < 8 or data[offset + 2] != 8:
                break
            height, width = struct.unpack(">HH", data[offset + 3:offset + 7])
            return width, height
        offset += length
    _fail("JPEG dimensions unavailable")


def forward_artwork_pins(site, reader, repo):
    """The manifest supplies hashes. Only the catalog can select title and relationship paths."""
    slug, order = reader['slug'], reader['editorialOrder']
    if (type(order) is not int or order < 0 or not SLUG.fullmatch(slug)
            or reader['id'] != 'reader:' + slug):
        _fail('invalid Reader identity')
    prefix = 'reader' + str(order + 1)
    path = 'content/reader-artwork/' + prefix + '-art-manifest.json'
    art = json.loads(read(repo, path), object_pairs_hook=unique)
    if art['schemaVersion'] != 1 or art['reader'] != reader['id'] or not art['masters']:
        _fail('wrong artwork owner')
    for name, master in art['masters'].items():
        if not SLUG.fullmatch(name):
            _fail('invalid master role')
        data = read(repo, f'content/reader-artwork/{prefix}-{name}-original.png')
        if not data.startswith(b'\x89PNG\r\n\x1a\n') or hashlib.sha256(data).hexdigest() != master['sha256']:
            _fail('unbound artwork master')

    covers = art.get('relatedCovers', {})
    expected = {'og': 'og.png'}
    targets = {}
    for edge in reader['relationships']:
        target = edge['target'].removeprefix('reader:')
        if not SLUG.fullmatch(target) or edge['target'] != 'reader:' + target:
            _fail('invalid related Reader')
        targets['/' + target + '/'] = (target, 'GhostMesh Reader')
    for edge in reader['sharePlaneRelationships']:
        url = edge['url']
        work = re.fullmatch(r'https://shareplane\.malott\.ai/(?:artifacts|tools)/([a-z0-9-]+)/', url)
        if not work or not SLUG.fullmatch(work[1]):
            _fail('invalid related Work')
        targets[url] = (work[1], 'SharePlane Work')
    if len(targets) != len(reader['relationships']) + len(reader['sharePlaneRelationships']) or set(targets) != set(covers):
        _fail('relationship artwork differs from approved links')
    for url, (role, label) in targets.items():
        cover = covers[url]
        if (role in expected or role in ('cover', 'interior') or cover['file'] != role + '.jpg'
                or cover['label'] != label or not HEX.fullmatch(cover['original'])
                or cover['thumbnail'] != art['published'][role]['sha256']):
            _fail('related image ownership mismatch')
        expected[role] = role + '.jpg'
    # Cover and interior are optional article illustrations, never arbitrary paths.
    for role in ('cover', 'interior'):
        if role in art['published']:
            name = role + '.jpg'
            if f'/{prefix}/{name}'.encode() not in read(site, slug + '/index.html'):
                _fail('unreferenced illustration')
            expected[role] = name
    if set(art['published']) != set(expected):
        _fail('extra or unbound image role')
    directory = site / prefix
    if directory.is_symlink() or {p.name for p in directory.iterdir()} != set(expected.values()):
        _fail('unexpected image directory')

    pins = {}
    def pin(name, sha, size):
        raw = read(site, name)
        if hashlib.sha256(raw).hexdigest() != sha or sha in pins.values():
            _fail('changed or duplicate image')
        if name.endswith('.jpg'):
            actual = _jpeg_size(raw)
        elif raw.startswith(b'\x89PNG\r\n\x1a\n') and raw[12:16] == b'IHDR' and len(raw) >= 33:
            actual = struct.unpack('>II', raw[16:24])
        else:
            _fail('wrong image format')
        if list(actual) != size or min(actual) <= 0:
            _fail('wrong image dimensions')
        pins[name] = sha

    for role, name in expected.items():
        item = art['published'][role]
        path = prefix + '/' + name
        if item['url'] != '/' + path or (role == 'og' and item['dimensions'] != [1200, 630]):
            _fail('image path and dimensions must be role-bound')
        pin(path, item['sha256'], item['dimensions'])
    cards = json.loads(read(site, 'social/originals/index.json'), object_pairs_hook=unique)[slug]
    if (set(cards) != {'title', 'input', 'link', 'wide'} or cards['title'] != reader['title']
            or not HEX.fullmatch(cards['input'])):
        _fail('wrong original cards')
    for layout, height in (('link', 630), ('wide', 600)):
        pin(f'social/originals/{slug}-{layout}.jpg', cards[layout], [1200, height])
    return pins

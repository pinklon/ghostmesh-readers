"""Require the private Library preview's public commitment for new Readers."""
import hashlib
import http.client
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path




def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Expected isolated canonical directory')
    digest = hashlib.sha256()
    for file in sorted(root.rglob('*')):
        if file.is_symlink() or not (file.is_dir() or file.is_file()):
            raise ValueError('Invalid deployment member')
        if file.is_file():
            digest.update(file.relative_to(root).as_posix().encode() + b'\0')
            digest.update(hashlib.sha256(file.read_bytes()).digest())
    return digest.hexdigest()


def commitment(identity, body, revision):
    digest = hashlib.sha256(body).hexdigest()
    if not re.fullmatch('[0-9a-f]{64}', revision):
        raise ValueError('Invalid canonical revision')
    return hashlib.sha256(f'library-ready-v3\nreader\n{identity}\n{digest}\n{revision}\n'.encode()).hexdigest()

def witness(key):
    connection = http.client.HTTPSConnection('ghostmesh.ai', timeout=10)
    try:
        connection.request('GET', '/library/edition?readiness=' + key,
                           headers={'Cache-Control': 'no-cache'})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Library readiness unavailable')
        return response.read(257)
    finally:
        connection.close()


def check(before, after, output, lookup=witness):
    revision = inventory(output)
    grants = []
    old = {r['id'] for r in before}
    for row in after:
        slug = row['slug']
        if not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug) or row['id'] != 'reader:' + slug:
            raise ValueError('Invalid Reader identity')
        if row['id'] in old:
            continue
        body = (output / slug / 'index.html').read_bytes()
        key = commitment(row['id'], body, revision)
        response = lookup(key)
        match = re.fullmatch(rb'library-ready-v3 '+key.encode()+rb' ([a-f0-9]{64}) ([a-f0-9]{64})\n', response)
        if not body or not match:
            raise ValueError('Missing or stale Library readiness for ' + slug)
        grants.append({'approval': match[1].decode(), 'decision': match[2].decode(),
                       'html': hashlib.sha256(body).hexdigest(), 'id': row['id']})
    if inventory(output) != revision:
        raise ValueError('Canonical revision changed during witness')
    return grants


def main(base):
    from .build_public_site import main as build
    if not re.fullmatch('[0-9a-f]{40}', base):
        raise ValueError('Missing trusted base')
    before = json.loads(subprocess.check_output(
        ['git', 'show', base + ':content/catalog.json']))['readers']
    after = json.loads(Path('content/catalog.json').read_bytes())['readers']
    if {r['id'] for r in after} - {r['id'] for r in before}:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'canonical'
            build(['--canonical-output', str(output)])
            check(before, after, output)


if __name__ == '__main__':
    main(sys.argv[1])


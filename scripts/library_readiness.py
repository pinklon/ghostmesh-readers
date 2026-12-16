"""Require the private Library preview's public commitment for new Readers."""
import hashlib
import http.client
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .build_public_site import main as build


def commitment(identity, body):
    digest = hashlib.sha256(body).hexdigest()
    return hashlib.sha256(f'library-ready-v1\n{identity}\n{digest}'.encode()).hexdigest()


def witness(key):
    connection = http.client.HTTPSConnection('ghostmesh.ai', timeout=10)
    try:
        connection.request('GET', '/library/edition?readiness=' + key,
                           headers={'Cache-Control': 'no-cache'})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Library readiness unavailable')
        return response.read(128)
    finally:
        connection.close()


def check(before, after, output, lookup=witness):
    old = {r['id'] for r in before}
    for row in after:
        slug = row['slug']
        if not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug) or row['id'] != 'reader:' + slug:
            raise ValueError('Invalid Reader identity')
        if row['id'] in old:
            continue
        body = (output / slug / 'index.html').read_bytes()
        key = commitment(row['id'], body)
        if not body or lookup(key) != f'library-ready-v1 {key}\n'.encode():
            raise ValueError('Missing or stale Library readiness for ' + slug)


def main(base):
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

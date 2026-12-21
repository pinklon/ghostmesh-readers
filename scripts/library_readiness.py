"""Require the private Library preview's public commitment for new Readers."""
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def file_digests(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Expected isolated canonical directory')
    result = {}
    for file in root.rglob('*'):
        if file.is_symlink() or not (file.is_dir() or file.is_file()):
            raise ValueError('Invalid deployment member')
        if file.is_file():
            result[file.relative_to(root).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return result


def tree_digest(files):
    # Preserve the existing v3/v4 Path sort order and binary digest format.
    digest = hashlib.sha256()
    for name in sorted(files, key=Path):
        digest.update(name.encode() + b'\0')
        digest.update(bytes.fromhex(files[name]))
    return digest.hexdigest()


def inventory(root):
    return tree_digest(file_digests(root))


def commitment(identity, body, revision, *, version='v3'):
    if version not in ('v3','v4'):
        raise ValueError('Unknown Library readiness version')
    digest = hashlib.sha256(body).hexdigest()
    if not re.fullmatch('[0-9a-f]{64}', revision):
        raise ValueError('Invalid canonical revision')
    return hashlib.sha256(f'library-ready-{version}\nreader\n{identity}\n{digest}\n{revision}\n'.encode()).hexdigest()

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


def check(before, after, output, lookup=witness, *, version='v3'):
    if version not in ('v3','v4'):
        raise ValueError('Unknown Library readiness version')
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
        key = commitment(row['id'], body, revision, version=version)
        response = lookup(key)
        match = re.fullmatch(('library-ready-'+version+' ').encode()+key.encode()+rb' ([a-f0-9]{64}) ([a-f0-9]{64})\n', response)
        if not body or not match:
            raise ValueError('Missing or stale Library readiness for ' + slug)
        grants.append({'approval': match[1].decode(), 'decision': match[2].decode(),
                       'html': hashlib.sha256(body).hexdigest(), 'id': row['id']})
    if inventory(output) != revision:
        raise ValueError('Canonical revision changed during witness')
    return grants


def preview(before, after, output, head, tested):
    """Validate existing canonical projection, never create authority or a witness."""
    if not all(re.fullmatch('[a-f0-9]{40}', x) for x in (head, tested)):
        raise ValueError('Missing preview revision')
    tree = inventory(output)
    origin = json.loads((output / '.well-known/ghostmesh-origin-migration.json').read_bytes())
    if (origin.get('schema') != 'ghostmesh-public-origin-projection-v1'
            or origin.get('canonicalOrigin') != 'https://readers.ghostmesh.ai'):
        raise ValueError('Canonical origin receipt mismatch')
    projected = {}
    for item in origin['files']:
        path = item['path']
        member = output / path
        if (member.resolve().is_relative_to(output.resolve()) is False
                or path in projected or not member.is_file()
                or hashlib.sha256(member.read_bytes()).hexdigest() != item['projectedSha256']):
            raise ValueError('Canonical origin receipt member mismatch')
        projected[path] = item['projectedSha256']
    old = {r['id'] for r in before}
    new = []
    for row in after:
        slug = row['slug']
        if not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug) or row['id'] != 'reader:' + slug:
            raise ValueError('Invalid Reader identity')
        if row['id'] in old:
            continue
        path = slug + '/index.html'
        body = (output / path).read_bytes()
        if not body or projected.get(path) != hashlib.sha256(body).hexdigest():
            raise ValueError('New Reader lacks canonical origin binding')
        new.append({'id': row['id'], 'html': projected[path]})
    if inventory(output) != tree:
        raise ValueError('Canonical preview changed')
    return {'result': 'NON_AUTHORIZING_PREVIEW_ONLY', 'candidate_head': head,
            'tested_head': tested, 'tree': tree, 'readers': new}


def main(base, preview_head=None):
    from . import reader_scope
    from .build_public_site import main as build
    if not re.fullmatch('[0-9a-f]{40}', base):
        raise ValueError('Missing trusted base')
    before = json.loads(subprocess.check_output(
        ['git', 'show', base + ':content/catalog.json']))['readers']
    after = json.loads(Path('content/catalog.json').read_bytes())['readers']
    if {r['id'] for r in after} - {r['id'] for r in before}:
        row = reader_scope.addition(before, after)
        basis = reader_scope.trusted(base, row)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'canonical'
            build(['--canonical-output', str(output)])
            reader_scope.isolate(output, row['id'], basis, inventory(output), basis['generated']['catalog.json'])
            if preview_head is not None:
                if not re.fullmatch('[a-f0-9]{40}', preview_head):
                    raise ValueError('Missing candidate head')
                tested = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
                subprocess.run(['git', 'merge-base', '--is-ancestor', preview_head, tested], check=True)
                print(json.dumps(preview(before, after, output, preview_head, tested), sort_keys=True))
                return
            policy=os.environ.get('READERS_CLAIM_POLICY')
            if policy not in ('owner-controlled-v3','owner-controlled-v4'):
                raise ValueError('Explicit Library readiness policy missing')
            check(before, after, output, version=policy[-2:])
    else:
        reader_scope.check_closeout(base)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[2] == '--preview':
        main(sys.argv[1], sys.argv[3])
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        raise SystemExit('Expected trusted base and optional --preview candidate-head')

"""Final check and upload of one qualified canonical tree. Never builds or merges."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from .library_readiness import check, witness, inventory
from .reader_claim import claim as claim_approval
from .reader_postflight import verify as verify_postflight


def predecessor():
    client = http.client.HTTPSConnection('readers.ghostmesh.ai', timeout=10)
    try:
        client.request('GET', '/catalog.json', headers={'Cache-Control': 'no-cache'})
        response = client.getresponse()
        raw = response.read(8_388_609)
        if response.status != 200 or len(raw) > 8_388_608:
            raise ValueError('Unverified production predecessor')
        return raw
    finally:
        client.close()


def catalog(data):
    obj = json.loads(data)
    if obj['host'] != 'https://readers.ghostmesh.ai' or not obj['readers']:
        raise ValueError('Unexpected catalog')
    rows = obj['readers']
    ids = set()
    for row in rows:
        slug = row['slug']
        if (not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug)
                or row['id'] != 'reader:' + slug or row['id'] in ids):
            raise ValueError('Invalid catalog identity')
        ids.add(row['id'])
    return rows


def release(output, expected_tree, expected_prior, upload, current=predecessor, lookup=witness, *, admitted_sha=None, claim=None, version='v3'):
    if inventory(output) != expected_tree:
        raise ValueError('Unqualified delivery tree')
    live = current()
    if hashlib.sha256(live).hexdigest() != expected_prior:
        raise ValueError('Live predecessor changed')
    before = catalog(live)
    after = catalog((output / 'catalog.json').read_bytes())
    prior = {r['id'] for r in before}
    if not prior.issubset({r['id'] for r in after}):
        raise ValueError('Withdrawal requires separate authorization')
    # Validate exact staged files, then make the final network check next to upload.
    if len(after) - len(prior) != 1:
        raise ValueError('This release path is for exactly one new Reader')
    if inventory(output) != expected_tree:
        raise ValueError('Delivery tree changed')
    grants = check(before, after, output, lookup, version=version)
    if len(grants) != 1 or not re.fullmatch('[a-f0-9]{40}', admitted_sha or ''):
        raise ValueError('Exact admitted release authority missing')
    if claim is None:
        raise ValueError('READERS_DURABLE_CLAIM_WRITER_UNQUALIFIED')
    scope = {'project': 'ghostmesh-readers', 'main': admitted_sha,
             'tree': expected_tree, 'predecessor': expected_prior, **grants[0]}
    # Adapter MUST perform atomic create-if-absent and exact readback.
    # A returned False, error or unknown is never retry authority.
    if claim(scope) is not True:
        raise ValueError('READERS_APPROVAL_ALREADY_SPENT_OR_UNKNOWN')
    if hashlib.sha256(current()).hexdigest() != expected_prior:
        raise ValueError('Predecessor changed after claim; reconcile')
    if check(before, after, output, lookup, version=version) != grants:
        raise ValueError('Decision changed after claim; reconcile')
    if inventory(output) != expected_tree:
        raise ValueError('Delivery tree changed during readiness check')
    upload(output)
    if inventory(output) != expected_tree:
        raise ValueError('Delivery tree changed after upload')
    # Bind postflight's canonical /slug/ bytes to the same approved Reader body.
    # The simulation boundary returns this scope without requiring credentials.
    scope['html_sha256'] = hashlib.sha256(
        (output / scope['id'].removeprefix('reader:') / 'index.html').read_bytes()).hexdigest()
    return scope


def main():
    env = os.environ
    sha = env['GITHUB_SHA']
    if (env.get('GITHUB_REPOSITORY') != 'pinklon/ghostmesh-readers'
            or env.get('GITHUB_REF') != 'refs/heads/main'
            or env.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or not re.fullmatch('[a-f0-9]{40}', sha)
            or env['APPROVED_MAIN'] != sha
            or not env.get('CLOUDFLARE_API_TOKEN') or not env.get('CLOUDFLARE_ACCOUNT_ID')):
        raise ValueError('Protected release context missing')
    for ref in ('HEAD', 'refs/remotes/origin/main'):
        if subprocess.check_output(['git','rev-parse',ref], text=True).strip() != sha:
            raise ValueError('Main drift')
    runner = Path(env['RUNNER_TEMP'])
    def upload(root):
        upload_env = {k: env[k] for k in ('PATH', 'HOME', 'TMPDIR', 'CLOUDFLARE_API_TOKEN',
                      'CLOUDFLARE_ACCOUNT_ID') if k in env}
        subprocess.run([str(runner / 'cli/node_modules/.bin/wrangler'), 'pages','deploy',
                        str(root),'--project-name','ghostmesh-readers','--branch','main',
                        '--commit-hash',sha], check=True, env=upload_env)
    # Activation remains a separate protected-workflow commissioning action.
    # Existing owner-dispatch checks stay in force. No fallback to an unclaimed upload.
    if env.get('READERS_CLAIM_CLIENT_ENABLED') != 'true':
        raise ValueError('READERS_DURABLE_CLAIM_WRITER_UNQUALIFIED')
    if env.get('GITHUB_ACTOR') != 'pinklon' or env.get('GITHUB_TRIGGERING_ACTOR') != 'pinklon':
        raise ValueError('Protected owner dispatch context missing')
    policy=env.get('READERS_CLAIM_POLICY')
    if policy not in ('owner-controlled-v3','owner-controlled-v4'):
        raise ValueError('Explicit Library readiness policy missing')
    claim_env = {k: env[k] for k in ('GITHUB_REPOSITORY', 'GITHUB_EVENT_NAME', 'GITHUB_REF',
                 'GITHUB_SHA', 'ACTIONS_ID_TOKEN_REQUEST_URL', 'ACTIONS_ID_TOKEN_REQUEST_TOKEN') if k in env}
    scope = release(runner / 'canonical', env['APPROVED_TREE'], env['LIVE_CATALOG'], upload,
                    admitted_sha=sha, claim=lambda scope: claim_approval(scope, claim_env),
                    version=policy[-2:])
    verify_postflight(runner / 'canonical', scope, env)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--digest']:
        print(inventory(Path(sys.argv[2])))
    else:
        main()

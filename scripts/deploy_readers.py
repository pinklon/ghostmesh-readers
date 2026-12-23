"""Final check and upload of one qualified canonical tree. Never builds or merges."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from .library_readiness import check, witness, inventory, preview
from . import reader_scope
from .reader_claim import claim as claim_approval
from .reader_postflight import verify as verify_postflight, verify_uploaded_tree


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


def single_addition(output, prior_bytes):
    before = catalog(prior_bytes)
    after = catalog((output / 'catalog.json').read_bytes())
    prior = {r['id'] for r in before}
    if not prior.issubset({r['id'] for r in after}):
        raise ValueError('Withdrawal requires separate authorization')
    if len(after) - len(prior) != 1:
        raise ValueError('This release path is for exactly one new Reader')
    reader_scope.addition(before, after)
    return before, after


REPOSITORY = 'pinklon/ghostmesh-readers'


def public_metadata(path):
    """Read public repository metadata directly without a token or redirects."""
    client = http.client.HTTPSConnection('api.github.com', timeout=10)
    try:
        client.request('GET', f'/repos/{REPOSITORY}/{path}',
                       headers={'Cache-Control': 'no-cache', 'User-Agent': 'Reader-preparation'})
        response = client.getresponse()
        raw = response.read(1_048_577)
        if response.status != 200 or len(raw) > 1_048_576:
            raise ValueError('Unverified GitHub metadata')
        return json.loads(raw)
    finally:
        client.close()


def prepare(number, output, retained, prior_bytes, *, prior_root=None, current=predecessor, read=public_metadata):
    """Derive input values only. No claim, decision, workflow or uploader."""
    if not re.fullmatch('[1-9][0-9]{0,9}', number):
        raise ValueError('Expected a PR number')
    if inventory(output) != retained['tree']:
        raise ValueError('Preview tree changed')
    before, after = single_addition(output, prior_bytes)
    candidate = retained['candidate_head']
    if retained != preview(before, after, output, candidate, retained['tested_head']):
        raise ValueError('Preview receipt mismatch')
    pr = read('pulls/' + number)
    merged = pr['merge_commit_sha']
    if (pr['number'] != int(number) or pr['merged'] is not True or pr['state'] != 'closed'
            or pr['base']['repo']['full_name'] != REPOSITORY or pr['base']['ref'] != 'main'
            or pr['head']['repo']['full_name'] != REPOSITORY or pr['head']['sha'] != candidate
            or not isinstance(merged, str) or not re.fullmatch('[0-9a-f]{40}', merged)):
        raise ValueError('Reviewed PR was not admitted to main')
    if current() != prior_bytes:
        raise ValueError('Live predecessor changed')
    ref = read('git/ref/heads/main')
    if (ref['ref'] != 'refs/heads/main' or ref['object']['type'] != 'commit'
            or ref['object']['sha'] != merged):
        raise ValueError('Main drift')
    if inventory(output) != retained['tree']:
        raise ValueError('Preview tree changed during preparation')
    basis = reader_scope.previous(merged)
    if prior_root is None or inventory(prior_root) != basis['tree']:
        raise ValueError('Verified retained delivery required')
    reader_scope.isolate(output, reader_scope.addition(before, after)['id'], basis, retained['tree'],
                         hashlib.sha256(prior_bytes).hexdigest())
    return {'status': 'NON_AUTHORIZING', 'inputs': {
        'approved_main': merged, 'approved_tree': retained['tree'],
        'live_catalog': hashlib.sha256(prior_bytes).hexdigest()}}


def release(output, expected_tree, expected_prior, upload, current=predecessor, lookup=witness, *, admitted_sha=None, claim=None, version='v3'):
    if inventory(output) != expected_tree:
        raise ValueError('Unqualified delivery tree')
    live = current()
    if hashlib.sha256(live).hexdigest() != expected_prior:
        raise ValueError('Live predecessor changed')
    before, after = single_addition(output, live)
    # Validate exact staged files, then make the final network check next to upload.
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
    verify_uploaded_tree(output, scope, os.environ)
    # Use the exact HTML digest already bound by the pre-upload approval.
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
    root = runner / 'canonical'
    basis = reader_scope.previous(sha)
    projections = []

    claimed = False

    def verify_serving():
        # Only the protected job has provider access. Recheck this same deployment
        # and exact directory at both effects, still under exclusive custody.
        reader_scope.require_serving(basis, env)
        if inventory(root) != env['APPROVED_TREE']:
            raise ValueError('Reader delivery changed during verification')

    def protected_claim(scope):
        nonlocal claimed
        if (projections or scope['tree'] != env['APPROVED_TREE']
                or scope['predecessor'] != env['LIVE_CATALOG'] or scope['main'] != sha):
            raise ValueError('Reader scope mismatch')
        projections.extend(reader_scope.isolate(root, scope['id'], basis,
                                                scope['tree'], scope['predecessor']))
        if not projections:
            raise ValueError('Missing Reader projections')
        verify_serving()
        claimed = claim_approval(scope, claim_env) is True
        return claimed

    def protected_upload(ready):
        nonlocal claimed
        if not claimed or ready != root:
            raise ValueError('Unclaimed Reader delivery')
        claimed = False
        verify_serving()
        upload_env = {k: env[k] for k in ('PATH', 'HOME', 'TMPDIR', 'CLOUDFLARE_API_TOKEN',
                      'CLOUDFLARE_ACCOUNT_ID') if k in env}
        subprocess.run([str(runner / 'cli/node_modules/.bin/wrangler'), 'pages','deploy',
                        str(root),'--project-name','ghostmesh-readers','--branch','main',
                        '--commit-hash',sha], check=True, env=upload_env)

    scope = release(root, env['APPROVED_TREE'], env['LIVE_CATALOG'], protected_upload,
                    admitted_sha=sha, claim=protected_claim, version=policy[-2:])
    verify_postflight(root, scope, env, projections=[*projections, 'feed.xml'])


def cli(args):
    if not args:
        main()
    elif len(args) == 2 and args[0] == '--digest':
        print(inventory(Path(args[1])))
    elif len(args) == 3 and args[0] == '--retain':
        # No provider, publication or repository write. Independently authenticate inputs.
        record = reader_scope.retained(Path(args[1]), json.loads(Path(args[2]).read_bytes()))
        print(json.dumps(record, sort_keys=True, indent=2))
    elif len(args) == 5 and args[0] == '--prepare':
        _, number, root, receipt, prior = args
        result = prepare(number, Path(root), json.loads(Path(receipt).read_bytes()),
                         Path(prior).read_bytes(), prior_root=Path(prior).parent)
        print(json.dumps(result, sort_keys=True))
    else:
        raise SystemExit('Expected --digest TREE, --retain TREE VERIFIED or --prepare PR TREE PREVIEW PRIOR_CATALOG')


if __name__ == '__main__':
    cli(sys.argv[1:])

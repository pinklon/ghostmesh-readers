"""One-title scope for the existing canonical Reader build. No release authority."""
from datetime import date, datetime
import hashlib
import http.client
import json
from pathlib import Path
import re
import subprocess

from .library_readiness import file_digests, tree_digest

RECORD = 'content/verified-reader-delivery.json'
PROJECT = 'ghostmesh-readers'
HOST = 'https://readers.ghostmesh.ai'
ORIGIN = '.well-known/ghostmesh-origin-migration.json'
SOCIAL = 'social/originals/index.json'
LOCAL = 'readers/search-index.json'
SEARCH = 'readers/unified-search-index.json'
MAP = 'map/relationships.json'
KNOWLEDGE = 'knowledge/v0.1/'
CATEGORIES = tuple(f'readers/categories/{i}/index.html' for i in range(6))
# Only these existing generated files may be replaced. A feed release is separate.
GENERATED = (ORIGIN, 'catalog.json', SOCIAL, LOCAL, SEARCH, MAP, 'sitemap.xml',
             'index.html', 'readers/index.html', 'map/index.html', 'knowledge/index.html',
             *(KNOWLEDGE + name for name in ('readers.json', 'readers.jsonld',
                                            'claim-register.json', 'publication-manifest.json')),
             *CATEGORIES)


def require(ok, reason):
    if not ok:
        raise ValueError('Reader isolation: ' + reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hex_value(value, size=64):
    return isinstance(value, str) and bool(re.fullmatch('[a-f0-9]{%d}' % size, value))


def records_digest(root, omit=None):
    """Old discovery rows must survive in order, including cross-publisher records."""
    def read(name):
        return json.loads((root / name).read_bytes())

    def rows(name, key, field, value):
        return [r for r in read(name)[key] if r[field] != value]

    slug = omit['slug'] if omit else None
    identity = omit['id'] if omit else None
    urn = 'urn:ghostmesh-readers:' + identity if identity else None
    catalog = read('catalog.json')
    cards = read(SOCIAL)
    if omit:
        cards.pop(slug)
    data = [
        {k: v for k, v in catalog.items() if k not in ('readers', 'revision', 'featuredId')},
        rows('catalog.json', 'readers', 'id', identity), cards,
        rows(LOCAL, 'readers', 'id', identity),
        rows(SEARCH, 'records', 'id', identity), read(SEARCH)['sources']['SharePlane'],
        rows(MAP, 'nodes', 'id', identity), rows(MAP, 'edges', 'from', identity),
        rows(MAP, 'sharePlaneEdges', 'from', identity),
        rows(KNOWLEDGE + 'readers.json', 'nodes', 'id', urn),
        read(KNOWLEDGE + 'readers.json')['relationships'],
        rows(KNOWLEDGE + 'readers.jsonld', '@graph', '@id', urn),
        rows(KNOWLEDGE + 'claim-register.json', 'claims', 'readerSlug', slug),
        read(ORIGIN)['addressedAssets'],
    ]
    return digest(json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())


def retained(root, verified):
    """Build a non-authorizing, hash-only record from independent closeout evidence."""
    require(set(verified) == {'project', 'deploymentSha256', 'main', 'tree'}
            and verified['project'] == PROJECT and hex_value(verified['main'], 40)
            and hex_value(verified['deploymentSha256']), 'verified deployment required')
    files = file_digests(root)
    require(tree_digest(files) == verified['tree'], 'retained directory mismatch')
    catalog = json.loads((root / 'catalog.json').read_bytes())
    require(catalog['host'] == HOST, 'wrong origin')
    return {**verified, 'records': records_digest(root), 'feature': digest(catalog['featuredId'].encode()),
            'generated': {name: files[name] for name in GENERATED}}


def article_sources(paths, title):
    """Only article data and the separately checked public directory may change."""
    slug = title['slug']
    number = title['editorialOrder'] + 1
    require(title['id'] == 'reader:' + slug and re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug),
            'invalid source identity')
    art = f'content/reader-artwork/reader{number}-'
    allowed = {f'content/readers/{slug}.html', f'content/editorial-depth/{slug}.json',
               f'content/editorial-reviews/{slug}.json', f'content/source-maps/{slug}.json',
               art + 'art-manifest.json'}
    for status, path in paths:
        if status in ('A', 'M') and path.startswith('site/'):
            continue  # The canonical inventory constrains this entire directory.
        if status == 'M' and path in ('content/catalog.json', 'knowledge/v0.1/readers.source.json'):
            continue
        require(status == 'A' and (path in allowed
                or re.fullmatch(art + r'[a-z0-9]+(-[a-z0-9]+)*-original\.png', path)),
                'separate publisher changes from article changes')


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL)


def checked_record(data, base):
    require(len(data) <= 8192, 'oversized predecessor')
    row = json.loads(data)
    require(isinstance(row, dict)
            and set(row) == {'project', 'deploymentSha256', 'main', 'tree', 'records', 'feature', 'generated'}
            and row['project'] == PROJECT and hex_value(row['main'], 40)
            and all(hex_value(row[k]) for k in ('deploymentSha256', 'tree', 'records', 'feature'))
            and isinstance(row['generated'], dict) and set(row['generated']) == set(GENERATED)
            and all(hex_value(v) for v in row['generated'].values()), 'invalid predecessor')
    git('merge-base', '--is-ancestor', row['main'], base)
    return row


def check_closeout(base):
    """Check a record-only change. Independent review authenticates private evidence."""
    require(hex_value(base, 40), 'missing trusted parent')
    try:
        names = git('diff', '--no-renames', '--name-only', '-z', base, 'HEAD', '--').split(b'\0')
        if RECORD.encode() not in names:
            return
        require(names == [RECORD.encode(), b''], 'closeout must change the record only')
        require(git('ls-tree', 'HEAD', '--', RECORD).startswith(b'100644 blob '),
                'expected a regular closeout record')
        data = git('show', 'HEAD:' + RECORD)
        row = checked_record(data, base)
        # Use the exact --retain representation, including one newline.
        # Duplicate JSON fields could otherwise conceal unreviewed values.
        require(data == (json.dumps(row, sort_keys=True, indent=2) + '\n').encode(),
                'expected the original hash-only record')
        trees = git('rev-parse', row['main'] + ':site', base + ':site').splitlines()
        require(len(trees) == 2 and trees[0] == trees[1], 'different site at closeout')
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        raise ValueError('Reader isolation: invalid closeout') from None


def trusted(base, title):
    """The last independently verified delivery must predate the article PR."""
    require(hex_value(base, 40), 'missing trusted parent')
    try:
        raw = git('diff', '--no-renames', '--name-status', '-z', base, 'HEAD', '--')
        changes = raw.decode().rstrip('\0').split('\0')
        article_sources(zip(changes[::2], changes[1::2], strict=True), title)
        require(not git('status', '--porcelain', '-z', '--untracked-files=normal'),
                'clean checkout required')
        return checked_record(git('show', base + ':' + RECORD), base)
    except (subprocess.CalledProcessError, TypeError, KeyError, json.JSONDecodeError):
        raise ValueError('Reader isolation: missing verified predecessor') from None


def previous(main):
    require(hex_value(main, 40), 'invalid admitted main')
    head, parent = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD', 'HEAD^1'], text=True).splitlines()
    require(head == main, 'not the admitted revision')
    before = json.loads(subprocess.check_output(
        ['git', 'show', parent + ':content/catalog.json']))['readers']
    after = json.loads(Path('content/catalog.json').read_bytes())['readers']
    return trusted(parent, addition(before, after))


def addition(before, after):
    old = {r['id'] for r in before}
    new = [r for r in after if r['id'] not in old]
    require(len(new) == 1 and [r for r in after if r['id'] in old] == before,
            'prior catalog readers changed')
    return new[0]


def title_files(root, row, repo):
    from .reader_artwork import forward_artwork_pins
    images = forward_artwork_pins(root, row, repo)
    return {row['slug'] + '/index.html', row['slug'] + '/receipt.json', *images}


def generated_files(root, repo, current):
    # The existing CI regenerates site and knowledge from the accepted inputs.
    # The canonical builder creates the origin receipt and combined search.
    receipt = json.loads((root / ORIGIN).read_bytes())
    bound = {r['path']: r for r in receipt['files']}
    require(receipt['canonicalOrigin'] == HOST and len(bound) == len(receipt['files']),
            'ambiguous projection')
    for name in GENERATED:
        if name == ORIGIN:
            continue
        if name in bound:
            require(bound[name]['projectedSha256'] == current[name], 'projection drift')
        if name == SEARCH:
            require(name in bound, 'unbound unified index')
            continue
        source = bound[name]['sourceSha256'] if name in bound else current[name]
        require(digest((repo / 'site' / name).read_bytes()) == source, 'source projection drift')


def reject_nonstandard_number(_):
    # Python otherwise accepts NaN and infinities. A browser rejects the
    # entire catalog even when the number is in an unused field.
    raise ValueError('Reader isolation: Library catalog JSON has a non-finite number')


def check_library_entry(catalog, row):
    """Library accepts the catalog as a whole. Check the proposed public row."""
    def text(value, limit):
        # Browser string lengths are UTF-16 code units. A byte cap applies
        # separately to the entire response, including its JSON framing.
        return (isinstance(value, str) and len(value.encode('utf-16-le')) <= 2 * limit
                and bool(re.search(r'[^\s\ufeff]', value)))

    require(type(catalog.get('schemaVersion')) is int and catalog['schemaVersion'] == 1,
            'Library catalog schema')
    revision = catalog.get('revision')
    stamp = r'\d{4}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:[0-5]\d)?)?'
    require(isinstance(revision, str) and re.fullmatch(stamp, revision, re.ASCII),
            'Library catalog revision')
    try:
        datetime.fromisoformat(revision)
    except ValueError:
        raise ValueError('Reader isolation: Library catalog revision') from None

    slug = row.get('slug')
    require(text(slug, 180) and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug)
            and row['id'] == 'reader:' + slug, 'Library slug')
    require(text(row.get('title'), 600), 'Library title')
    require(text(row.get('overview'), 5000), 'Library overview')
    tags = row.get('tags')
    require(isinstance(tags, list) and len(tags) <= 100 and all(text(t, 300) for t in tags),
            'Library tags')
    published = row.get('published')
    try:
        valid = isinstance(published, str) and date.fromisoformat(published).isoformat() == published
    except ValueError:
        valid = False
    require(valid, 'Library published date')


def isolate(root, identity, basis, expected_tree, prior_catalog, *, repo=Path('.')):
    """Reverse only the named data delta in memory, then reproduce the full prior tree."""
    current = file_digests(root)
    require(tree_digest(current) == expected_tree, 'candidate tree drift')
    previous = basis['generated']
    require(previous['catalog.json'] == prior_catalog, 'different predecessor catalog')
    raw_catalog = (root / 'catalog.json').read_bytes()
    require(len(raw_catalog) <= 8 * 1024 * 1024, 'Library catalog size')
    catalog = json.loads(raw_catalog.decode('utf-8'), parse_constant=reject_nonstandard_number)
    # The editorial row contains source-only receipt fields. Bind by the
    # stable identity and validate the actual projected row, including rank.
    matches = [r for r in catalog['readers'] if r['id'] == identity]
    require(len(matches) == 1, 'missing or ambiguous public identity')
    row = matches[0]
    feature = catalog['featuredId']
    require(catalog['host'] == HOST and row['rank'] == row['editorialOrder']
            and (feature == identity or digest(feature.encode()) == basis['feature']),
            'unexpected catalog change')
    check_library_entry(catalog, row)
    category = CATEGORIES[catalog['categories'].index(row['category'])]
    added = title_files(root, row, repo)
    require(added.isdisjoint(GENERATED) and added.issubset(current)
            and set(GENERATED).issubset(current), 'missing or overlapping output')
    changed = {name for name in GENERATED if previous[name] != current[name]}
    require(not (changed & (set(CATEGORIES) - {category})), 'unrelated category')
    retained_files = {name: sha for name, sha in current.items() if name not in added}
    retained_files.update(previous)
    require(tree_digest(retained_files) == basis['tree'], 'unrelated path changed')
    generated_files(root, repo, current)
    require(records_digest(root, row) == basis['records'], 'unrelated discovery change')
    return sorted(added | changed)


def require_serving(basis, env):
    """Read only the existing Pages project. Never log provider data or follow redirects."""
    account = env['CLOUDFLARE_ACCOUNT_ID']
    require(re.fullmatch('[a-f0-9]{32}', account), 'missing project account')
    client = http.client.HTTPSConnection('api.cloudflare.com', timeout=10)
    try:
        client.request('GET', f'/client/v4/accounts/{account}/pages/projects/{PROJECT}',
                       headers={'Authorization': 'Bearer ' + env['CLOUDFLARE_API_TOKEN'],
                                'Cache-Control': 'no-cache'})
        response = client.getresponse()
        raw = response.read(1_048_577)
        require(response.status == 200 and len(raw) <= 1_048_576, 'unverified provider')
        document = json.loads(raw)
        project = document['result']
        live = project['canonical_deployment']
        metadata = live['deployment_trigger']['metadata']
        require(document['success'] is True and project['name'] == PROJECT
                and project['production_branch'] == metadata['branch'] == 'main'
                and live['environment'] == 'production' and live['is_skipped'] is False
                and live['latest_stage']['status'] == 'success'
                and metadata['commit_hash'] == basis['main']
                and digest(live['id'].encode()) == basis['deploymentSha256'],
                'serving deployment changed')
    except (OSError, http.client.HTTPException, KeyError, TypeError, AttributeError, ValueError):
        raise ValueError('Reader isolation: serving predecessor unverified') from None
    finally:
        client.close()

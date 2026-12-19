"""Candidate client for Reader-only OIDC claim; not commissioned or wired to main."""
import http.client
import json
import re
import urllib.parse

HOST = 'ghostmesh.ai'
PATH = '/library/reader-claim'
AUD = 'https://' + HOST + PATH


def request(host, path, method, headers, body=None, limit=4096):
    conn = http.client.HTTPSConnection(host, timeout=15)
    try:
        conn.request(method, path, body=body, headers=headers)
        res = conn.getresponse()
        raw = res.read(limit+1)
        if len(raw) > limit or res.status != 200:
            raise ValueError('Opaque claim transport HOLD')
        return raw
    finally:
        conn.close()


def claim(scope, env, transport=request):
    # No arbitrary target, retry, redirection, long-lived token, or claim release.
    if (not isinstance(scope, dict) or set(scope) != {'project','main','tree','predecessor','approval','decision','html','id'}
            or scope.get('project') != 'ghostmesh-readers'
            or not re.fullmatch(r'reader:[a-z0-9]+(?:-[a-z0-9]+)*', scope.get('id',''))
            or not re.fullmatch(r'[a-f0-9]{40}', scope.get('main',''))
            or not all(re.fullmatch(r'[a-f0-9]{64}',scope.get(k,'')) for k in ('tree','predecessor','approval','decision','html'))):
        raise ValueError('Exact decision scope unavailable')
    if (env.get('GITHUB_REPOSITORY') != 'pinklon/ghostmesh-readers'
            or env.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or env.get('GITHUB_REF') != 'refs/heads/main'
            or env.get('GITHUB_SHA') != scope.get('main')):
        raise ValueError('Protected claim context missing')
    url = urllib.parse.urlsplit(env.get('ACTIONS_ID_TOKEN_REQUEST_URL', ''))
    if (url.scheme != 'https' or not url.hostname
            or not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)*\.actions\.githubusercontent\.com', url.hostname)
            or url.username or url.password or url.port not in (None, 443) or url.fragment
            or not url.path.startswith('/') or not url.query):
        raise ValueError('OIDC provider endpoint invalid')
    query = urllib.parse.parse_qsl(url.query, keep_blank_values=True, strict_parsing=True)
    if any(k == 'audience' for k, _ in query):
        raise ValueError('OIDC audience already present')
    token = env.get('ACTIONS_ID_TOKEN_REQUEST_TOKEN', '')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,8192}', token):
        raise ValueError('OIDC job token missing')
    path = url.path + '?' + url.query + '&' + urllib.parse.urlencode({'audience': AUD})
    raw = transport(url.hostname, path, 'GET', {'Authorization':'Bearer '+token,'Accept':'application/json'}, limit=16384)
    assertion = json.loads(raw).get('value','')
    if not isinstance(assertion,str) or not re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', assertion) or len(assertion)>16384:
        raise ValueError('OIDC assertion unavailable')
    body = json.dumps({'scope':scope},separators=(',',':')).encode()
    if len(body)>4096:
        raise ValueError('Claim request too large')
    response = transport(HOST, PATH, 'POST', {'Authorization':'Bearer '+assertion,'Content-Type':'application/json'},body,limit=256)
    return response == ('reader-approval-claimed-v1 '+scope['approval']+' '+scope['decision']+'\n').encode()

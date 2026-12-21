"""asc_submit.py - Vec EMU on the App Store, by itself: after the iOS workflow (branch ios-store) has uploaded a build,
this waits until App Store Connect has processed it, puts it in the App Store version of the same number with release
"automatically after approval", and submits that version for review (the owner, 2026-12-21: "the public auto updates
when we make changes to it"). A version still waiting for review is taken out of review first and gets the new build
(and the new number); a version already live needs a higher number in VERSION.

  python3 tools/asc_submit.py <version 2.0.4> <build number> [WHATS_NEW.md]

The App Store Connect API key: ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_P8 (the workflow's secrets). Needs `cryptography`.
What's New (for an update; the first version has none) comes from WHATS_NEW.md's section of that version; the
description from ios/store_description.txt (the owner, 2026-12-21: the store text kept in the project, set with each
submission - Apple locks it while a version waits for review)."""
import base64, json, os, re, sys, time, urllib.error, urllib.request

APP = '6836312922'                                  # (Vec EMU, com.hugob.vectrexemu)
API = 'https://api.appstoreconnect.apple.com/v1'
EDITABLE = ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED', 'INVALID_BINARY')
IN_REVIEW = ('WAITING_FOR_REVIEW', 'IN_REVIEW', 'READY_FOR_REVIEW')
LIVE = ('READY_FOR_SALE', 'READY_FOR_DISTRIBUTION', 'PROCESSING_FOR_APP_STORE', 'PENDING_APPLE_RELEASE',
        'PENDING_DEVELOPER_RELEASE', 'REPLACED_WITH_NEW_VERSION', 'DEVELOPER_REMOVED_FROM_SALE', 'REMOVED_FROM_SALE')


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode()


def token():
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    key = serialization.load_pem_private_key(os.environ['ASC_KEY_P8'].strip().encode() + b'\n', None)
    now = int(time.time())
    head = b64(json.dumps({'alg': 'ES256', 'kid': os.environ['ASC_KEY_ID'], 'typ': 'JWT'}).encode())
    body = b64(json.dumps({'iss': os.environ['ASC_ISSUER_ID'], 'iat': now, 'exp': now + 1100,
                           'aud': 'appstoreconnect-v1'}).encode())
    r, s = decode_dss_signature(key.sign((head + '.' + body).encode(), ec.ECDSA(hashes.SHA256())))
    return head + '.' + body + '.' + b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))


def call(method, path, data=None, ok404=False):
    url = path if path.startswith('http') else API + path
    req = urllib.request.Request(url, method=method, data=json.dumps(data).encode() if data is not None else None,
                                 headers={'Authorization': 'Bearer ' + token(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        t = e.read().decode('utf-8', 'replace')
        if ok404 and e.code == 404:
            return None
        raise SystemExit('App Store Connect: %s %s -> %d\n%s' % (method, path, e.code, t[:2000]))


def log(*a):
    print('[asc]', *a, flush=True)


def whats_new(md, ver):
    try:
        s = open(md, encoding='utf-8').read()
    except OSError:
        return ''
    m = re.search(r'^## v?%s\s*$(.*?)(?=^## |\Z)' % re.escape(ver), s, re.M | re.S)
    if not m:
        return ''
    lines = [l.strip()[1:].strip() for l in m.group(1).splitlines() if l.strip().startswith('-')]
    return '\n'.join('- ' + l for l in lines)[:4000]


def wait_build(ver, num):
    """the uploaded build, once App Store Connect has processed it (VALID)"""
    for i in range(120):                            # (up to an hour: processing takes 5-30 minutes)
        r = call('GET', '/builds?filter[app]=%s&filter[version]=%s&filter[preReleaseVersion.version]=%s&limit=5'
                 % (APP, num, ver))
        b = (r.get('data') or [None])[0]
        st = b and b['attributes'].get('processingState')
        if st == 'VALID':
            log('build %s (%s): processed' % (num, ver))
            return b
        if st in ('FAILED', 'INVALID'):
            raise SystemExit('build %s: %s at App Store Connect' % (num, st))
        log('build %s: %s - waiting' % (num, st or 'not there yet'))
        time.sleep(30)
    raise SystemExit('build %s: not processed within an hour' % num)


def versions():
    r = call('GET', '/apps/%s/appStoreVersions?filter[platform]=IOS&limit=50' % APP)
    return [(v['id'], v['attributes']['versionString'], v['attributes'].get('appStoreState') or
             v['attributes'].get('appVersionState')) for v in r.get('data', [])]


def take_out_of_review():
    r = call('GET', '/reviewSubmissions?filter[app]=%s&filter[platform]=IOS&limit=20' % APP)
    for s in r.get('data', []):
        st = s['attributes'].get('state')
        if st in ('WAITING_FOR_REVIEW', 'IN_REVIEW', 'UNRESOLVED_ISSUES'):
            log('taking submission %s (%s) out of review' % (s['id'], st))
            call('PATCH', '/reviewSubmissions/' + s['id'],
                 {'data': {'type': 'reviewSubmissions', 'id': s['id'], 'attributes': {'canceled': True}}})


def main():
    ver, num = sys.argv[1], sys.argv[2]
    md = sys.argv[3] if len(sys.argv) > 3 else 'WHATS_NEW.md'
    build = wait_build(ver, num)
    vs = versions()
    log('versions:', ', '.join('%s %s' % (v, st) for _, v, st in vs))
    if any(v == ver and st in LIVE for _, v, st in vs):
        log('%s is approved or live already: a new build needs a higher number in VERSION - not submitted' % ver)
        return
    if any(st in IN_REVIEW for _, v, st in vs):
        take_out_of_review()
        for i in range(40):                         # (the version becomes editable again)
            time.sleep(15)
            vs = versions()
            if not any(st in IN_REVIEW for _, v, st in vs):
                break
        else:
            raise SystemExit('the version waiting for review did not come back for editing')
    ed = [x for x in vs if x[2] in EDITABLE]
    if ed:
        vid, old, st = ed[0]
        log('version %s (%s) -> %s, build %s' % (old, st, ver, num))
        call('PATCH', '/appStoreVersions/' + vid, {'data': {'type': 'appStoreVersions', 'id': vid,
             'attributes': {'versionString': ver, 'releaseType': 'AFTER_APPROVAL'}}})
    else:
        log('a new version %s, build %s' % (ver, num))
        vid = call('POST', '/appStoreVersions', {'data': {'type': 'appStoreVersions',
                   'attributes': {'platform': 'IOS', 'versionString': ver, 'releaseType': 'AFTER_APPROVAL'},
                   'relationships': {'app': {'data': {'type': 'apps', 'id': APP}}}}})['data']['id']
    call('PATCH', '/appStoreVersions/%s/relationships/build' % vid, {'data': {'type': 'builds', 'id': build['id']}})
    attrs = {}
    try:                                            # (the description: the project's text)
        desc = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ios', 'store_description.txt'),
                    encoding='utf-8').read().strip()
        if 0 < len(desc) <= 4000:
            attrs['description'] = desc
    except OSError:
        pass
    if any(st in LIVE for _, v, st in vs):           # (an update: What's New - the first version has none)
        attrs['whatsNew'] = whats_new(md, ver) or 'Fixes and improvements.'
        log("What's New:", attrs['whatsNew'].replace('\n', ' | '))
    if attrs:
        loc = call('GET', '/appStoreVersions/%s/appStoreVersionLocalizations' % vid).get('data', [])
        for l in loc:
            call('PATCH', '/appStoreVersionLocalizations/' + l['id'], {'data': {'type': 'appStoreVersionLocalizations',
                 'id': l['id'], 'attributes': attrs}})
        log('store text set:', ', '.join(sorted(attrs)), '(%d localization%s)' % (len(loc), '' if len(loc) == 1 else 's'))
    r = call('GET', '/reviewSubmissions?filter[app]=%s&filter[platform]=IOS&filter[state]=READY_FOR_REVIEW' % APP)
    sub = (r.get('data') or [None])[0]
    if sub:
        sid = sub['id']
    else:
        sid = call('POST', '/reviewSubmissions', {'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'},
                   'relationships': {'app': {'data': {'type': 'apps', 'id': APP}}}}})['data']['id']
    items = call('GET', '/reviewSubmissions/%s/items' % sid).get('data', [])
    if not items:
        call('POST', '/reviewSubmissionItems', {'data': {'type': 'reviewSubmissionItems', 'relationships': {
             'reviewSubmission': {'data': {'type': 'reviewSubmissions', 'id': sid}},
             'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': vid}}}}})
    call('PATCH', '/reviewSubmissions/' + sid, {'data': {'type': 'reviewSubmissions', 'id': sid,
         'attributes': {'submitted': True}}})
    log('Vec EMU %s (build %s) submitted for review; released automatically once approved' % (ver, num))


if __name__ == '__main__':
    main()

"""Original fictional catalog/search example. Offline CLI; no server or network client."""
import argparse
from collections import Counter
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROLES = frozenset({'viewer', 'developer', 'owner'})
STATES = frozenset({'fresh', 'stale', 'unknown', 'unavailable'})
# Trusted server-side exact destinations. This module is NOT a viewer asset.
DESTINATIONS = {
    'project-activity': 'https://hub.example.invalid/projects/',
    'developer-activity': 'https://hub.example.invalid/development/',
    'sanitized-events': 'https://hub.example.invalid/events/',
    'grafana-status': 'https://metrics.example.invalid/status/',
    'ai-costs': 'https://hub.example.invalid/owner/costs/',
    'owner-profile': 'https://hub.example.invalid/owner/profile/',
    'admin-controls': 'https://hub.example.invalid/owner/admin/',
    'raw-log-archive': 'https://hub.example.invalid/owner/logs/',
}
PUBLIC_FIELDS = ('id', 'name', 'description', 'group', 'href', 'state', 'sampled_at', 'evidence_class')


def authorize(catalog, role):
    """Filter in a trusted context BEFORE reading searchable/display fields."""
    if role not in ROLES:
        raise ValueError('unknown-role')
    visible = []
    for item in catalog:
        acl = item.get('roles', [])
        if (isinstance(acl, list)
                and all(isinstance(value, str) and value in ROLES for value in acl)
                and role in acl):
            visible.append(item)
    return visible


def project(catalog, role):
    result = []
    seen = set()
    for item in authorize(catalog, role):
        ident = item.get('id')
        if ident in seen or ident not in DESTINATIONS:
            raise ValueError('invalid-or-duplicate-id')
        seen.add(ident)
        if item.get('href') != DESTINATIONS[ident]:
            raise ValueError('destination-not-exactly-allowed')
        if item.get('state') not in STATES:
            raise ValueError('invalid-state')
        if any(not isinstance(item.get(k), str) for k in ('name', 'description', 'group')):
            raise ValueError('invalid-display-field')
        if item.get('evidence_class') != 'synthetic':
            raise ValueError('not-synthetic')
        sample = item.get('sampled_at')
        if sample is not None and not isinstance(sample, str):
            raise ValueError('invalid-sample')
        result.append({key: item.get(key) for key in PUBLIC_FIELDS})
    return result


def search_visible(visible, query):
    """Only an already-authorized projection may enter ranking or suggestions."""
    query = query.casefold().strip()
    ranked = []
    for item in visible:
        name = item['name'].casefold()
        text = ' '.join(item[k] for k in ('name', 'description', 'group')).casefold()
        if not query or query in text:
            score = 3 if name == query else 2 if name.startswith(query) else 1
            ranked.append((score, item))
    ranked.sort(key=lambda pair: (-pair[0], pair[1]['name'].casefold(), pair[1]['id']))
    hits = [item for _, item in ranked]
    return {'results': hits, 'result_count': len(hits),
            'authorized_count': len(visible),
            'group_counts': dict(sorted(Counter(item['group'] for item in visible).items())),
            'suggestions': [item['name'] for item in hits[:3]]}


def query_catalog(catalog, role, query):
    return search_visible(project(catalog, role), query)


def safe_json(value):
    # JSON script data cannot terminate its surrounding HTML script element.
    return (json.dumps(value, ensure_ascii=True).replace('<', '\\u003c')
            .replace('>', '\\u003e').replace('&', '\\u0026'))


def render_html(bundle, query, report):
    esc = lambda value: html.escape(str(value), quote=True)
    cards = ''.join('<li><a rel="noopener noreferrer" href="' + esc(item['href']) + '">'
                    + esc(item['name']) + '</a><p>' + esc(item['description']) + '</p><small>'
                    + esc(item['state']) + ' · synthetic</small></li>' for item in report['results'])
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>OUTLANDS // Fictional workspace</title>
<link rel="stylesheet" href="style.css"></head><body><main>
<p>OUTLANDS // SYNTHETIC OFFLINE EXAMPLE</p><h1>Your workspace.</h1>
<p>Fictional data. No live status, account, logs or costs are connected.</p>
<label for="search">Search authorized apps</label><input id="search" type="search" value="''' + esc(query) + '''">
<p id="count">''' + esc(report['result_count']) + ''' results</p>
<p id="groups"></p><ul id="suggestions" aria-label="Authorized suggestions"></ul>
<ul id="results">''' + cards + '''</ul><p>Unknown or stale is never a fabricated zero.</p>
<script id="authorized-catalog" type="application/json">''' + safe_json(bundle) + '''</script>
<script defer src="search.js"></script></main></body></html>'''


def build(catalog, role, query, output):
    visible = project(catalog, role)
    report = search_visible(visible, query)
    bundle = {'role': role, 'entries': visible,
              'destinations': {item['id']: item['href'] for item in visible}}
    # A new per-role directory only. Never mix roles or overwrite an older bundle.
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    files = {'index.html': render_html(bundle, query, report),
             'index.json': safe_json(bundle) + '\n',
             'result.json': safe_json(report) + '\n',
             'search.js': (ROOT / 'search.js').read_text(),
             'style.css': (ROOT / 'style.css').read_text()}
    for name, text in files.items():
        path = output / name
        with path.open('x') as target:
            target.write(text)
        path.chmod(0o600)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=sorted(ROLES), required=True,
                        help='Trusted offline test principal, never a client-supplied production role')
    parser.add_argument('--query', default='')
    parser.add_argument('--output', type=Path, required=True, help='New directory; no overwrite')
    args = parser.parse_args()
    try:
        catalog = json.loads((ROOT / 'catalog.synthetic.json').read_text())
        result = build(catalog, args.role, args.query, args.output)
    except (OSError, ValueError, TypeError, KeyError):
        print(json.dumps({'status': 'stopped', 'reason': 'invalid-input-or-output'}))
        return 1
    print(json.dumps({'status': 'built-offline', 'role': args.role,
                      'authorized_count': result['authorized_count'],
                      'result_count': result['result_count'], 'live_calls': 0}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

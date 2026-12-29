"""Original synthetic issue rollup/HTML fragment. No server, credentials or live connector."""
import argparse
from datetime import datetime, timedelta, timezone
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCOPES = {
    'viewer': frozenset({('demo/workspace', 'hub')}),
    'developer': frozenset({('demo/workspace', 'hub'), ('demo/workspace', 'tools')}),
    'owner': frozenset({('demo/workspace', 'hub'), ('demo/workspace', 'tools'), ('demo/owner-lab', 'private')}),
}
REVIEWERS = frozenset({'demo-independent-reviewer'})
FACETS = ('blocked', 'staged', 'accepted', 'accepted_offline', 'accepted_runtime')


def utc(value):
    if not isinstance(value, str):
        raise ValueError('missing-time')
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None or result.utcoffset() != timedelta(0):
        raise ValueError('utc-required')
    return result


def allowed(role):
    if role not in SCOPES:
        raise ValueError('unknown-role')
    return SCOPES[role]


def request_contract(role, start, end, as_of):
    a, b, clock = utc(start), utc(end), utc(as_of)
    if not a < b <= clock or b - a > timedelta(days=31):
        raise ValueError('invalid-window')
    return {'schema': 'demo.issue-read-request/v1', 'operation': 'issues.page.read',
            'scopes': [list(pair) for pair in sorted(allowed(role))],
            'window': {'start_inclusive': start, 'end_exclusive': end}, 'as_of': as_of,
            'include': 'issues-only; include older backlog for open-at-snapshot',
            'max_pages_per_scope': 20, 'max_items_per_page': 100,
            'fields': ['repository', 'project', 'number', 'kind', 'title', 'state',
                       'created_at', 'closed_at', 'revision', 'curated_proof_projection'],
            'write_operations': [], 'tokens_bodies_comments_raw_logs': False}


def progress(row, sampled):
    if (row.get('curation_complete') is not True
            or not isinstance(row.get('revision'), str) or not row['revision']
            or not isinstance(row.get('author'), str) or not row['author']
            or not isinstance(row.get('proofs'), list)
            or any(not isinstance(proof, dict) for proof in row['proofs'])
            or row.get('blocker') not in {None, 'access', 'approval', 'dependency', 'evidence'}):
        return {key: None for key in FACETS}
    result = {key: False for key in FACETS}
    result['blocked'] = row.get('blocker') in {'access', 'approval', 'dependency', 'evidence'}
    for proof in row.get('proofs', []):
        try:
            valid = (proof.get('verified') is True and proof.get('result') == 'pass'
                     and proof.get('revision') == row['revision']
                     and proof.get('producer') == row.get('author')
                     and utc(row['created_at']) <= utc(proof['at']) <= sampled
                     and proof.get('scope') in {'offline', 'runtime'})
            if not valid:
                continue
            if proof.get('kind') == 'staged-candidate':
                result['staged'] = True
            if (proof.get('kind') == 'acceptance'
                    and proof.get('reviewer') in REVIEWERS
                    and proof.get('reviewer') != proof.get('producer')):
                result['accepted'] = True
                result['accepted_' + proof['scope']] = True
        except (KeyError, TypeError, ValueError):
            continue
    return result


def normalize(row, scope, sampled):
    number = row['number']
    if type(number) is not int or number < 1 or not isinstance(row['title'], str):
        raise ValueError('invalid-issue')
    created = utc(row['created_at'])
    closed = utc(row['closed_at']) if row.get('closed_at') is not None else None
    if (row['state'] not in {'open', 'closed'} or created > sampled
            or (row['state'] == 'closed') != (closed is not None)
            or closed is not None and not created <= closed <= sampled):
        raise ValueError('inconsistent-state-time')
    return {'repository': scope[0], 'projects': [scope[1]], 'number': number,
            'title': row['title'], 'state': row['state'],
            'created_at': row['created_at'], 'closed_at': row.get('closed_at'),
            'progress': progress(row, sampled),
            'href': 'https://code.example.invalid/' + scope[0] + '/issues/' + str(number)}


def rollup(envelope, role, start, end, as_of, query='', max_age_seconds=300):
    request_contract(role, start, end, as_of)
    scopes = allowed(role)
    first, last, clock = utc(start), utc(end), utc(as_of)
    if max_age_seconds < 0:
        raise ValueError('invalid-freshness-policy')
    if (not isinstance(envelope, dict) or envelope.get('schema') != 'demo.issue-pages/v1'
            or not isinstance(envelope.get('pages'), list)):
        raise ValueError('invalid-envelope')
    # Scope authorization happens before page completeness/freshness, titles,
    # evidence, counting, search or ranking. Hidden pages cannot poison a rollup.
    pages = [page for page in envelope['pages'] if isinstance(page, dict)
             and (page.get('repository'), page.get('project')) in scopes]
    coverage, freshness = 'complete', 'fresh'
    records, snapshot_times = {}, []
    for scope in sorted(scopes):
        batch = [page for page in pages if (page['repository'], page['project']) == scope]
        if not batch:
            if coverage != 'unavailable':
                coverage = 'partial'
            continue
        if any(page.get('status') != 'ok' for page in batch):
            coverage, freshness = 'unavailable', 'unavailable'
            continue
        try:
            total = batch[0]['page_count']
            if (type(total) is not int or not 1 <= total <= 20 or len(batch) != total
                    or any(type(page['page_index']) is not int for page in batch)
                    or {page['page_index'] for page in batch} != set(range(1, total + 1))
                    or any(not isinstance(page['snapshot_id'], str) or not page['snapshot_id'] for page in batch)
                    or len({page['snapshot_id'] for page in batch}) != 1
                    or len({page['snapshot_at'] for page in batch}) != 1
                    or any(page['page_count'] != total for page in batch)
                    or any(bool(page.get('next_cursor')) != (page['page_index'] < total) for page in batch)):
                if coverage != 'unavailable':
                    coverage = 'partial'
                continue
            sampled = utc(batch[0]['snapshot_at'])
            snapshot_times.append(batch[0]['snapshot_at'])
            age = (clock - sampled).total_seconds()
            if age < 0:
                if coverage != 'unavailable':
                    coverage = 'partial'
                if freshness != 'unavailable':
                    freshness = 'unknown'
            elif age > max_age_seconds and freshness != 'unavailable':
                freshness = 'stale'
            for page in batch:
                if not isinstance(page.get('items'), list) or len(page['items']) > 100:
                    raise ValueError('page-budget')
                for row in page['items']:
                    if not isinstance(row, dict):
                        raise ValueError('invalid-normalized-record')
                    if (row.get('repository'), row.get('project')) not in scopes:
                        continue
                    if (row['repository'], row['project']) != scope:
                        raise ValueError('page-scope-mismatch')
                    if row.get('kind') == 'pull_request':
                        continue
                    if row.get('kind') != 'issue':
                        raise ValueError('unknown-item-kind')
                    item = normalize(row, scope, sampled)
                    key = (scope[0], item['number'])
                    if key in records:
                        prior = records[key]
                        if {k: v for k, v in prior.items() if k != 'projects'} != {k: v for k, v in item.items() if k != 'projects'}:
                            raise ValueError('conflicting-duplicate')
                        prior['projects'] = sorted(set(prior['projects'] + item['projects']))
                    else:
                        records[key] = item
        except (ValueError, KeyError, TypeError):
            if coverage != 'unavailable':
                coverage = 'partial'
    if not snapshot_times and freshness != 'unavailable':
        freshness = 'unknown'
    visible = sorted(records.values(), key=lambda row: (row['repository'], row['number']))
    counts, series = None, None
    if coverage == 'complete' and freshness == 'fresh':
        counts = {'opened': sum(first <= utc(row['created_at']) < last for row in visible),
                  'closed': sum(row['closed_at'] is not None and first <= utc(row['closed_at']) < last for row in visible),
                  'open': sum(row['state'] == 'open' for row in visible)}
        for field in FACETS:
            values = [row['progress'][field] for row in visible]
            counts[field] = sum(value is True for value in values) if all(value is not None for value in values) else None
        series = []
        day = first.replace(hour=0, minute=0, second=0, microsecond=0)
        while day < last:
            stop = day + timedelta(days=1)
            series.append({'date_utc': day.date().isoformat(),
                           'opened': sum(first <= utc(row['created_at']) < last and day <= utc(row['created_at']) < stop for row in visible),
                           'closed': sum(row['closed_at'] is not None and first <= utc(row['closed_at']) < last and day <= utc(row['closed_at']) < stop for row in visible)})
            day = stop
    needle = query.casefold().strip()
    hits = [row for row in visible if needle in row['title'].casefold()]
    hits.sort(key=lambda row: (not row['title'].casefold().startswith(needle), row['title'].casefold(), row['repository'], row['number']))
    ready = counts is not None
    return {'schema': 'demo.issue-rollup/v1', 'evidence_class': 'synthetic',
            'window': {'start_inclusive': start, 'end_exclusive': end}, 'as_of': as_of,
            'snapshot_at': sorted(set(snapshot_times)), 'freshness_limit_seconds': max_age_seconds,
            'coverage': coverage, 'freshness': freshness, 'counts': counts, 'daily_series': series,
            'search_result_count': len(hits) if ready else None,
            'suggestions': [row['title'] for row in hits[:3]], 'items': hits,
            'count_definition': 'Issue metadata snapshot only; no PRs. Open is backlog at snapshot. Closed is unique issues with final closed_at in window, not closure events. Evidence facets are independent and may overlap.'}


def render_fragment(report):
    esc = lambda value: html.escape(str(value), quote=True)
    counts = report['counts']
    summary = 'Trend totals unavailable: ' + report['coverage'] + ' / ' + report['freshness']
    if counts is not None:
        summary = ' · '.join(key + ': ' + ('unknown' if value is None else str(value)) for key, value in counts.items())
    items = ''.join('<li><a rel="noopener noreferrer" href="' + esc(row['href']) + '">'
                    + esc(row['title']) + '</a> · ' + esc(row['state']) + '</li>' for row in report['items'])
    return ('<section aria-label="Issue activity"><h2>Issue activity · synthetic</h2><p>'
            + esc(summary) + '</p><p>' + esc(report['window']['start_inclusive']) + ' ≤ time &lt; '
            + esc(report['window']['end_exclusive']) + '</p><p>Snapshot: '
            + esc(', '.join(report['snapshot_at']) or 'unknown') + ' · reporting clock: '
            + esc(report['as_of']) + '</p><p>Open is backlog at snapshot. Progress facets are evidence counts and may overlap.</p><ul>'
            + items + '</ul></section>\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, default=ROOT / 'issues.synthetic.json')
    parser.add_argument('--role', choices=sorted(SCOPES), required=True)
    parser.add_argument('--start', required=True)
    parser.add_argument('--end', required=True)
    parser.add_argument('--as-of', required=True)
    parser.add_argument('--query', default='')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = rollup(json.loads(args.fixture.read_text()), args.role, args.start, args.end, args.as_of, args.query)
        args.output.mkdir(mode=0o700, exist_ok=False)
        for name, text in [('rollup.json', json.dumps(report, indent=2) + '\n'), ('fragment.html', render_fragment(report))]:
            path = args.output / name
            with path.open('x') as out:
                out.write(text)
            path.chmod(0o600)
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({'status': 'stopped', 'reason': 'invalid-fixture-or-output'}))
        return 1
    print(json.dumps({'status': 'rendered-offline', 'coverage': report['coverage'],
                      'freshness': report['freshness'], 'external_calls': 0}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

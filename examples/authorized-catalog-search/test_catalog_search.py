"""Offline negative cases and actual CLI/client entry-point checks."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('fictional_catalog', ROOT / 'catalog_search.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / 'catalog.synthetic.json').read_text())

    def test_role_projection(self):
        self.assertEqual(len(app.project(self.catalog, 'viewer')), 4)
        self.assertEqual(len(app.project(self.catalog, 'developer')), 4)
        self.assertEqual(len(app.project(self.catalog, 'owner')), 8)

    def test_unknown_role_denied(self):
        with self.assertRaisesRegex(ValueError, 'unknown-role'):
            app.project(self.catalog, 'administrator')

    def test_malformed_acl_fails_closed(self):
        item = dict(self.catalog[0], roles='viewer')
        self.assertEqual(app.project([item], 'viewer'), [])

    def test_hidden_fields_not_touched_before_authorization(self):
        class Unreadable:
            def __str__(self):
                raise AssertionError('unauthorized display field was read')
        self.catalog.append({'roles': ['owner'], 'name': Unreadable(), 'id': Unreadable()})
        result = app.query_catalog(self.catalog, 'viewer', 'costs')
        self.assertEqual(result['results'], [])
        self.assertEqual(result['suggestions'], [])
        self.assertEqual(result['authorized_count'], 4)

    def test_owner_words_do_not_leak_counts_or_suggestions(self):
        for word in ['costs', 'profile', 'admin', 'raw log archive', 'DEMO_OWNER_ONLY']:
            with self.subTest(query=word):
                result = app.query_catalog(self.catalog, 'viewer', word)
                self.assertEqual(result['result_count'], 0)
                self.assertEqual(result['suggestions'], [])
                self.assertNotIn('Owner', result['group_counts'])

    def test_shared_log_summary_is_not_private_log_disclosure(self):
        result = app.query_catalog(self.catalog, 'viewer', 'raw log')
        self.assertEqual([item['id'] for item in result['results']], ['sanitized-events'])
        self.assertNotIn('raw-log-archive', json.dumps(result))
        self.assertNotIn('DEMO_OWNER_ONLY_RAW', json.dumps(result))

    def test_field_projection_drops_unapproved_fields(self):
        self.catalog[0]['private_notes'] = 'NOT_FOR_VIEWER'
        self.assertNotIn('NOT_FOR_VIEWER', json.dumps(app.project(self.catalog, 'viewer')))

    def test_exact_destination_allowlist(self):
        for bad in ['javascript:alert(1)', 'https://evil.example.invalid/',
                    app.DESTINATIONS['project-activity'] + '?next=evil',
                    app.DESTINATIONS['project-activity'].rstrip('/'),
                    'https://user:pass@hub.example.invalid/projects/']:
            with self.subTest(destination=bad):
                record = dict(self.catalog[0], href=bad)
                with self.assertRaisesRegex(ValueError, 'destination-not-exactly-allowed'):
                    app.project([record], 'viewer')

    def test_duplicate_id_rejected(self):
        with self.assertRaisesRegex(ValueError, 'invalid-or-duplicate-id'):
            app.project([self.catalog[0], self.catalog[0]], 'viewer')

    def test_unknown_identity_rejected(self):
        with self.assertRaisesRegex(ValueError, 'invalid-or-duplicate-id'):
            app.project([dict(self.catalog[0], id='unlisted')], 'viewer')

    def test_wrong_evidence_class_rejected(self):
        with self.assertRaisesRegex(ValueError, 'not-synthetic'):
            app.project([dict(self.catalog[0], evidence_class='production')], 'viewer')

    def test_unknown_stale_and_unavailable_are_not_zero(self):
        visible = app.project(self.catalog, 'owner')
        self.assertTrue({'unknown', 'stale', 'unavailable'} <= {x['state'] for x in visible})
        self.assertTrue(all('value' not in x for x in visible))
        self.assertIsNone(next(x for x in visible if x['id'] == 'grafana-status')['sampled_at'])

    def test_rank_and_counts_only_visible(self):
        result = app.query_catalog(self.catalog, 'viewer', 'Project activity')
        self.assertEqual(result['results'][0]['id'], 'project-activity')
        self.assertEqual(sum(result['group_counts'].values()), 4)

    def test_html_and_embedded_json_escape(self):
        payload = '</script><img src=x onerror=alert(1)>'
        self.catalog[0]['name'] = payload
        visible = app.project(self.catalog, 'viewer')
        rendered = app.render_html({'entries': visible}, payload, app.search_visible(visible, ''))
        self.assertNotIn(payload, rendered)
        self.assertIn('&lt;img', rendered)
        self.assertIn('\\u003c/script', rendered)

    def test_viewer_directory_and_index_contain_no_owner_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'viewer'
            app.build(self.catalog, 'viewer', '', output)
            contents = '\n'.join(x.read_text() for x in output.iterdir())
            for marker in ['DEMO_OWNER_ONLY', '/owner/', 'ai-costs', 'owner-profile',
                           'admin-controls', 'raw-log-archive']:
                self.assertNotIn(marker, contents)
            self.assertEqual(len(json.loads((output / 'index.json').read_text())['entries']), 4)

    def test_actual_cli_entry_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'viewer'
            cmd = [sys.executable, '-I', '-B', str(ROOT / 'catalog_search.py'),
                   '--role', 'viewer', '--query', 'metrics', '--output', str(output)]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report['authorized_count'], 4)
            self.assertEqual(report['result_count'], 1)
            self.assertEqual(report['live_calls'], 0)
            self.assertTrue((output / 'index.html').is_file())
            original = (output / 'index.html').read_bytes()
            second = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.assertEqual(second.returncode, 1)
            self.assertEqual((output / 'index.html').read_bytes(), original)

    def test_invalid_role_cli_creates_no_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'viewer'
            result = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'catalog_search.py'),
                                     '--role', 'admin', '--output', str(output)],
                                    capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_client_entry_point_searches_only_authorized_bundle(self):
        bundle = {'role': 'viewer', 'entries': app.project(self.catalog, 'viewer')}
        bundle['destinations'] = {x['id']: x['href'] for x in bundle['entries']}
        harness = r'''
const vm = require('node:vm');
let text = ''; process.stdin.setEncoding('utf8'); process.stdin.on('data', x => text += x);
process.stdin.on('end', () => {
  const input = JSON.parse(text);
  function node() { return {children:[], textContent:'', value:'',
    replaceChildren(){this.children=[]}, append(...xs){this.children.push(...xs)},
    addEventListener(event,fn){this.listener=fn}}; }
  const ids = Object.fromEntries(['authorized-catalog','search','results','suggestions','groups','count'].map(k=>[k,node()]));
  ids['authorized-catalog'].textContent=JSON.stringify(input.bundle); ids.search.value='costs';
  const document={getElementById:id=>ids[id],createElement:()=>node()};
  vm.runInNewContext(input.source,{document});
  const denied={results:ids.results.children.length,suggestions:ids.suggestions.children.length,count:ids.count.textContent,groups:ids.groups.textContent};
  ids.search.value='metrics'; ids.search.listener();
  console.log(JSON.stringify({denied,allowed:ids.results.children.length}));
});'''
        result = subprocess.run(['node', '-e', harness],
                                input=json.dumps({'bundle': bundle, 'source': (ROOT / 'search.js').read_text()}),
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        checked = json.loads(result.stdout)
        self.assertEqual(checked['denied']['results'], 0)
        self.assertEqual(checked['denied']['suggestions'], 0)
        self.assertNotIn('Owner', checked['denied']['groups'])
        self.assertEqual(checked['allowed'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""Original offline issue semantics, authorization, completeness and CLI tests."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('demo_activity', ROOT / 'issue_activity.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
START, END = '2026-01-01T00:00:00Z', '2026-01-08T00:00:00Z'


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'issues.synthetic.json').read_text())

    def run_report(self, role='viewer', query=''):
        return app.rollup(self.data, role, START, END, END, query)

    def test_window_totals_and_open_backlog(self):
        r = self.run_report()
        self.assertEqual(r['coverage'], 'complete')
        self.assertEqual(r['freshness'], 'fresh')
        self.assertEqual({k: r['counts'][k] for k in ['opened', 'closed', 'open']},
                         {'opened': 3, 'closed': 1, 'open': 4})

    def test_half_open_dates_and_daily_totals(self):
        r = self.run_report()
        self.assertEqual(len(r['daily_series']), 7)
        self.assertEqual(r['daily_series'][0]['opened'], 1)
        self.assertEqual(sum(x['opened'] for x in r['daily_series']), 3)
        self.assertEqual(sum(x['closed'] for x in r['daily_series']), 1)
        self.assertTrue(all(x['date_utc'] != '2026-01-08' for x in r['daily_series']))

    def test_prs_are_never_issues(self):
        self.assertNotIn(105, [x['number'] for x in self.run_report()['items']])
        for page in self.data['pages'][:2]:
            for row in page['items']:
                if row['kind'] == 'pull_request':
                    row['title'] = 'PR_ONLY_MARKER'
        self.assertEqual(self.run_report(query='PR_ONLY_MARKER')['search_result_count'], 0)

    def test_progress_facets_are_independent(self):
        r = self.run_report()
        self.assertEqual({key: r['counts'][key] for key in app.FACETS},
                         {'blocked': 1, 'staged': 2, 'accepted': 1,
                          'accepted_offline': 1, 'accepted_runtime': 0})
        self.assertTrue(next(x for x in r['items'] if x['number'] == 101)['progress']['staged'])
        self.assertTrue(next(x for x in r['items'] if x['number'] == 101)['progress']['blocked'])

    def test_closed_or_claimed_accepted_is_not_acceptance(self):
        rows = {x['number']: x for x in self.run_report()['items']}
        self.assertFalse(rows[103]['progress']['accepted'])
        self.assertFalse(rows[106]['progress']['accepted'])

    def test_unverified_wrong_revision_or_self_review_not_accepted(self):
        proof = self.data['pages'][0]['items'][1]['proofs'][1]
        for change in [{'verified': False}, {'revision': 'other'},
                       {'reviewer': 'demo-author'}, {'reviewer': 'untrusted'},
                       {'at': '2026-01-09T00:00:00Z'}]:
            altered = dict(proof, **change)
            row = copy.deepcopy(self.data['pages'][0]['items'][1])
            row['proofs'] = [altered]
            with self.subTest(change=change):
                self.assertFalse(app.progress(row, app.utc(END))['accepted'])

    def test_runtime_and_offline_acceptance_separate(self):
        r = self.run_report('owner')
        self.assertEqual(r['counts']['accepted'], 2)
        self.assertEqual(r['counts']['accepted_offline'], 1)
        self.assertEqual(r['counts']['accepted_runtime'], 1)
        owner = next(x for x in r['items'] if x['number'] == 301)
        self.assertFalse(owner['progress']['staged'])

    def test_missing_curation_is_unknown_not_zero(self):
        self.data['pages'][0]['items'][0]['curation_complete'] = False
        r = self.run_report()
        self.assertEqual(r['counts']['opened'], 3)
        self.assertIsNone(r['counts']['blocked'])
        self.assertIsNone(r['counts']['accepted'])

    def test_incomplete_curation_claim_is_unknown(self):
        for change in [{'revision': None}, {'proofs': ['not-a-proof']}]:
            data = copy.deepcopy(self.data)
            data['pages'][0]['items'][0].update(change)
            r = app.rollup(data, 'viewer', START, END, END)
            self.assertIsNone(r['counts']['staged'])
            self.assertIsNone(r['counts']['accepted'])

    def test_malformed_normalized_page_withholds_totals(self):
        self.data['pages'][0]['items'] = 'not-a-list'
        r = self.run_report()
        self.assertEqual(r['coverage'], 'partial')
        self.assertIsNone(r['counts'])

    def test_hidden_page_does_not_affect_counts_or_freshness(self):
        self.data['pages'].append({'repository': 'secret/not-allowed', 'project': 'hub',
                                   'status': 'unavailable', 'title': object()})
        r = self.run_report()
        self.assertEqual(r['coverage'], 'complete')
        self.assertEqual(r['freshness'], 'fresh')
        self.assertEqual(r['counts']['opened'], 3)

    def test_repository_and_project_pair_required_before_fields(self):
        hidden = [{'repository': 'demo/workspace', 'project': 'private', 'title': object()},
                  {'repository': 'not-allowed/repo', 'project': 'hub', 'title': object()}]
        self.data['pages'][0]['items'].extend(hidden)
        r = self.run_report()
        self.assertEqual(r['coverage'], 'complete')
        self.assertEqual(r['counts']['open'], 4)

    def test_owner_data_absent_from_viewer_report_and_fragment(self):
        r = self.run_report(query='OWNER_ONLY_DEMO')
        self.assertEqual(r['search_result_count'], 0)
        self.assertEqual(r['suggestions'], [])
        text = json.dumps(r) + app.render_fragment(r)
        self.assertNotIn('owner-lab', text)
        self.assertNotIn('OWNER_ONLY_DEMO', text)
        self.assertEqual(r['counts']['opened'], 3)

    def test_cross_project_duplicate_counted_once(self):
        row = copy.deepcopy(self.data['pages'][0]['items'][1])
        row['project'] = 'tools'
        self.data['pages'][2]['items'].append(row)
        r = self.run_report('developer')
        self.assertEqual(r['counts']['opened'], 4)
        self.assertEqual(len([x for x in r['items'] if x['number'] == 102]), 1)

    def test_conflicting_duplicate_prevents_totals(self):
        self.data['pages'][1]['items'][-1]['title'] = 'conflicting copy'
        r = self.run_report()
        self.assertEqual(r['coverage'], 'partial')
        self.assertIsNone(r['counts'])

    def test_missing_or_incomplete_page_is_not_zero(self):
        self.data['pages'].pop(1)
        r = self.run_report()
        self.assertEqual(r['coverage'], 'partial')
        self.assertIsNone(r['counts'])
        self.assertIsNone(r['search_result_count'])
        self.assertIsNone(r['daily_series'])

    def test_unavailable_not_false_zero(self):
        self.data['pages'][0]['status'] = 'unavailable'
        r = self.run_report()
        self.assertEqual((r['coverage'], r['freshness']), ('unavailable', 'unavailable'))
        self.assertIsNone(r['counts'])

    def test_stale_retains_label_without_current_totals(self):
        r = app.rollup(self.data, 'viewer', START, END, '2026-01-08T00:10:00Z')
        self.assertEqual(r['coverage'], 'complete')
        self.assertEqual(r['freshness'], 'stale')
        self.assertIsNone(r['counts'])
        self.assertIn('stale', app.render_fragment(r))

    def test_future_snapshot_clock_is_unknown(self):
        for page in self.data['pages'][:2]:
            page['snapshot_at'] = '2026-01-08T00:01:00Z'
        r = self.run_report()
        self.assertEqual(r['freshness'], 'unknown')
        self.assertIsNone(r['counts'])

    def test_no_authorized_pages_is_unknown_not_empty_success(self):
        self.data['pages'] = self.data['pages'][2:]
        r = self.run_report()
        self.assertEqual((r['coverage'], r['freshness']), ('partial', 'unknown'))
        self.assertIsNone(r['counts'])

    def test_inconsistent_snapshot_or_cursor_is_partial(self):
        for field, value in [('snapshot_id', 'different'), ('next_cursor', 'unexpected')]:
            data = copy.deepcopy(self.data)
            data['pages'][1][field] = value
            r = app.rollup(data, 'viewer', START, END, END)
            self.assertEqual(r['coverage'], 'partial')
            self.assertIsNone(r['counts'])

    def test_empty_complete_snapshot_has_observed_zeros(self):
        for page in self.data['pages'][:2]:
            page['items'] = []
        r = self.run_report()
        self.assertEqual(r['coverage'], 'complete')
        self.assertEqual(r['counts']['open'], 0)
        self.assertEqual(r['counts']['opened'], 0)

    def test_utc_window_validation(self):
        for start, end in [('2026-01-01', END), (END, START),
                           (START, '2026-02-20T00:00:00Z')]:
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                app.rollup(self.data, 'viewer', start, end, END)

    def test_unknown_role_denied(self):
        with self.assertRaisesRegex(ValueError, 'unknown-role'):
            self.run_report('administrator')

    def test_safe_html_fragment(self):
        payload = '<img src=x onerror=alert(1)>'
        self.data['pages'][0]['items'][0]['title'] = payload
        text = app.render_fragment(self.run_report())
        self.assertNotIn(payload, text)
        self.assertIn('&lt;img', text)

    def test_exact_local_read_only_request(self):
        request = app.request_contract('viewer', START, END, END)
        self.assertEqual(request['operation'], 'issues.page.read')
        self.assertEqual(request['scopes'], [['demo/workspace', 'hub']])
        self.assertEqual(request['write_operations'], [])
        self.assertFalse(request['tokens_bodies_comments_raw_logs'])

    def test_actual_cli_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'fragment'
            command = [sys.executable, '-I', '-B', str(ROOT / 'issue_activity.py'),
                       '--role', 'viewer', '--start', START, '--end', END,
                       '--as-of', END, '--output', str(out)]
            result = subprocess.run(command, text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads((out / 'rollup.json').read_text())['counts']['opened'], 3)
            before = (out / 'rollup.json').read_bytes()
            self.assertEqual(subprocess.run(command, capture_output=True, timeout=10).returncode, 1)
            self.assertEqual((out / 'rollup.json').read_bytes(), before)


if __name__ == '__main__':
    unittest.main(verbosity=2)

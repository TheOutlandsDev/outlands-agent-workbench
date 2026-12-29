# OUTLANDS // Synthetic issue activity component

Original standard-library Python example. It emits a small JSON rollup and escaped HTML **fragment** for an existing authorized catalog/search view. It creates no dashboard server, backend, token, integration, scheduler or data source. All repository/project names, issue metadata and acceptance evidence are fictional. This is an offline candidate, not production authorization or runtime acceptance.

Run from this directory with a NEW output path:

```sh
python3 -I -B issue_activity.py --role viewer --start 2026-01-01T00:00:00Z --end 2026-01-08T00:00:00Z --as-of 2026-01-08T00:00:00Z --output demo-viewer
python3 -I -B test_issue_activity.py
```

The role is a trusted TEST principal. Production identity/scope must come from a separately verified server session, never a URL, form, issue label or client role selector. The example's fixed scopes and reviewer name are fictional policies, not real grants. No environment variable or credential is read. Do not supply real issue data to this prototype without separate review.

Scope authorization uses an exact **repository AND project pair**, before page completeness, freshness, record fields, counts, ranking or suggestions. Hidden pages/records cannot affect the viewer's totals or search. A rendered viewer fragment/index receives only its projected records. Duplicate issues are keyed by repository and number, including across permitted project memberships; conflicting duplicates withhold totals. Pull requests are explicitly excluded.

The window is UTC, start inclusive/end exclusive, at most31 days. `opened` counts issues created inside it. `closed` counts unique issues whose final observed `closed_at` is inside it, not every close event. `open` is backlog at the snapshot, including older issues. Reopening history is not reconstructed from current metadata; opened minus closed is not backlog growth. Daily buckets use the same clipped window. The reporting clock and source snapshot times are displayed independently.

`blocked`, `staged` and `accepted` are independent evidence facets and can overlap. A closed issue or an accepted label is not acceptance. A staged receipt does not imply acceptance. The fixture adapter requires a verified, revision-matched receipt and a different allowlisted reviewer for acceptance; offline and runtime acceptance remain separately counted. In real use, an upstream trusted adapter would have to verify those receipt bindings—an issue body or a client-provided `verified:true` is not proof. Missing curation yields null facets rather than fabricated zero acceptance.

Complete/fresh snapshots can yield observed zeros. Missing pages, pagination inconsistencies, unknown snapshots, unavailable sources, future clock anomalies or stale data withhold headline counts/series. The default300-second freshness limit is only the fictional replay policy, not a production polling interval. Available authorized records may remain searchable with coverage/freshness labels, while partial search totals remain null. The fragment adds no live Grafana queries and changes no Grafana Viewer access.

Tests cover half-open dates/backlog, PR exclusion, independent phase evidence, missing/invalid acceptance, repository/project denial before fields, owner-data absence, deduplication, conflicting snapshots, partial/stale/unavailable/empty pages, UTC validation, escaping, exact local read-only request generation and actual CLI/no-overwrite behavior. No browser/device/live connector/security signoff is implied. Publication, source matching/provenance and licensing review remain separate; no new license is assigned here.

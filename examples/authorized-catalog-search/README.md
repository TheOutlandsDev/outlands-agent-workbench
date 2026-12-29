# OUTLANDS // Fictional authorized catalog search

Original synthetic offline prototype. Standard-library Python3 plus local Node.js for the client test; no package install, network client, HTTP server, external integration or production authentication is included. All addresses use example.invalid and all profile/cost/log entries are fictional placeholders. No real logs, telemetry, credentials, costs, accounts or private catalog was used.

Run the actual offline entry point, using a NEW output directory:

```sh
python3 -I -B catalog_search.py --role viewer --query metrics --output demo-viewer
python3 -I -B test_catalog_search.py
```

The CLI role is a TRUSTED TEST PRINCIPAL. It is not a production login and must never be accepted from an unauthenticated browser, query parameter or role selector. Production use would require a separately reviewed server-side identity adapter and authorization on every protected destination. The prototype creates no grants and supplies no access bypass.

The trusted builder filters by role before reading display/search fields, validation of destinations, ranking, suggestions and counts. It validates visible entries against an exact server-side destination map. It emits only that role's projected catalog and URL map into index.json and index.html. Viewer/developer outputs contain4 shared records; owner output would contain8 fictional records. Do not serve the full server fixture, this Python module or owner bundles as viewer assets. Use separate directories; existing bundles cannot be overwritten or mixed. The client searches only its pre-authorized subset, uses textContent rather than HTML interpolation, and never receives hidden owner entries or their destinations. Client filtering is not the security boundary.

Shared project/developer activity, curated sanitized-event summaries and a Grafana status placeholder are separate from owner-only AI costs/profile, administration and raw-log placeholders. Sanitized summaries are not unrestricted raw logs. No new source of metrics, identity, model usage or logs is created. Integrations are absent and require a separately verified authorized site before use.

Unknown, stale and unavailable labels are explicit synthetic source states; no missing value becomes zero. This example does not implement a production freshness clock, poller, log redaction pipeline, Grafana session, metrics transport or real account system. Those require source-specific contracts and verification. Do not use a synthetic status as live evidence.

Eighteen offline tests cover authorized projection, role-denied queries/suggestions/counts, malformed ACLs, hidden-field noninspection, exact URL variants, duplicate/unknown IDs, extra-field exclusion, evidence class, unknown/stale state, HTML/embedded-JSON escaping, absent owner data in every viewer artifact, the actual CLI/no-overwrite path, and the actual client JavaScript entry point in a minimal DOM harness. The harness is not a physical browser or assistive-technology acceptance check.

This is a source candidate for review, not publication approval, production security acceptance or a licensed upstream release. No license is assigned here. Preserve original authorship; publication/provenance/license review remains separate.

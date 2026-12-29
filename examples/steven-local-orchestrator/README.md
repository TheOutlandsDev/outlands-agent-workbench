# Steven local orchestrator protocol POC

Steven is the coordinator. An approved task can name up to two specialist roles from the shared owner profile. The router invokes those roles serially, then gives their bounded notes to Steven for synthesis. The owner chooses the specialist slots in this POC. Model output cannot create a task, choose a new route, or call a tool.

The standard-library Python demo uses synthetic text, route aliases and identities. It makes no network connections, starts no model, and writes no persistent data. Run it and the tests from this directory with Python 3.10 or newer:

```bash
sha256sum --strict -c SHA256SUMS &&
python3 -I -B test_router.py &&
python3 -I -B demo.py
```

The demo completes two specialist fixtures and one synthesis, meets its three-paragraph and phrase checks, and holds the same task ID on replay.

## Contract

- The trusted operator provides a versioned local-text registry and owner profile. Each role binds an approved directive and route. Each route binds a worker alias, model and exact model digest. The registry contains no host addresses or credentials.
- The request binds a UUIDv4, profile revision, selected text, ordered specialist roles, and an output contract. The router looks up approval separately in the trusted owner store. Its receipt binds the full canonical task, profile and registry hashes and expires within 15 minutes. These hashes bind data revisions. Authentication belongs to the caller and the trusted approval store.
- Each claim is recorded before dispatch. One workflow is in flight per shared ledger and a claimed ID cannot be replayed. Busy, unavailable, malformed, unverified, expired and out-of-budget work ends in HOLD. There is no automatic second route, retry, or hosted fallback. An incomplete claim stays held for review. A separately approved new attempt needs a new UUID.
- The adapter gets one role at a time, an absolute monotonic deadline, an output byte limit, the selected excerpt and earlier specialist notes labeled as untrusted data. Each worker reply must match the expected route, worker, model and digest. A reply with extra fields or a tool request is rejected. The 45-second workflow budget and 4 KiB text limit apply independently of any model context size. An actual adapter must enforce its I/O deadline and wire-size limits. The core can reject a late reply and stop further calls.
- The SQLite ledger stores task IDs and bounded outcomes only. It stores no prompts, model answers, approval hash, or profile text. The owner-facing receipt returns per-stage latency and reported token fields when present, with unknown usage left null. Phrase and paragraph checks catch structural omissions. They leave correctness and judgment to the owner.

## Private integration for a future pilot

Use one authenticated owner approval store and the same pinned profile and registry for Dot/Steven and the native Codex Desktop opt-in flow. Each front end would submit one selected excerpt through the same bounded contract, with no chat history. A production adapter would reuse an explicitly enrolled private local route and enforce provenance at the transport boundary. Worker echoes alone do not prove which model generated text.

Use one authoritative ledger if both hosts can submit the same task. A copied profile can identify the same revisions on both hosts, but copying the SQLite file would create independent deduplication scopes.

The existing local-task hook remains useful for its fixed worker and model. Its current enrollment does not authorize the larger coordinator or new specialists. A DNS or access failure remains a HOLD. Extend the adapter only after a separately approved local model and route proof. Keep the ordinary Desktop default in place and choose the owner-approved local flow explicitly. Output brought back into a hosted Codex chat can appear in its tool trace. An entirely local session uses the separate native local flow. This POC makes no claim about hosted usage savings or Desktop integration.

Files are `router.py` for the contract, `demo.py` for the portable synthetic route/profile examples, and `test_router.py` for the offline acceptance cases.

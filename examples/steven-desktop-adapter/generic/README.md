# Fictional desktop action and approval adapter

This standard-library Python fixture models a local desktop action loop. Each action targets a fictional host, app and session. The driver keeps its state in memory. The examples use fictional screen text and emit only metadata receipts.

```bash
cd generic
/usr/bin/python3 -E -s -B test_desktop.py
/usr/bin/python3 -E -s -B demo.py
```

Python 3.10 or newer is required. Run the commands from the enclosing packet directory. The demo approves and simulates list, launch, selected-window view and graceful close. It then rejects a replay. The three host aliases are synthetic routing scopes. The fixture permits one enrolled app per host.

## Approval and execution

- An owner-store record binds the task UUID, exact action, host, app, session, window or expected absence, scene revision, profile and registry fingerprints, and UTC expiry. Approval allows one action and lives at most 60 seconds. Approval lookup happens separately from the request. The fixture store represents a trusted in-process owner, with authentication left to a future host integration.
- The adapter reuses the existing local router's canonical encoding, strict packet parsing, and SQLite claim/finish ledger. It defines a distinct desktop approval schema so a text-task approval cannot authorize desktop actions. The demo uses an in-memory ledger. Each claimed task UUID is consumed even when the action later holds. A real cross-host flow requires one authoritative deduplication scope or explicit host-owned allocation.
- Before the fictional effect, the adapter rechecks expiry and revocation while holding the approval-store lock. The driver compares the current session, scene revision, selected window and foreground under its own lock. List and launch require expected window absence. Busy locks hold immediately. The synthetic run has a two-second execution budget. A late result after a simulated effect is held as uncertain; replay remains blocked.
- Only the exact safe fictional screen is recognized. Changed, unknown or instruction-like screen text holds without interpretation. Unsaved work and confirmation prompts also hold. Screen text, window handles, task IDs, profile data, prompts and results stay out of the outward receipts. View reports that the selected fictional window was verified. The fixture never captures an image or sends content to a model.
- The protocol has no URL, command, executable, input text, pointer coordinate or clipboard fields. It cannot access a real desktop and contains no external driver, API client, fallback route or service.

The public documentation provided the observe, approve, act, and recheck pattern. This fixture does not use the hosted API or the SDK. [Computer-use guide](https://developers.openai.com/api/docs/guides/tools-computer-use) · [Browser and desktop drivers](https://developers.openai.com/api/docs/guides/tools-computer-use-sdk-drivers)

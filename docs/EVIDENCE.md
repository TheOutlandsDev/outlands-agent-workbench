# Workbench evidence and measurements

[Agent Workbench](../README.md) · [Validation record](../VALIDATION.md) ·
[Historical release notes](RELEASE-NOTES.md)

The Workbench evaluates a task in a private copy and gives the operator
a diff, checks, and a review decision. A passed check supports the behavior
it tested. Model quality, hosted usage, and deployment readiness each need
their own evidence.

## Workflow and acceptance

| Stage | Evidence to inspect |
| --- | --- |
| Scope | The selected project, file allowlist, task, and execution mode |
| Run | The recorded outcome and fixed checks in the private copy |
| Inspect | The diff, check results, and any refusal or uncertain completion |
| Review and export | The recorded verdict and, after acceptance, the exact downloadable patch |

The [scripted arithmetic exercise](../README.md#start-with-the-invented-demo)
is the quickest walkthrough. Its expected baseline is one of four checks
passing. The corrected private copy is expected to pass all four checks.
These expectations describe the invented fixture. The original project is
preserved and adoption is a separate manual step.

## Recorded preflight validation

![November 14, 2026 UTC v0.31 results. 72 fake-only methods passed: 9 launcher, 28 HTTP and CLI preflight, and 35 supervisor and worker methods. All 11 owned children were reaped: one historical counterexample, eight candidate expiries, and two candidate normal exits.](visuals/preflight-validation.png)

| Evidence set | Recorded result | Scope |
| --- | --- | --- |
| Focused fake-only unit methods | 72 passed: 9 launcher, 28 HTTP and CLI, 35 supervisor and worker | In-process fakes with external operations blocked |
| Owned Python children | 11 reaped: 1 historical counterexample and 10 candidate cases | Synthetic HTTP objects and shortened work and reap budgets |
| Candidate outcomes | 8 deadline expiries and 2 normal exits | One normal success and one normal refusal. Two earlier refusal reasons survived deadline cleanup and are included within the eight expiries. |

These are dated v0.31 observations. The child harness exercised real process
handling with fake HTTP objects. Live transport, inference quality, and
production latency remain outside that test scope. [Recorded qualification](../VALIDATION.md#bounded-preflight-deadlines---offline-qualification)

## Fictional hosted-usage comparison

![Fictional hosted tokens for one exact-answer task: hosted-only 1,000, hosted with local helper 1,300, and direct local zero.](visuals/fictional-hosted-tokens.png)

| Example mode | Hosted tokens | Result in the fictional example |
| --- | ---: | --- |
| Hosted-only | 1,000 | All three fields passed |
| Hosted with a local helper | 1,300 | All three fields passed after fallback |
| Direct local | 0 | All three fields passed without hosted follow-up |

The invented example makes one distinction measurable. The helper arm used
300 additional hosted tokens, and the direct-local arm avoided one hosted turn.
For a real comparison, freeze the same inputs and checks, then measure final
quality, hosted usage including fallback, formatting repairs, and wall time.
Keep actual usage and billing evidence with the test owner. [Public Blueprint method](https://github.com/TheOutlandsDev/outlands-private-workspace-blueprint/blob/ee7ade63dd9da26fa0b8dd67d4003bfd0efdb4af/docs/09-ai-workbench.md#measure-whether-local-inference-saves-hosted-work)

## Native Desktop prototype

The separate lab compares an explicit local tool call inside a hosted
conversation with a fresh conversation explicitly routed to a local provider.
The first still uses hosted coordination. Both routes need their own acceptance
record. The public prototype log tracks metadata and isolated text cases,
alongside managed cluster checks that are still pending. [Prototype diagram and evidence](../NATIVE-LOCAL-INFERENCE-POC.md)

## Public Server-01 reference methods

- The Blueprint's fictional local AI module shows loopback publishing,
  explicit model setup, and a separate hardware review. It is a portable
  starting point for a local model host. [Ollama and Open WebUI example](https://github.com/TheOutlandsDev/outlands-private-workspace-blueprint/blob/ee7ade63dd9da26fa0b8dd67d4003bfd0efdb4af/modules/ai/ollama-open-webui/README.md)
- The Grafana replay checks saved dashboard and datasource identities and
  runs a fictional panel query after restore. The same evidence discipline
  applies to the Workbench: passing a file check and passing a run are
  separate outcomes. [Seeded recovery example](https://github.com/TheOutlandsDev/outlands-private-workspace-blueprint/tree/ee7ade63dd9da26fa0b8dd67d4003bfd0efdb4af/examples/grafana-dashboard-restore)

## Related public upstream work

These examples credit the published OpenAI repository contributors and identify
the testing practice relevant to the Workbench.

| Public contribution | TheOutlandsDev’s role | Workbench practice |
| --- | --- | --- |
| Codex CLI piped input | Independently verified four stdin cases on a Linux prerelease using a loopback mock. [Public verification](https://github.com/openai/codex/issues/60999#issuecomment-7710820002) | Verify the user's input reaches the intended execution path with fixed markers. |
| Cookbook Markdown fences | Checked longer fences. Justin Beckwith authored the merged CRLF regression tests. [Merged PR #3714](https://github.com/openai/openai-cookbook/pull/3714) | Evaluate structure and field correctness separately. |
| Cookbook tool-call attribution | Verified and proposed an overlapping same-name tool case. YourWisemaker added the regression. [Maintainer acknowledgment](https://github.com/openai/openai-cookbook/pull/3610#issuecomment-8042277934) | Tie outcomes to exact calls and keep errors visible in the run summary. |

The Workbench documentation uses public outcomes and fictional examples.
Private prompts, project data, system addresses, and operational receipts are
excluded from this page.

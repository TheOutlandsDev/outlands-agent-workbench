# Workbench evidence and measurements

[Agent Workbench](../README.md) · [Validation record](../VALIDATION.md) ·
[Historical release notes](RELEASE-NOTES.md)

The Workbench evaluates a task in a private copy and gives the operator
a diff, checks, and a review decision. A passed check supports the behavior
it tested. Model quality, hosted usage, and deployment readiness each need
their own evidence.

## Workflow and acceptance

1. **Scope** — Check the selected project, file allowlist, task, and execution mode.
2. **Run** — Check the outcome and fixed checks in the private copy.
3. **Inspect** — Read the diff, check results, and any refusal or uncertain completion.
4. **Review and export** — Record the verdict. Acceptance unlocks the exact patch for download.

The [scripted arithmetic exercise](../README.md#start-with-the-invented-demo)
uses an invented fixture. It expects one of four checks to pass on the baseline
and all four to pass in the corrected private copy. The original project is
preserved and adoption is a separate manual step.

## Recorded preflight validation

**v0.31 · November 14, 2026 UTC**

- **72 fake-only unit methods passed.** The suite covered 9 launcher, 28 HTTP and CLI, and 35 supervisor and worker cases. Its guard blocked external operations.
- **11 of 11 owned Python children were reaped.** The harness used synthetic HTTP objects and shortened work and reap budgets. It covered one historical counterexample, eight candidate deadline expiries, and two candidate normal exits.

![Recorded v0.31 preflight counts for fake-only tests and the owned-child harness.](visuals/preflight-validation.png)

The two normal exits were one success and one refusal. Two earlier refusal
reasons survived cleanup during the eight expiries. Live transport, inference
quality, and production latency remain outside this test scope. [Recorded qualification](../VALIDATION.md#bounded-preflight-deadlines---offline-qualification)

## Fictional hosted-usage comparison

**Illustrative hosted tokens for one invented task**

- **1,000** for hosted-only.
- **1,300** for hosted with a local helper and fallback.
- **0** for direct local with no hosted follow-up.

![Fictional hosted tokens by mode: 1,000 hosted-only, 1,300 with a helper, and 0 for direct local.](visuals/fictional-hosted-tokens.png)

All three modes passed the same three field checks in this example. The helper
arm used 300 additional hosted tokens, and the direct-local arm avoided one hosted
turn. For a real comparison, freeze the same inputs and checks, then measure final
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

- **Codex CLI piped input.** TheOutlandsDev independently verified four stdin cases on a Linux prerelease using a loopback mock. Use fixed markers to verify inputs reach the intended path. [Public verification](https://github.com/openai/codex/issues/60999#issuecomment-7710820002)
- **Cookbook Markdown fences.** TheOutlandsDev checked longer fences. Justin Beckwith authored the merged CRLF regression tests. Score structure and field accuracy independently. [Merged PR #3714](https://github.com/openai/openai-cookbook/pull/3714)
- **Cookbook tool-call attribution.** TheOutlandsDev verified and proposed an overlapping same-name call case. YourWisemaker added the regression. Tie each outcome to its exact call and keep errors visible. [Maintainer acknowledgment](https://github.com/openai/openai-cookbook/pull/3610#issuecomment-8042277934)

The Workbench documentation uses public outcomes and fictional examples.
Private prompts, project data, system addresses, and operational receipts are
excluded from this page.

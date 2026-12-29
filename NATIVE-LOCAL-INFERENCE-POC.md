# Native Desktop local inference — proof-of-concept log

**Checkpoint: December 29, 2026 (UTC).** Independent Outlands lab experiment, companion to the Agent Workbench. This document describes a separate prototype; it is not a feature of the existing Workbench browser runtime or an official OpenAI integration. Deployment on a new cluster is not yet qualified.

## Goal

Use a private, authenticated model gateway so an operator can deliberately choose local inference without replacing the normal Codex sign-in or losing existing conversations.

Two distinct modes are the target:

1. In an existing native GPT conversation, an explicitly selected local-inference tool or skill submits a bounded task to the local gateway and returns the result to the conversation. The directing GPT turns still consume their normal usage.
2. In a separate native Desktop conversation, the operator explicitly selects a configured local provider and uses the local model without a hosted inference request. This is not an automatic fallback, a way to circumvent platform safeguards, or a claim that local models have feature or quality parity with hosted models.

![Conceptual Desktop routes. A hosted conversation can explicitly call a local tool, and a fresh conversation can explicitly select a local provider. Both use private gateway admission to reach an eligible local worker.](docs/visuals/desktop-prototype-routes.png)

Workers independently schedule requests. Do not treat GPU memory on different hosts as one shared VRAM pool. Keep the normal hosted provider as the default and refuse a busy, unavailable or incompatible worker; never silently resubmit a request to a paid provider.

## Evidence so far

### Dec 28 (UTC)

- Private gateway returned an authenticated model catalog over strict HTTPS; anonymous access was denied. The normal Desktop sign-in remained in place.

  **Scope.** No general authentication or multi-tenant security claim.

- Two separate native app-server clients each returned a synthetic read-only tool marker and same-thread follow-up.

  **Scope.** Isolated tool contract only, not unrestricted tool compatibility.

- On two Desktop clients, the process-local explicit provider launcher completed a local text task and saved it to native chat history.

  **Scope.** Fresh text-only conversations; no global model picker change or existing conversation provider switch.

- An initial request exceeded the experimental gateway's request limit because of tool-schema overhead. A process-local pilot preset reduced the captured size enough to pass the filter; the ordinary configuration was preserved.

  **Scope.** Does not qualify every Apps, plugin or MCP schema. A separate earlier gateway error was not explained.

- Offline two-worker selection and Kubernetes zero-replica pilot fixtures exercised safe config, bounded busy handling and an isolated synthetic native history.

  **Scope.** Multi-worker live inference, GPU allocation, failover, and an in-place tool route from an existing GPT conversation are not accepted yet.

- Owner-side preflight exposed a real deployment difference: the worker agent and embedded containerd can use the same versioned executable. A GPU was also excluded by the device plugin following a driver-class event.

  **Scope.** Root cause is not assumed; preserve the existing workload and correct the read-only preflight before activation.

- **21:53.** Actual owner-side CRI and storage preflight verified an active containerd CRI v1 socket, a healthy registered accelerator and sufficient free space on the reported image and model filesystems. Namespace, low-priority class and local persistent volume passed strict server-side dry-run.

  **Scope.** No cluster objects were persisted, images or models pulled, or inference executed. Namespaced admission, actual device allocation and native end-to-end worker route remain pending.

### Dec 29 (UTC)

- **00:15.** An operator-side cache-only integrity check verified the existing model manifest and every model blob, plus both pinned OCI image manifests, configs and layers. Image and model filesystem reserves passed. The dedicated restricted namespace exists; the zero-replica Deployment and supporting objects passed strict server dry-run.

  **Scope.** Asset staging and admission rehearsal only. No managed inference Pods, device assignment, model residency or live multi-worker route verified.

- **00:19.** After fresh controller checks and strict dry-run, the operator created seven scoped Kubernetes objects at zero replicas; the static model PV and claim reported Bound. Deployment readback was 0/0 with no Pods.

  **Scope.** No enrolled live endpoint, workload activation, GPU allocation, inference, or second-worker integration demonstrated.

- **01:12.** The attended pilot activated one dedicated Kubernetes Pod with both containers Ready and only the approved accelerator visible.

  **Scope.** GPU assignment is not model residency; no second managed worker demonstrated.

- **01:50.** A model-catalog HTTP 500 was isolated to the pinned runner attempting to create an absent manifest-layout directory on a read-only model mount. An operator created only that empty directory; all verified model content and the read-only mount were retained. The authenticated catalog reported the exact enrolled model and idle capacity.

  **Scope.** Narrow layout correction only; no broader filesystem permissions or service migration.

- **01:53.** One native Desktop synthetic text turn through the K3s-managed worker completed with its expected marker and was independently read back from saved native history. The exact model digest matched and an in-turn sample reported approximately 1.17 GB of GPU memory residency, with zero models loaded before and after and zero sampler errors.

  **Scope.** Single local turn on one managed worker; no hosted fallback, second managed worker, concurrent routing, general tool compatibility or throughput claim.

A separate explicitly authorized synthetic API patch-draft experiment demonstrated that a proposed patch could pass `git apply --check` without being applied. That API experiment is not the local inference path, and is deliberately kept distinct from it.

### Dec 29 — local task accounting and orchestration design

- The operator accepted a private owner-only metrics view, separate from ordinary cluster viewer access. Local request counts and token samples retain their measurement scope; missing tokens are not zero. A manually imported gateway observation is not an automated feed or an estimate of hosted savings.
- A disposable, offline identity test passed distinct writer/reader permissions, atomic aggregate replacement, stale invocation handling, and cleanup. A read-only live observation then confirmed distinct service identities. The attempted automatic aggregate export did not become ready after an approved gateway-only maintenance window. The operator restored the verified baseline, and the controller was never switched. The original inference path remained available; automatic export is still unverified. These are useful negative acceptance results, not a production rollout claim.
- One explicitly selected genuine text task completed using an existing local inference route (`qwen2.5:7b-instruct`), with 253 reported input and 83 output tokens. An earlier attempt from a restricted execution session held; no charged fallback occurred. The successful response preserved the core facts and attribution but missed requested structure and important evidence, so it required rework. No matching hosted measurement or cost-saving claim is made. Real task contents and user-specific profile data are intentionally omitted.
- **Next design:** a single human-facing orchestration interface, an explicit model registry and bounded specialist task interfaces. Separate deterministic policy from model proposals: exact selected input, profile revision, approved route, deadline, result/receipt correlation, busy or unavailable HOLD, no silent charged fallback, and human review of external-facing work. The larger orchestrator model and multi-worker concurrency remain unqualified; measure hardware residency and task quality before selection. Existing native hosted histories are not switched in place. Future portable source will use synthetic fixtures; no private deployment artifacts or data are published.

### Unified webapp hosting design (proposed)

Converge independently hosted webapp backends into a cluster-managed architecture with a common hub navigation and an owner-only metrics view. Preserve existing entry-point URLs and role boundaries during migration; distinguish normal viewer status from private provider usage, task outcomes, and model routing detail. The telemetry projection should label source, observation age, measurement scope, and unavailable or stale values; overlapping request counters must not be added.

Migration acceptance proceeds one application at a time: inventory actual serving components and storage dependencies; establish role and source behavior; stage pinned manifests at zero replicas and validate admission; test isolated readiness, versioned projections and owner/viewer denial; then explicitly approve switching the existing route with a verified preimage and rollback. No app migration, real route switch, storage failover or HA is claimed yet. The cluster router and web interface are separate work lanes; a working local inference path is not contingent on rebuilding the webapps.

**Service catalog and search.** Use the existing lab homepage as a single navigation surface for AI orchestration, cluster health, service status, game server links, storage and operations tools. Provide an internal search over approved service names, descriptions and tags rather than an unrestricted web proxy. Apply the current role before ranking, suggestions, counts, or results; owner-only metrics cannot enter viewer search data. Link only to reviewed registered destinations and show live status with source age or unavailable. The catalog and search are proposed, with future synthetic-fixture tests for role isolation, stale status, exact links and bounds; no new listener, live index or webapp migration has been deployed.

## Portable POC acceptance plan

The following is a reproducible **test plan**, not a copy of the private host installer. Use invented prompts, isolated workspaces and an operator-owned test model.

- Establish the model catalog through authenticated private transport; verify an anonymous request is denied. Check exact model availability, request and output budgets, busy and unavailable behavior.
- Start a dedicated test worker at zero replicas; verify the admission manifest and exact asset digests offline, and use a server dry-run before any managed deployment. Confirm actual available accelerators, memory and storage rather than trusting advertising alone.
- On a single verified GPU, run just one local synthetic request: `Reply exactly with LOCAL-POC-OK.` Correlate its marker, the exact worker/model and observed device residency. A metadata-only check does not establish actual acceleration.
- In a synthetic native Desktop chat, verify the explicit local provider returns the marker and saves a conversation. Separately, qualify a read-only tool call and follow-up against the same route with scoped inputs. Prove no charged fallback.
- For the existing GPT conversation mode, prove a deliberately selected local tool returns a bounded invented result to a synthetic native conversation; verify original hosted model and history are unchanged. A local tool does not make the coordinating hosted turn free.
- Repeat individually on a second verified worker. Use an offline fake busy response first; only when headroom and isolation are proved, measure independent concurrent requests and routing to an eligible idle worker before submission. Do not auto-replay failed requests.
- Record which checks were observed, which were not run, asset and fixture revisions, response class, observed device allocation and cleanup. Stop only the test workload and verify original services were preserved.

The public record includes architecture, sanitized observations, and planned acceptance gates. Site addresses, credentials, real prompts, private source, raw logs, device identifiers and host deployment bundles are not published. Future public source examples will use synthetic fixtures and generic configuration. The current experiment has **not** demonstrated an unrestricted agent, a production cluster, transfer of hosted usage allowance to a different provider, or a safe automatic fallback.

## Technical references

- [Codex App Server](https://learn.chatgpt.com/docs/app-server#threads) — the stored provider is meaningful; a history fork is a distinct new conversation. Existing GPT conversations must not be changed to a different provider in place.
- [Kubernetes device plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/) — distinguish capacity, allocatable resources and actual hardware assignment.
- [Kubernetes local volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — verify node-local storage geometry and ownership before running workloads.

## Collaborative portal direction (planned)

A single cluster-hosted portal can unify the service catalog, health, developer work items, repository history, deployments and approved operational logs. Prefer self-hosted open-source observability (Prometheus, Grafana and Loki) with measured storage/retention limits. A permission-filtered search should never index private operator data into developer-visible results. Source-of-truth work items and code remain in their existing systems; the portal presents authorized links and source-backed snapshots. Use reviewable append-only change receipts instead of introducing a blockchain dependency. No live integration or role expansion is claimed; validate with synthetic role and stale-data controls first.

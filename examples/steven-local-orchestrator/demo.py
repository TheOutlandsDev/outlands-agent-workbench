"""Run a hardcoded synthetic task through two specialist fixtures and Steven."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import runpy
import sqlite3

R = runpy.run_path(str(Path(__file__).with_name("router.py")))
NOW = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
ID = "32c5d6ae-5af4-4c32-9b14-61c064909dad"
REGISTRY = {
    "schema": "local-route-registry-v1", "revision": "fixture-registry-v1", "routes": {
        "synthesis": {"kind": "local_text", "worker": "fixture-worker-a",
                      "model": "fixture-orchestrator:large", "model_digest": "sha256:" + "1" * 64},
        "checks": {"kind": "local_text", "worker": "fixture-worker-b",
                   "model": "fixture-specialist:small", "model_digest": "sha256:" + "2" * 64},
        "summary": {"kind": "local_text", "worker": "fixture-worker-b",
                    "model": "fixture-specialist:small", "model_digest": "sha256:" + "2" * 64},
    },
}
PROFILE = {
    "schema": "local-owner-profile-v1", "revision": "fixture-profile-v1", "registry_revision": REGISTRY["revision"],
    "roles": {
        "coordinator": {"route": "synthesis", "directive": "Synthesize the approved text and optional specialist notes."},
        "reviewer": {"route": "checks", "directive": "List omissions that could make the requested result incomplete."},
        "brief": {"route": "summary", "directive": "Suggest a short structure for the approved result."},
    },
}
TASK = {
    "schema": "local-text-task-v1", "task_id": ID, "profile_revision": PROFILE["revision"],
    "text": "A fictional museum is trying a quieter entry queue. Draft a short notice about trial hours, "
            "the accessibility desk, and one limitation. Use three paragraphs.",
    "specialists": ["reviewer", "brief"],
    "quality": {"paragraphs": 3, "phrases": ["trial hours", "accessibility desk", "limitation"]},
}


def approval(task=TASK, profile=PROFILE, registry=REGISTRY, start=NOW, end=NOW + timedelta(minutes=3)):
    stamp = lambda when: when.strftime("%Y-%m-%dT%H:%M:%SZ")
    return R["canonical"]({
        "schema": "local-text-approval-v1", "task_id": task["task_id"],
        "task_sha256": R["fingerprint"](task), "profile_sha256": R["fingerprint"](profile),
        "registry_sha256": R["fingerprint"](registry), "issued_utc": stamp(start), "expires_utc": stamp(end),
    })


def simulated_worker(request, deadline):
    displays = {
        "reviewer": "Check whether trial hours and the accessibility desk are both explicit.",
        "brief": "Keep the notice to three short paragraphs and state one limitation.",
        "coordinator": "Trial hours are 10 a.m. to noon this Saturday. Follow the signs for the quieter queue.\n\n"
                       "The accessibility desk can help visitors who need a different entry route.\n\n"
                       "One limitation: the trial covers the entrance only.",
    }
    identity = {key: request[key] for key in ("route", "worker", "model", "model_digest")}
    return identity | {"state": "completed", "text": displays[request["role"]], "usage": None}


def main():
    with closing(sqlite3.connect(":memory:")) as db:
        ledger = R["Ledger"](db)
        owner_records = {ID: approval()}
        router = R["Router"](R["canonical"](REGISTRY), R["canonical"](PROFILE), ledger,
                             owner_records.get, simulated_worker, now=lambda: NOW)
        task = R["canonical"](TASK)
        first = router.dispatch(task)
        duplicate = router.dispatch(task)
        print(json.dumps({"mode": "offline_fixture", "first": first, "replay": duplicate}, sort_keys=True))
        return 0 if first["state"] == "completed" and duplicate.get("reason") == "duplicate_task" else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Four fictional desktop turns and one replay, using the existing router ledger."""

from datetime import datetime, timedelta, timezone
import json
import sqlite3
from uuid import uuid4

from desktop import (
    APPROVAL_SCHEMA, TASK_SCHEMA, Adapter, FixtureApprovals, FixtureDesktop, Scene,
)
from router import Ledger, canonical, fingerprint

NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
REGISTRY = {"schema": "fictional-desktop-registry-v1", "revision": "fixture-registry",
            "hosts": {"fixture-controller": "fictional-editor", "fixture-worker-a": "fictional-editor",
                      "fixture-worker-b": "fictional-editor"}}
PROFILE = {"schema": "fictional-desktop-profile-v1", "revision": "fixture-profile",
           "registry_revision": REGISTRY["revision"]}


def fixture(db, **clocks):
    approvals = FixtureApprovals()
    desktop = FixtureDesktop(Scene("fixture-controller", "fictional-editor", "fictional-session"))
    adapter = Adapter(canonical(REGISTRY), canonical(PROFILE), approvals, Ledger(db), desktop,
                      **({"wall": lambda: NOW} | clocks))
    return adapter, approvals, desktop


def request(scene, action, **changes):
    window = scene.window if action in ("view", "graceful-close") else None
    return {"schema": TASK_SCHEMA, "task_id": str(uuid4()), "profile_revision": PROFILE["revision"],
            "host": scene.host, "app": scene.app, "action": action, "session": scene.session,
            "window": window, "snapshot_revision": scene.revision, "max_actions": 1} | changes


def owner_record(task, now=NOW, seconds=30):
    return canonical({
        "schema": APPROVAL_SCHEMA, "task_id": task["task_id"], "task_sha256": fingerprint(task),
        "profile_sha256": fingerprint(PROFILE), "registry_sha256": fingerprint(REGISTRY),
        "issued_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_utc": (now + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })


def main():
    with sqlite3.connect(":memory:", timeout=0) as db:
        adapter, approvals, desktop = fixture(db)
        for action in ("list", "launch", "view", "graceful-close"):
            task = request(desktop.observation(), action)
            approvals.put(task["task_id"], owner_record(task))
            result = adapter.run(canonical(task))
            print(json.dumps(result, sort_keys=True))
            if result["status"] != "completed":
                return 1
        replay = adapter.run(canonical(task))
        print(json.dumps(replay, sort_keys=True))
        return int(replay.get("reason") != "duplicate_task")


if __name__ == "__main__":
    raise SystemExit(main())

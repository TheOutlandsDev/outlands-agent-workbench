"""Versioned desktop approval adapter with an in-memory fictional desktop only."""

from dataclasses import dataclass, replace
from contextlib import contextmanager
from datetime import datetime, timedelta
from threading import Lock
import time

from router import (
    HEX, LABEL, UTC, Hold, Ledger, fingerprint, keys, matches, need, packet, task_id, utc,
)

ACTIONS = ("list", "launch", "view", "graceful-close")
TASK_SCHEMA = "local-desktop-task-v1"
APPROVAL_SCHEMA = "local-desktop-approval-v1"
LIFETIME = timedelta(seconds=60)
BUDGET_SECONDS = 2
SAFE_SCREEN = "Fictional sample document. All changes saved."


@contextmanager
def without_waiting(lock, reason):
    need(lock.acquire(blocking=False), reason)
    try:
        yield
    finally:
        lock.release()


def parse_task(raw, profile, registry):
    doc = keys(packet(raw), (
        "schema", "task_id", "profile_revision", "host", "app", "action",
        "session", "window", "snapshot_revision", "max_actions",
    ), "task_shape")
    need(doc["schema"] == TASK_SCHEMA and task_id(doc["task_id"])
         and doc["profile_revision"] == profile["revision"], "task_profile_binding")
    need(all(matches(LABEL, doc[field]) for field in ("host", "app", "session"))
         and (doc["window"] is None or matches(LABEL, doc["window"])), "target_shape")
    need(registry["hosts"].get(doc["host"]) == doc["app"], "target_not_enrolled")
    need(doc["action"] in ACTIONS and isinstance(doc["action"], str)
         and (doc["window"] is not None) == (doc["action"] in ("view", "graceful-close"))
         and type(doc["max_actions"]) is int and doc["max_actions"] == 1
         and type(doc["snapshot_revision"]) is int and 0 <= doc["snapshot_revision"] <= 10000,
         "action_scope")
    return doc


def verify_approval(raw, task, profile, registry, now):
    need(raw is not None, "approval_missing_or_revoked")
    approval = keys(packet(raw), (
        "schema", "task_id", "task_sha256", "profile_sha256", "registry_sha256",
        "issued_utc", "expires_utc",
    ), "approval_shape")
    need(approval["schema"] == APPROVAL_SCHEMA and approval["task_id"] == task["task_id"],
         "approval_binding")
    for name, value in (("task", task), ("profile", profile), ("registry", registry)):
        bound = approval[name + "_sha256"]
        need(matches(HEX, bound) and bound == fingerprint(value), "approval_binding")
    start, end = utc(approval["issued_utc"]), utc(approval["expires_utc"])
    need(start <= now < end and end - start <= LIFETIME, "approval_expired_or_future")


class FixtureApprovals:
    """Process-local owner fixture. Its lock serializes revocation and one fictional action."""

    def __init__(self):
        self.lock = Lock()
        self.records = {}

    def put(self, run_id, raw):
        with self.lock:
            need(run_id not in self.records, "approval_already_issued")
            self.records[run_id] = raw

    def revoke(self, run_id):
        with self.lock:
            self.records[run_id] = None


@dataclass(frozen=True)
class Scene:
    host: str
    app: str
    session: str
    revision: int = 0
    window: str | None = None
    foreground: bool = False
    active: bool = True
    unsaved: bool = False
    confirmation_prompt: bool = False
    screen: str | None = None


class FixtureDesktop:
    """No OS driver. The exact state check and the simulated action share one lock."""

    def __init__(self, scene):
        self.scene = scene
        self.lock = Lock()

    def observation(self):
        with self.lock:
            return self.scene

    def step(self, task, check_at_action):
        with without_waiting(self.lock, "desktop_busy"):
            scene = self.scene
            need(scene.active is True and (scene.host, scene.app, scene.session, scene.revision)
                 == (task["host"], task["app"], task["session"], task["snapshot_revision"]),
                 "session_or_snapshot_changed")
            need(scene.unsaved is False and scene.confirmation_prompt is False, "owner_attention_required")
            need((scene.window is None and scene.screen is None and scene.foreground is False)
                 or (matches(LABEL, scene.window) and scene.screen == SAFE_SCREEN),
                 "untrusted_or_unknown_screen")
            action = task["action"]
            if action in ("view", "graceful-close"):
                need(scene.window == task["window"] and scene.foreground is True,
                     "window_or_foreground_changed")
            if action in ("list", "launch"):
                need(scene.window is None, "window_already_present")
            if action in ("launch", "graceful-close"):
                need(scene.revision < 10000, "snapshot_revision_exhausted")

            # Revocation and time are rechecked immediately before even a read result.
            check_at_action()
            if action == "launch":
                self.scene = replace(scene, window=f"fixture-window-{scene.revision + 1}", foreground=True,
                                     screen=SAFE_SCREEN, revision=scene.revision + 1)
            elif action == "graceful-close":
                self.scene = replace(scene, window=None, foreground=False,
                                     screen=None, revision=scene.revision + 1)
            if action == "list":
                return {"approved_app_count": 1}
            if action == "view":
                return {"selected_window_verified": True}
            return {"fictional_window_present": self.scene.window is not None}


class Adapter:
    def __init__(self, registry_raw, profile_raw, approvals, ledger, desktop,
                 wall=lambda: datetime.now(UTC), mono=time.monotonic):
        self.registry = keys(packet(registry_raw), ("schema", "revision", "hosts"), "registry_shape")
        self.profile = keys(packet(profile_raw), ("schema", "revision", "registry_revision"), "profile_shape")
        need(self.registry["schema"] == "fictional-desktop-registry-v1"
             and self.profile["schema"] == "fictional-desktop-profile-v1"
             and matches(LABEL, self.registry["revision"]) and matches(LABEL, self.profile["revision"])
             and self.profile["registry_revision"] == self.registry["revision"], "profile_registry_binding")
        hosts = self.registry["hosts"]
        need(isinstance(hosts, dict) and 1 <= len(hosts) <= 3 and all(
            matches(LABEL, host) and matches(LABEL, app) for host, app in hosts.items()), "registry_hosts")
        need(type(approvals) is FixtureApprovals and type(desktop) is FixtureDesktop
             and type(ledger) is Ledger, "fixture_only")
        self.approvals, self.ledger, self.desktop = approvals, ledger, desktop
        self.wall, self.mono = wall, mono

    def run(self, raw):
        receipt = {"schema": "local-desktop-receipt-v1", "mode": "synthetic_only",
                   "status": "held", "attempted_actions": 0}
        claimed, action_started = False, False
        started = self.mono()
        try:
            task = parse_task(raw, self.profile, self.registry)
            run_id = task["task_id"]

            def require_current_approval():
                need(0 <= self.mono() - started < BUDGET_SECONDS, "time_budget")
                verify_approval(self.approvals.records.get(run_id), task, self.profile, self.registry, self.wall())

            with without_waiting(self.approvals.lock, "approval_store_busy"):
                require_current_approval()
            state, _ = self.ledger.claim(run_id)
            if state != "running":
                raise Hold("duplicate_task" if state == "duplicate" else "router_busy")
            claimed = True

            def before_action():
                nonlocal action_started
                require_current_approval()
                action_started = True

            with without_waiting(self.approvals.lock, "approval_store_busy"):
                result = self.desktop.step(task, before_action)
            need(0 <= self.mono() - started < BUDGET_SECONDS, "time_budget")
            self.ledger.finish(run_id, "completed", None)
            return receipt | {"status": "completed", "action": task["action"], "attempted_actions": 1} | result
        except Hold as error:
            reason = "action_outcome_uncertain" if action_started else str(error)
        except Exception:
            reason = "action_outcome_uncertain" if action_started else "adapter_unavailable"

        if claimed:
            try:
                self.ledger.finish(run_id, "held", reason)
            except Exception:
                reason = "ledger_outcome_uncertain"
        return receipt | {"reason": reason, "attempted_actions": int(action_started)}

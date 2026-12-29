"""Offline protocol for an owner-approved local specialist workflow."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
import sqlite3
import time
from uuid import UUID

UTC = timezone.utc
LABEL = re.compile(r"[a-z][a-z0-9-]{0,47}")
MODEL = re.compile(r"[a-z0-9][a-z0-9._:-]{0,63}")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
HEX = re.compile(r"[0-9a-f]{64}")
MAX_PACKET = 16384
MAX_TEXT = 4096
MAX_DIRECTIVE = 512
MAX_FRAGMENT = 1024
MAX_ANSWER = 2048
MAX_RUNS = 10000
APPROVAL_LIFETIME = timedelta(minutes=15)
SECONDS = 45


class Hold(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise Hold(reason)


def keys(value, fields, reason):
    need(isinstance(value, dict) and set(value) == set(fields), reason)
    return value


def packet(raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_PACKET, "packet_shape")

    def pairs(items):
        result = dict(items)
        need(len(result) == len(items), "duplicate_field")
        return result

    def bad(_):
        raise Hold("nonfinite_value")

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise Hold("packet_shape") from None


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")).encode("ascii")


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def matches(expr, value):
    return isinstance(value, str) and expr.fullmatch(value) is not None


def text(value, limit):
    return (isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip())
            and all(char.isprintable() or char in "\n\t" for char in value)
            and len(value.encode("utf-8")) <= limit)


def task_id(value):
    try:
        parsed = UUID(value)
    except (ValueError, TypeError, AttributeError):
        return False
    return parsed.version == 4 and str(parsed) == value


def route_config(raw_registry, raw_profile):
    registry = keys(packet(raw_registry), ("schema", "revision", "routes"), "registry_shape")
    profile = keys(packet(raw_profile), ("schema", "revision", "registry_revision", "roles"), "profile_shape")
    need(registry["schema"] == "local-route-registry-v1" and matches(LABEL, registry["revision"])
         and profile["schema"] == "local-owner-profile-v1" and matches(LABEL, profile["revision"])
         and profile["registry_revision"] == registry["revision"], "profile_registry_binding")
    routes, roles = registry["routes"], profile["roles"]
    need(isinstance(routes, dict) and 1 <= len(routes) <= 8 and isinstance(roles, dict)
         and 1 <= len(roles) <= 5 and "coordinator" in roles, "registry_size")
    for name, route in routes.items():
        keys(route, ("kind", "worker", "model", "model_digest"), "route_shape")
        need(matches(LABEL, name) and route["kind"] == "local_text" and matches(LABEL, route["worker"])
             and matches(MODEL, route["model"]) and matches(DIGEST, route["model_digest"]), "route_not_approved")
    for role, spec in roles.items():
        keys(spec, ("route", "directive"), "role_not_approved")
        need(matches(LABEL, role) and matches(LABEL, spec["route"]) and spec["route"] in routes
             and text(spec["directive"], MAX_DIRECTIVE), "role_not_approved")
    return registry, profile


def task_packet(raw, profile):
    doc = keys(packet(raw), ("schema", "task_id", "profile_revision", "text", "specialists", "quality"), "task_shape")
    roles = doc["specialists"]
    need(doc["schema"] == "local-text-task-v1" and task_id(doc["task_id"])
         and doc["profile_revision"] == profile["revision"] and text(doc["text"], MAX_TEXT), "task_not_approved")
    need(isinstance(roles, list) and len(roles) <= 2 and all(
        matches(LABEL, role) and role != "coordinator" and role in profile["roles"] for role in roles)
        and len(set(roles)) == len(roles), "specialists_not_approved")
    quality = keys(doc["quality"], ("paragraphs", "phrases"), "quality_shape")
    phrases = quality["phrases"]
    need((quality["paragraphs"] is None or (type(quality["paragraphs"]) is int and 1 <= quality["paragraphs"] <= 5))
         and isinstance(phrases, list) and len(phrases) <= 5 and all(
             text(phrase, 48) and "\n" not in phrase and "\t" not in phrase for phrase in phrases),
         "quality_shape")
    return doc


def utc(value):
    need(matches(re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"), value), "approval_clock")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise Hold("approval_clock") from None


def approve(record, task, profile, registry, now):
    fields = ("schema", "task_id", "task_sha256", "profile_sha256", "registry_sha256",
              "issued_utc", "expires_utc")
    approval = keys(packet(record), fields, "approval_shape")
    need(approval["schema"] == "local-text-approval-v1" and approval["task_id"] == task["task_id"],
         "approval_binding")
    for name, value in (("task", task), ("profile", profile), ("registry", registry)):
        bound = approval[name + "_sha256"]
        need(matches(HEX, bound) and bound == fingerprint(value), "approval_binding")
    issued, expires = utc(approval["issued_utc"]), utc(approval["expires_utc"])
    need(issued <= now < expires and expires - issued <= APPROVAL_LIFETIME, "approval_expired_or_future")
    return expires


class Ledger:
    """Task IDs and bounded outcomes only. A crashed reservation is never replayed."""

    def __init__(self, db):
        self.db = db
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, state TEXT NOT NULL "
                       "CHECK(state IN ('running','completed','held')), reason TEXT CHECK(length(reason) <= 64))")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_active ON runs(state) WHERE state='running'")

    def status(self, run_id):
        need(task_id(run_id), "task_id_shape")
        row = self.db.execute("SELECT state, reason FROM runs WHERE id=?", (run_id,)).fetchone()
        return {"state": row[0], "reason": row[1]} if row else {"state": "unknown", "reason": None}

    def claim(self, run_id):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            known = self.status(run_id)
            if known["state"] != "unknown":
                result = "duplicate", known["state"]
            else:
                need(self.db.execute("SELECT count(*) FROM runs").fetchone()[0] < MAX_RUNS, "ledger_full")
                busy = self.db.execute("SELECT EXISTS (SELECT 1 FROM runs WHERE state='running')").fetchone()[0]
                result = ("held", "router_busy") if busy else ("running", None)
                self.db.execute("INSERT INTO runs VALUES (?, ?, ?)", (run_id, *result))
            # Make the claim durable before any adapter is called.
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        return result

    def finish(self, run_id, state, reason):
        with self.db:
            cursor = self.db.execute("UPDATE runs SET state=?, reason=? WHERE id=? AND state='running'",
                                     (state, reason, run_id))
            need(cursor.rowcount == 1, "reservation_lost")


def usage(value):
    if value is None:
        return None
    data = keys(value, ("input", "output"), "worker_usage")
    need(all(count is None or (type(count) is int and 0 <= count <= 1000000) for count in data.values()),
         "worker_usage")
    return data.copy()


def quality(answer, contract):
    paragraphs = len([part for part in re.split(r"\n[ \t]*\n", answer) if part.strip()])
    hits = sum(re.search(r"(?<!\w)" + re.escape(phrase.casefold()) + r"(?!\w)", answer.casefold()) is not None
               for phrase in contract["phrases"])
    return {"paragraphs": paragraphs, "matched": hits, "requested": len(contract["phrases"]),
            "passed": (contract["paragraphs"] is None or paragraphs == contract["paragraphs"]) and
                      hits == len(contract["phrases"])}


class Router:
    def __init__(self, registry, profile, ledger, approvals, local_adapter, *,
                 now=lambda: datetime.now(UTC), monotonic=time.monotonic):
        self.registry, self.profile = route_config(registry, profile)
        self.ledger, self.approvals, self.local_adapter = ledger, approvals, local_adapter
        self.now, self.monotonic = now, monotonic

    def dispatch(self, raw):
        answer = None
        stage_notes = []
        checks = None
        run_id = None
        try:
            task = task_packet(raw, self.profile)
            run_id = task["task_id"]
            try:
                record = self.approvals(run_id)
            except Exception:
                raise Hold("approval_unavailable") from None
            need(isinstance(record, bytes), "owner_approval_required")
            expires = approve(record, task, self.profile, self.registry, self.now())
            claimed, prior = self.ledger.claim(run_id)
        except Hold as error:
            return {"task_id": run_id, "state": "held", "reason": str(error)}
        except Exception:
            return {"task_id": run_id, "state": "held", "reason": "approval_or_ledger_unavailable"}
        if claimed == "duplicate":
            return {"task_id": run_id, "state": "held", "reason": "duplicate_task", "prior_state": prior}
        if claimed == "held":
            return {"task_id": run_id, "state": "held", "reason": prior}

        context = []
        state, reason = "completed", None
        try:
            deadline = self.monotonic() + SECONDS
            for role in [*task["specialists"], "coordinator"]:
                need(self.monotonic() < deadline and self.now() < expires, "deadline")
                specialist = self.profile["roles"][role]
                route_id = specialist["route"]
                route = self.registry["routes"][route_id]
                limit = MAX_ANSWER if role == "coordinator" else MAX_FRAGMENT
                stage = {"role": role, "route": route_id, "model": route["model"], "state": "held",
                         "tokens": None, "elapsed_ms": None}
                stage_notes.append(stage)
                request = {
                    "task_id": run_id, "profile_revision": self.profile["revision"], "role": role,
                    "route": route_id, "worker": route["worker"], "model": route["model"],
                    "model_digest": route["model_digest"], "text": task["text"],
                    "role_directive": specialist["directive"],
                    "untrusted_context": [fragment.copy() for fragment in context],
                    "max_output_bytes": limit,
                }
                if role == "coordinator":
                    request["quality_constraints"] = {"paragraphs": task["quality"]["paragraphs"],
                                                      "phrases": list(task["quality"]["phrases"])}
                started = self.monotonic()
                remaining_approval = (expires - self.now()).total_seconds()
                need(started < deadline and remaining_approval > 0, "deadline")
                try:
                    response = self.local_adapter(request, min(deadline, started + remaining_approval))
                except TimeoutError:
                    raise Hold("worker_timeout") from None
                except OSError:
                    raise Hold("worker_unavailable") from None
                except Exception:
                    raise Hold("worker_error") from None
                finished = self.monotonic()
                need(started <= finished < deadline and self.now() < expires, "deadline")
                stage["elapsed_ms"] = int((finished - started) * 1000)
                response = keys(response, ("route", "worker", "model", "model_digest", "state", "text", "usage"),
                                "worker_response_shape")
                need(all(response[key] == expected for key, expected in (("route", route_id),
                    ("worker", route["worker"]), ("model", route["model"]), ("model_digest", route["model_digest"]))),
                    "worker_provenance")
                need(response["state"] in ("completed", "busy", "unavailable"), "worker_response_shape")
                if response["state"] != "completed":
                    need(response["text"] is None and response["usage"] is None, "worker_response_shape")
                    stage["state"] = response["state"]
                    raise Hold("worker_" + response["state"])
                need(text(response["text"], limit), "worker_text_bounds")
                stage["tokens"] = usage(response["usage"])
                stage["state"] = "completed"
                if role == "coordinator":
                    checks = quality(response["text"], task["quality"])
                    need(checks["passed"], "quality_review_required")
                    answer = response["text"]
                else:
                    context.append({"role": role, "text": response["text"]})
        except Hold as error:
            state, reason = "held", str(error)
        except Exception:
            state, reason = "held", "worker_error"
        try:
            self.ledger.finish(run_id, state, reason)
        except (sqlite3.Error, Hold):
            state, reason, answer = "held", "ledger_unavailable", None
        return {"task_id": run_id, "state": state, "reason": reason, "stages": stage_notes,
                "quality": checks, "text": answer}

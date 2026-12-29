"""Offline fixtures for approval, routing, at-most-once behavior and bounded receipts."""

from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import runpy
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

D = runpy.run_path(str(Path(__file__).with_name("demo.py")))
R = D["R"]
NOW, TASK, PROFILE, REGISTRY, ID = (D[key] for key in ("NOW", "TASK", "PROFILE", "REGISTRY", "ID"))
SECOND = "75f1481b-9061-4c66-ae8c-c32c93d6d92f"
encode, approve_fixture = R["canonical"], D["approval"]


class Workflow(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.ledger = R["Ledger"](self.db)
        self.worker = Mock(side_effect=D["simulated_worker"])

    def router(self, *, worker=None, profile=PROFILE, registry=REGISTRY, records=None,
               now=lambda: NOW, monotonic=lambda: 0):
        approval_lookup = {ID: approve_fixture()}.get if records is None else records
        actual = self.worker if worker is None else worker
        return R["Router"](encode(registry), encode(profile), self.ledger, approval_lookup, actual,
                           now=now, monotonic=monotonic)

    def test_exact_order_binding_quality_and_dedupe(self):
        router = self.router()
        result = router.dispatch(encode(TASK))
        self.assertEqual(result["state"], "completed")
        self.assertEqual(result["quality"], {"paragraphs": 3, "matched": 3, "requested": 3, "passed": True})
        requests = [call.args[0] for call in self.worker.call_args_list]
        self.assertEqual([item["role"] for item in requests], ["reviewer", "brief", "coordinator"])
        self.assertEqual([len(item["untrusted_context"]) for item in requests], [0, 1, 2])
        for item in requests:
            self.assertNotIn("tools", item)
            self.assertEqual(item["text"], TASK["text"])
            self.assertEqual(item["profile_revision"], PROFILE["revision"])
            self.assertEqual(item["role_directive"], PROFILE["roles"][item["role"]]["directive"])
        self.assertEqual(requests[-1]["quality_constraints"], TASK["quality"])
        self.assertTrue(all(stage["tokens"] is None for stage in result["stages"]))
        replay = router.dispatch(encode(TASK))
        self.assertEqual(replay["reason"], "duplicate_task")
        self.assertNotIn("text", replay)
        self.assertEqual(router.ledger.status(ID), {"state": "completed", "reason": None})
        self.assertEqual(self.worker.call_count, 3)
        self.assertEqual(self.db.execute("SELECT * FROM runs").fetchall(), [(ID, "completed", None)])

    def test_approval_cannot_be_reused_for_changed_text_routes_or_profile(self):
        edit = TASK | {"text": TASK["text"] + " Add a photograph."}
        ordered = TASK | {"specialists": list(reversed(TASK["specialists"]))}
        profile = deepcopy(PROFILE)
        profile["roles"]["brief"]["directive"] = "Alter the approved scope."
        registry = deepcopy(REGISTRY)
        registry["routes"]["checks"]["model_digest"] = "sha256:" + "9" * 64
        for router, task in ((self.router(), edit), (self.router(), ordered),
                             (self.router(profile=profile), TASK), (self.router(registry=registry), TASK),
                             (self.router(), TASK | {"quality": {"paragraphs": 1, "phrases": []}})):
            self.assertEqual(router.dispatch(encode(task))["reason"], "approval_binding")
        self.worker.assert_not_called()

    def test_no_self_approval_or_hosted_route(self):
        self.assertEqual(self.router(records=lambda _: None).dispatch(encode(TASK))["reason"],
                         "owner_approval_required")
        self.assertEqual(self.router().dispatch(encode(TASK | {"approved": True}))["reason"], "task_shape")
        registry = deepcopy(REGISTRY)
        registry["routes"]["synthesis"]["kind"] = "hosted"
        with self.assertRaisesRegex(ValueError, "route_not_approved"):
            self.router(registry=registry)
        self.worker.assert_not_called()

    def test_reject_duplicate_keys_extra_roles_and_bad_text(self):
        router = self.router()
        duplicate = encode(TASK).replace(b'"text":', b'"text":"other","text":')
        self.assertEqual(router.dispatch(duplicate)["reason"], "duplicate_field")
        for role_list in (["coordinator"], ["unknown"], ["brief", "brief"], ["brief", "reviewer", "extra"]):
            self.assertEqual(router.dispatch(encode(TASK | {"specialists": role_list}))["reason"],
                             "specialists_not_approved")
        for invalid in ("x" * 4097, "\0secret", "\u202e", ""):
            self.assertEqual(router.dispatch(encode(TASK | {"text": invalid}))["reason"], "task_not_approved")
        self.worker.assert_not_called()

    def test_approval_clock_requires_current_short_window(self):
        for issued, until in ((NOW - timedelta(minutes=2), NOW), (NOW + timedelta(seconds=1), NOW + timedelta(minutes=5)),
                              (NOW, NOW + timedelta(minutes=16))):
            token = approve_fixture(start=issued, end=until)
            held = self.router(records=lambda _: token).dispatch(encode(TASK))
            self.assertEqual(held["reason"], "approval_expired_or_future")
        self.worker.assert_not_called()

    def test_error_text_and_unavailable_route_have_no_fallback(self):
        unavailable = Mock(side_effect=OSError("synthetic private endpoint text"))
        router = self.router(worker=unavailable)
        result = router.dispatch(encode(TASK))
        self.assertEqual(result["reason"], "worker_unavailable")
        self.assertNotIn("endpoint", str(result))
        unavailable.assert_called_once()
        self.assertEqual(router.dispatch(encode(TASK))["reason"], "duplicate_task")
        unavailable.assert_called_once()

    def test_busy_worker_stops_before_synthesis(self):
        def busy(request, deadline):
            return D["simulated_worker"](request, deadline) | {"state": "busy", "text": None}
        request = Mock(side_effect=busy)
        routed = self.router(worker=request).dispatch(encode(TASK))
        self.assertEqual(routed["reason"], "worker_busy")
        self.assertEqual(routed["stages"][0]["state"], "busy")
        request.assert_called_once()

    def test_worker_provenance_and_tool_requests_fail_closed(self):
        for override, reason in (({"model_digest": "sha256:" + "a" * 64}, "worker_provenance"),
                                 ({"tool_calls": [{"command": "fixture"}]}, "worker_response_shape"),
                                 ({"text": "x" * 1025}, "worker_text_bounds"),
                                 ({"usage": {"input": True, "output": None}}, "worker_usage")):
            with self.subTest(override=override), tempfile.TemporaryDirectory() as tmp:
                db = sqlite3.connect(Path(tmp) / "receipts.db")
                self.addCleanup(db.close)
                ledger = R["Ledger"](db)
                worker = Mock(side_effect=lambda request, deadline: D["simulated_worker"](request, deadline) | override)
                router = R["Router"](encode(REGISTRY), encode(PROFILE), ledger, lambda _: approve_fixture(),
                                     worker, now=lambda: NOW, monotonic=lambda: 0)
                self.assertEqual(router.dispatch(encode(TASK))["reason"], reason)
                worker.assert_called_once()

    def test_quality_omissions_hold_without_an_automatic_rewrite(self):
        def weak(request, deadline):
            out = D["simulated_worker"](request, deadline)
            return out if request["role"] != "coordinator" else out | {"text": "The trial hours are listed nearby."}
        worker = Mock(side_effect=weak)
        router = self.router(worker=worker)
        result = router.dispatch(encode(TASK))
        self.assertIsNone(result["text"])
        self.assertEqual(result["reason"], "quality_review_required")
        self.assertEqual(result["quality"], {"paragraphs": 1, "matched": 1, "requested": 3, "passed": False})
        self.assertEqual(worker.call_count, 3)

    def test_late_response_cannot_advance_to_next_specialist(self):
        ticker = [0]
        def late(request, deadline):
            self.assertEqual(deadline, 45)
            ticker[0] = 45
            return D["simulated_worker"](request, deadline)
        worker = Mock(side_effect=late)
        self.assertEqual(self.router(worker=worker, monotonic=lambda: ticker[0]).dispatch(encode(TASK))["reason"], "deadline")
        worker.assert_called_once()

    def test_reported_usage_is_per_stage_and_unknown_stays_null(self):
        def usage(request, deadline):
            result = D["simulated_worker"](request, deadline)
            if request["role"] == "reviewer":
                result["usage"] = {"input": 17, "output": None}
            return result
        receipt = self.router(worker=usage).dispatch(encode(TASK))
        self.assertEqual(receipt["stages"][0]["tokens"], {"input": 17, "output": None})
        self.assertTrue(all(stage["tokens"] is None for stage in receipt["stages"][1:]))

    def test_existing_claim_blocks_second_connection_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.db"
            one, two = sqlite3.connect(path), sqlite3.connect(path)
            self.addCleanup(one.close)
            self.addCleanup(two.close)
            second = TASK | {"task_id": SECOND}
            r1, r2 = R["Ledger"](one), R["Ledger"](two)
            calls = Mock(side_effect=D["simulated_worker"])
            shared = {ID: approve_fixture(), SECOND: approve_fixture(second)}.get
            r_b = R["Router"](encode(REGISTRY), encode(PROFILE), r2, shared, calls, now=lambda: NOW)
            self.assertEqual(r1.claim(ID), ("running", None))
            self.assertEqual(r_b.dispatch(encode(second))["reason"], "router_busy")
            r1.finish(ID, "held", "fixture_finished")
            self.assertEqual(r_b.dispatch(encode(second))["reason"], "duplicate_task")
            calls.assert_not_called()

    def test_ledger_cap_holds_before_another_dispatch(self):
        self.ledger.claim(SECOND)
        self.ledger.finish(SECOND, "completed", None)
        with patch.dict(R["Ledger"].claim.__globals__, {"MAX_RUNS": 1}):
            result = self.router().dispatch(encode(TASK))
        self.assertEqual(result["reason"], "ledger_full")
        self.assertEqual(self.ledger.status(ID)["state"], "unknown")
        self.worker.assert_not_called()


if __name__ == "__main__":
    unittest.main()

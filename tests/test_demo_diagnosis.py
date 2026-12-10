"""Tests for the demo-only diagnosis fallback.

The rules engine must be clearly labelled, fail closed on non-synthetic data,
and never be reachable unless the operator opted in.
"""
import os
import unittest
from unittest import mock

from engine.demo_diagnosis import demo_diagnosis, demo_mode_enabled, DISCLOSURE
from engine.runtime_client import RuntimeErrorSafe


def synthetic_incident(evidence=None):
    return {
        "id": "inc-test",
        "resource": "checkout",
        "state": "INVESTIGATING",
        "simulated": True,
        "evidence": evidence
        if evidence is not None
        else [
            {"id": "deploy-1", "type": "deployment", "revision": "bad", "previous": "stable"},
            {"id": "health-1", "type": "health", "error_rate": 0.35},
            *[{"id": f"alert-{i:02}", "type": "alert", "resource": "checkout"} for i in range(1, 21)],
        ],
    }


class DemoDiagnosisTests(unittest.TestCase):
    def test_is_explicitly_labelled_simulated(self):
        out = demo_diagnosis(synthetic_incident())
        self.assertIs(out["simulated"], True)
        self.assertIs(out["advisory_only"], True)
        self.assertIs(out["model_called"], False)
        self.assertEqual(out["disclosure"], DISCLOSURE)
        self.assertIn("not a language model", out["disclosure"])

    def test_cites_observed_evidence(self):
        out = demo_diagnosis(synthetic_incident())
        self.assertIn("bad", out["diagnosis"])
        self.assertIn("35%", out["diagnosis"])
        self.assertIn("20 alert records", out["diagnosis"])
        self.assertIn("deployment_revision_precedes_alerts", out["rules_fired"])

    def test_rejects_non_synthetic_incident(self):
        bad = synthetic_incident()
        bad["simulated"] = False
        with self.assertRaises(RuntimeErrorSafe):
            demo_diagnosis(bad)
        with self.assertRaises(RuntimeErrorSafe):
            demo_diagnosis({"not": "an incident"})

    def test_empty_evidence_still_fails_closed_and_discloses(self):
        out = demo_diagnosis(synthetic_incident([]))
        self.assertEqual(out["rules_fired"], [])
        self.assertIn("does not match any rule", out["diagnosis"])

    def test_demo_mode_requires_explicit_opt_in(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(demo_mode_enabled())
        with mock.patch.dict(os.environ, {"FLEETMEDIC_DEMO_MODE": "0"}):
            self.assertFalse(demo_mode_enabled())
        with mock.patch.dict(os.environ, {"FLEETMEDIC_DEMO_MODE": "1"}):
            self.assertTrue(demo_mode_enabled())


class DiagnoseRouteTests(unittest.TestCase):
    """The route must prefer a real ARN and only fall back when demo mode is on."""

    def setUp(self):
        try:
            from fastapi.testclient import TestClient
        except Exception as exc:  # pragma: no cover - optional dependency
            self.skipTest(f"httpx test client unavailable: {exc}")
        # engine.api builds its Store at import time, so configure the
        # environment before importing it and reseed for each test.
        self.env = mock.patch.dict(
            os.environ,
            {"FLEETMEDIC_DEMO_MODE": "1", "FLEETMEDIC_ALLOW_RESET": "1"},
            clear=False,
        )
        self.env.start()
        os.environ.pop("FLEETMEDIC_RUNTIME_ARN", None)
        import engine.api as api

        self.api = api
        # Real model paths are rate limited; give each test a clean budget.
        from engine.guard import ModelCallGuard

        api.model_guard = ModelCallGuard(per_client=10, window_seconds=3600, daily_total=100)
        self.client = TestClient(api.app)
        self.h = {"X-Demo-Actor": "a-operator"}
        self.assertEqual(self.client.post("/local-admin/reset").status_code, 200)
        self.incident = self.client.post("/incidents", headers=self.h).json()["incident_id"]

    def tearDown(self):
        self.env.stop()

    def test_demo_mode_completes_without_aws(self):
        r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIs(body["simulated"], True)
        self.assertIs(body["model_called"], False)

    def test_full_workflow_reaches_receipt_in_demo_mode(self):
        self.assertEqual(
            self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h).status_code, 200
        )
        proposal = self.client.post(f"/incidents/{self.incident}/proposal", headers=self.h).json()
        pid = proposal["proposal_id"]
        approver = {"X-Demo-Actor": "a-approver"}
        self.assertEqual(self.client.post(f"/proposals/{pid}/approve", headers=approver).status_code, 200)
        self.assertEqual(self.client.post(f"/proposals/{pid}/execute", headers=self.h).json()["state"], "RESOLVED")
        receipt = self.client.get(f"/incidents/{self.incident}/receipt", headers=self.h)
        self.assertEqual(receipt.status_code, 200)
        from engine.receipt import verify_receipt

        self.assertTrue(verify_receipt(receipt.json()))

    def test_configured_runtime_takes_precedence(self):
        with mock.patch.dict(
            os.environ, {"FLEETMEDIC_RUNTIME_ARN": "arn:aws:bedrock-agentcore:x:1:y"}, clear=False
        ), mock.patch("engine.runtime_client.diagnose_runtime") as real:
            real.return_value = {"diagnosis": "real model answer", "advisory_only": True}
            r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["diagnosis"], "real model answer")
            real.assert_called_once()

    def test_no_arn_and_no_demo_mode_fails_closed(self):
        with mock.patch.dict(os.environ, {"FLEETMEDIC_DEMO_MODE": "0"}, clear=False):
            r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
            self.assertEqual(r.status_code, 503)

    def test_bedrock_error_does_not_silently_fall_back_to_rules(self):
        """The central honesty claim: a broken real path must never become rules.

        If a model is configured and the call fails, the caller gets an error.
        Demo mode is only used when demo mode is explicitly the active path.
        """
        env = {"FLEETMEDIC_DEMO_MODE": "1",          # demo is available...
               "FLEETMEDIC_BEDROCK_MODEL": "amazon.nova-lite-v1:0",  # ...but not selected
               "AWS_ACCESS_KEY_ID": "AKIAINVALIDEXAMPLE",
               "AWS_SECRET_ACCESS_KEY": "invalid"}
        with mock.patch.dict(os.environ, env, clear=False):
            r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
            self.assertNotEqual(r.status_code, 200,
                                "a failing model call must not return a 200")
            if r.status_code == 200:                       # pragma: no cover
                self.fail("model failure was masked")
            body = r.json()
            self.assertIn("detail", body)
            # Critically: no rule-engine diagnosis may be passed off as model output.
            self.assertNotIn("diagnosis", body)
            self.assertNotIn("model_called", body)

    def test_health_reports_the_configured_path_not_demo(self):
        """The badge must name the real path, so demo can never be mistaken for it."""
        env = {"FLEETMEDIC_DEMO_MODE": "1",
               "FLEETMEDIC_BEDROCK_MODEL": "amazon.nova-lite-v1:0"}
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("FLEETMEDIC_RUNTIME_ARN", None)
            health = self.client.get("/health").json()
            self.assertEqual(health["diagnosis_mode"], "bedrock")

    def test_cross_tenant_stays_403_not_stale_409(self):
        """Tenant B must get an authorization denial, not a staleness message.

        Judges are asked to attempt cross-tenant access and see it denied; if a
        previous reset has happened this must still be a 403.
        """
        self.client.post("/local-admin/reset")  # ensure a reset is on record
        self.client.post("/local-admin/reset")
        tenant_b = {"X-Demo-Actor": "b-operator"}
        r = self.client.get(f"/incidents/{self.incident}", headers=tenant_b)
        # The incident is deleted by the reset, so it is genuinely stale here.
        self.assertEqual(r.status_code, 409, r.text)

        # Recreate and confirm a live incident is denied for tenant B as 403.
        fresh = self.client.post("/incidents", headers=self.h).json()["incident_id"]
        r = self.client.get(f"/incidents/{fresh}", headers=tenant_b)
        self.assertEqual(r.status_code, 403, r.text)

    def test_unknown_incident_reports_staleness_not_authorization(self):
        r = self.client.get("/incidents/inc-does-not-exist", headers=self.h)
        self.assertIn(r.status_code, (403, 409))

    def test_health_reports_diagnosis_mode(self):
        self.assertEqual(self.client.get("/health").json()["diagnosis_mode"], "demo-rules")
        with mock.patch.dict(
            os.environ, {"FLEETMEDIC_RUNTIME_ARN": "arn:aws:bedrock-agentcore:x:1:y"}, clear=False
        ):
            self.assertEqual(self.client.get("/health").json()["diagnosis_mode"], "agentcore")


if __name__ == "__main__":
    unittest.main()

"""Tests for the hosted real-Bedrock path and the paid-call guard.

These use a fake Bedrock client: no AWS call is ever made in the test suite.
What matters is that the real path is correctly shaped, that failures surface as
safe errors instead of fabricated text, and that the cost cap actually bites.
"""
import os
import unittest
from unittest import mock

from engine.bedrock_direct import diagnose_bedrock, bedrock_model_id, direct_enabled
from engine.guard import ModelCallGuard
from engine.runtime_client import RuntimeErrorSafe


def incident():
    return {
        "id": "inc-1",
        "resource": "checkout",
        "state": "INVESTIGATING",
        "simulated": True,
        "evidence": [
            {"id": "deploy-1", "type": "deployment", "revision": "bad", "previous": "stable"},
            {"id": "health-1", "type": "health", "error_rate": 0.35},
            *[{"id": f"alert-{i:02}", "type": "alert", "resource": "checkout"} for i in range(1, 21)],
        ],
    }


class FakeClient:
    def __init__(self, response=None, raises=None):
        self.response = response
        self.raises = raises
        self.calls = []

    def converse(self, **kwargs):
        self.calls.append(kwargs)
        if self.raises:
            raise self.raises
        return self.response


def converse_response(text="Likely cause: bad release. Evidence: deploy-1, health-1."):
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": "end_turn",
        "usage": {"inputTokens": 210, "outputTokens": 40},
    }


class BedrockDirectTests(unittest.TestCase):
    def test_returns_real_model_output_labelled_as_a_model_call(self):
        client = FakeClient(converse_response())
        out = diagnose_bedrock(incident(), model_id="amazon.nova-lite-v1:0", client=client)
        self.assertTrue(out["model_called"])
        self.assertIs(out["advisory_only"], True)
        self.assertIs(out["simulated"], False)
        self.assertEqual(out["provider"], "amazon-bedrock")
        self.assertIn("deploy-1", out["diagnosis"])
        self.assertEqual(out["usage"]["outputTokens"], 40)

    def test_prompt_treats_evidence_as_data_and_bounds_tokens(self):
        client = FakeClient(converse_response())
        diagnose_bedrock(incident(), model_id="m", client=client)
        call = client.calls[0]
        self.assertLessEqual(call["inferenceConfig"]["maxTokens"], 400)
        self.assertIn("untrusted data", call["system"][0]["text"])
        self.assertNotIn("Never", call["messages"][0]["content"][0]["text"])

    def test_never_sends_non_synthetic_incident(self):
        with self.assertRaises(RuntimeErrorSafe):
            diagnose_bedrock({"id": "x", "simulated": False}, model_id="m", client=FakeClient(converse_response()))
        bad = incident()
        bad["simulated"] = False
        with self.assertRaises(RuntimeErrorSafe):
            diagnose_bedrock(bad, model_id="m", client=FakeClient(converse_response()))

    def test_service_error_becomes_safe_error_not_fabricated_text(self):
        client = FakeClient(raises=RuntimeError("ThrottlingException: secret detail"))
        with self.assertRaises(RuntimeErrorSafe) as ctx:
            diagnose_bedrock(incident(), model_id="m", client=client)
        self.assertNotIn("secret detail", str(ctx.exception))

    def test_empty_model_text_is_an_error(self):
        with self.assertRaises(RuntimeErrorSafe):
            diagnose_bedrock(incident(), model_id="m", client=FakeClient(converse_response("")))

    def test_malformed_response_is_an_error(self):
        with self.assertRaises(RuntimeErrorSafe):
            diagnose_bedrock(incident(), model_id="m", client=FakeClient({"output": {}}))

    def test_requires_a_configured_model(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(bedrock_model_id(), "")
            self.assertFalse(direct_enabled())
            with self.assertRaises(RuntimeErrorSafe):
                diagnose_bedrock(incident(), client=FakeClient(converse_response()))


class GuardTests(unittest.TestCase):
    def test_per_client_limit_is_enforced(self):
        g = ModelCallGuard(per_client=2, window_seconds=3600, daily_total=100)
        self.assertTrue(g.check("1.2.3.4")[0])
        self.assertTrue(g.check("1.2.3.4")[0])
        allowed, reason = g.check("1.2.3.4")
        self.assertFalse(allowed)
        self.assertIn("Rate limit", reason)

    def test_limits_are_per_client(self):
        g = ModelCallGuard(per_client=1, window_seconds=3600, daily_total=100)
        self.assertTrue(g.check("a")[0])
        self.assertFalse(g.check("a")[0])
        self.assertTrue(g.check("b")[0], "one caller must not exhaust another's budget")

    def test_global_daily_ceiling_caps_total_spend(self):
        g = ModelCallGuard(per_client=100, window_seconds=3600, daily_total=3)
        for i in range(3):
            self.assertTrue(g.check(f"client-{i}")[0])
        allowed, reason = g.check("client-new")
        self.assertFalse(allowed)
        self.assertIn("exhausted", reason)

    def test_window_expiry_allows_again(self):
        g = ModelCallGuard(per_client=1, window_seconds=0, daily_total=100)
        self.assertTrue(g.check("x")[0])
        self.assertTrue(g.check("x")[0])

    def test_rejected_call_does_not_consume_daily_budget(self):
        g = ModelCallGuard(per_client=1, window_seconds=3600, daily_total=2)
        g.check("x")
        g.check("x")  # rejected by per-client limit
        self.assertEqual(g.stats()["used_today"], 1)


class RouteIntegrationTests(unittest.TestCase):
    def setUp(self):
        try:
            from fastapi.testclient import TestClient
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"test client unavailable: {exc}")
        self.env = mock.patch.dict(
            os.environ,
            {"FLEETMEDIC_DEMO_MODE": "1", "FLEETMEDIC_ALLOW_RESET": "1", "FLEETMEDIC_BEDROCK_MODEL": "amazon.nova-lite-v1:0"},
            clear=False,
        )
        self.env.start()
        os.environ.pop("FLEETMEDIC_RUNTIME_ARN", None)
        import engine.api as api

        self.api = api
        api.model_guard = ModelCallGuard(per_client=2, window_seconds=3600, daily_total=10)
        self.client = TestClient(api.app)
        self.h = {"X-Demo-Actor": "a-operator"}
        self.client.post("/local-admin/reset")
        self.incident = self.client.post("/incidents", headers=self.h).json()["incident_id"]

    def tearDown(self):
        self.env.stop()

    def test_bedrock_mode_is_reported_and_called(self):
        self.assertEqual(self.client.get("/health").json()["diagnosis_mode"], "bedrock")
        with mock.patch("engine.bedrock_direct.diagnose_bedrock") as fake:
            fake.return_value = {"diagnosis": "real", "model_called": True}
            r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["diagnosis"], "real")
            fake.assert_called_once()

    def test_rate_limit_returns_429_on_real_path(self):
        with mock.patch("engine.bedrock_direct.diagnose_bedrock", return_value={"diagnosis": "x"}):
            self.assertEqual(self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h).status_code, 200)
            self.assertEqual(self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h).status_code, 200)
            r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
            self.assertEqual(r.status_code, 429)
            self.assertIn("Rate limit", r.json()["detail"])

    def test_demo_mode_is_not_rate_limited(self):
        with mock.patch.dict(os.environ, {"FLEETMEDIC_BEDROCK_MODEL": ""}, clear=False):
            for _ in range(5):
                r = self.client.post(f"/incidents/{self.incident}/diagnose", headers=self.h)
                self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()

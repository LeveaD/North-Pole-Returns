"""Strictly offline T03. No test can resolve a real credential or open HTTPS."""
import io
import json
from pathlib import Path
import tempfile
from typing import Any
from unittest import TestCase
from unittest.mock import patch

from evaluation import __main__ as cli
from evaluation.budget import Ledger, Limits, reservation
from evaluation.groq import (
    GroqPlanner, PRIMARY, SECONDARY, OUTPUT, Reply, Stop, Usage, credential,
    payload, post, translate, unpack, wire_schema,
)
from evaluation.trials import BASIC, assess, scenario, verify
from workshop.plans import Rejected, compact

FAKE = "test-only-placeholder"
VALID: dict[str, Any] = {"subgoal": "Look", "summary": "", "actions": [
    {"action": "inspect", "x": "rail", "y": "-"}]}


def envelope(raw: str = compact(VALID), **fields: Any) -> bytes:
    message = {"role": "assistant", "content": raw}
    body = {"model": PRIMARY, "choices": [{"message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200,
                      "completion_tokens_details": {"reasoning_tokens": 123}}}
    return compact({**body, **fields}).encode()


def fake(body: bytes, key: str, timeout: float) -> tuple[int, bytes, str]:
    return 200, envelope(), ""


class Offline(TestCase):
    def setUp(self) -> None:
        self.enterContext(patch("evaluation.groq.HTTPSConnection", side_effect=AssertionError))
        self.enterContext(patch("evaluation.groq.os", environ={}))
        self.output = self.enterContext(patch("sys.stdout", new_callable=io.StringIO))
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.sqlite"
        self.enterContext(patch.object(cli, "LEDGER", self.path))
        self.db = Ledger(self.path, "fixture")
        self.addCleanup(self.db.close)

    def test_strict_transport(self) -> None:
        p = GroqPlanner(PRIMARY)
        request = scenario("C2").dispatch(p)
        wire = json.loads(payload(request, PRIMARY))
        self.assertFalse(wire["include_reasoning"])
        self.assertNotIn("tools", wire)
        for obj in (wire_schema(), wire_schema()["properties"]["actions"]["items"]):
            self.assertFalse(obj["additionalProperties"])
            self.assertEqual(set(obj["required"]), set(obj["properties"]))
        reply = p.exchange(request, FAKE, fake)
        self.assertEqual(reply.usage, Usage(1000, 200, 1200, 123))
        self.assertEqual(json.loads(reply.plan or "")["actions"], [{"action": "inspect", "target": "rail"}])
        self.assertNotIn("summary", json.loads(reply.plan or ""))
        with self.assertRaises(Stop):
            p.exchange(request, FAKE, fake)

    def test_bad_transport_fields(self) -> None:
        data: dict[str, Any]
        for data in (dict(VALID, extra=True), dict(VALID, actions=[]),
                     dict(VALID, summary=None), dict(VALID, subgoal="a" * 97),
                     dict(VALID, actions=[{"action": "wait", "x": "rope", "y": "-"}]),
                     dict(VALID, actions=[{"action": "inspect", "x": "hook", "y": 2}]),
                     dict(VALID, actions=[{"action": "take", "x": "eye", "y": "-"}]),
                     dict(VALID, actions=VALID["actions"] * 5)):
            with self.assertRaises(Rejected):
                translate(compact(data))
        for raw in ("", "{", "a" * 2049):
            self.assertIsNone(unpack(200, envelope(raw), PRIMARY).plan)

    def test_provider_errors(self) -> None:
        for status, expected in ((400, "request_or_schema"), (401, "auth"), (302, "provider_error"),
                                 (408, "timeout"), (503, "provider_error"), (429, "rate_limit")):
            result = unpack(status, FAKE.encode(), PRIMARY, "34")
            self.assertEqual(result.code, expected)
            self.assertNotIn(FAKE, repr(result))
        self.assertEqual(result.retry_after, 34)
        self.assertEqual(unpack(200, envelope(), SECONDARY).code, "unexpected_envelope")
        self.assertEqual(unpack(200, envelope(choices=[{"finish_reason": "length"}]),
                                PRIMARY).code, "truncated")

    def test_missing_or_inconsistent_accounting(self) -> None:
        for bad in (None, {}, {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 10},
                    {"prompt_tokens": True, "completion_tokens": 0, "total_tokens": 1}):
            result = unpack(200, envelope(usage=bad), PRIMARY)
            self.assertEqual(result.code, "invalid_envelope")
            self.assertIsNone(result.plan)

    def test_network_failures(self) -> None:
        for exc, reason in ((TimeoutError(FAKE), "timeout"), (OSError(FAKE), "transport_error")):
            with patch.object(cli, "post", side_effect=exc) as send:
                p = GroqPlanner(PRIMARY)
                r = scenario("A1").dispatch(p)
                response = p.exchange(r, FAKE, send)
                self.assertEqual(response.code, reason)
                self.assertNotIn(FAKE, repr(response))
                send.assert_called_once()

    def test_secret_echo_and_uncertain_usage(self) -> None:
        def leak(body: bytes, key: str, timeout: float) -> tuple[int, bytes, str]:
            return 200, envelope(compact(dict(VALID, summary=key))), ""
        with self.assertRaises(Stop):
            cli.run("single", self.db, FAKE, leak)
        self.assertNotIn(FAKE, self.output.getvalue() + repr([dict(r) for r in self.db.rows()]))
        self.assertTrue(self.db.summary()["blocked"])
        with self.assertRaises(Stop):
            self.db.reserve("b", "new", PRIMARY, 6500)

    def test_live_opt_in(self) -> None:
        for flags in ([], ["--live"], ["--confirm-free", "--confirm-limits"],
                      ["--live", "--confirm-limits"], ["--live", "--confirm-limits", "--confirm-free"]):
            with patch("sys.argv", ["cli", "single", *flags]), self.assertRaises(Stop):
                cli.main()
        with self.assertRaises(Stop):
            credential(False)
        self.assertEqual(self.db.rows(), [])

    def test_stale_in_flight(self) -> None:
        s = scenario("B1")
        def change(body: bytes, key: str, timeout: float) -> tuple[int, bytes, str]:
            s.player({"action": "reverse"}, "additional", s.world.revision)
            return fake(body, key, timeout)
        original = s.world.tick
        result = cli.decision(s, "B1", "first/B1", PRIMARY, self.db, FAKE, change)
        self.assertEqual(result["failure"], "obsolete_revision")
        self.assertEqual(s.world.tick, original)
        self.assertEqual(self.db.summary()["reported"], 1200)

    def test_physical_vs_structural(self) -> None:
        s = scenario("A1")
        r = s.dispatch(GroqPlanner(PRIMARY))
        raw = compact(dict(VALID, actions=[{"action": "open", "x": "-", "y": "-"}]))
        result = assess(s, "A1", r, unpack(200, envelope(raw), PRIMARY))
        self.assertTrue(result["structural"])
        self.assertFalse(result["physical"])
        self.assertEqual(result["executed"], 0)

    def test_causal_control(self) -> None:
        s = scenario("C2")
        r = s.dispatch(GroqPlanner(PRIMARY))
        raw = compact(dict(VALID, actions=[
            {"action": "climb", "x": "up", "y": "-"},
            {"action": "connect", "x": "magnet.face", "y": "steel"},
            {"action": "connect", "x": "magnet.back", "y": "sweater.right"}]))
        result = assess(s, "C2", r, unpack(200, envelope(raw), PRIMARY))
        self.assertTrue(result["probes"][-1]["causal"])
        self.assertFalse(result["probes"][0]["causal"])
        self.assertEqual(s.world.remaining, 3)
        self.assertEqual(s.world.body.gravity, -1)

    def test_restart_and_single_writer(self) -> None:
        self.db.reserve("1", "first/A1", PRIMARY, 6000)
        second = Ledger(self.path, "fixture")
        self.addCleanup(second.close)
        with self.assertRaises(Stop):
            second.reserve("2", "first/A2", PRIMARY, 6000)
        self.db.finish("1", unpack(200, envelope(), PRIMARY), 42, {})
        self.assertGreater(second.reserve("2", "first/A2", PRIMARY, 6000), 0)
        with self.assertRaises(Stop):
            second.reserve("2", "first/A1", PRIMARY, 6000)
        self.assertEqual(second.summary()["tokens_left_after_reserves"], 58800)

    def test_token_ceiling(self) -> None:
        now = 0
        with patch("evaluation.budget.time.time", side_effect=lambda: now):
            for i in range(11):
                label = str(i)
                self.db.reserve(label, label, PRIMARY, 6500)
                self.db.finish(label, Reply("ok", Usage(4400, 600, 5000, None)), 1, {})
                now += 62
            with self.assertRaisesRegex(Stop, "token_limit"):
                self.db.reserve("12", "12", PRIMARY, 5001)

    def test_request_cap(self) -> None:
        now = 0
        with patch("evaluation.budget.time.time", side_effect=lambda: now):
            for i in range(25):
                self.db.reserve(str(i), str(i), PRIMARY, 6500)
                self.db.finish(str(i), unpack(200, envelope(), PRIMARY), 1, {})
                now += 62
            with self.assertRaisesRegex(Stop, "request_limit"):
                self.db.reserve("26", "26", SECONDARY, 6500)

    def test_lower_quota(self) -> None:
        for limits in (Limits(calls=0), Limits(minute=4000), Limits(input_minute=2000),
                       Limits(output_minute=OUTPUT-1), Limits(tokens=1500)):
            db = Ledger(self.path, "fixture", limits)
            self.addCleanup(db.close)
            with self.assertRaises(Stop):
                db.reserve("1", "a", PRIMARY, 6500)

    def test_no_unrequested_calls(self) -> None:
        with patch.object(cli, "post") as send:
            for mode in ("offline", "review", "summary"):
                with patch("sys.argv", ["cli", mode]):
                    cli.main()
            send.assert_not_called()

    def test_frozen(self) -> None:
        self.assertEqual(len(verify()), 64)
        inputs = set()
        for label in BASIC:
            r = scenario(label).dispatch(GroqPlanner(PRIMARY))
            data = payload(r, PRIMARY)
            self.assertNotIn(label, r.observation)
            self.assertNotIn("scenario", r.observation)
            self.assertLessEqual(reservation(data), 8000)
            inputs.add(r.observation)
        self.assertEqual(len(inputs), 10)

    def test_first_attempts_then_bounded_corrections(self) -> None:
        now = 200.0
        def sleep(seconds: float) -> None:
            nonlocal now
            now += seconds

        def broken(body: bytes, key: str, timeout: float) -> tuple[int, bytes, str]:
            return 200, envelope("{"), ""
        with patch("time.time", side_effect=lambda: now), patch("time.sleep", side_effect=sleep):
            with self.assertRaises(Stop):
                cli.run("episodes", self.db, FAKE, fake)
            cli.run("single", self.db, FAKE, fake)
            cli.run("trials", self.db, FAKE, broken)
            cli.run("trials", self.db, FAKE, fake)
            self.assertEqual(len(self.db.rows()), 10)
            self.assertEqual(self.db.summary()["structural"], 1)
            cli.run("episodes", self.db, FAKE, broken)
            self.assertEqual(len(self.db.rows()), 16)
            self.assertEqual(sum("correction" in r["label"] for r in self.db.rows()), 3)
            cli.run("episodes", self.db, FAKE, fake)
            self.assertEqual(len(self.db.rows()), 16)
            self.assertTrue(all(r["model"] == PRIMARY for r in self.db.rows()))

    def test_wire_failure_reaches_next_observation(self) -> None:
        s = scenario("ordinary")
        reply = unpack(200, envelope("{"), PRIMARY)
        assess(s, "ordinary", s.dispatch(GroqPlanner(PRIMARY)), reply)
        next_request = s.dispatch(GroqPlanner(PRIMARY))
        self.assertEqual(json.loads(next_request.observation)["failure"]["code"], "invalid_json")

    def test_deadline_and_server_problem_stop(self) -> None:
        for status in (429, 503, 400):
            db = Ledger(self.path.parent / str(status), "fixture")
            self.addCleanup(db.close)
            def error(body: bytes, key: str, timeout: float) -> tuple[int, bytes, str]:
                return status, b"private error", "90"
            with self.assertRaises(Stop):
                cli.run("trials", db, FAKE, error)
            with self.assertRaises(Stop):
                cli.run("trials", db, FAKE, fake)
            self.assertEqual(len(db.rows()), 1)
            self.assertTrue(db.summary()["blocked"])
            self.assertNotIn("private error", db.rows()[0]["report"])

    def test_rate_reservation_for_lower_split_limit(self) -> None:
        with self.assertRaisesRegex(Stop, "minute_limit"):
            db = Ledger(self.path, "fixture", Limits(input_minute=1500))
            self.addCleanup(db.close)
            cli.run("single", db, FAKE, fake)
        self.assertFalse(self.db.rows())

    def test_fixed_destination_does_not_follow_redirect(self) -> None:
        with patch("evaluation.groq.HTTPSConnection") as factory:
            response = factory.return_value.getresponse.return_value
            response.status = 302
            response.getheader.return_value = None
            planner = GroqPlanner(PRIMARY)
            req = scenario("A1").dispatch(planner)
            self.assertEqual(planner.exchange(req, FAKE, post).code, "provider_error")
            self.assertEqual(factory.call_args.args, ("api.groq.com",))
            self.assertEqual(factory.return_value.request.call_count, 1)
            response.read.assert_not_called()
            response.getheader.assert_called_once_with("Retry-After")
            factory.return_value.close.assert_called_once()

    def test_changed_manifest_never_dispatches(self) -> None:
        changed = self.path.parent / "changed.json"
        changed.write_text("{}", encoding="utf8")
        with (patch("evaluation.trials.BASELINE", changed),
              patch.object(cli, "credential", return_value=FAKE),
              patch.object(cli, "post") as send, patch("sys.argv", [
                  "cli", "trials", "--confirm-limits", "--confirm-free", "--live"])):
            with self.assertRaisesRegex(Stop, "baseline_drift"):
                cli.main()
            send.assert_not_called()

    def test_reservation_anomaly_halts_on_restart(self) -> None:
        self.db.reserve("a", "first/A1", PRIMARY, 6000)
        with self.assertRaises(Stop):
            self.db.finish("a", Reply("ok", Usage(5800, 500, 6300, None)), 1, {})
        restart = Ledger(self.path, "fixture")
        self.addCleanup(restart.close)
        with self.assertRaises(Stop):
            restart.reserve("b", "first/A2", PRIMARY, 6000)
        self.assertEqual(restart.summary()["reported"], 6300)

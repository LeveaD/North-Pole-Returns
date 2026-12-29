"""Second-pass checks using raw wire messages and alternate event orderings."""
from dataclasses import replace
from itertools import permutations
import json
from unittest import TestCase

from workshop.engine import World
from workshop.physics import Invalid
from workshop.plans import Rejected, compact, decode
from workshop.replay import checksum, replay
from workshop.session import Request, Session

LOOK = '{"actions":[{"action":"inspect","target":"rail"}],"subgoal":"Look"}'
MOVE = '{"actions":[{"action":"grip"},{"action":"climb","direction":"up"}],"subgoal":"Move"}'


class Transport:
    def submit(self, request: Request) -> None:
        pass


class Unavailable:
    def submit(self, request: Request) -> None:
        raise RuntimeError("untrusted upstream error")


class Challenges(TestCase):
    def test_failed_action_observation(self) -> None:
        s = Session()
        raw = '{"subgoal":"Move","actions":[{"action":"grip"},{"action":"climb","direction":"down"}]}'
        s.receive(s.dispatch(Transport()).ticket, raw)
        obs = json.loads(s.dispatch(Transport()).observation)
        self.assertEqual(obs["failure"]["code"], "rail_end")
        self.assertEqual(obs["failure"]["failed_action"], {"action": "climb", "direction": "down"})
        self.assertFalse(obs["grip"])

    def test_transport_failure(self) -> None:
        s = Session()
        for _ in range(2):
            with self.assertRaisesRegex(Invalid, "^planner_unavailable$"):
                s.dispatch(Unavailable())
        self.assertFalse(s.pending)
        self.assertEqual(s.paused, "retry_limit")
        self.assertEqual(s.world, World())

    def test_last_tick_unreachable(self) -> None:
        s = Session(World(tick=23))
        for _ in range(2):
            self.assertIsNotNone(s.receive(s.dispatch(Transport()).ticket, MOVE))
        self.assertFalse(s.needs_plan)
        self.assertEqual(s.world.tick, 23)
        self.assertEqual(s.world.status, "active")

    def test_all_orderings(self) -> None:
        for order in permutations(("reverse", "remove", "reply")):
            s = Session()
            request = s.dispatch(Transport())
            for event in order:
                if event == "reply":
                    s.receive(request.ticket, MOVE)
                elif event == "remove":
                    s.player({"action": event, "target": "hook"}, event, s.world.revision)
                else:
                    s.player({"action": event}, event, s.world.revision)
            self.assertFalse(s.active)
            self.assertEqual((s.world.tick, s.world.revision, s.world.remaining), (0, 2, 1))
            self.assertTrue(s.needs_plan)
            self.assertEqual(s.world, replay(s.recording()))

    def test_deadline_of_superseded_request(self) -> None:
        now = [0.0]
        s = Session(clock=lambda: now[0])
        stale = s.dispatch(Transport())
        s.player({"action": "reverse"}, "test", 0)
        now[0] = stale.deadline
        s.expire()
        fresh = s.dispatch(Transport())
        self.assertIsNotNone(s.receive(stale.ticket, LOOK))
        self.assertIsNone(s.receive(fresh.ticket, LOOK))
        self.assertEqual(s.advance().world.tick, 1)

    def test_non_gameplay_changes(self) -> None:
        results = []
        for delay in (0, 8):
            s = Session(World(owner=str(delay)), clock=lambda: float(delay))
            s.receive(s.dispatch(Transport()).ticket, LOOK)
            s.advance()
            results.append(checksum(replay(s.recording())))
        self.assertEqual(results[0], results[1])

    def test_adversarial_json(self) -> None:
        for raw in (LOOK.replace('"rail"', '"rail","target":"eye"'),
                    LOOK.replace('"rail"', 'NaN'), LOOK.replace('Look', '\\ud800'),
                    LOOK.replace('Look', '\\u0000'), LOOK.replace('Look', '   '),
                    LOOK + LOOK, compact({"subgoal": "a", "actions": [[]]})):
            with self.assertRaises(Rejected):
                decode(raw)

    def test_recheck_before_execution(self) -> None:
        s = Session()
        s.receive(s.dispatch(Transport()).ticket, MOVE)
        s.advance()
        # Fault injection: lost grip even though the revision did not change.
        s.world = replace(s.world, body=replace(s.world.body, grip=False))
        with self.assertRaisesRegex(Invalid, "no_grip"):
            s.advance()
        self.assertFalse(s.active)
        self.assertEqual(s.world.tick, 1)
        assert s.failure
        self.assertEqual(s.failure.action_number, 2)

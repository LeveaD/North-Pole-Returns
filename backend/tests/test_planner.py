import json
from dataclasses import replace
from unittest import TestCase

from workshop.engine import World
from workshop.observation import observe
from workshop.physics import Body, Invalid
from workshop.plans import Rejected, compact, decode
from workshop.replay import Applied, capture, checksum, replay
from workshop.session import Request, Session


def proposal(*actions: dict[str, str]) -> str:
    return compact({"subgoal": "Explore", "actions": actions})


GRIP = {"action": "grip"}
UP = {"action": "climb", "direction": "up"}
WAIT = {"action": "wait"}
FLIP = {"action": "reverse"}
TAKE = {"action": "take", "target": "rope"}
TIE = {"action": "connect", "a": "rope.a", "b": "sweater.left"}
REMOVE = {"action": "remove", "target": "rope"}
OPEN = {"action": "open"}


class Delayed:
    def __init__(self) -> None:
        self.sent: list[Request] = []

    def submit(self, request: Request) -> None:
        self.sent.append(request)


class BoundaryTests(TestCase):
    def setUp(self) -> None:
        self.time = 0.0
        self.s = Session(clock=lambda: self.time)
        self.fake = Delayed()

    def accept(self, *actions: dict[str, str]) -> None:
        r = self.s.dispatch(self.fake)
        self.assertIsNone(self.s.receive(r.ticket, proposal(*actions)))

    def test_single(self) -> None:
        self.accept(GRIP)
        self.assertFalse(self.s.world.body.grip)
        self.assertTrue(self.s.advance().world.body.grip)

    def test_sequential_dependencies(self) -> None:
        self.accept(TAKE, TIE, GRIP, UP)
        for tick in range(1, 5):
            self.assertEqual(self.s.advance().world.tick, tick)
        self.assertEqual(self.s.world.body.edges, (("rope.a", "sweater.left"),))

    def test_atomic_rejection_and_feedback(self) -> None:
        before = self.s.world
        r = self.s.dispatch(self.fake)
        f = self.s.receive(r.ticket, proposal(TAKE, TAKE, GRIP))
        assert f
        self.assertEqual((f.code, f.action_number), ("unavailable", 2))
        self.assertIs(before, self.s.world)
        self.assertFalse(self.s.entries or self.s.active)
        obs = json.loads(self.s.dispatch(self.fake).observation)
        self.assertEqual(obs["failure"], {"action_number": 2, "code": f.code, "failed_action": TAKE})

    def test_schema(self) -> None:
        for raw in ("", "{", "null", "[]", "NaN", "[" * 1500, "a" * 2049,
                    '{"subgoal":"x","subgoal":"y","actions":[{"action":"wait"}]}',
                    proposal(), proposal(*([WAIT] * 5)), proposal(FLIP),
                    proposal(dict(GRIP, hidden="x")), proposal(dict(TAKE, target="unknown")),
                    proposal(dict(UP, direction="side")), proposal(dict(TIE, b="face")),
                    compact({"actions": [WAIT], "subgoal": "x" * 97}),
                    compact({"actions": [WAIT], "subgoal": "x", "summary": "a" * 141}),
                    compact({"actions": [WAIT], "subgoal": "x", "reasoning": "x"}),
                    compact({"actions": [WAIT], "subgoal": "x", "summary": None}),
                    compact({"actions": [False], "subgoal": "x"}),
                    compact({"actions": [{"action": "take", "target": 3}], "subgoal": "x"})):
            with self.subTest(raw=raw[:60]), self.assertRaises(Rejected):
                decode(raw)

    def test_impossible_and_cycle(self) -> None:
        for actions, code in (
            ((TAKE, TIE, dict(TIE, a="rope.b", b="sweater.right")), "cycle"),
            ((dict(TAKE, target="hook"), dict(TIE, a="hook.clip", b="eye")), "out_of_reach"),
            ((TAKE, dict(TIE, b="rope.b")), "incompatible"),
        ):
            s = Session()
            failure = s.receive(s.dispatch(self.fake).ticket, proposal(*actions))
            assert failure
            self.assertEqual(failure.code, code)
            self.assertEqual(s.world, World())

    def test_two_flips_one_replan(self) -> None:
        r = self.s.dispatch(self.fake)
        self.s.player(FLIP, "a", 0)
        self.s.player(FLIP, "b", 1)
        self.assertTrue(self.s.player(FLIP, "a", 0).duplicate)
        with self.assertRaises(Invalid):
            self.s.advance()
        with self.assertRaises(Invalid):
            self.s.dispatch(self.fake)
        self.assertEqual((self.s.world.tick, self.s.world.revision, self.s.world.remaining), (0, 2, 1))
        failure = self.s.receive(r.ticket, proposal(GRIP))
        assert failure
        self.assertEqual(failure.code, "obsolete_revision")
        latest = self.s.dispatch(self.fake)
        self.assertEqual(json.loads(latest.observation)["revision"], 2)
        self.assertEqual(len(self.fake.sent), 2)
        self.assertIsNotNone(self.s.receive(r.ticket, proposal(WAIT)))
        self.assertIs(self.s.pending, latest)
        self.assertIsNone(self.s.receive(latest.ticket, proposal(GRIP)))

    def test_removal_during_wait(self) -> None:
        r = self.s.dispatch(self.fake)
        self.s.player(REMOVE, "r", 0)
        self.assertNotIn("rope", self.s.world.body.available)
        self.assertIsNotNone(self.s.receive(r.ticket, proposal(TAKE)))
        latest = self.s.dispatch(self.fake)
        self.assertNotIn("rope.a", json.loads(latest.observation)["ports"])
        self.assertIsNotNone(self.s.receive(latest.ticket, proposal(TAKE)))
        self.assertEqual(self.s.world.tick, 0)

    def test_interrupt_after_first_step(self) -> None:
        self.accept(TAKE, TIE)
        self.s.advance()
        self.s.player(REMOVE, "cut", 1)
        with self.assertRaises(Invalid):
            self.s.advance()
        self.assertFalse(self.s.world.body.edges)
        self.assertEqual(replay(self.s.recording()), self.s.world)

    def test_cross_world_reset_and_duplicate(self) -> None:
        old = self.s.dispatch(self.fake)
        other = Session(replace(World(), world_id="second"))
        other.dispatch(self.fake)
        self.assertIsNotNone(other.receive(old.ticket, proposal(GRIP)))
        self.s.reset(World())
        fresh = self.s.dispatch(self.fake)
        self.assertIsNotNone(self.s.receive(old.ticket, proposal(GRIP)))
        self.assertIsNone(self.s.receive(fresh.ticket, proposal(GRIP)))
        self.assertIsNotNone(self.s.receive(fresh.ticket, proposal(WAIT)))
        self.assertEqual(len(self.s.entries), 1)

    def test_timeout_and_retry(self) -> None:
        r = self.s.dispatch(self.fake)
        self.time = r.deadline
        self.assertIsNotNone(self.s.expire())
        new = self.s.dispatch(self.fake)
        self.assertIsNotNone(self.s.receive(r.ticket, proposal(WAIT)))
        self.time = new.deadline + 1
        self.assertIsNotNone(self.s.receive(new.ticket, proposal(GRIP)))
        self.assertEqual(self.s.paused, "retry_limit")
        self.assertEqual(self.s.world.tick, 0)

    def test_blocked(self) -> None:
        self.s.reset(World(body=Body(available=())))
        for _ in range(2):
            r = self.s.dispatch(self.fake)
            self.assertIsNotNone(self.s.receive(r.ticket, proposal(TAKE)))
        self.assertEqual(self.s.paused, "retry_limit")
        with self.assertRaises(Invalid):
            self.s.dispatch(self.fake)
        self.assertFalse(self.s.active)

    def test_request_limit(self) -> None:
        s = Session(limit=1)
        r = s.dispatch(self.fake)
        s.player(FLIP, "x", 0)
        s.receive(r.ticket, proposal(GRIP))
        s.player(FLIP, "y", 1)
        s.reset(World())
        self.assertEqual(s.paused, "request_limit")
        self.assertFalse(s.needs_plan)

    def test_no_progress(self) -> None:
        for _ in range(2):
            self.accept(WAIT)
            self.s.advance()
        self.assertEqual(self.s.paused, "no_progress")
        self.assertFalse(self.s.needs_plan)

    def test_final_tick_both_orders(self) -> None:
        w = World(body=Body(position=3, grip=True, dwell=True), tick=23)
        self.s.reset(w)
        self.accept(OPEN)
        self.s.player(FLIP, "flip", 0)
        self.assertEqual(self.s.world.tick, 23)
        self.assertEqual(self.s.world.body.position, 4)
        self.accept(WAIT)
        self.assertEqual(self.s.advance().world.status, "contained")
        self.s.reset(w)
        self.accept(OPEN)
        self.assertEqual(self.s.advance().world.status, "escaped")
        with self.assertRaises(Invalid):
            self.s.player(FLIP, "flip", 1)

    def test_replay_and_tampering(self) -> None:
        self.accept(GRIP, UP)
        self.s.advance()
        self.s.advance()
        self.s.player(FLIP, "a", 2)
        record = self.s.recording()
        for _ in range(2):
            self.assertEqual(checksum(replay(record)), record.final)
        last = record.entries[-1]
        assert isinstance(last, Applied)
        altered = record.entries[:-1] + (replace(last, command=compact(REMOVE)),)
        with self.assertRaisesRegex(Invalid, "trace_changed"):
            replay(replace(record, entries=altered))
        with self.assertRaisesRegex(Invalid, "outcome_changed"):
            replay(capture(record.initial, altered, self.s.world))
        with self.assertRaisesRegex(Invalid, "checksum_changed"):
            replay(replace(record, final="bad"))
        with self.assertRaisesRegex(Invalid, "rules_version"):
            replay(replace(record, initial=replace(record.initial, rules_version="other")))

    def test_observation_scope(self) -> None:
        self.s.reset(World(owner="private-owner", world_id="private-id", seed=912345))
        self.accept(GRIP, UP)
        self.s.advance()
        self.s.advance()
        self.s.player(FLIP, "private-command", 2)
        raw = observe(self.s.world, self.s.entries)
        self.assertNotIn("private", raw)
        self.assertNotIn("912345", raw)
        obs = json.loads(raw)
        self.assertEqual(obs["reversals_after_climb"], 1)
        self.assertTrue(obs["recent"][-1][-1]["impact"])
        self.assertEqual(obs["position"], 4)

    def test_loaded_equipment_replay(self) -> None:
        self.accept(dict(TAKE, target="magnet"), GRIP, UP, UP)
        while self.s.active:
            self.s.advance()
        self.accept(UP, dict(TIE, a="magnet.face", b="steel"),
                    dict(TIE, a="sweater.right", b="magnet.back"))
        while self.s.active:
            self.s.advance()
        held = self.s.player(FLIP, "flip", 7)
        self.assertEqual(held.event.motion.cause, "holding")
        dropped = self.s.player(dict(REMOVE, target="magnet"), "cut", 8)
        self.assertTrue(dropped.event.motion.impact)
        self.assertEqual(dropped.world.tick, 7)
        for _ in range(2):
            self.assertEqual(replay(self.s.recording()), dropped.world)

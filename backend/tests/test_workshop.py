"""T01 physical contracts. No network, planner or renderer."""
from dataclasses import asdict, replace
import json
from itertools import permutations, product
from unittest import TestCase

from workshop.challenge import ASCENT, SCENARIOS, TETHER, execute
from workshop.engine import World, intervene, step
from workshop.physics import Body, Invalid, Rules, support

FLIP = {"action": "reverse"}


def play(*lines: str, rules: Rules = Rules()) -> World:
    w = World(body=Body(rules=rules))
    for line in lines:
        w = execute(w, line).world
    return w


class WorkshopTests(TestCase):
    def test_escape(self) -> None:
        w = play(*ASCENT)
        with self.assertRaisesRegex(Invalid, "unstable"):
            execute(w, "open")
        done = play(*SCENARIOS["escape"])
        self.assertEqual((done.status, done.tick), ("escaped", 6))
        for command in ("reverse", "wait"):
            with self.assertRaisesRegex(Invalid, "finished"):
                execute(done, command)

    def test_free_fall_and_recovery(self) -> None:
        result = execute(play("grip", "climb up"), "reverse")
        self.assertTrue(result.event.motion.impact)
        self.assertTrue(result.event.interrupted)
        self.assertEqual(result.event.motion.distance, 3)
        self.assertFalse(result.world.body.grip)
        with self.assertRaisesRegex(Invalid, "no_grip"):
            execute(result.world, "climb down")
        self.assertEqual(play(*SCENARIOS["fall"], "grip", "climb down", "wait",
                              "open").status, "escaped")

    def test_same_snapshot_ablation(self) -> None:
        w = play(*TETHER)
        self.assertEqual(execute(w, "reverse").event.motion.distance, 0)
        for edge in w.body.edges:
            with self.subTest(edge=edge):
                reduced = tuple(e for e in w.body.edges if e != edge)
                cut = replace(w, body=replace(w.body, edges=reduced))
                self.assertEqual(execute(cut, "reverse").event.motion.distance, 1)
        self.assertEqual(play(*SCENARIOS["cut"]).body.position, 4)

    def test_remove_under_load(self) -> None:
        w = play(*TETHER, "reverse")
        cut = execute(w, "remove hook")
        self.assertEqual(cut.world.body.position, 4)
        self.assertEqual(cut.world.tick, w.tick)
        self.assertNotIn("hook", cut.world.body.inventory)

    def test_magnet(self) -> None:
        w = play(*SCENARIOS["magnet"])
        self.assertEqual(support(w.body).holding, ("steel",))
        self.assertEqual(execute(w, "reverse").world.body.position, 3)
        with self.assertRaisesRegex(Invalid, "incompatible"):
            play("take magnet", *ASCENT, "connect magnet.face eye")

    def test_slack_and_direction(self) -> None:
        for eye, reason in ((3, "slack"), (4, "wrong_direction")):
            w = play(*TETHER, rules=Rules(eye=eye))
            result = execute(w, "reverse")
            self.assertEqual(result.event.motion.cause, reason)
            self.assertEqual(result.world.body.position, 4)

    def test_break_on_load(self) -> None:
        for rules in (Rules(load=4), Rules(hook_limit=1), Rules(socket_limit=1)):
            w = play(*TETHER, rules=rules)
            self.assertEqual(len(w.body.edges), 3)
            result = execute(w, "reverse")
            self.assertEqual(result.event.motion.cause, "overload")
            self.assertTrue(result.event.motion.broken)
            self.assertEqual(result.world.body.position, 4)

    def test_reject_connections(self) -> None:
        for lines, reason in (
            (("take rope", "connect rope.a rope.b"), "incompatible"),
            (("take hook", "connect hook.clip eye"), "out_of_reach"),
            (("connect rope.a sweater.left",), "not_owned"),
            (("connect hidden sweater.left",), "unknown_port"),
            (("take rope", "connect rope.a sweater.left", "connect rope.b sweater.right"), "cycle"),
            ((*TETHER, "connect sweater.right rope.b"), "occupied"),
            ((*TETHER, "climb up"), "out_of_span"),
            ((*TETHER, "disconnect eye rope.b"), "missing_edge"),
            (("take magnet", *ASCENT[:3], "connect magnet.face steel",
              "connect magnet.back sweater.left"), "out_of_span"),
        ):
            with self.subTest(lines=lines), self.assertRaisesRegex(Invalid, reason):
                play(*lines)

    def test_duplicate_and_stale(self) -> None:
        a = intervene(World(), FLIP, "x", 0)
        b = intervene(a.world, FLIP, "y", 1)
        again = intervene(b.world, FLIP, "x", 0)
        self.assertTrue(again.duplicate)
        self.assertEqual(again.event, a.event)
        self.assertIs(again.world, b.world)
        self.assertEqual((b.world.revision, b.world.remaining, b.world.body.position), (2, 1, 0))
        with self.assertRaisesRegex(Invalid, "id_conflict"):
            intervene(b.world, {"action": "remove", "target": "hook"}, "x", 0)
        with self.assertRaisesRegex(Invalid, "stale"):
            intervene(b.world, FLIP, "z", 1)

    def test_budget(self) -> None:
        w = play("reverse", "reverse", "reverse")
        self.assertEqual((w.tick, w.revision, w.remaining), (0, 3, 0))
        for command in ("reverse", "remove rope"):
            with self.assertRaisesRegex(Invalid, "budget"):
                execute(w, command)

    def test_availability(self) -> None:
        for commands in (("take spring",), ("take rope", "take rope"),
                         ("remove rope", "take rope"), ("remove steel",),
                         (*ASCENT, "take hook"), ("inspect fake",)):
            with self.assertRaises(Invalid):
                play(*commands)
        self.assertEqual(execute(World(), "inspect rope").event.result, "available_at_floor")

    def test_atomic_invalid_actions(self) -> None:
        w = play(*TETHER)
        before = asdict(w)
        for bad in ({}, {"action": "wait", "admin": True}, {"action": "fly"},
                    {"action": "inspect"}, {"action": "connect", "a": None, "b": 1},
                    {"action": "climb", "direction": "east"}, {"action": "grip"},
                    {"action": "connect", "a": "eye", "b": "steEl"}):
            with self.assertRaises(Invalid):
                step(w, bad, w.revision)
            self.assertEqual(asdict(w), before)
        with self.assertRaises(Invalid):
            intervene(w, dict(FLIP, amount="5"), "a", w.revision)
        self.assertEqual(asdict(w), before)

    def test_final_tick(self) -> None:
        prefix = ("wait",) * 18 + ASCENT + ("wait",)
        self.assertEqual(play(*prefix, "open").status, "escaped")
        self.assertEqual(play(*prefix, "wait").status, "contained")
        self.assertEqual(play(*prefix, "reverse").status, "active")

    def test_pause(self) -> None:
        w = play(*ASCENT)
        with self.assertRaisesRegex(Invalid, "paused"):
            step(w, {"action": "wait"}, w.revision, paused=True)
        changed = intervene(w, FLIP, "pause", w.revision).world
        self.assertEqual((changed.tick, changed.body.position), (w.tick, 4))
        with self.assertRaisesRegex(Invalid, "stale"):
            step(changed, {"action": "wait"}, w.revision)

    def test_deterministic(self) -> None:
        for scenario in SCENARIOS.values():
            self.assertEqual(json.dumps(asdict(play(*scenario)), sort_keys=True),
                             json.dumps(asdict(play(*scenario)), sort_keys=True))


class IndependentChallenges(TestCase):
    def test_all_assembly_orders_and_both_gravity_signs(self) -> None:
        # At 3, only the anchor opposite the fall can take tension.
        edges = ("connect eye hook.clip", "connect rope.b hook.loop",
                 "connect sweater.right rope.a")
        for order, eye, upward, capacity in product(
                permutations(edges), (2, 3, 4), (False, True), (1, 2)):
            approach = ("reverse", "grip", "climb down") if not upward else ASCENT
            w = play("take hook", "take rope", *approach, *order,
                     rules=Rules(eye=eye, rope_limit=capacity))
            outcome = execute(w, "reverse")
            holds = capacity == 2 and eye == (2 if upward else 4)
            self.assertEqual(outcome.world.body.position, 3 if holds else (4 if upward else 0))
            self.assertEqual(outcome.event.motion.impact, not holds)

    def test_multiple_independent_paths(self) -> None:
        w = play("take magnet", *TETHER, "connect steel magnet.face",
                 "connect magnet.back sweater.right", rules=Rules(hook_limit=1))
        result = execute(w, "reverse")
        self.assertEqual(len(result.event.motion.broken), 1)
        self.assertEqual(support(result.world.body).holding, ("steel",))
        dropped = execute(result.world, "disconnect magnet.face steel")
        self.assertTrue(dropped.event.motion.impact)
        self.assertEqual(dropped.world.body.position, 4)

    def test_magnet_as_a_remote_tether_anchor(self) -> None:
        w = play("take magnet", "take rope", *ASCENT[:3], "connect magnet.face steel",
                 "connect rope.a magnet.back", "connect sweater.left rope.b")
        self.assertEqual(support(w.body).holding, ("steel",))
        self.assertEqual(execute(w, "reverse").world.body.position, 4)

    def test_reversal_does_not_grant_dwell(self) -> None:
        # A fresh arrival with a rope already attached gets no bonus tick.
        w = play("take hook", "take rope", *ASCENT[:3],
                 "connect hook.clip eye", "connect rope.a hook.loop",
                 "connect rope.b sweater.right", "climb up", "reverse")
        with self.assertRaisesRegex(Invalid, "unstable"):
            execute(w, "open")
        self.assertEqual(execute(execute(w, "wait").world, "open").world.status, "escaped")

    def test_duplicate_after_terminal_and_exhaustion(self) -> None:
        w = play("reverse", "reverse", "reverse", "wait", rules=Rules(ticks=1))
        retry = intervene(w, FLIP, "manual-0", 0)
        self.assertTrue(retry.duplicate)
        self.assertIs(retry.world, w)
        for bad_id in ("", "a" * 65, "a\nb"):
            with self.assertRaisesRegex(Invalid, "bad_id"):
                intervene(World(), FLIP, bad_id, 0)
        with self.assertRaises(Invalid):
            intervene(World(), FLIP, "z", False)

"""Offline engineering fixtures and manual console. No strategic decisions."""
import argparse
from collections.abc import Iterable

from .engine import ACTIONS, INTERVENTIONS, Transition, World, intervene, step
from .physics import Invalid, support

ASCENT = ("grip", "climb up", "climb up", "climb up")
TETHER = ("take rope", "take hook", *ASCENT, "connect hook.clip eye",
          "connect hook.loop rope.a", "connect rope.b sweater.left")
SCENARIOS = {
    "escape": (*ASCENT, "wait", "open"),
    "fall": (*ASCENT[:3], "reverse"),
    "tether": (*TETHER, "reverse"),
    "cut": (*TETHER, "remove hook", "reverse"),
    "magnet": ("take magnet", *ASCENT, "connect sweater.right magnet.back",
               "connect magnet.face steel", "reverse"),
    "timeout": ("wait",) * 24,
}


def execute(world: World, line: str) -> Transition:
    words = line.split()
    if not words:
        raise Invalid("empty")
    verb = words[0]
    fields = ACTIONS.get(verb, INTERVENTIONS.get(verb))
    if fields is None or len(words) != len(fields) + 1:
        raise Invalid("unknown_action_or_fields")
    command = dict(zip(("action", *fields), words, strict=True))
    if verb in INTERVENTIONS:
        return intervene(world, command, f"manual-{world.revision}", world.revision)
    return step(world, command, world.revision)


def describe(world: World) -> str:
    b = world.body
    edges = ",".join(f"{a}={z}" for a, z in b.edges)
    return (f"tick={world.tick}/{b.rules.ticks} rev={world.revision} "
            f"gravity={'up' if b.gravity == 1 else 'down'} pos={b.position} "
            f"grip={b.grip} support={support(b).state} remaining={world.remaining} "
            f"status={world.status} inventory={','.join(b.inventory) or '-'} "
            f"available={','.join(b.available) or '-'} edges={edges or '-'}")


def manual() -> Iterable[str]:
    print("inspect ID | take ID | grip | climb up/down | connect A B | "
          "disconnect A B | open | wait | reverse | remove ID | quit")
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            return
        if line == "quit":
            return
        yield line


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=[*SCENARIOS, "manual"], default="escape", nargs="?")
    name = parser.parse_args().scenario
    world = World()
    print("OFFLINE FIXTURE" if name != "manual" else "MANUAL", describe(world))
    for line in manual() if name == "manual" else SCENARIOS[name]:
        try:
            transition = execute(world, line)
        except Invalid as exc:
            if name != "manual":
                raise
            print(line, "rejected", exc, describe(world))
            continue
        world = transition.world
        event = transition.event
        m = event.motion
        print(f"{line} -> {event.result} {m.cause} distance={m.distance} "
              f"impact={m.impact} broken={m.broken}", describe(world))
        if world.status != "active":
            break


if __name__ == "__main__":
    main()

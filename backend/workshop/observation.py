"""Bounded observations from authoritative facts only."""
from dataclasses import asdict, dataclass
import json

from .engine import ACTIONS, World
from .physics import CEILING, FLOOR, HATCH, MATES, PORTS, Invalid, check_port, support
from .plans import compact
from .replay import Applied, Entry


@dataclass(frozen=True)
class Failure:
    code: str
    action_number: int | None = None
    failed_action: dict[str, str] | None = None


def observe(world: World, entries: tuple[Entry, ...] = (), failure: Failure | None = None) -> str:
    b = world.body
    ports = {p: spec.kind for p, spec in PORTS.items()
             if spec.owner in (*b.available, *b.inventory, "sweater", "eye", "steel")}
    reachable = []
    for port in ports:
        try:
            check_port(b, port)
        except Invalid:
            continue
        reachable.append(port)
    events = [e for e in entries if isinstance(e, Applied)]
    climb_reversals = sum(a.event.action == "climb" and z.event.action == "reverse"
                          for a, z in zip(events, events[1:]))
    recent = []
    for item in events[-4:]:
        ev = item.event
        recent.append([ev.revision, json.loads(item.command), ev.result, asdict(ev.motion)])
    load = support(b)
    return compact({
        "goal": "escape through hatch", "revision": world.revision,
        "ticks_left": b.rules.ticks - world.tick, "interventions_left": world.remaining,
        "gravity": "up" if b.gravity == 1 else "down", "position": b.position,
        "grip": b.grip, "hatch_dwell": b.dwell, "support": load.state,
        "holding": load.holding, "rail": [FLOOR, CEILING], "hatch": HATCH,
        "rules": asdict(b.rules), "floor_parts": b.available, "inventory": b.inventory,
        "can_take": b.available if b.position <= b.rules.reach else (),
        "ports": ports, "reachable_ports": reachable, "connections": b.edges,
        "compatible": sorted(sorted(pair) for pair in MATES), "actions": ACTIONS,
        "reversals_after_climb": climb_reversals,
        "recent": recent, "failure": asdict(failure) if failure else None,
    })

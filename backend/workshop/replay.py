"""Immutable per-session evidence. Re-simulate every action without a planner."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from .engine import Event, World, intervene, step
from .physics import Invalid
from .plans import Plan, compact, preflight


@dataclass(frozen=True)
class Decision:
    revision: int
    tick: int
    plan: Plan


@dataclass(frozen=True)
class Applied:
    command: str
    event: Event
    command_id: str | None = None  # player input only


Entry = Decision | Applied


def digest(value: object) -> str:
    return sha256(compact(value).encode()).hexdigest()


def checksum(world: World) -> str:
    state = asdict(world)
    for key in ("owner", "world_id", "receipts"):
        del state[key]
    return digest(state)


@dataclass(frozen=True)
class Recording:
    initial: World
    entries: tuple[Entry, ...]
    final: str
    trace: str


def capture(initial: World, entries: tuple[Entry, ...], world: World) -> Recording:
    return Recording(initial, entries, checksum(world),
                     digest([asdict(initial), [asdict(e) for e in entries]]))


def replay(record: Recording) -> World:
    world = record.initial
    if world.rules_version != World().rules_version:
        raise Invalid("rules_version")
    if capture(world, record.entries, world).trace != record.trace:
        raise Invalid("trace_changed")
    queue: tuple[str, ...] = ()
    for entry in record.entries:
        if isinstance(entry, Decision):
            if queue or (world.revision, world.tick) != (entry.revision, entry.tick):
                raise Invalid("decision_order")
            preflight(world, entry.plan)
            queue = entry.plan.actions
            continue
        data = json.loads(entry.command)
        if entry.command_id is not None:
            result = intervene(world, data, entry.command_id, world.revision)
            queue = ()
        else:
            if not queue or entry.command != queue[0]:
                raise Invalid("unexpected_action")
            result = step(world, data, world.revision)
            queue = queue[1:]
        if result.duplicate or result.event != entry.event:
            raise Invalid("outcome_changed")
        world = result.world
    if checksum(world) != record.final:
        raise Invalid("checksum_changed")
    return world

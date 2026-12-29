"""Pure one-command transitions. The caller serializes writes to each world."""
from dataclasses import dataclass, replace
import re
from typing import Literal, Mapping

from .physics import (
    Body, CEILING, FLOOR, HATCH, FIXED, PARTS, Invalid, Motion, anchor,
    check_geometry, edit, resolve, support,
)

ACTIONS = {
    "inspect": ("target",), "take": ("target",), "connect": ("a", "b"),
    "disconnect": ("a", "b"), "grip": (), "climb": ("direction",),
    "open": (), "wait": (),
}
INTERVENTIONS = {"reverse": (), "remove": ("target",)}


@dataclass(frozen=True)
class Event:
    action: str
    result: str
    tick: int
    revision: int
    motion: Motion
    interrupted: bool = False


@dataclass(frozen=True)
class Receipt:
    command_id: str
    expected: int
    target: str
    event: Event


@dataclass(frozen=True)
class World:
    body: Body = Body()
    tick: int = 0
    revision: int = 0
    remaining: int = 3
    status: Literal["active", "escaped", "contained"] = "active"
    receipts: tuple[Receipt, ...] = ()
    rules_version: str = "rail-1"
    seed: int = 0
    world_id: str = "local"
    owner: str = "offline"


@dataclass(frozen=True)
class Transition:
    world: World
    event: Event
    duplicate: bool = False


def validate(data: Mapping[str, object], verbs: dict[str, tuple[str, ...]]) -> dict[str, str]:
    if not isinstance(data, dict) or any(type(v) is not str for v in data.values()):
        raise Invalid("expected_string_fields")
    action = data.get("action")
    if action not in verbs or set(data) != {"action", *verbs[action]}:
        raise Invalid("unknown_action_or_fields")
    return dict(data)


def current(world: World, expected: int) -> None:
    if type(expected) is not int or expected != world.revision:
        raise Invalid("stale_revision")
    if world.status != "active":
        raise Invalid("finished")


def inspect(body: Body, name: str) -> str:
    if name in body.inventory:
        return "owned"
    if name in body.available:
        return "available_at_floor"
    if name in FIXED:
        return f"fixed_at_{anchor(body, name)}"
    if name in ("rail", "hatch", "sweater"):
        return {"rail": "climbable", "hatch": f"at_{HATCH}",
                "sweater": support(body).state}[name]
    raise Invalid("unavailable")


def step(world: World, data: Mapping[str, object], expected: int, *,
         paused: bool = False) -> Transition:
    current(world, expected)
    if paused:
        raise Invalid("paused")
    args = validate(data, ACTIONS)
    action = args["action"]
    body = world.body
    result = "ok"
    motion = Motion("still")
    if action == "inspect":
        result = inspect(body, args["target"])
    elif action == "take":
        part = args["target"]
        if part not in body.available:
            raise Invalid("unavailable")
        if body.position > body.rules.reach:
            raise Invalid("out_of_reach")
        body = replace(body, inventory=tuple(sorted((*body.inventory, part))),
                       available=tuple(p for p in body.available if p != part))
    elif action in ("connect", "disconnect"):
        body = edit(body, args["a"], args["b"], detach=action == "disconnect")
        body, motion = resolve(body)
    elif action == "grip":
        if body.grip:
            raise Invalid("already_gripping")
        body = replace(body, grip=True)
    elif action == "climb":
        if not body.grip:
            raise Invalid("no_grip")
        direction = args["direction"]
        if direction not in ("up", "down"):
            raise Invalid("bad_direction")
        position = body.position + (1 if direction == "up" else -1)
        if not FLOOR <= position <= CEILING:
            raise Invalid("rail_end")
        body = replace(body, position=position)
        check_geometry(body)
        motion = Motion("climb", 1)
    elif action == "open":
        if not (body.position == HATCH and body.dwell and (body.grip or support(body).holding)):
            raise Invalid("hatch_unstable")
    # Arrival alone does not satisfy a full stationary tick at the hatch.
    body = replace(body, dwell=body.position == world.body.position == HATCH)
    tick = world.tick + 1
    outcome = replace(world, body=body, revision=world.revision + 1, tick=tick,
                      status="escaped" if action == "open" else
                      "contained" if tick >= body.rules.ticks else "active")
    return Transition(outcome, Event(action, result, tick, outcome.revision, motion))


def intervene(world: World, data: Mapping[str, object], command_id: str,
              expected: int) -> Transition:
    args = validate(data, INTERVENTIONS)
    if type(command_id) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", command_id):
        raise Invalid("bad_id")
    if type(expected) is not int:
        raise Invalid("bad_revision")
    action = args["action"]
    target = args.get("target", "")
    for receipt in world.receipts:
        if receipt.command_id == command_id:
            if (receipt.expected, receipt.target, receipt.event.action) != (expected, target, action):
                raise Invalid("id_conflict")
            return Transition(world, receipt.event, duplicate=True)
    current(world, expected)
    if world.remaining <= 0:
        raise Invalid("budget_exhausted")
    body = world.body
    if action == "reverse":
        body = replace(body, gravity=1 if body.gravity == -1 else -1)
        body, motion = resolve(body, flip=True)
    else:
        if target not in PARTS or target not in body.available + body.inventory:
            raise Invalid("unavailable")
        body = replace(body, available=tuple(p for p in body.available if p != target),
                       inventory=tuple(p for p in body.inventory if p != target),
                       edges=tuple(e for e in body.edges
                                   if not any(p.startswith(target + ".") for p in e)))
        body, motion = resolve(body)
    event = Event(action, "ok", world.tick, world.revision + 1, motion, interrupted=True)
    record = Receipt(command_id, expected, target, event)
    return Transition(replace(world, body=body, revision=event.revision,
                              remaining=world.remaining - 1,
                              receipts=(*world.receipts, record)), event)

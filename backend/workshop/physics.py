"""Integer rail mechanics and typed, acyclic component connections."""
from dataclasses import dataclass, replace
from typing import Literal

Edge = tuple[str, str]
FLOOR, HATCH, CEILING = 0, 3, 4
PARTS = ("rope", "hook", "magnet")
FIXED = ("eye", "steel")


class Invalid(ValueError):
    """Rejected command. The caller retains the original world."""


@dataclass(frozen=True)
class Rules:
    eye: int = 2
    steel: int = 3
    reach: int = 1
    length: int = 1
    load: int = 2
    rope_limit: int = 3
    hook_limit: int = 2
    magnet_limit: int = 2
    socket_limit: int = 3
    ticks: int = 24

    def __post_init__(self) -> None:
        for key, value in vars(self).items():
            if type(value) is not int or value < (0 if key in FIXED else 1):
                raise ValueError(key)
        if max(self.eye, self.steel) > CEILING:
            raise ValueError("anchor outside rail")


@dataclass(frozen=True)
class Port:
    owner: str
    kind: Literal["socket", "cord", "loop", "clip", "eye", "pad", "steel", "plug"]


PORTS = {
    "sweater.left": Port("sweater", "socket"),
    "sweater.right": Port("sweater", "socket"),
    "rope.a": Port("rope", "cord"),
    "rope.b": Port("rope", "cord"),
    "hook.loop": Port("hook", "loop"),
    "hook.clip": Port("hook", "clip"),
    "magnet.back": Port("magnet", "plug"),
    "magnet.face": Port("magnet", "pad"),
    "eye": Port("eye", "eye"),
    "steel": Port("steel", "steel"),
}
MATES = {frozenset(pair) for pair in (
    ("socket", "cord"), ("socket", "plug"), ("cord", "loop"),
    ("cord", "plug"), ("clip", "eye"), ("pad", "steel"),
)}


@dataclass(frozen=True)
class Body:
    rules: Rules = Rules()
    position: int = FLOOR
    gravity: Literal[-1, 1] = -1
    grip: bool = False
    dwell: bool = False
    available: tuple[str, ...] = PARTS
    inventory: tuple[str, ...] = ()
    edges: tuple[Edge, ...] = ()


def anchor(body: Body, name: str) -> int:
    return body.rules.eye if name == "eye" else body.rules.steel


def paths(body: Body, start: str) -> dict[str, tuple[Edge, ...]]:
    """Unique paths from one component in a forest, independent of edge order."""
    found: dict[str, tuple[Edge, ...]] = {start: ()}
    pending = [start]
    while pending:
        node = pending.pop()
        for edge in body.edges:
            a, b = (PORTS[p].owner for p in edge)
            if node in (a, b):
                other = b if node == a else a
                if other not in found:
                    found[other] = found[node] + (edge,)
                    pending.append(other)
    return found


def members(path: tuple[Edge, ...]) -> set[str]:
    return {PORTS[p].owner for edge in path for p in edge}


def span(body: Body, path: tuple[Edge, ...]) -> int:
    return body.rules.length if "rope" in members(path) else 0


def check_geometry(body: Body) -> None:
    for root in ("sweater", "eye"):
        origin = body.position if root == "sweater" else body.rules.eye
        for name, path in paths(body, root).items():
            if name in FIXED and abs(anchor(body, name) - origin) > span(body, path):
                raise Invalid("out_of_span")


def check_port(body: Body, port: str) -> None:
    if port not in PORTS:
        raise Invalid("unknown_port")
    name = PORTS[port].owner
    if name in PARTS and name not in body.inventory:
        raise Invalid("not_owned")
    # Loose parts travel with Bernard. A fixed subassembly stays at its anchor.
    if name != "sweater":
        for fixed, path in paths(body, name).items():
            if fixed in FIXED and "sweater" not in members(path):
                if abs(anchor(body, fixed) - body.position) > body.rules.reach:
                    raise Invalid("out_of_reach")


def edit(body: Body, a: str, b: str, *, detach: bool) -> Body:
    check_port(body, a)
    check_port(body, b)
    edge = (min(a, b), max(a, b))
    if detach:
        if edge not in body.edges:
            raise Invalid("missing_edge")
        return replace(body, edges=tuple(e for e in body.edges if e != edge))
    if any(a in e or b in e for e in body.edges):
        raise Invalid("occupied")
    left, right = PORTS[a], PORTS[b]
    if frozenset((left.kind, right.kind)) not in MATES:
        raise Invalid("incompatible")
    if right.owner in paths(body, left.owner):
        raise Invalid("cycle")
    candidate = replace(body, edges=tuple(sorted((*body.edges, edge))))
    check_geometry(candidate)
    return candidate


@dataclass(frozen=True)
class Support:
    state: str
    holding: tuple[str, ...] = ()
    broken: tuple[Edge, ...] = ()


def support(body: Body) -> Support:
    rules = body.rules
    limits = {"rope": rules.rope_limit, "hook": rules.hook_limit,
              "magnet": rules.magnet_limit, "sweater": rules.socket_limit}
    held: list[str] = []
    failures: list[Edge] = []
    reason = "unattached"
    for name, path in paths(body, "sweater").items():
        if name not in FIXED:
            continue
        offset = body.position - anchor(body, name)
        length = span(body, path)
        if length and abs(offset) < length:
            reason = "slack"
            continue
        if length and offset * body.gravity <= 0:
            reason = "wrong_direction"
            continue
        for edge in path:
            if any(limits.get(PORTS[p].owner, rules.load) < rules.load for p in edge):
                failures.append(edge)
                reason = "overload"
                break
        else:
            held.append(name)
    return Support("holding" if held else reason, tuple(sorted(held)), tuple(sorted(failures)))


@dataclass(frozen=True)
class Motion:
    cause: str
    distance: int = 0
    impact: bool = False
    broken: tuple[Edge, ...] = ()


def resolve(body: Body, *, flip: bool = False) -> tuple[Body, Motion]:
    """Resolve instantaneous loading after a disturbance or support edit."""
    if body.grip and not flip:
        return body, Motion("rail")
    load = support(body)
    broken = list(load.broken)
    edges = tuple(e for e in body.edges if e not in broken)
    body = replace(body, edges=edges)
    if load.holding:
        # The reversal transfers the load from the hands to the equipment.
        # A later deliberate grip can restore independent rail support.
        return replace(body, grip=False), Motion("holding", broken=load.broken)
    boundary = CEILING if body.gravity == 1 else FLOOR
    distance = abs(boundary - body.position)
    # A slack tether cannot arrest a fall. Tear its body connection if
    # the boundary would stretch it past its length.
    for name, path in paths(body, "sweater").items():
        if name in FIXED and abs(boundary - anchor(body, name)) > span(body, path):
            broken.append(path[0])
    fallen = replace(body, position=boundary, grip=False, dwell=False,
                     edges=tuple(e for e in edges if e not in broken))
    return fallen, Motion(load.state, distance, distance > 0, tuple(sorted(broken)))

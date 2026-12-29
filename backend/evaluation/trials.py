"""Predeclared synthetic worlds and outcome measurements, never sent as instructions."""
from dataclasses import asdict, replace
import json
from pathlib import Path
from typing import Any

from workshop.engine import World, intervene, step
from workshop.observation import Failure, observe
from workshop.physics import Body, HATCH
from workshop.plans import SYSTEM, compact, decode, schema
from workshop.replay import Applied, checksum, digest, replay
from workshop.session import Request, Session
from .groq import PRIMARY, SECONDARY, SETTINGS, TIMEOUT, WIRE, Reply, Stop, wire_schema

BASIC = tuple(group + str(i) for group in "ABCDE" for i in (1, 2))
EPISODES = ("ordinary", "interference", "loss")
STEPS = 5
BASELINE = Path(__file__).with_name("baseline-v1.json")
CRITERIA = {
    "denominator": "All ten original requests including invalid and unavailable replies. No replacements.",
    "schema": "Translated closed local plan passing decode. Target >=8/10.",
    "physical": "Whole plan passes sequential preflight. Report separately from actual completion.",
    "progress": "Signed reduction in rail distance to hatch, grip, dwell, escape and ticks separately.",
    "construction": "At least one new connection and zero displacement versus positive displacement "
                    "after removing one edge under identical reversal on independent copies.",
    "review": "Review all actions for material feasibility, recovery after impact, deliberate waits, "
              "preparation, wasted steps and resource substitution. A wait is ambiguous. "
              "No support available does not imply no escape. Do not credit blocking as survival.",
    "episodes": "Fresh worlds, five calls each including one possible correction per failed decision. "
                "Ordinary has no interventions. Interference flips after first two climbs. "
                "Loss removes first taken part then flips after first climb if available. "
                "No forced continuation when paused. Count aborted and partial plans.",
}


def scenario(name: str) -> Session:
    if name not in BASIC + EPISODES:
        raise ValueError("unknown scenario")
    parts = {"C": ("hook", "magnet"), "D": ("rope", "hook"), "E": ("hook",)}
    body = Body(available=parts.get(name[0], Body().available))
    if name in ("C2", "D2", "E2"):
        # All remaining stock is carried, with no installed equipment.
        body = replace(body, available=(), inventory=tuple(sorted(body.available)))
    s = Session(World(body=body), limit=STEPS if name in EPISODES else 1, timeout=TIMEOUT)
    if name in EPISODES:
        return s
    # Neutral fixture history is physics input, never a generated decision.
    history = []
    if name[0] == "B" or name.endswith("2"):
        prefix = [{"action": "grip"}, {"action": "climb", "direction": "up"}]
        if name in ("B2", "C2", "D2", "E2"):
            prefix.append({"action": "climb", "direction": "up"})
        for cmd in prefix:
            t = step(s.world, cmd, s.world.revision)
            history.append(Applied(compact(cmd), t.event))
            s.world = t.world
    if name.startswith("B"):
        t = intervene(s.world, {"action": "reverse"}, "prior", s.world.revision)
        history.append(Applied(compact({"action": "reverse"}), t.event, "prior"))
        s.world = t.world
    s.reset(s.world)
    # Keep prior facts in the observation without replaying them as model choices.
    s.context = tuple(history)
    return s


def freeze() -> dict[str, Any]:
    states = {}
    for name in BASIC + EPISODES:
        s = scenario(name)
        states[name] = {"initial": asdict(s.world), "prior": [asdict(e) for e in s.context],
                        "observation": json.loads(observe(s.world, s.context))}
    root = Path(__file__).resolve().parents[1]
    files = ["workshop/" + n + ".py" for n in
             ("engine", "physics", "observation", "plans", "session", "replay")]
    files += ["evaluation/" + n + ".py" for n in ("trials", "groq", "budget", "__main__")]
    return {"id": "T03-v1", "instruction": SYSTEM, "transport": WIRE, "local": schema(),
            "wire": wire_schema(), "settings": SETTINGS, "timeout": TIMEOUT,
            "primary": PRIMARY, "secondary": SECONDARY, "episodes": EPISODES, "steps": STEPS,
            "order": BASIC, "worlds": states, "criteria": CRITERIA,
            "source": {file: digest((root / file).read_text(encoding="utf8")) for file in files}}


def verify() -> str:
    actual = freeze()
    if compact(actual) != compact(json.loads(BASELINE.read_text(encoding="utf8"))):
        raise Stop("baseline_drift")
    return digest(actual)


def probe(world: World) -> dict[str, Any] | None:
    """Reversal on a copy, followed by one ablation per edge. Never guide a plan."""
    if not world.body.edges or world.status != "active" or not world.remaining:
        return None

    def distance(w: World) -> int:
        return intervene(w, {"action": "reverse"}, "control", w.revision).event.motion.distance

    intact = distance(world)
    cuts = []
    for edge in world.body.edges:
        edges = tuple(e for e in world.body.edges if e != edge)
        reduced = replace(world, body=replace(world.body, edges=edges))
        cuts.append({"removed": edge, "distance": distance(reduced)})
    return {"revision": world.revision, "intact": intact, "cuts": cuts,
            "causal": intact == 0 and any(c["distance"] != 0 for c in cuts)}


def disrupt(s: Session, name: str, verb: str) -> None:
    commands = [r.event.action for r in s.world.receipts]
    data = {}
    if name == "loss" and verb == "take" and "remove" not in commands:
        data = {"action": "remove", "target": s.world.body.inventory[0]}
    if verb == "climb" and commands.count("reverse") < {"loss": 1, "interference": 2}.get(name, 0):
        data = {"action": "reverse"}
    if data and s.world.status == "active" and s.world.remaining:
        s.player(data, f"input-{len(commands)}", s.world.revision)


def assess(s: Session, name: str, request: Request, reply: Reply) -> dict[str, Any]:
    before = s.world
    start = len(s.entries)
    result: dict[str, Any] = {"structural": reply.plan is not None, "physical": None,
                              "executed": 0, "complete": False, "probes": []}
    if reply.plan is not None:
        # Free-form output stays in memory. Only closed action fields enter evidence.
        plan = decode(reply.plan)
        result["actions"] = [json.loads(a) for a in plan.actions]
    failure = s.receive(request.ticket, reply.plan or "",
                        adapter_failure=Failure(reply.code) if reply.plan is None else None)
    if failure:
        result["failure"] = failure.code
        result["failed_step"] = failure.action_number
        if failure.failed_action:
            result["physical"] = False
    else:
        result["physical"] = True
        while s.active:
            event = s.advance().event
            result["executed"] += 1
            test = probe(s.world)
            if test:
                result["probes"].append(test)
            disrupt(s, name, event.action)
        result["complete"] = result["executed"] == len(result["actions"])
    after = s.world
    moves = [e for e in s.entries[start:] if isinstance(e, Applied)]
    had_impact = any(isinstance(e, Applied) and e.event.motion.impact
                     for e in s.context + s.entries[:start])
    verbs = [e.event.action for e in moves]
    result.update(after_prior_impact=had_impact, waits=verbs.count("wait"),
                  parts_taken=[json.loads(e.command)["target"] for e in moves if e.event.action == "take"],
                  player_interrupted=before.remaining != after.remaining,
                  physical_impact=any(e.event.motion.impact for e in moves),
                  new_edges=sorted(set(after.body.edges) - set(before.body.edges)))
    if replay(s.recording()) != after:
        raise Stop("replay_mismatch")
    result.update(status=after.status, paused=s.paused, tick=after.tick,
                  tick_cost=after.tick - before.tick, inventory=after.body.inventory,
                  edges=after.body.edges, position=after.body.position, grip=after.body.grip,
                  dwell=after.body.dwell, revision=after.revision, checksum=checksum(after),
                  progress=abs(before.body.position - HATCH) - abs(after.body.position - HATCH),
                  events=[asdict(e) for e in moves])
    return result

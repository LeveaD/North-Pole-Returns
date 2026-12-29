"""Single-writer planner session. Queue callbacks on the same owner as player input."""
from collections import Counter
from dataclasses import dataclass
import json
from time import monotonic
from typing import Callable, Mapping, Protocol
from uuid import uuid4

from .engine import Transition, World, intervene, step
from .observation import Failure, observe
from .physics import Body, Invalid
from .plans import SYSTEM, Rejected, compact, decode, preflight, schema
from .replay import Applied, Decision, Entry, Recording, capture


@dataclass(frozen=True)
class Ticket:
    world_id: str
    epoch: str
    revision: int
    request_id: str


@dataclass(frozen=True)
class Request:
    ticket: Ticket
    instruction: str
    observation: str
    response_schema: str
    deadline: float


class Planner(Protocol):
    def submit(self, request: Request) -> None:
        """Enqueue without blocking. Return results to the session owner by ticket."""
        ...


class Session:
    """All public operations are serialized by the caller. No autonomous loops."""

    def __init__(self, world: World = World(), *, clock: Callable[[], float] = monotonic,
                 limit: int = 12, timeout: float = 12.0):
        if type(limit) is not int or not 1 <= limit <= 100 or not 0 < timeout <= 60:
            raise ValueError("invalid_limits")
        self.clock = clock
        self.timeout = timeout
        self.left = limit
        self.reset(world)

    def reset(self, world: World) -> None:
        # Request quota belongs to this session, even across world resets.
        self.initial = self.world = world
        self.epoch = uuid4().hex
        self.pending: Request | None = None
        self.active: tuple[str, ...] = ()
        self.action_number = 1
        self.expected = world.revision
        self.entries: tuple[Entry, ...] = ()
        self.context: tuple[Applied, ...] = ()
        self.failure: Failure | None = None
        self.failures = 0
        self.paused: str | None = None
        self.visits: Counter[Body] = Counter([world.body])
        self._check_limit()

    def _check_limit(self) -> None:
        if not self.left and not self.active and not self.pending and self.world.status == "active":
            self.paused = "request_limit"

    @property
    def needs_plan(self) -> bool:
        return (self.world.status == "active" and not self.active and not self.pending
                and self.paused is None)

    def dispatch(self, planner: Planner) -> Request:
        if not self.needs_plan:
            raise Invalid(self.paused or "not_ready")
        ticket = Ticket(self.world.world_id, self.epoch, self.world.revision, uuid4().hex)
        request = Request(ticket, SYSTEM, observe(self.world, self.context + self.entries, self.failure),
                          compact(schema()), self.clock() + self.timeout)
        self.pending = request
        self.left -= 1
        try:
            planner.submit(request)
        except Exception:
            self.pending = None
            self._reject(Failure("planner_unavailable"))
            raise Invalid("planner_unavailable") from None
        return request

    def _reject(self, failure: Failure) -> Failure:
        self.failure = failure
        self.failures += 1
        if self.failures >= 2:
            self.paused = "retry_limit"
        self._check_limit()
        return failure

    def _obsolete(self) -> Failure:
        self.failure = Failure("obsolete_revision")
        self._check_limit()
        return self.failure

    def expire(self) -> Failure | None:
        """Poll while waiting, including when no planner reply ever arrives."""
        if self.pending is None or self.clock() < self.pending.deadline:
            return None
        ticket = self.pending.ticket
        self.pending = None
        if ticket.revision != self.world.revision:
            return self._obsolete()
        return self._reject(Failure("timeout"))

    def receive(self, ticket: Ticket, raw: str, *,
                adapter_failure: Failure | None = None) -> Failure | None:
        if self.pending is None or self.pending.ticket != ticket:
            return Failure("unknown_or_duplicate")
        timeout = self.expire()
        if timeout:
            return timeout
        self.pending = None
        if self.world.revision != ticket.revision:
            return self._obsolete()
        if adapter_failure is not None:
            return self._reject(adapter_failure)
        try:
            plan = decode(raw)
        except Rejected as exc:
            return self._reject(Failure(str(exc), exc.index))
        try:
            preflight(self.world, plan)
        except Rejected as exc:
            # Only echo an action that passed the closed schema.
            failed = json.loads(plan.actions[exc.index - 1]) if exc.index else None
            return self._reject(Failure(str(exc), exc.index, failed))
        self.entries += (Decision(ticket.revision, self.world.tick, plan),)
        self.expected = ticket.revision
        self.active = plan.actions
        self.action_number = 1
        self.failure = None
        self.failures = 0
        return None

    def advance(self) -> Transition:
        if not self.active:
            raise Invalid(self.paused or "no_accepted_action")
        action = self.active[0]
        try:
            result = step(self.world, json.loads(action), self.expected)
        except Invalid as exc:
            self.active = ()
            self._reject(Failure(str(exc), self.action_number, json.loads(action)))
            raise
        self.entries += (Applied(action, result.event),)
        self.world = result.world
        self.expected = self.world.revision
        self.active = self.active[1:]
        self.action_number += 1
        # Compare exact physical states, independent of ticking and wording.
        if not self.active and self.world.status == "active":
            self.visits[self.world.body] += 1
            if self.visits[self.world.body] >= 3:
                self.paused = "no_progress"
            self._check_limit()
        return result

    def player(self, data: Mapping[str, object], command_id: str, expected: int) -> Transition:
        result = intervene(self.world, data, command_id, expected)
        if not result.duplicate:
            self.world = result.world
            self.entries += (Applied(compact(data), result.event, command_id),)
            self.active = ()
            self.failure = Failure("interrupted")
            if self.paused in ("retry_limit", "no_progress"):
                self.paused = None
                self.failures = 0
            self._check_limit()
        return result

    def recording(self) -> Recording:
        return capture(self.initial, self.entries, self.world)

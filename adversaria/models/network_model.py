"""Lightweight network anomaly model for isolation research (≠ WAN/QEMU acceptance)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Envelope:
    msg_id: str
    seq: int
    payload: dict[str, Any]
    delivered: bool = False


@dataclass
class Network:
    """In-memory channel with delay/dup/reorder/drop/partition knobs."""

    inbox: deque = field(default_factory=deque)
    outbox: list = field(default_factory=list)
    delay_queue: list = field(default_factory=list)  # (release_tick, env)
    dropped: list = field(default_factory=list)
    tick: int = 0
    partitioned: bool = False
    next_seq: int = 1

    def send(self, msg_id: str, payload: dict, *, delay: int = 0, drop: bool = False, dup: int = 1) -> None:
        if self.partitioned and payload.get("requires_remote"):
            # fail-closed: do not enqueue sensitive remote ops during partition
            self.dropped.append(("partition", msg_id, payload))
            return
        for i in range(dup):
            env = Envelope(f"{msg_id}#{i}", self.next_seq, dict(payload))
            self.next_seq += 1
            if drop:
                self.dropped.append(("drop", env.msg_id, payload))
                continue
            if delay > 0:
                self.delay_queue.append((self.tick + delay, env))
            else:
                self.inbox.append(env)

    def advance(self, n: int = 1) -> None:
        for _ in range(n):
            self.tick += 1
            ready = [e for t, e in self.delay_queue if t <= self.tick]
            self.delay_queue = [(t, e) for t, e in self.delay_queue if t > self.tick]
            # optional reorder: sort by seq reverse to simulate disorder
            for e in sorted(ready, key=lambda x: -x.seq):
                self.inbox.append(e)

    def recv(self) -> Envelope | None:
        if not self.inbox:
            return None
        env = self.inbox.popleft()
        env.delivered = True
        self.outbox.append(env)
        return env

    def partition_on(self) -> None:
        self.partitioned = True

    def partition_off(self) -> None:
        self.partitioned = False


def classify_op(kind: str) -> str:
    """local vs needs_remote_authority."""
    local = {
        "vote_local",
        "propose_local",
        "close_local",
        "execute_local_auth",
        "revoke_local_member",
    }
    remote = {
        "activate_treaty",
        "cross_forum_cite",
        "federated_decision",
        "remote_auth_confirm",
    }
    if kind in local:
        return "local"
    if kind in remote:
        return "needs_remote"
    return "unknown"

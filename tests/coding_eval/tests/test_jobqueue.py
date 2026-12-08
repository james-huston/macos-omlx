"""Hidden oracle tests for the visibility-timeout job queue challenge.

Submissions provide queue.py on sys.path (see run_eval.py).
"""

from __future__ import annotations

import pytest

from queue import (  # noqa: A004 — challenge module name
    InvalidStateError,
    JobQueue,
    LeaseError,
    NotFoundError,
    QueueError,
)


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, dt: float) -> None:
        self.now += dt


def test_enqueue_and_get_pending():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({"x": 1})
    job = q.get(jid)
    assert job.id == jid
    assert job.payload == {"x": 1}
    assert job.status == "pending"
    assert job.attempts == 0
    assert job.max_attempts == 3
    assert job.available_at == clock.now
    assert job.lease_owner is None


def test_enqueue_rejects_bad_args():
    q = JobQueue(clock=FakeClock())
    with pytest.raises(QueueError):
        q.enqueue({}, delay=-1)
    with pytest.raises(QueueError):
        q.enqueue({}, max_attempts=0)


def test_claim_empty_returns_none():
    q = JobQueue(clock=FakeClock())
    assert q.claim(worker_id="w1", visibility_timeout=10) is None


def test_claim_rejects_bad_args():
    q = JobQueue(clock=FakeClock())
    q.enqueue({})
    with pytest.raises(QueueError):
        q.claim(worker_id="", visibility_timeout=10)
    with pytest.raises(QueueError):
        q.claim(worker_id="w", visibility_timeout=0)
    with pytest.raises(QueueError):
        q.claim(worker_id="w", visibility_timeout=-1)


def test_claim_ack_happy_path():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({"n": 1})
    job = q.claim(worker_id="w1", visibility_timeout=30)
    assert job is not None
    assert job.id == jid
    assert job.status == "leased"
    assert job.attempts == 1
    assert job.lease_owner == "w1"
    assert job.lease_until == clock.now + 30
    q.ack(jid, worker_id="w1")
    done = q.get(jid)
    assert done.status == "done"
    assert done.lease_owner is None
    assert done.lease_until is None


def test_fifo_among_ready():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    a = q.enqueue({"i": "a"})
    b = q.enqueue({"i": "b"})
    c = q.enqueue({"i": "c"})
    assert q.claim(worker_id="w", visibility_timeout=5).id == a
    assert q.claim(worker_id="w", visibility_timeout=5).id == b
    assert q.claim(worker_id="w", visibility_timeout=5).id == c


def test_delay_not_claimable_until_ready():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    delayed = q.enqueue({"d": 1}, delay=10)
    ready = q.enqueue({"d": 0}, delay=0)
    job = q.claim(worker_id="w", visibility_timeout=100)
    assert job is not None and job.id == ready
    q.ack(ready, worker_id="w")
    assert q.claim(worker_id="w", visibility_timeout=100) is None
    clock.advance(10)
    job2 = q.claim(worker_id="w", visibility_timeout=100)
    assert job2 is not None and job2.id == delayed


def test_wrong_worker_ack_nack():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.claim(worker_id="owner", visibility_timeout=60)
    with pytest.raises(LeaseError):
        q.ack(jid, worker_id="other")
    with pytest.raises(LeaseError):
        q.nack(jid, worker_id="other")
    still = q.get(jid)
    assert still.status == "leased"
    assert still.lease_owner == "owner"
    assert still.attempts == 1


def test_ack_expired_lease_fails_then_reclaim():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.claim(worker_id="w1", visibility_timeout=10)
    clock.advance(10)
    # LeaseError (still marked leased but past lease_until) or InvalidStateError
    # (implementation expired the lease into pending first) are both acceptable.
    with pytest.raises((LeaseError, InvalidStateError)):
        q.ack(jid, worker_id="w1")
    job = q.claim(worker_id="w2", visibility_timeout=10)
    assert job is not None
    assert job.id == jid
    assert job.attempts == 2
    assert job.lease_owner == "w2"
    q.ack(jid, worker_id="w2")
    assert q.get(jid).status == "done"


def test_nack_requeues_with_delay():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({}, max_attempts=5)
    q.claim(worker_id="w", visibility_timeout=30)
    q.nack(jid, worker_id="w", requeue_delay=7)
    job = q.get(jid)
    assert job.status == "pending"
    assert job.attempts == 1
    assert job.available_at == clock.now + 7
    assert job.lease_owner is None
    assert q.claim(worker_id="w", visibility_timeout=30) is None
    clock.advance(7)
    again = q.claim(worker_id="w2", visibility_timeout=30)
    assert again is not None and again.id == jid
    assert again.attempts == 2


def test_nack_dead_letters_at_max_attempts():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({}, max_attempts=2)
    q.claim(worker_id="w", visibility_timeout=30)
    q.nack(jid, worker_id="w")
    assert q.get(jid).status == "pending"
    clock.advance(0)  # still available immediately
    q.claim(worker_id="w", visibility_timeout=30)
    q.nack(jid, worker_id="w")
    dead = q.get(jid)
    assert dead.status == "dead"
    assert dead.attempts == 2
    assert q.claim(worker_id="w", visibility_timeout=30) is None


def test_nack_rejects_negative_requeue_delay():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.claim(worker_id="w", visibility_timeout=10)
    with pytest.raises(QueueError):
        q.nack(jid, worker_id="w", requeue_delay=-1)


def test_cancel_pending():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.cancel(jid)
    assert q.get(jid).status == "cancelled"
    assert q.claim(worker_id="w", visibility_timeout=10) is None


def test_cancel_leased():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.claim(worker_id="w", visibility_timeout=30)
    q.cancel(jid)
    job = q.get(jid)
    assert job.status == "cancelled"
    assert job.lease_owner is None


def test_cancel_done_or_dead_invalid():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    done_id = q.enqueue({})
    q.claim(worker_id="w", visibility_timeout=10)
    q.ack(done_id, worker_id="w")
    with pytest.raises(InvalidStateError):
        q.cancel(done_id)

    dead_id = q.enqueue({}, max_attempts=1)
    q.claim(worker_id="w", visibility_timeout=10)
    q.nack(dead_id, worker_id="w")
    assert q.get(dead_id).status == "dead"
    with pytest.raises(InvalidStateError):
        q.cancel(dead_id)


def test_cancel_already_cancelled_invalid():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.cancel(jid)
    with pytest.raises(InvalidStateError):
        q.cancel(jid)


def test_get_missing_and_ack_missing():
    q = JobQueue(clock=FakeClock())
    with pytest.raises(NotFoundError):
        q.get("nope")
    with pytest.raises(NotFoundError):
        q.ack("nope", worker_id="w")


def test_get_expires_lease_in_snapshot():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.claim(worker_id="w", visibility_timeout=5)
    clock.advance(5)
    job = q.get(jid)
    assert job.status == "pending"
    assert job.lease_owner is None
    assert job.lease_until is None
    # persisted: another get stays pending; claimable
    assert q.get(jid).status == "pending"
    claimed = q.claim(worker_id="w2", visibility_timeout=5)
    assert claimed is not None and claimed.id == jid


def test_ack_pending_invalid_state():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    with pytest.raises(InvalidStateError):
        q.ack(jid, worker_id="w")


def test_fifo_prefers_earlier_available_at_after_nack_delay():
    """Ready ordering is by available_at, then enqueue order."""
    clock = FakeClock()
    q = JobQueue(clock=clock)
    first = q.enqueue({"i": "first"})
    second = q.enqueue({"i": "second"})
    q.claim(worker_id="w", visibility_timeout=100)  # claims first
    q.nack(first, worker_id="w", requeue_delay=20)
    # second is immediately ready; first waits
    job = q.claim(worker_id="w", visibility_timeout=100)
    assert job is not None and job.id == second
    q.ack(second, worker_id="w")
    clock.advance(20)
    job2 = q.claim(worker_id="w", visibility_timeout=100)
    assert job2 is not None and job2.id == first


def test_unique_job_ids():
    q = JobQueue(clock=FakeClock())
    ids = {q.enqueue({"i": i}) for i in range(20)}
    assert len(ids) == 20


def test_payload_is_isolated_copy():
    clock = FakeClock()
    q = JobQueue(clock=clock)
    payload = {"k": "v"}
    jid = q.enqueue(payload)
    payload["k"] = "mutated"
    assert q.get(jid).payload == {"k": "v"}


def test_expired_leased_not_returned_by_claim_twice_without_time():
    """While lease is live, job must not be double-claimed."""
    clock = FakeClock()
    q = JobQueue(clock=clock)
    jid = q.enqueue({})
    q.enqueue({"other": True})
    first = q.claim(worker_id="w1", visibility_timeout=100)
    second = q.claim(worker_id="w2", visibility_timeout=100)
    assert first is not None and first.id == jid
    assert second is not None and second.payload == {"other": True}
    assert q.claim(worker_id="w3", visibility_timeout=100) is None

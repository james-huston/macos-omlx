# Coding challenge: Visibility-timeout job queue

Implement a single Python 3 module named `queue.py` that provides an in-memory
job queue with visibility timeouts (lease-based claim/ack). Your code must be
runnable under Python 3.11+ with the standard library only (no third-party
packages).

## Public API

```python
from dataclasses import dataclass
from typing import Any, Callable, Optional

class QueueError(Exception):
    """Base error for queue operations."""

class NotFoundError(QueueError):
    ...

class LeaseError(QueueError):
    """Wrong worker, missing/expired lease, or lease mismatch."""

class InvalidStateError(QueueError):
    """Operation not allowed in the job's current status."""

@dataclass
class Job:
    id: str
    payload: dict
    status: str          # "pending" | "leased" | "done" | "dead" | "cancelled"
    attempts: int        # successful claim count so far (increments on each claim)
    max_attempts: int
    available_at: float  # clock time when the job becomes claimable
    lease_owner: Optional[str]   # worker_id while leased; else None
    lease_until: Optional[float] # clock time when the lease expires; else None

class JobQueue:
    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        """Use clock() for all time reads. Default: time.monotonic."""

    def enqueue(
        self,
        payload: dict,
        *,
        delay: float = 0.0,
        max_attempts: int = 3,
    ) -> str:
        """Enqueue a job. Return a unique job id (str).
        delay >= 0: job becomes claimable at clock() + delay.
        max_attempts >= 1: after this many claims that end in nack (or equivalent
        failure path that counts an attempt), the job becomes "dead" instead of
        returning to pending.
        Raise QueueError if delay < 0 or max_attempts < 1.
        payload must be a dict (shallow copy is fine to store).
        """

    def claim(self, *, worker_id: str, visibility_timeout: float) -> Job | None:
        """Claim the earliest ready pending job for worker_id.
        Ready means: status == "pending" AND available_at <= now.
        Also: a job whose status is "leased" but lease_until <= now is treated as
        pending again (lease expired) and may be claimed by any worker.
        Among ready jobs, pick the one with the smallest available_at; ties break
        by earliest enqueue order.
        On claim: status -> "leased", attempts += 1, lease_owner = worker_id,
        lease_until = now + visibility_timeout. Return a Job snapshot.
        Return None if no ready job.
        Raise QueueError if worker_id is empty or visibility_timeout <= 0.
        """

    def ack(self, job_id: str, *, worker_id: str) -> None:
        """Mark a leased job done. Requires an active lease owned by worker_id
        (status == "leased" and lease_until > now and lease_owner == worker_id).
        Sets status "done", clears lease fields.
        Raise NotFoundError if missing.
        Raise LeaseError if not leased by this worker / lease expired.
        Raise InvalidStateError if status is done/dead/cancelled/pending.
        """

    def nack(
        self,
        job_id: str,
        *,
        worker_id: str,
        requeue_delay: float = 0.0,
    ) -> None:
        """Release a leased job after failure. Same lease checks as ack.
        If attempts >= max_attempts: status -> "dead", clear lease, do not requeue.
        Else: status -> "pending", available_at = now + requeue_delay, clear lease.
        Raise QueueError if requeue_delay < 0.
        Raise NotFoundError / LeaseError / InvalidStateError as with ack.
        """

    def cancel(self, job_id: str) -> None:
        """Cancel a job.
        Allowed when status is "pending", or "leased" (including expired lease).
        Sets status "cancelled", clears lease fields.
        Raise NotFoundError if missing.
        Raise InvalidStateError if status is done/dead/cancelled.
        """

    def get(self, job_id: str) -> Job:
        """Return a snapshot of the job. Raise NotFoundError if missing.
        Before returning, if status is "leased" and lease_until <= now, expose
        status as "pending" with lease_owner/lease_until cleared in the snapshot
        (and persist that expiry transition).
        """
```

## Requirements

1. All times come from the injected `clock` (or `time.monotonic` by default).
   Tests will pass a fake clock — do not call `time.time` / sleep for logic.
2. Job ids must be unique within the queue instance.
3. `claim` must be FIFO among ready jobs as defined above.
4. Lease expiry makes the job claimable again without an explicit nack.
5. `ack` / `nack` require a **live** lease owned by `worker_id`. An expired lease
   is not ackable/nackable by the old owner (`LeaseError`); another worker may
   `claim` it instead.
6. Each successful `claim` increments `attempts` by 1. When `nack` runs and
   `attempts >= max_attempts`, the job becomes `"dead"`.
7. Do not write tests. Do not print. Do not add a `main`. Only implement the module.
8. Reply with **only** the full contents of `queue.py` inside one markdown Python
   code fence. No prose before or after the fence.

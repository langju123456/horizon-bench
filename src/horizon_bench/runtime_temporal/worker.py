"""A Temporal worker process for the T14 rental workload.

    python -m horizon_bench.runtime_temporal.worker --id w1 --address 127.0.0.1:7233 --sink http://127.0.0.1:8765

The worker polls the task queue, runs workflow tasks (replaying histories) and activities. Killing it loses nothing
that Temporal recorded: its in-flight activities time out and are retried on another worker, its cached workflows
are replayed elsewhere from their histories.
"""

from __future__ import annotations

import argparse
import asyncio

from temporalio.client import Client
from temporalio.worker import Worker

from horizon_bench.runtime_temporal.activities import Activities
from horizon_bench.runtime_temporal.workflow import RentalTicket

TASK_QUEUE = "t14-rental"


async def serve(worker_id: str, address: str, sink: str, slots: int) -> None:
    client = await Client.connect(address)
    acts = Activities(sink, worker_id)
    worker = Worker(client, task_queue=TASK_QUEUE, workflows=[RentalTicket], activities=acts.all(),
                    max_concurrent_activities=slots, identity=worker_id)
    await worker.run()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--address", default="127.0.0.1:7233")
    ap.add_argument("--sink", default="http://127.0.0.1:8765")
    ap.add_argument("--slots", type=int, default=8, help="concurrent activities on this worker")
    args = ap.parse_args()
    asyncio.run(serve(args.id, args.address, args.sink, args.slots))


if __name__ == "__main__":
    main()

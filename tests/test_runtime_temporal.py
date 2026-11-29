"""T14 backend B: the backend-neutral workload and sink always; the Temporal parts only where temporalio is installed
and a dev server answers on 127.0.0.1:7233 (`temporal server start-dev`), otherwise skipped."""

from __future__ import annotations

import asyncio
import socket
import threading
import uuid
from http.server import ThreadingHTTPServer
from typing import Any

import httpx
import pytest

from horizon_bench.runtime_temporal import workload
from horizon_bench.runtime_temporal.sink import Sink, handler


def test_tasks_are_deterministic_and_span_three_tenants() -> None:
    a, b = workload.tasks(40), workload.tasks(40)
    assert [t.task_id for t in a] == [t.task_id for t in b]
    assert {t.tenant for t in a} == {"tenant0", "tenant1", "tenant2"}
    assert all(t.ticket.get("category") and "kind" not in t.ticket for t in a)  # the agent's view only


def test_expected_effects_are_side_effects_in_step_order() -> None:
    effects = [workload.expected_effects(t.to_dict()) for t in workload.tasks(60)]
    assert all(1 <= len(e) <= 2 for e in effects)
    assert all(int(e[0].split(":")[0]) >= 0 for e in effects)
    tools = {x.split(":")[1] for e in effects for x in e}
    assert "request_approval" not in tools and "reply" in tools  # an approved order counts as the order itself


def test_latency_is_deterministic_per_attempt_and_near_the_scaled_median() -> None:
    assert workload.latency("t", 1, 1) == workload.latency("t", 1, 1) != workload.latency("t", 1, 2)
    xs = sorted(workload.latency(f"t{i}", 0, 1) for i in range(400))
    assert 0.08 < xs[200] < 0.14
    assert workload.idempotency_key("s1-T01", 3) == "s1-T01:3:0"


def test_sink_counts_every_delivery_and_applies_a_key_once(tmp_path: Any) -> None:
    sink = Sink(str(tmp_path / "s.sqlite"))
    assert sink.deliver({"key": "a:1:0", "task_id": "a", "tool": "reply"})["applied"]
    assert not sink.deliver({"key": "a:1:0", "task_id": "a", "tool": "reply"})["applied"]
    sink.deliver({"key": "b:2:0", "task_id": "b", "tool": "reply"})
    assert sink.stats() == {"delivery_attempts": 3, "applied": 2, "keys_delivered_more_than_once": 1,
                            "extra_deliveries": 1}
    assert sink.delivered("a:1:0") == {"delivered": True}


def test_sink_http_round_trip(tmp_path: Any) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(Sink(str(tmp_path / "s.sqlite"))))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        httpx.post(url + "/fault", json={"storm_until": 5})
        assert httpx.get(url + "/fault").json() == {"storm_until": 5}
        httpx.post(url + "/progress", json={"task_id": "a", "step": 0, "kind": "model_start", "worker": "w1",
                                            "attempt": 1, "ts": 1.0})
        assert httpx.get(url + "/events", params={"since": 0}).json()[0]["kind"] == "model_start"
    finally:
        server.shutdown()


def test_resume_times_and_percentiles() -> None:
    pytest.importorskip("temporalio")
    from horizon_bench.runtime_temporal.driver import pct, resume_times

    ev = [{"task_id": "a", "step": 1, "kind": "model_start", "worker": "w1", "attempt": 1, "ts": 1.0},
          {"task_id": "b", "step": 0, "kind": "read_start", "worker": "w2", "attempt": 1, "ts": 1.5},
          {"task_id": "a", "step": 1, "kind": "model_end", "worker": "w2", "attempt": 2, "ts": 5.0},
          {"task_id": "a", "step": 1, "kind": "model_end", "worker": "w1", "attempt": 1, "ts": 6.0}]
    r = resume_times(ev, 2.0, "w1")
    assert r["steps_interrupted"] == 1 and r["_times"] == [3.0] and r["late_completions_from_faulted_worker"] == 1
    xs = [1.0, 2.0, 3.0, 4.0]
    assert pct(xs, 50, 1) == 2.0 and pct(xs, 95, 1) == 4.0 and pct([], 50, 1) is None


def _server_up() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 7233), timeout=0.5):
            return True
    except OSError:
        return False


def test_a_ticket_runs_end_to_end_on_a_live_dev_server(tmp_path: Any) -> None:
    pytest.importorskip("temporalio")
    if not _server_up():
        pytest.skip("no Temporal dev server on 127.0.0.1:7233")
    from temporalio.client import Client
    from temporalio.worker import Worker

    from horizon_bench.runtime_temporal.activities import Activities
    from horizon_bench.runtime_temporal.workflow import RentalTicket

    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(Sink(str(tmp_path / "s.sqlite"))))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sink = f"http://127.0.0.1:{server.server_address[1]}"
    task = next(t for t in workload.tasks(30) if len(workload.expected_effects(t.to_dict())) == 1)

    async def go() -> dict[str, Any]:
        client = await Client.connect("127.0.0.1:7233")
        queue = f"t14-test-{uuid.uuid4().hex[:8]}"
        async with Worker(client, task_queue=queue, workflows=[RentalTicket],
                          activities=Activities(sink, "test").all()):
            out: dict[str, Any] = await client.execute_workflow(
                "RentalTicket", task.to_dict(), id=f"t14-test-{uuid.uuid4().hex[:8]}", task_queue=queue)
            return out

    try:
        out = asyncio.run(go())
        assert out["effects"] and httpx.get(sink + "/stats").json()["extra_deliveries"] == 0
    finally:
        server.shutdown()

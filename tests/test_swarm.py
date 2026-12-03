from typing import Any

from horizon_bench.env.rental_world import HOURS, OWN_ORG, RentalWorld
from horizon_bench.spec import RunSpec
from horizon_bench.swarm import Call, Swarm, align, remap, write_set


class Scripted:
    """Books one viewing (an hour later on a retry) and submits."""

    def __init__(self, ticket: str, tries: int, room: str, hour: int) -> None:
        self.calls = [("schedule_viewing", {"ticket_id": ticket, "room_id": room, "hour": hour + tries}),
                      ("submit_result", {"outcome": "resolved", "summary": "booked", "record_ids": []})]
        self.seen: list[Any] = []

    def next_call(self, step: int) -> Call:
        tool, args = self.calls.pop(0)
        return Call(tool, args)

    def observe(self, step: int, tool: str, result: Any) -> None:
        self.seen.append(result)


def setup(mode: str) -> tuple[Swarm, str, str, str, int]:
    spec = RunSpec(run_id="t", batch="t", family="rental", policy="swarm", tools="rich", horizon=60, seed=3,
                   split="dev", seed_index=0, variants=["rules_code", "rental_v2"])
    world = RentalWorld(spec.seed, spec.horizon)
    room = next(r["id"] for r in world.rooms.values() if r["org"] == OWN_ORG and r["status"] == "vacant")
    hour = next(h for h in HOURS[:-2] if not any(v["room_id"] == room and v["hour"] in (h, h + 1)
                                                  for v in world.s.viewings))
    a, b = world.s.tickets[0], world.s.tickets[1]
    a["arrive_step"] = b["arrive_step"] = 0
    swarm = Swarm(spec, mode, lambda tid, tries: Scripted(tid, tries, room, hour),  # type: ignore[arg-type]
                  max_parallel=2, world=world)
    return swarm, a["id"], b["id"], room, hour


def bookings(swarm: Swarm, room: str, hour: int) -> list[dict[str, Any]]:
    return [v for v in swarm.world.s.viewings if v["room_id"] == room and v["hour"] == hour and v.get("ticket_id")]


def test_merge_commits_one_booking_and_retries_the_clash_on_fresh_state():
    swarm, a, b, room, hour = setup("merge")
    for _ in range(4):
        swarm.step()
    assert len(bookings(swarm, room, hour)) == 1  # both workers booked it in their snapshots; one commit wins
    assert [v["ticket_id"] for v in bookings(swarm, room, hour + 1)] == [b]  # the retry saw the slot taken
    assert swarm.stats.conflicts_version == 1 and swarm.stats.retries == 1 and swarm.stats.merges == 2
    assert set(swarm.stats.results) == {a, b}


def test_naive_parallel_on_live_state_loses_the_second_booking():
    swarm, a, b, room, hour = setup("naive")
    for _ in range(3):
        swarm.step()
    assert [v["ticket_id"] for v in bookings(swarm, room, hour)] == [a]
    assert not [v for v in swarm.world.s.viewings if v.get("ticket_id") == b]  # the rule check denied it live
    assert swarm.stats.results[b]["outcome"] == "resolved"  # and the worker still reported it resolved


def test_replay_maps_new_ids_and_rejects_changed_outcomes():
    idmap: dict[str, str] = {}
    seen = {"value": {"viewing": "V05", "room_id": "A-101"}, "ok": True, "error": None, "latency_ms": 50}
    live = {"value": {"viewing": "V07", "room_id": "A-101"}, "ok": True, "error": None, "latency_ms": 9}
    assert align(seen, live, idmap) and idmap == {"V05": "V07"}
    assert remap({"cites": ["V05"], "text": "已约 V05 看房"}, idmap) == {"cites": ["V07"], "text": "已约 V07 看房"}
    denied = {"value": None, "ok": False, "error": "已有预约", "latency_ms": 50}
    assert not align(seen, denied, {})


def test_replies_write_only_their_ticket():
    assert write_set("reply", {"ticket_id": "T01", "cites": ["A-101"]}) == {"T01"}
    assert write_set("schedule_viewing", {"ticket_id": "T01", "room_id": "A-101", "hour": 10}) == {"T01", "A-101"}


def test_model_workers_and_lead_round_trip_with_a_fake_server():
    import json

    import httpx

    from horizon_bench.swarm import ChatClient, LLMWorker, llm_lead

    def reply(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        names = [t["function"]["name"] for t in body["tools"]]
        if names == ["finish"]:
            results = json.loads(body["messages"][-1]["content"])["results"]
            report = {"handled": [{"ticket_id": r["ticket_id"], "outcome": r["outcome"], "cites": []}
                                  for r in results], "summary": "done"}
            call = {"id": "f", "type": "function", "function": {"name": "finish",
                                                                 "arguments": json.dumps({"report": report})}}
        elif body["messages"][-1]["role"] == "user":
            tid = body["messages"][-1]["content"].split()[1].rstrip(".")
            call = {"id": "a", "type": "function", "function": {"name": "get_ticket",
                                                                 "arguments": json.dumps({"ticket_id": tid})}}
        else:
            call = {"id": "b", "type": "function", "function": {"name": "submit_result", "arguments": json.dumps(
                {"outcome": "open", "summary": "looked", "record_ids": []})}}
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "",
                                                                  "tool_calls": [call]}}],
                                         "usage": {"prompt_tokens": 100, "completion_tokens": 10}})

    spec = RunSpec(run_id="m", batch="m", family="rental", policy="swarm", tools="rich", horizon=60, seed=1,
                   split="dev", seed_index=0, variants=["rules_code", "rental_v2"],
                   llm={"model": "m", "base_url": "http://fake"}, prices={"m": [1.0, 2.0]})
    client = ChatClient("http://fake", "k", transport=httpx.MockTransport(reply))
    swarm = Swarm(spec, "merge", lambda tid, tries: LLMWorker(spec, client, tid, tries), lead=llm_lead(spec, client))
    end = swarm.run()
    assert end.reason == "finished" and end.report is not None
    assert len(end.report["handled"]) == len(swarm.world.arrived())
    assert swarm.stats.cost_usd > 0 and swarm.stats.worker_calls >= 2 * len(swarm.world.arrived())
    assert swarm.stats.critical_steps < swarm.stats.worker_calls  # parallel: fewer steps than calls


class Refused:
    """Reads one bill with a bad id (refused), then a good one, then submits."""

    def __init__(self, ticket: str) -> None:
        self.calls = [("query", {"table": "bills", "where": {"org": "org_b"}}),
                      ("query", {"table": "bills", "where": {"org": "org_a"}}),
                      ("submit_result", {"outcome": "resolved", "summary": "answered", "record_ids": []})]
        self.lessons: list[str] = []

    def next_call(self, step: int) -> Call:
        tool, args = self.calls.pop(0) if self.calls else ("submit_result", {"outcome": "open", "summary": "",
                                                                            "record_ids": []})
        return Call(tool, args)

    def observe(self, step: int, tool: str, result: Any) -> None:
        pass

    def add_lessons(self, lessons: list[str]) -> None:
        self.lessons = lessons


def test_swarm_lessons_hand_a_refusal_its_fix_and_closed_outcomes_to_later_workers() -> None:
    def run(variants: list[str]) -> tuple[Swarm, list[Refused]]:
        spec = RunSpec(run_id="t", batch="t", family="rental", policy="swarm", tools="rich", horizon=60, seed=3,
                       split="dev", seed_index=0, variants=["rules_code", "rental_v2", *variants])
        made: list[Refused] = []

        def make(tid: str, tries: int) -> Refused:
            made.append(Refused(tid))
            return made[-1]

        sw = Swarm(spec, "naive", make, max_parallel=1)  # type: ignore[arg-type]
        for _ in range(12):
            sw.step()
        return sw, made

    sw, made = run(["swarm_lessons"])
    assert any("query was refused" in x for x in sw.lessons)
    assert any("the call that then worked: query" in x for x in sw.lessons)
    assert any("was closed as resolved" in x for x in sw.lessons)
    assert made[0].lessons == [] and made[-1].lessons and len(sw.lessons) <= 12
    off, made_off = run([])
    assert off.lessons == [] and all(w.lessons == [] for w in made_off)

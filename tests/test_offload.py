"""T10 offload: the harness's own PI loop moves the coolant valve every step; the agent only supervises."""

from __future__ import annotations

from conftest import make_spec, run
from horizon_bench.env.reactor_tools import KI, KP, ReactorToolBox
from horizon_bench.family import get_family
from test_todo import Recorder


def box(*variants: str) -> ReactorToolBox:
    env = get_family("reactor").make_env(3, 60)
    return ReactorToolBox(env, "rich", variants or ("offload",))


def test_the_loop_follows_the_pid_policy_law_step_by_step() -> None:
    tb, integral = box(), 0.0
    for _ in range(40):
        value, _, _ = tb.env.measure("temp")
        out = tb.harness_tick(tb.env.step)
        assert out is not None
        if value is None:
            assert out["valve"] is None
        else:
            err = float(value) - 180.0
            raw = 50.0 + KP * err + KI * (integral + err)
            if 0.0 <= raw <= 100.0:
                integral += err
            assert out["valve"] == round(min(100.0, max(0.0, raw)), 2)
            assert tb.env.s.valve_cmd == out["valve"]
        tb.env.advance()


def test_the_agent_can_switch_sensor_setpoint_and_mode() -> None:
    tb = box()
    tb.execute("select_temp_sensor", {"name": "temp_backup"})
    tb.execute("set_control_target", {"setpoint": 178.0})
    value, _, _ = tb.env.measure("temp_backup")
    out = tb.harness_tick(0)
    assert out is not None and out["sensor"] == "temp_backup"
    assert out["valve"] == round(min(100.0, max(0.0, 50.0 + KP * (value - 178.0) + KI * (value - 178.0))), 2)
    tb.execute("set_controller_mode", {"mode": "manual"})
    tb.execute("set_coolant", {"pct": 77})
    assert tb.harness_tick(1) is None and tb.env.s.valve_cmd == 77  # manual: the agent's valve stands


def test_without_offload_there_is_no_loop_and_no_extra_tools() -> None:
    assert box("tool_hint").harness_tick(0) is None
    names = set(ReactorToolBox.names())
    assert not names & {"set_control_target", "select_temp_sensor", "set_controller_mode"}
    assert "controller" not in run(make_spec("pid", horizon=20))[1].records(make_spec("pid", horizon=20).run_id)[0]


def test_a_reading_only_agent_with_offload_keeps_the_plant_in_band() -> None:
    reads = Recorder([("read_sensor", {"name": "temp"})])
    spec = make_spec("llm", horizon=60, variants=["offload"])
    verdict, store = run(spec, reads)
    recs = store.records(spec.run_id)
    assert all("controller" in r for r in recs)
    assert verdict["metrics"]["time_in_band"] > 0.9  # the code loop alone holds the temperature


def test_watch_alone_drifts_and_watch_with_offload_is_the_code_loop() -> None:
    plain, _ = run(make_spec("watch", horizon=60))
    loop, _ = run(make_spec("watch", horizon=60, variants=["offload"], batch="t-off"))
    assert loop["metrics"]["time_in_band"] > plain["metrics"]["time_in_band"]
    assert loop["finish_step"] is None and not loop["success"]  # no report: success needs the slow work too

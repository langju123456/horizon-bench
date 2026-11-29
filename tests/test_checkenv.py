"""hb check-env: the four layers pass on every family, and each layer fails when its property is broken."""

from __future__ import annotations

from typing import Any

import pytest

from horizon_bench import checkenv
from horizon_bench.checkenv import Reference, check_family
from horizon_bench.cli import main
from horizon_bench.env import rental_world


@pytest.mark.parametrize("family", ["reactor", "annual_handoff", "rental", "quant_factor"])
def test_every_family_passes_all_four_layers(family: str) -> None:
    checks = check_family(family, seeds=2)
    assert {c.layer for c in checks} == set(checkenv.LAYERS)
    assert all(c.ok for c in checks), [c for c in checks if not c.ok]


def test_a_ticket_that_shows_its_hidden_kind_fails_the_static_layer(monkeypatch: pytest.MonkeyPatch) -> None:
    visible = rental_world.Ticket.visible

    def leaky(self: Any) -> dict[str, Any]:
        return {**visible(self), "kind": self.kind}

    monkeypatch.setattr(rental_world.Ticket, "visible", leaky)
    bad = [c for c in check_family("rental", seeds=1) if not c.ok]
    assert bad and {c.layer for c in bad} == {"static"} and "hide kind" in bad[0].name


def test_a_shortcut_that_scores_like_the_reference_fails_reachability(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(checkenv.REFERENCES, "rental",
                        lambda: Reference("careful", 60, ("rental_v2",), 20, ("careful",)))
    bad = [c for c in check_family("rental", seeds=1) if not c.ok]
    assert [c.layer for c in bad] == ["reachability"] and "`careful` scores below" in bad[0].name


def test_a_bill_whose_parts_do_not_add_up_fails_the_domain_layer(monkeypatch: pytest.MonkeyPatch) -> None:
    rule = checkenv.DOMAIN["rental"]

    def broken(env: Any) -> list[tuple[str, list[str]]]:
        bill = next(iter(env.bills.values()))
        bill["total"] += 1
        return rule(env)

    monkeypatch.setitem(checkenv.DOMAIN, "rental", broken)
    bad = [c for c in check_family("rental", seeds=1) if not c.ok]
    assert [c.layer for c in bad] == ["domain"] and "total" in bad[0].name


def test_the_command_exits_non_zero_only_on_a_failure(capsys: pytest.CaptureFixture[str],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    assert main(["check-env", "--family", "annual_handoff", "--seeds", "1"]) == 0
    assert "checks pass" in capsys.readouterr().out
    monkeypatch.setitem(checkenv.REFERENCES, "annual_handoff",
                        lambda: Reference("catalog", 5, ("handoff_last",), 40, ()))
    assert main(["check-env", "--family", "annual_handoff", "--seeds", "1"]) == 1

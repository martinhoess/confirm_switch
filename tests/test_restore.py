"""Restart of Home Assistant: run time and waiting go on from the stored state."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.confirm_switch.const import DOMAIN

from .conftest import ENTITY, TRIGGER, options

BY_TRIGGER = {"confirm": "trigger", "confirm_trigger": TRIGGER, "confirm_minutes": 5}


async def _start(hass: HomeAssistant, hass_storage: dict[str, Any], stored: dict[str, Any], **overrides: Any) -> None:
    """Load a switch whose state was stored before a restart, then let HA finish starting."""
    entry = MockConfigEntry(domain=DOMAIN, title="Pause test", data={}, options=options(**overrides))
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {"version": 1, "minor_version": 1, "key": f"{DOMAIN}.{entry.entry_id}",
                                                 "data": stored}
    hass.set_state(CoreState.not_running)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await hass.async_start()
    await hass.async_block_till_done()


def _iso(delta: timedelta) -> str:
    return (dt_util.utcnow() + delta).isoformat()


async def test_running_switch_goes_on_after_restart(
    hass: HomeAssistant, hass_storage, calls, freezer: FrozenDateTimeFactory
) -> None:
    ends = _iso(timedelta(minutes=15))
    await _start(hass, hass_storage, {"state": "on", "ends_at": ends, "confirm_until": None, "switched_at": None})
    assert hass.states.get(ENTITY).state == "on"
    assert hass.states.get(ENTITY).attributes["ends_at"] == ends
    freezer.tick(timedelta(minutes=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["expire"]) == 1


async def test_run_time_ended_while_down(hass: HomeAssistant, hass_storage, calls) -> None:
    await _start(hass, hass_storage, {"state": "on", "ends_at": _iso(-timedelta(minutes=1)), "confirm_until": None,
                                      "switched_at": None})
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["expire"]) == 1
    assert calls["off"] == []


async def test_waiting_goes_on_after_restart(
    hass: HomeAssistant, hass_storage, calls, freezer: FrozenDateTimeFactory
) -> None:
    await _start(hass, hass_storage, {"state": "waiting", "ends_at": None, "confirm_until": _iso(timedelta(minutes=4)),
                                      "switched_at": None}, **BY_TRIGGER)
    assert hass.states.get(ENTITY).attributes["waiting"] is True
    freezer.tick(timedelta(minutes=4))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert calls["off"] == [] and calls["expire"] == []


async def test_trigger_after_restart_confirms(hass: HomeAssistant, hass_storage) -> None:
    await _start(hass, hass_storage, {"state": "waiting", "ends_at": None, "confirm_until": _iso(timedelta(minutes=4)),
                                      "switched_at": None}, **BY_TRIGGER)
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.state == "on" and state.attributes["waiting"] is False


async def test_deadline_passed_while_down(hass: HomeAssistant, hass_storage, calls) -> None:
    await _start(hass, hass_storage, {"state": "waiting", "ends_at": None, "confirm_until": _iso(-timedelta(seconds=1)),
                                      "switched_at": None}, **BY_TRIGGER)
    assert hass.states.get(ENTITY).state == "off"
    assert all(not c for c in calls.values())


async def test_reload_keeps_state(hass: HomeAssistant, hass_storage) -> None:
    await _start(hass, hass_storage, {"state": "on", "ends_at": _iso(timedelta(minutes=15)), "confirm_until": None,
                                      "switched_at": None})
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "on"

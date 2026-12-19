"""Restart of Home Assistant: run time and waiting go on from the stored state."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from homeassistant.const import EVENT_HOMEASSISTANT_START
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.confirm_switch.const import DOMAIN

from .conftest import ENTITY, TEMPLATE, TRIGGER, options, setup_switch, switch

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


BY_TEMPLATE = {"confirm": "template", "confirm_template": TEMPLATE, "confirm_minutes": 5}
OFF = {"state": "off", "ends_at": None, "confirm_until": None, "switched_at": None, "template": TEMPLATE}


async def _start_with_source(hass: HomeAssistant, hass_storage: dict[str, Any], stored: dict[str, Any],
                             source: str, at_start_event: bool = False) -> None:
    """Like _start, but the template's source entity only appears while Home Assistant starts.

    at_start_event: the source gets its value at EVENT_HOMEASSISTANT_START (CoreState.starting), like template
    sensors and groups do.
    """
    entry = MockConfigEntry(domain=DOMAIN, title="Pause test", data={}, options=options(**BY_TEMPLATE))
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {"version": 1, "minor_version": 1, "key": f"{DOMAIN}.{entry.entry_id}",
                                                 "data": stored}
    hass.set_state(CoreState.not_running)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    if at_start_event:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_START,
                                   lambda _e: hass.states.async_set("input_boolean.outside", source))
    else:
        hass.states.async_set("input_boolean.outside", source)
        await hass.async_block_till_done()
    await hass.async_start()
    await hass.async_block_till_done()


async def test_source_loading_at_start_does_not_switch_on(hass: HomeAssistant, hass_storage, reasons) -> None:
    await _start_with_source(hass, hass_storage, {**OFF, "template_true": True}, "on")
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == []


async def test_source_loading_while_starting_does_not_switch_on(hass: HomeAssistant, hass_storage, reasons) -> None:
    await _start_with_source(hass, hass_storage, {**OFF, "template_true": True}, "on", at_start_event=True)
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == []


async def test_run_time_ended_and_template_false_while_down(hass: HomeAssistant, hass_storage, calls, reasons) -> None:
    stored = {**OFF, "state": "on", "ends_at": _iso(-timedelta(minutes=5)), "template_true": True}
    await _start_with_source(hass, hass_storage, stored, "off")
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == ["expired"]
    assert len(calls["expire"]) == 1


async def test_template_false_while_down_switches_off(hass: HomeAssistant, hass_storage, calls, reasons) -> None:
    stored = {**OFF, "state": "on", "ends_at": _iso(timedelta(minutes=15)), "template_true": True}
    await _start_with_source(hass, hass_storage, stored, "off")
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == ["followed_off"]
    assert calls["off"] == [] and calls["expire"] == []


async def test_template_true_while_down_switches_on(hass: HomeAssistant, hass_storage, calls, reasons) -> None:
    await _start_with_source(hass, hass_storage, {**OFF, "template_true": False}, "on")
    assert hass.states.get(ENTITY).state == "on"
    assert reasons == ["followed_on"]
    assert calls["on"] == []


async def test_waiting_with_template_true_after_restart_confirms(hass: HomeAssistant, hass_storage, reasons) -> None:
    stored = {**OFF, "state": "waiting", "confirm_until": _iso(timedelta(minutes=4)), "template_true": False}
    await _start_with_source(hass, hass_storage, stored, "on")
    state = hass.states.get(ENTITY)
    assert state.state == "on" and state.attributes["waiting"] is False
    assert reasons == ["confirmed"]


def _stored(hass_storage: dict[str, Any], entry: MockConfigEntry) -> dict[str, Any]:
    return hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]


async def test_store_keeps_deadline_and_template_value(hass: HomeAssistant, hass_storage) -> None:
    entry = await setup_switch(hass, **BY_TRIGGER)
    await switch(hass, "turn_on")
    assert _stored(hass_storage, entry)["confirm_until"] == hass.states.get(ENTITY).attributes["confirm_until"]
    hass.states.async_set("input_boolean.outside", "on")
    other = await setup_switch(hass, **BY_TEMPLATE)
    assert _stored(hass_storage, other)["template_true"] is True
    hass.states.async_set("input_boolean.outside", "off")  # off and template false: no change, only the value
    await hass.async_block_till_done()
    assert _stored(hass_storage, other)["template_true"] is False


async def test_template_failing_at_start_compares_its_first_value(hass: HomeAssistant, hass_storage, reasons) -> None:
    failing = "{{ states('input_number.level') | float > 5 }}"  # fails while the source is unknown
    stored = {**OFF, "state": "on", "ends_at": _iso(timedelta(minutes=15)), "template": failing, "template_true": True}
    await _start(hass, hass_storage, stored, confirm="template", confirm_template=failing, confirm_minutes=5)
    assert hass.states.get(ENTITY).state == "on"
    hass.states.async_set("input_number.level", "1")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == ["followed_off"]


async def test_run_time_ended_and_template_true_stays_off(hass: HomeAssistant, hass_storage, calls, reasons) -> None:
    stored = {**OFF, "state": "on", "ends_at": _iso(-timedelta(minutes=5)), "template_true": False}
    await _start_with_source(hass, hass_storage, stored, "on")
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == ["expired"]


async def test_deadline_passed_and_template_failing_at_start_stays_off(hass: HomeAssistant, hass_storage, reasons) -> None:
    failing = "{{ states('input_number.level') | float > 5 }}"
    stored = {**OFF, "state": "waiting", "confirm_until": _iso(-timedelta(minutes=1)), "template": failing,
              "template_true": False}
    await _start(hass, hass_storage, stored, confirm="template", confirm_template=failing, confirm_minutes=5)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_reload(entry.entry_id)  # e.g. the options changed, template still failing
    await hass.async_block_till_done()
    hass.states.async_set("input_number.level", "9")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == ["not_confirmed"]


async def test_store_keeps_template_value_until_it_renders(hass: HomeAssistant, hass_storage) -> None:
    failing = "{{ states('input_number.level') | float > 5 }}"
    stored = {**OFF, "state": "on", "ends_at": _iso(timedelta(minutes=15)), "template": failing, "template_true": True}
    await _start(hass, hass_storage, stored, confirm="template", confirm_template=failing, confirm_minutes=5)
    await switch(hass, "turn_off")
    assert _stored(hass_storage, hass.config_entries.async_entries(DOMAIN)[0])["template_true"] is True


async def test_run_time_ended_and_template_failing_at_start_stays_off(hass: HomeAssistant, hass_storage, reasons) -> None:
    failing = "{{ states('input_number.level') | float > 5 }}"
    stored = {**OFF, "state": "on", "ends_at": _iso(-timedelta(minutes=5)), "template": failing, "template_true": False}
    await _start(hass, hass_storage, stored, confirm="template", confirm_template=failing, confirm_minutes=5)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set("input_number.level", "9")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert reasons == ["expired"]

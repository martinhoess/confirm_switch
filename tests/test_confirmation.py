"""Spec switch-confirmation: waiting for a trigger or a template, deadline, following the template."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import async_fire_time_changed

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .conftest import ENTITY, TEMPLATE, TRIGGER, setup_switch, switch

BY_TRIGGER = {"confirm": "trigger", "confirm_trigger": TRIGGER, "confirm_minutes": 5}
BY_TEMPLATE = {"confirm": "template", "confirm_template": TEMPLATE, "confirm_minutes": 5}


async def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, **delta: float) -> None:
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_trigger_confirms_and_run_time_starts(
    hass: HomeAssistant, reasons, freezer: FrozenDateTimeFactory
) -> None:
    await setup_switch(hass, **BY_TRIGGER)
    start = dt_util.utcnow()
    await switch(hass, "turn_on")
    state = hass.states.get(ENTITY)
    assert state.state == "on"
    assert state.attributes["waiting"] is True
    assert state.attributes["confirm_until"] == (start + timedelta(minutes=5)).isoformat()
    assert state.attributes["ends_at"] is None
    await _tick(hass, freezer, seconds=90)
    hass.bus.async_fire("test_status", {"status": "buffered"})
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).attributes["waiting"] is True
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.attributes["waiting"] is False
    assert state.attributes["confirm_until"] is None
    assert state.attributes["ends_at"] == (start + timedelta(seconds=90, minutes=20)).isoformat()
    assert reasons == ["confirmed"]


async def test_run_time_counts_from_confirmation(
    hass: HomeAssistant, calls, freezer: FrozenDateTimeFactory
) -> None:
    await setup_switch(hass, **BY_TRIGGER)
    await switch(hass, "turn_on")
    await _tick(hass, freezer, minutes=2)
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    await _tick(hass, freezer, minutes=19, seconds=59)
    assert hass.states.get(ENTITY).state == "on"
    await _tick(hass, freezer, seconds=1)
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["expire"]) == 1


async def test_trigger_while_off_does_nothing(hass: HomeAssistant, calls) -> None:
    await setup_switch(hass, **BY_TRIGGER)
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert all(not c for c in calls.values())


async def test_deadline_switches_back_without_actions(
    hass: HomeAssistant, calls, reasons, freezer: FrozenDateTimeFactory
) -> None:
    await setup_switch(hass, **BY_TRIGGER)
    await switch(hass, "turn_on")
    await _tick(hass, freezer, minutes=5)
    assert hass.states.get(ENTITY).state == "off"
    assert calls["off"] == [] and calls["expire"] == []
    assert reasons == ["not_confirmed"]
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"


async def test_presses_while_waiting_are_ignored(hass: HomeAssistant, calls, reasons) -> None:
    await setup_switch(hass, **BY_TRIGGER)
    await switch(hass, "turn_on")
    await switch(hass, "turn_off")
    await switch(hass, "turn_on")
    state = hass.states.get(ENTITY)
    assert state.state == "on" and state.attributes["waiting"] is True
    assert calls["off"] == [] and len(calls["on"]) == 1
    assert reasons == ["ignored_waiting", "ignored_waiting"]
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["off"]) == 1


async def test_template_confirms(hass: HomeAssistant, reasons) -> None:
    hass.states.async_set("input_boolean.outside", "off")
    await setup_switch(hass, **BY_TEMPLATE)
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).attributes["waiting"] is True
    hass.states.async_set("input_boolean.outside", "on")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).attributes["waiting"] is False
    assert reasons == ["confirmed"]


async def test_template_already_true_confirms_at_once(hass: HomeAssistant, calls) -> None:
    hass.states.async_set("input_boolean.outside", "on")
    await setup_switch(hass, **BY_TEMPLATE)
    await switch(hass, "turn_on")
    state = hass.states.get(ENTITY)
    assert state.state == "on" and state.attributes["waiting"] is False
    assert len(calls["on"]) == 1


async def test_template_turns_off_from_outside(hass: HomeAssistant, calls, reasons) -> None:
    hass.states.async_set("input_boolean.outside", "on")
    await setup_switch(hass, **BY_TEMPLATE)
    await switch(hass, "turn_on")
    hass.states.async_set("input_boolean.outside", "off")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert calls["off"] == [] and calls["expire"] == []
    assert reasons[-1] == "followed_off"


async def test_template_turns_on_from_outside(hass: HomeAssistant, calls, reasons) -> None:
    hass.states.async_set("input_boolean.outside", "off")
    await setup_switch(hass, **BY_TEMPLATE)
    hass.states.async_set("input_boolean.outside", "on")
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.state == "on" and state.attributes["waiting"] is False
    assert state.attributes["ends_at"] is not None
    assert calls["on"] == []
    assert reasons == ["followed_on"]


async def test_template_that_stays_true_does_not_switch_on_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass.states.async_set("input_boolean.outside", "on")
    await setup_switch(hass, **BY_TEMPLATE)
    await switch(hass, "turn_on")
    await _tick(hass, freezer, minutes=20)
    assert hass.states.get(ENTITY).state == "off"
    hass.states.async_set("input_boolean.outside", "on", {"changed": True})
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"

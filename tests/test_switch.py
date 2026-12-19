"""Spec switch-control: switching, actions, lock time, run time, attributes, icons."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .conftest import ENTITY, TEMPLATE, TRIGGER, failing_service, setup_switch, switch

BY_TRIGGER = {"confirm": "trigger", "confirm_trigger": TRIGGER, "confirm_minutes": 5}
BY_TEMPLATE = {"confirm": "template", "confirm_template": TEMPLATE, "confirm_minutes": 5}


async def test_turn_on_runs_on_action_once(hass: HomeAssistant, calls) -> None:
    await setup_switch(hass)
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).state == "on"
    assert len(calls["on"]) == 1
    await switch(hass, "turn_on")
    assert len(calls["on"]) == 1


async def test_on_action_gets_the_callers_context(hass: HomeAssistant, calls) -> None:
    await setup_switch(hass)
    context = Context()
    await hass.services.async_call("switch", "turn_on", {"entity_id": ENTITY}, blocking=True, context=context)
    await hass.async_block_till_done()
    assert calls["on"][0].context.id == context.id


async def test_failing_on_action_switches_back(hass: HomeAssistant, calls, reasons) -> None:
    failing_service(hass)
    await setup_switch(hass, on_action=[{"action": "test.fail"}])
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).state == "off"
    assert calls["off"] == []
    assert reasons == ["on_action_failed"]


async def test_turn_off_runs_off_action(hass: HomeAssistant, calls) -> None:
    await setup_switch(hass)
    await switch(hass, "turn_on")
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["off"]) == 1
    await switch(hass, "turn_off")
    assert len(calls["off"]) == 1


async def test_lock_time_ignores_second_press(
    hass: HomeAssistant, calls, reasons, freezer: FrozenDateTimeFactory
) -> None:
    await setup_switch(hass, lock_seconds=3)
    await switch(hass, "turn_on")
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "on"
    assert calls["off"] == []
    assert reasons == ["ignored_lock"]
    freezer.tick(timedelta(seconds=3))
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["off"]) == 1


async def test_lock_time_counts_from_switching_back(
    hass: HomeAssistant, calls, reasons, freezer: FrozenDateTimeFactory
) -> None:
    async def slow_fail(call: ServiceCall) -> None:
        freezer.tick(timedelta(seconds=5))  # the action takes longer than the lock time
        raise HomeAssistantError("refused")

    hass.services.async_register("test", "slow_fail", slow_fail)
    await setup_switch(hass, lock_seconds=3, on_action=[{"action": "test.slow_fail"}])
    await switch(hass, "turn_on")
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_on")
    assert reasons == ["on_action_failed", "ignored_lock"]


async def test_run_time_ends_with_expire_action(
    hass: HomeAssistant, calls, reasons, freezer: FrozenDateTimeFactory
) -> None:
    await setup_switch(hass)
    start = dt_util.utcnow()
    await switch(hass, "turn_on")
    state = hass.states.get(ENTITY)
    assert state.attributes["ends_at"] == (start + timedelta(minutes=20)).isoformat()
    assert state.attributes["waiting"] is False
    assert state.attributes["confirm_until"] is None
    freezer.tick(timedelta(minutes=20))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["expire"]) == 1
    assert calls["off"] == []
    assert reasons == ["expired"]


async def test_run_time_zero_stays_on(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await setup_switch(hass, run_minutes=0)
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).attributes["ends_at"] is None
    freezer.tick(timedelta(days=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "on"


async def test_without_actions(hass: HomeAssistant) -> None:
    await setup_switch(hass, on_action=None, off_action=None, expire_action=None)
    await switch(hass, "turn_on")
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "off"


async def test_icon_follows_state(hass: HomeAssistant) -> None:
    await setup_switch(hass, confirm="trigger", confirm_trigger=[{"trigger": "event", "event_type": "x"}],
                       confirm_minutes=5)
    assert hass.states.get(ENTITY).attributes["icon"] == "mdi:play-circle"
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).attributes["icon"] == "mdi:timer-sand"
    hass.bus.async_fire("x")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).attributes["icon"] == "mdi:pause-circle"


async def test_lock_time_also_after_run_out(hass: HomeAssistant, calls, freezer: FrozenDateTimeFactory) -> None:
    await setup_switch(hass, lock_seconds=3)
    await switch(hass, "turn_on")
    freezer.tick(timedelta(minutes=20))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).state == "off"
    assert len(calls["on"]) == 1


async def test_failing_on_action_while_waiting_switches_back(hass: HomeAssistant) -> None:
    failing_service(hass)
    await setup_switch(hass, on_action=[{"action": "test.fail"}], **BY_TRIGGER)
    await switch(hass, "turn_on")
    state = hass.states.get(ENTITY)
    assert state.state == "off"
    assert state.attributes["confirm_until"] is None and state.attributes["ends_at"] is None
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"


async def test_lock_time_after_turn_off(hass: HomeAssistant, calls, freezer: FrozenDateTimeFactory) -> None:
    await setup_switch(hass, lock_seconds=3)
    await switch(hass, "turn_on")
    freezer.tick(timedelta(seconds=4))
    await switch(hass, "turn_off")
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).state == "off" and len(calls["on"]) == 1


async def test_lock_time_after_no_confirmation(hass: HomeAssistant, calls, freezer: FrozenDateTimeFactory) -> None:
    await setup_switch(hass, lock_seconds=3, **BY_TRIGGER)
    await switch(hass, "turn_on")
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).state == "off" and len(calls["on"]) == 1


async def test_lock_time_after_template_follows(hass: HomeAssistant, calls, freezer: FrozenDateTimeFactory) -> None:
    hass.states.async_set("input_boolean.outside", "off")
    await setup_switch(hass, lock_seconds=3, **BY_TEMPLATE)
    hass.states.async_set("input_boolean.outside", "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "on" and calls["off"] == []
    freezer.tick(timedelta(seconds=10))
    hass.states.async_set("input_boolean.outside", "off")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=1))
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).state == "off" and calls["on"] == []


async def test_confirmation_does_not_restart_lock_time(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await setup_switch(hass, lock_seconds=3, **BY_TRIGGER)
    await switch(hass, "turn_on")
    freezer.tick(timedelta(seconds=2))
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=2))
    await switch(hass, "turn_off")
    assert hass.states.get(ENTITY).state == "off"


async def test_switch_works_after_renaming_its_entity_id(hass: HomeAssistant, calls) -> None:
    await setup_switch(hass)
    er.async_get(hass).async_update_entity(ENTITY, new_entity_id="switch.renamed")
    await hass.async_block_till_done()
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.renamed"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("switch.renamed").state == "on"
    assert hass.states.get("switch.renamed").attributes["ends_at"] is not None
    assert len(calls["on"]) == 1


async def test_renaming_while_on_keeps_the_run_time(
    hass: HomeAssistant, calls, reasons, freezer: FrozenDateTimeFactory
) -> None:
    await setup_switch(hass)
    await switch(hass, "turn_on")
    er.async_get(hass).async_update_entity(ENTITY, new_entity_id="switch.renamed")
    await hass.async_block_till_done()
    assert hass.states.get("switch.renamed").state == "on"
    freezer.tick(timedelta(minutes=20))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("switch.renamed").state == "off"
    assert reasons == ["expired"] and len(calls["expire"]) == 1


async def test_renaming_while_waiting_keeps_the_trigger(hass: HomeAssistant, reasons) -> None:
    await setup_switch(hass, **BY_TRIGGER)
    await switch(hass, "turn_on")
    er.async_get(hass).async_update_entity(ENTITY, new_entity_id="switch.renamed")
    await hass.async_block_till_done()
    hass.bus.async_fire("test_status", {"status": "delivered"})
    await hass.async_block_till_done()
    assert hass.states.get("switch.renamed").attributes["waiting"] is False
    assert reasons == ["confirmed"]

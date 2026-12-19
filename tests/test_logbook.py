"""Logbook: the reason of a change, translated."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import async_fire_time_changed

from homeassistant.core import HomeAssistant

from custom_components.confirm_switch.const import EVENT_CHANGED
from custom_components.confirm_switch.logbook import async_describe_events

from .conftest import ENTITY, TRIGGER, failing_service, setup_switch, switch


async def test_logbook_names_the_reason_in_german(hass: HomeAssistant) -> None:
    hass.config.language = "de"
    await setup_switch(hass, confirm="trigger", confirm_trigger=TRIGGER, confirm_minutes=5)
    described = {}
    async_describe_events(hass, lambda domain, event_type, fn: described.update({event_type: fn}))
    seen = []
    hass.bus.async_listen(EVENT_CHANGED, seen.append)
    await switch(hass, "turn_on")
    await switch(hass, "turn_off")
    entry = described[EVENT_CHANGED](seen[0])
    assert entry["message"] == "Druck ignoriert, wartet auf Bestätigung"
    assert entry["entity_id"] == ENTITY
    assert entry["name"] == "Pause test"


async def test_logbook_names_switching_back(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    hass.config.language = "de"
    await setup_switch(hass, confirm="trigger", confirm_trigger=TRIGGER, confirm_minutes=5)
    described = {}
    async_describe_events(hass, lambda domain, event_type, fn: described.update({event_type: fn}))
    seen = []
    hass.bus.async_listen(EVENT_CHANGED, seen.append)
    await switch(hass, "turn_on")
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert described[EVENT_CHANGED](seen[-1])["message"] == "zurück ohne Bestätigung"


async def test_logbook_names_the_error(hass: HomeAssistant) -> None:
    failing_service(hass)
    await setup_switch(hass, on_action=[{"action": "test.fail"}])
    described = {}
    async_describe_events(hass, lambda domain, event_type, fn: described.update({event_type: fn}))
    seen = []
    hass.bus.async_listen(EVENT_CHANGED, seen.append)
    await switch(hass, "turn_on")
    assert described[EVENT_CHANGED](seen[-1])["message"].endswith(": refused")

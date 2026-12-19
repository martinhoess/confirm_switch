"""Logbook: the reason of a change, translated."""

from __future__ import annotations



from homeassistant.core import HomeAssistant

from custom_components.confirm_switch.const import EVENT_CHANGED
from custom_components.confirm_switch.logbook import async_describe_events

from .conftest import ENTITY, TRIGGER, setup_switch, switch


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

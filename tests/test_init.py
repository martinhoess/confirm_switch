"""Removing an entry stops its timers and drops its stored state."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant.common import async_fire_time_changed

from homeassistant.core import HomeAssistant

from custom_components.confirm_switch.const import DOMAIN

from .conftest import ENTITY, setup_switch, switch


async def test_removing_the_entry_stops_everything(
    hass: HomeAssistant, calls, hass_storage, freezer: FrozenDateTimeFactory
) -> None:
    entry = await setup_switch(hass)
    await switch(hass, "turn_on")
    key = f"{DOMAIN}.{entry.entry_id}"
    await hass.async_block_till_done()
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY) is None
    assert key not in hass_storage
    freezer.tick(timedelta(minutes=20))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert calls["expire"] == []

"""Shared fixtures; only made-up names, the repo is public."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry, async_mock_service

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

from custom_components.confirm_switch.const import DOMAIN, EVENT_CHANGED

ENTITY = "switch.pause_test"
ICONS = {"icon_on": "mdi:pause-circle", "icon_off": "mdi:play-circle", "icon_waiting": "mdi:timer-sand"}
ACTIONS = {
    "on_action": [{"action": "test.on"}],
    "off_action": [{"action": "test.off"}],
    "expire_action": [{"action": "test.expire"}],
}
TRIGGER = [{"trigger": "event", "event_type": "test_status", "event_data": {"status": "delivered"}}]
TEMPLATE = "{{ is_state('input_boolean.outside', 'on') }}"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/confirm_switch."""


@pytest.fixture(autouse=True)
def calls(hass: HomeAssistant) -> dict[str, list[ServiceCall]]:
    """Record the three test actions."""
    return {name: async_mock_service(hass, "test", name) for name in ("on", "off", "expire")}


@pytest.fixture
def reasons(hass: HomeAssistant) -> list[str]:
    """Reasons of every confirm_switch_changed event."""
    seen: list[str] = []
    hass.bus.async_listen(EVENT_CHANGED, lambda event: seen.append(event.data["reason"]))
    return seen


def options(**overrides: Any) -> dict[str, Any]:
    """Options of a switch: 20 min, no lock, three actions, no confirmation."""
    return {"run_minutes": 20, "lock_seconds": 0, **ACTIONS, **ICONS, "confirm": "none", **overrides}


async def setup_switch(hass: HomeAssistant, **overrides: Any) -> MockConfigEntry:
    """Add and load a switch named Pause test."""
    entry = MockConfigEntry(domain=DOMAIN, title="Pause test", data={}, options=options(**overrides))
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def switch(hass: HomeAssistant, service: str) -> None:
    """Call switch.turn_on/turn_off on the test switch."""
    await hass.services.async_call("switch", service, {"entity_id": ENTITY}, blocking=True)
    await hass.async_block_till_done()


def failing_service(hass: HomeAssistant) -> None:
    """test.fail raises like a gateway that refuses the message."""

    async def fail(call: ServiceCall) -> None:
        raise HomeAssistantError("refused")

    hass.services.async_register("test", "fail", fail)

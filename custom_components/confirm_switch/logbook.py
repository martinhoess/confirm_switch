"""Why a confirm switch did (or did not) change, in the logbook of the switch."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.logbook import LOGBOOK_ENTRY_ENTITY_ID, LOGBOOK_ENTRY_MESSAGE, LOGBOOK_ENTRY_NAME
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.translation import async_get_cached_translations

from .const import DOMAIN, EVENT_CHANGED


@callback
def async_describe_events(
    hass: HomeAssistant,
    async_describe_event: Callable[[str, str, Callable[[Event], dict[str, Any]]], None],
) -> None:
    """Describe confirm_switch_changed with its translated reason."""

    @callback
    def describe(event: Event) -> dict[str, Any]:
        data = event.data
        reasons = async_get_cached_translations(hass, hass.config.language, "selector", DOMAIN)
        message = reasons.get(f"component.{DOMAIN}.selector.reason.options.{data['reason']}", data["reason"])
        if error := data.get("error"):
            message = f"{message}: {error}"
        state = hass.states.get(data["entity_id"])
        return {
            LOGBOOK_ENTRY_NAME: state.name if state else data["entity_id"],
            LOGBOOK_ENTRY_MESSAGE: message,
            LOGBOOK_ENTRY_ENTITY_ID: data["entity_id"],
        }

    async_describe_event(DOMAIN, EVENT_CHANGED, describe)

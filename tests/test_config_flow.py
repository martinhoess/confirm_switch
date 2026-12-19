"""Spec switch-setup: creating and changing a switch in the dialog."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path

import pytest

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.util import dt as dt_util

from custom_components.confirm_switch.const import DOMAIN, REASONS

from .conftest import ACTIONS, ENTITY, ICONS, TEMPLATE, TRIGGER, setup_switch, switch

FIRST = {"name": "Pause test", "run_minutes": 20, "lock_seconds": 0, **ACTIONS, **ICONS}


async def _user(hass: HomeAssistant, **fields):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(result["flow_id"], {**FIRST, **fields})


async def test_create_without_confirmation(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="none")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Pause test"
    assert result["options"]["run_minutes"] == 20 and isinstance(result["options"]["run_minutes"], int)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"


async def test_create_with_trigger(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="trigger")
    assert result["step_id"] == "confirm"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"confirm_trigger": TRIGGER, "confirm_minutes": 5}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    # the trigger selector stores the validated form
    assert result["options"]["confirm_trigger"] == [{**{k: v for k, v in TRIGGER[0].items() if k != "trigger"},
                                                     "platform": "event"}]
    assert result["options"]["confirm_minutes"] == 5


async def test_missing_icon_is_refused(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    fields = {k: v for k, v in FIRST.items() if k != "icon_waiting"}
    with pytest.raises(InvalidData):
        await hass.config_entries.flow.async_configure(result["flow_id"], {**fields, "confirm": "none"})


async def test_empty_actions_are_allowed(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    fields = {k: v for k, v in FIRST.items() if k not in ACTIONS}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**fields, "confirm": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert not any(key in result["options"] for key in ACTIONS)


async def test_invalid_action(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="none", on_action=[{"action": "not a service"}])
    assert result["errors"] == {"on_action": "invalid_action"}


async def test_blank_name(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="none", name="  ")
    assert result["errors"] == {"name": "name_required"}


async def test_broken_template(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="template")
    with pytest.raises(InvalidData) as err:
        await hass.config_entries.flow.async_configure(
            result["flow_id"], {"confirm_template": "{{ states( }}", "confirm_minutes": 5}
        )
    assert err.value.schema_errors == {"confirm_template": "invalid template (TemplateSyntaxError: unexpected '}', expected ')')"}


async def test_invalid_trigger(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="trigger")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"confirm_trigger": [{"trigger": "no_such_trigger"}], "confirm_minutes": 5}
    )
    assert result["errors"] == {"confirm_trigger": "invalid_trigger"}


async def test_zero_minutes_to_wait(hass: HomeAssistant) -> None:
    result = await _user(hass, confirm="trigger")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"confirm_trigger": TRIGGER, "confirm_minutes": 0}
    )
    assert result["errors"] == {"confirm_minutes": "minutes_required"}


async def test_options_keep_a_running_switch(hass: HomeAssistant, freezer) -> None:
    entry = await setup_switch(hass)
    await switch(hass, "turn_on")
    ends_at = hass.states.get(ENTITY).attributes["ends_at"]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    first = {k: v for k, v in FIRST.items() if k != "name"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**first, "run_minutes": 30, "confirm": "none"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.state == "on" and state.attributes["ends_at"] == ends_at
    assert entry.options["run_minutes"] == 30
    await switch(hass, "turn_off")
    start = dt_util.utcnow()
    await switch(hass, "turn_on")
    assert hass.states.get(ENTITY).attributes["ends_at"] == (start + timedelta(minutes=30)).isoformat()


async def test_options_drop_a_removed_action_and_confirmation(hass: HomeAssistant) -> None:
    entry = await setup_switch(hass, confirm="trigger", confirm_trigger=TRIGGER, confirm_minutes=5)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    first = {k: v for k, v in FIRST.items() if k not in ("name", "off_action")}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**first, "confirm": "none"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert "off_action" not in entry.options and "confirm_trigger" not in entry.options


async def test_options_change_confirmation(hass: HomeAssistant) -> None:
    entry = await setup_switch(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    first = {k: v for k, v in FIRST.items() if k != "name"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**first, "confirm": "template"})
    assert result["step_id"] == "confirm"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm_template": "{{ true }}", "confirm_minutes": 2}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["confirm_template"] == "{{ true }}"


def test_translations_name_every_field() -> None:
    base = Path(__file__).parents[1] / "custom_components" / DOMAIN / "translations"
    en, de = (json.loads((base / f"{lang}.json").read_text()) for lang in ("en", "de"))
    assert de["config"]["step"]["user"]["data"]["run_minutes"] == "Laufzeit"
    assert de["config"]["step"]["user"]["data"]["icon_waiting"] == "Symbol beim Warten"

    def keys(tree, prefix=""):
        if isinstance(tree, dict):
            return {k for key, value in tree.items() for k in keys(value, f"{prefix}{key}.")}
        return {prefix}

    assert keys(en) == keys(de)
    assert set(de["selector"]["reason"]["options"]) == set(REASONS)


async def test_options_new_template_keeps_a_running_switch(hass: HomeAssistant) -> None:
    hass.states.async_set("input_boolean.outside", "on")
    hass.states.async_set("input_boolean.other", "off")
    entry = await setup_switch(hass, confirm="template", confirm_template=TEMPLATE, confirm_minutes=5)
    await switch(hass, "turn_on")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "confirm_template": "{{ is_state('input_boolean.other', 'on') }}"}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "on"
    hass.states.async_set("input_boolean.other", "on")
    hass.states.async_set("input_boolean.other", "off")
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "off"

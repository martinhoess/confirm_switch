"""Set up and change a confirm switch in the UI."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, selector
from homeassistant.helpers.script import async_validate_actions_config
from homeassistant.helpers.trigger import async_validate_trigger_config

from .const import (
    CONF_CONFIRM,
    CONF_CONFIRM_MINUTES,
    CONF_CONFIRM_TEMPLATE,
    CONF_CONFIRM_TRIGGER,
    CONF_EXPIRE_ACTION,
    CONF_ICON_OFF,
    CONF_ICON_ON,
    CONF_ICON_WAITING,
    CONF_LOCK_SECONDS,
    CONF_OFF_ACTION,
    CONF_ON_ACTION,
    CONF_RUN_MINUTES,
    CONFIRM_NONE,
    CONFIRM_TEMPLATE,
    CONFIRM_TRIGGER,
    DOMAIN,
)

ACTIONS = (CONF_ON_ACTION, CONF_OFF_ACTION, CONF_EXPIRE_ACTION)


def _minutes(maximum: int) -> selector.NumberSelector:
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=0, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="min",
    ))


SWITCH_FIELDS = {
    vol.Required(CONF_RUN_MINUTES, default=0): _minutes(1440),
    vol.Required(CONF_LOCK_SECONDS, default=0): selector.NumberSelector(selector.NumberSelectorConfig(
        min=0, max=3600, step=1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="s",
    )),
    vol.Optional(CONF_ON_ACTION): selector.ActionSelector(),
    vol.Optional(CONF_OFF_ACTION): selector.ActionSelector(),
    vol.Optional(CONF_EXPIRE_ACTION): selector.ActionSelector(),
    vol.Required(CONF_ICON_ON): selector.IconSelector(),
    vol.Required(CONF_ICON_OFF): selector.IconSelector(),
    vol.Required(CONF_ICON_WAITING): selector.IconSelector(),
    vol.Required(CONF_CONFIRM, default=CONFIRM_NONE): selector.SelectSelector(selector.SelectSelectorConfig(
        options=[CONFIRM_NONE, CONFIRM_TRIGGER, CONFIRM_TEMPLATE], translation_key=CONF_CONFIRM,
    )),
}
USER_SCHEMA = vol.Schema({vol.Required(CONF_NAME): selector.TextSelector(), **SWITCH_FIELDS})
OPTIONS_SCHEMA = vol.Schema(SWITCH_FIELDS)
MINUTES_FIELD = {vol.Required(CONF_CONFIRM_MINUTES, default=5): _minutes(1440)}
TRIGGER_SCHEMA = vol.Schema({vol.Required(CONF_CONFIRM_TRIGGER): selector.TriggerSelector(), **MINUTES_FIELD})
TEMPLATE_SCHEMA = vol.Schema({vol.Required(CONF_CONFIRM_TEMPLATE): selector.TemplateSelector(), **MINUTES_FIELD})


async def _switch_options(hass: HomeAssistant, user_input: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """First step as stored options (numbers as int, empty actions dropped) and errors."""
    options: dict[str, Any] = {
        key: int(user_input[key]) if key in (CONF_RUN_MINUTES, CONF_LOCK_SECONDS) else user_input[key]
        for key in map(str, SWITCH_FIELDS)  # the schema keys are markers, the stored keys plain strings
        if key in user_input and key not in ACTIONS
    }
    errors: dict[str, str] = {}
    for key in ACTIONS:
        if not (actions := user_input.get(key)):
            continue
        try:
            await async_validate_actions_config(hass, cv.SCRIPT_SCHEMA(actions))
        except (vol.Invalid, HomeAssistantError):
            errors[key] = "invalid_action"
        options[key] = actions if isinstance(actions, list) else [actions]
    return options, errors


async def _confirm_options(
    hass: HomeAssistant, kind: str, user_input: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Second step as stored options and errors."""
    errors: dict[str, str] = {}
    minutes = int(user_input[CONF_CONFIRM_MINUTES])
    if minutes <= 0:
        errors[CONF_CONFIRM_MINUTES] = "minutes_required"
    if kind == CONFIRM_TRIGGER:
        triggers = user_input[CONF_CONFIRM_TRIGGER]
        triggers = triggers if isinstance(triggers, list) else [triggers]
        try:
            await async_validate_trigger_config(hass, cv.TRIGGER_SCHEMA(triggers))
        except (vol.Invalid, HomeAssistantError):
            errors[CONF_CONFIRM_TRIGGER] = "invalid_trigger"
        return {CONF_CONFIRM_TRIGGER: triggers, CONF_CONFIRM_MINUTES: minutes}, errors
    # the template selector already refuses a template that does not parse
    return {CONF_CONFIRM_TEMPLATE: user_input[CONF_CONFIRM_TEMPLATE], CONF_CONFIRM_MINUTES: minutes}, errors


class _ConfirmStep:
    """Second step shared by config and options flow: what confirms and how long to wait."""

    _options: dict[str, Any]

    def _confirm_schema(self, values: dict[str, Any]) -> vol.Schema:
        schema = TRIGGER_SCHEMA if self._options[CONF_CONFIRM] == CONFIRM_TRIGGER else TEMPLATE_SCHEMA
        return self.add_suggested_values_to_schema(schema, values)  # type: ignore[attr-defined]


class ConfirmSwitchConfigFlow(_ConfirmStep, ConfigFlow, domain=DOMAIN):
    """One entry per switch."""

    VERSION = 1

    def __init__(self) -> None:
        self._options = {}
        self._name = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> ConfirmSwitchOptionsFlow:
        return ConfirmSwitchOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._options, errors = await _switch_options(self.hass, user_input)
            self._name = user_input[CONF_NAME].strip()
            if not self._name:
                errors[CONF_NAME] = "name_required"
            if not errors:
                if self._options[CONF_CONFIRM] == CONFIRM_NONE:
                    return self.async_create_entry(title=self._name, data={}, options=self._options)
                return await self.async_step_confirm()
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input or {}),
            errors=errors,
        )

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            confirm, errors = await _confirm_options(self.hass, self._options[CONF_CONFIRM], user_input)
            if not errors:
                return self.async_create_entry(title=self._name, data={}, options={**self._options, **confirm})
        return self.async_show_form(
            step_id="confirm", data_schema=self._confirm_schema(user_input or {}), errors=errors,
        )


class ConfirmSwitchOptionsFlow(_ConfirmStep, OptionsFlowWithReload):
    """Change everything but the name; the entry reloads and keeps its state."""

    def __init__(self) -> None:
        self._options = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._options, errors = await _switch_options(self.hass, user_input)
            if not errors:
                if self._options[CONF_CONFIRM] == CONFIRM_NONE:
                    return self.async_create_entry(data=self._options)
                return await self.async_step_confirm()
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(OPTIONS_SCHEMA, user_input or self.config_entry.options),
            errors=errors,
        )

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            confirm, errors = await _confirm_options(self.hass, self._options[CONF_CONFIRM], user_input)
            if not errors:
                return self.async_create_entry(data={**self._options, **confirm})
        return self.async_show_form(
            step_id="confirm", data_schema=self._confirm_schema(user_input or self.config_entry.options),
            errors=errors,
        )

"""The confirm switch: off, waiting for confirmation, on."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Context, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import (
    TrackTemplate,
    TrackTemplateResult,
    async_track_point_in_utc_time,
    async_track_template_result,
)
from homeassistant.helpers.script import Script, async_validate_actions_config
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.template import Template, result_as_boolean
from homeassistant.helpers.trigger import async_initialize_triggers, async_validate_trigger_config
from homeassistant.util import dt as dt_util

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
    CONFIRM_TEMPLATE,
    CONFIRM_TRIGGER,
    DOMAIN,
    EVENT_CHANGED,
    STATE_OFF,
    STATE_ON,
    STATE_WAITING,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """One switch per entry."""
    async_add_entities([ConfirmSwitch(hass, entry)])


def _time(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


class ConfirmSwitch(SwitchEntity):
    """Virtual switch that runs actions, waits for a confirmation and runs out."""

    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        self._opt = entry.options
        self._attr_unique_id = entry.entry_id
        self._attr_name = entry.title
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._state = STATE_OFF
        self._ends_at: datetime | None = None
        self._confirm_until: datetime | None = None
        self._switched_at: datetime | None = None
        self._scripts: dict[str, Script] = {}
        self._unsub_end: CALLBACK_TYPE | None = None
        self._unsub_deadline: CALLBACK_TYPE | None = None
        self._unsub_trigger: CALLBACK_TYPE | None = None
        self._template_true: bool | None = None
        self._stored_template_true: bool | None = None
        self._removed = False
        self._resumed = False

    # --- state shown to Home Assistant

    @property
    def is_on(self) -> bool:
        return self._state != STATE_OFF

    @property
    def icon(self) -> str:
        return {
            STATE_OFF: self._opt[CONF_ICON_OFF],
            STATE_WAITING: self._opt[CONF_ICON_WAITING],
            STATE_ON: self._opt[CONF_ICON_ON],
        }[self._state]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "waiting": self._state == STATE_WAITING,
            "ends_at": self._ends_at.isoformat() if self._ends_at else None,
            "confirm_until": self._confirm_until.isoformat() if self._confirm_until else None,
        }

    # --- lifecycle

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        # defining this hook makes Home Assistant rename in place; without it, it removes and re-adds this same
        # object, and _removed would stay set (deprecated path, gone in 2027.11)
        super().async_entity_id_changed(old_entity_id)

    async def async_added_to_hass(self) -> None:
        stored = await self._store.async_load() or {}
        self._state = stored.get("state", STATE_OFF)
        self._ends_at = _time(stored.get("ends_at"))
        self._confirm_until = _time(stored.get("confirm_until"))
        self._switched_at = _time(stored.get("switched_at"))
        # a value stored for another template (changed in the options) says nothing about this one
        if stored.get("template") == self._opt.get(CONF_CONFIRM_TEMPLATE):
            self._stored_template_true = stored.get("template_true")
        for key in (CONF_ON_ACTION, CONF_OFF_ACTION, CONF_EXPIRE_ACTION):
            if self._opt.get(key):
                # like Core's template entities: the validated form, not only the schema
                actions = await async_validate_actions_config(self.hass, cv.SCRIPT_SCHEMA(self._opt[key]))
                self._scripts[key] = Script(
                    self.hass, actions, f"{self._entry.title} {key}", DOMAIN, script_mode="parallel",
                )
        if self._opt.get(CONF_CONFIRM) == CONFIRM_TEMPLATE:
            info = async_track_template_result(
                self.hass, [TrackTemplate(Template(self._opt[CONF_CONFIRM_TEMPLATE], self.hass), None)],
                self._template_changed,
            )
            self.async_on_remove(info.async_remove)
            info.async_refresh()  # sets the baseline now, not at the first change
        # catch up after start, so that the actions find the entities they switch
        self.async_on_remove(async_at_started(self.hass, self._resume))

    async def async_will_remove_from_hass(self) -> None:
        # unload or reload: stop timers and listeners, keep the stored state; a call still running on this
        # entity must neither write the store nor start timers, the new entity owns them
        self._removed = True
        self._cancel_end()
        self._cancel_waiting()

    async def _resume(self, _hass: HomeAssistant) -> None:
        self._resumed = True
        now = dt_util.utcnow()
        expired = self._state == STATE_ON and self._ends_at is not None and self._ends_at <= now
        if expired:
            # the run time ended while Home Assistant was down; it stays off, the template does not switch it on again.
            # The old value is used up before saving, so that a reload does not bring it back.
            self._stored_template_true = None
            await self._expired(now)
        if (
            not expired
            and self._state != STATE_WAITING
            and self._opt.get(CONF_CONFIRM) == CONFIRM_TEMPLATE
            and None not in (self._stored_template_true, self._template_true)
            and self._template_true != self._stored_template_true
        ):
            # the template changed while Home Assistant was down
            await self._follow_template(bool(self._template_true))
        if self._state == STATE_WAITING:
            if self._confirm_until is None or self._confirm_until <= now:
                self._stored_template_true = None  # used up, as for the run time above
                await self._not_confirmed()
            else:
                await self._start_waiting()
                if self._template_true:
                    await self._confirmed(None)
        elif self._state == STATE_ON and self._ends_at is not None:
            self._schedule_end()
        if (
            self._opt.get(CONF_CONFIRM) == CONFIRM_TEMPLATE
            and self._template_true is not None
            and self._stored_template_true != self._template_true
        ):
            await self._save()  # the baseline for the next restart, also when nothing changed

    # --- services

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self._ignored():
            return
        if self._state != STATE_OFF:
            return
        context = self._context
        now = dt_util.utcnow()
        self._switched_at = now
        if self._opt.get(CONF_CONFIRM) in (CONFIRM_TRIGGER, CONFIRM_TEMPLATE):
            self._state = STATE_WAITING
            self._confirm_until = now + timedelta(minutes=self._opt[CONF_CONFIRM_MINUTES])
            await self._save()
            await self._start_waiting()
        else:
            self._state = STATE_ON
            self._start_run(now)
            await self._save()
        try:
            await self._run(CONF_ON_ACTION, context)
        except Exception as err:  # noqa: BLE001 - any failing action switches back
            _LOGGER.warning("%s: action on switching on failed: %s", self.entity_id, err)
            self._cancel_end()
            self._cancel_waiting()
            self._state = STATE_OFF
            self._ends_at = self._confirm_until = None
            self._switched_at = dt_util.utcnow()
            await self._save()
            self._fire("on_action_failed", context, error=str(err))
            return
        if self._state == STATE_WAITING and self._template_true:
            await self._confirmed(context)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self._ignored():
            return
        if self._state != STATE_ON:
            return
        context = self._context
        self._cancel_end()
        self._state = STATE_OFF
        self._ends_at = None
        self._switched_at = dt_util.utcnow()
        await self._save()
        try:
            await self._run(CONF_OFF_ACTION, context)
        except Exception as err:  # noqa: BLE001 - it is off already, only report
            _LOGGER.warning("%s: action on switching off failed: %s", self.entity_id, err)

    def _ignored(self) -> bool:
        """Swallow a call during the lock time or while waiting, and say so in the logbook."""
        lock = self._opt.get(CONF_LOCK_SECONDS, 0)
        if lock and self._switched_at and dt_util.utcnow() - self._switched_at < timedelta(seconds=lock):
            self._fire("ignored_lock", self._context)
            return True
        if self._state == STATE_WAITING:
            self._fire("ignored_waiting", self._context)
            return True
        return False

    # --- run time

    def _start_run(self, now: datetime) -> None:
        minutes = self._opt.get(CONF_RUN_MINUTES, 0)
        self._ends_at = now + timedelta(minutes=minutes) if minutes else None
        self._schedule_end()

    def _schedule_end(self) -> None:
        self._cancel_end()
        if self._ends_at is not None and not self._removed:
            self._unsub_end = async_track_point_in_utc_time(self.hass, self._expired, self._ends_at)

    def _cancel_end(self) -> None:
        if self._unsub_end:
            self._unsub_end()
            self._unsub_end = None

    async def _expired(self, _now: datetime) -> None:
        self._unsub_end = None
        if self._state != STATE_ON:
            return
        context = Context()
        self._state = STATE_OFF
        self._ends_at = None
        self._switched_at = dt_util.utcnow()
        await self._save()
        self._fire("expired", context)
        try:
            await self._run(CONF_EXPIRE_ACTION, context)
        except Exception as err:  # noqa: BLE001 - it is off already, only report
            _LOGGER.warning("%s: action on run out failed: %s", self.entity_id, err)

    # --- confirmation

    async def _start_waiting(self) -> None:
        """Listen for the trigger (if any) and watch the deadline."""
        self._cancel_waiting()
        if self._removed:
            return
        if self._confirm_until is not None:
            self._unsub_deadline = async_track_point_in_utc_time(
                self.hass, self._deadline_passed, self._confirm_until
            )
        if self._opt.get(CONF_CONFIRM) == CONFIRM_TRIGGER:
            # stored raw as the selector gave it; attaching needs the validated form
            triggers = await async_validate_trigger_config(self.hass, cv.TRIGGER_SCHEMA(self._opt[CONF_CONFIRM_TRIGGER]))
            if self._removed or self._state != STATE_WAITING:
                return
            unsub = await async_initialize_triggers(
                self.hass, triggers, self._triggered, DOMAIN, self.entity_id, _LOGGER.log,
            )
            if self._removed or self._state != STATE_WAITING:
                if unsub:
                    unsub()
                return
            self._unsub_trigger = unsub

    def _cancel_waiting(self) -> None:
        for unsub in (self._unsub_deadline, self._unsub_trigger):
            if unsub:
                unsub()
        self._unsub_deadline = self._unsub_trigger = None

    async def _triggered(self, _run_variables: dict[str, Any], context: Context | None = None) -> None:
        await self._confirmed(context)

    async def _confirmed(self, context: Context | None) -> None:
        if self._state != STATE_WAITING:
            return
        self._cancel_waiting()
        self._state = STATE_ON
        self._confirm_until = None
        self._start_run(dt_util.utcnow())
        await self._save()
        self._fire("confirmed", context)

    async def _deadline_passed(self, _now: datetime) -> None:
        self._unsub_deadline = None
        await self._not_confirmed()

    async def _not_confirmed(self) -> None:
        if self._state != STATE_WAITING:
            return
        self._cancel_waiting()
        self._state = STATE_OFF
        self._confirm_until = None
        self._switched_at = dt_util.utcnow()
        await self._save()
        self._fire("not_confirmed", Context())

    @callback
    def _template_changed(self, _event: Any, updates: list[TrackTemplateResult]) -> None:
        result = updates[-1].result
        if isinstance(result, Exception):
            _LOGGER.warning("%s: confirmation template failed: %s", self.entity_id, result)
            return
        now_true = result_as_boolean(result)
        before, self._template_true = self._template_true, now_true
        if not self._resumed:
            # entities still load during start (also while starting); _resume compares with the value stored
            # before the restart
            return
        if before is None:
            # first valid result after the start, e.g. the template failed while its source loaded
            before = self._stored_template_true
        if before is None or before == now_true:
            # first result only sets the baseline; only changes count
            if now_true and self._state == STATE_WAITING:
                self.hass.async_create_task(self._confirmed(None))
            return
        self.hass.async_create_task(self._follow_template(now_true))

    async def _follow_template(self, now_true: bool) -> None:
        if now_true and self._state == STATE_WAITING:
            await self._confirmed(None)
        elif now_true and self._state == STATE_OFF:
            self._state = STATE_ON
            self._switched_at = dt_util.utcnow()
            self._start_run(self._switched_at)
            await self._save()
            self._fire("followed_on", None)
        elif not now_true and self._state == STATE_ON:
            self._cancel_end()
            self._state = STATE_OFF
            self._ends_at = None
            self._switched_at = dt_util.utcnow()
            await self._save()
            self._fire("followed_off", None)
        else:
            await self._save()  # keeps the stored template value current

    # --- helpers

    async def _run(self, key: str, context: Context | None) -> None:
        if script := self._scripts.get(key):
            await script.async_run(context=context)

    async def _save(self) -> None:
        if self._removed:
            return
        self.async_write_ha_state()
        await self._store.async_save({
            "template": self._opt.get(CONF_CONFIRM_TEMPLATE),
            # keeps the stored value while the template has not rendered since the start
            "template_true": self._template_true if self._template_true is not None else self._stored_template_true,
            "state": self._state,
            "ends_at": self._ends_at.isoformat() if self._ends_at else None,
            "confirm_until": self._confirm_until.isoformat() if self._confirm_until else None,
            "switched_at": self._switched_at.isoformat() if self._switched_at else None,
        })

    def _fire(self, reason: str, context: Context | None, **extra: str) -> None:
        if self._removed:
            return
        self.hass.bus.async_fire(
            EVENT_CHANGED, {"entity_id": self.entity_id, "reason": reason, **extra}, context=context,
        )

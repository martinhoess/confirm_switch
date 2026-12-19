"""Constants of confirm_switch."""

from __future__ import annotations

DOMAIN = "confirm_switch"
EVENT_CHANGED = f"{DOMAIN}_changed"
STORAGE_VERSION = 1

CONF_RUN_MINUTES = "run_minutes"
CONF_LOCK_SECONDS = "lock_seconds"
CONF_ON_ACTION = "on_action"
CONF_OFF_ACTION = "off_action"
CONF_EXPIRE_ACTION = "expire_action"
CONF_ICON_ON = "icon_on"
CONF_ICON_OFF = "icon_off"
CONF_ICON_WAITING = "icon_waiting"
CONF_CONFIRM = "confirm"
CONF_CONFIRM_TRIGGER = "confirm_trigger"
CONF_CONFIRM_TEMPLATE = "confirm_template"
CONF_CONFIRM_MINUTES = "confirm_minutes"

CONFIRM_NONE = "none"
CONFIRM_TRIGGER = "trigger"
CONFIRM_TEMPLATE = "template"

STATE_OFF = "off"
STATE_WAITING = "waiting"
STATE_ON = "on"

# reasons in the logbook; plain on/off already show as state changes there
REASONS = (
    "confirmed",
    "not_confirmed",
    "expired",
    "on_action_failed",
    "ignored_lock",
    "ignored_waiting",
    "followed_on",
    "followed_off",
)

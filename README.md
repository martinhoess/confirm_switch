# Confirm Switch

Home Assistant custom integration for virtual switches that do something when you switch them, can
wait for a confirmation from outside, and switch off by themselves after a run time.

One switch replaces a helper, an automation and a timer: the actions, the confirmation and the run
time are all set in the switch's own dialog. There is no YAML, no custom card and no extra entity.

Use it for switches that exist only for logic, such as "pause the motion light for 90 minutes" or
"send a command and wait for the delivery report". For real devices that should switch off after a
time, use [Run Timer](https://github.com/martinhoess/run_timer) instead.

## Installation

HACS → Integrations → ⋮ → Custom repositories → add `https://github.com/martinhoess/confirm_switch`
as *Integration* → install **Confirm Switch** → restart Home Assistant.

Requires Home Assistant 2026.12.2 or newer.

## Setup

Settings → Devices & services → Helpers → Create helper → **Confirm Switch**. One entry per switch.

| Field | Meaning |
|---|---|
| Name | Name of the switch and its entity (`switch.<name>`). |
| Run time | Minutes until it switches off by itself; 0 keeps it on until switched off. |
| Lock time | Seconds after each switching in which every press is ignored; 0 for none. |
| Action when switched on | Runs when the switch is turned on. If it fails, the switch goes back to off. |
| Action when switched off | Runs whenever the switch is turned off, by anyone (dashboard, voice, automation). |
| Action when the run time ends | Runs instead of the off action when the run time ends. |
| Icon on / off / while waiting | The icon for each state. |
| Confirmation | None, a trigger or a template; a second step asks for it and for how long to wait. |

Everything but the name can be changed later with **Configure**. A running switch keeps its state.

## Behaviour

- **Switching on** runs the on action. With a confirmation, the switch shows `on` with the waiting
  icon and the attribute `waiting: true` until the confirmation arrives. Presses in that time are
  ignored. Without a confirmation in time it goes back to off, without any action.
- **The run time** starts when the switch is on and confirmed. When it ends, the switch goes off and
  runs the run-time action, not the off action.
- **Switching off** runs the off action, whoever switches it off.
- **A template confirmation** also keeps the switch in step afterwards: when the template turns
  false the switch goes off, when it turns true the switch goes on, both without actions. Only
  changes count, so a template that stays true does not switch it on again after the run time.
  A source that is `unavailable` or `unknown` usually renders as false, so the switch goes off
  (without actions) when the source drops out. Write the template so that it stays true then if
  that is not wanted.
- **Restarts**: state, end of the run time and end of the waiting time survive a restart of Home
  Assistant. A run time that ended while Home Assistant was down is caught up after the start. A
  trigger that fired while Home Assistant was down is lost.
- **Attributes**: `waiting`, `ends_at` (end of the run time) and `confirm_until` (end of the waiting
  time), for dashboards.
- **Logbook**: why the switch changed or ignored a press (confirmed, no confirmation in time, run time
  ended, on action failed, ignored during lock time or while waiting, followed its template).

To plan a switch-on ahead, add a Run Timer entry with default run time 0 for the switch: Run Timer
plans the start, Confirm Switch keeps the run time.

## Examples

**Pause an automation for 90 minutes**: run time 90, on action `automation.turn_off` for the
automation, off action and run-time action `automation.turn_on` for the same automation, no
confirmation.

**Send a command and wait for the delivery report**: run time 20, on action sends the command
(for example an SMS service), off action sends the stop command, no run-time action. Confirmation
by trigger: the event the gateway fires for a delivered message, filtered by recipient and status,
waiting time 5 minutes. If the message is not delivered in time, the switch goes back to off.

## License

[WTFPL](LICENSE)

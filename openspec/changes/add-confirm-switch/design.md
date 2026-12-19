# Design

## Context

Neues Repo, noch kein Code. Vorbilder im Haus: `run_timer` (eigener Controller, `Store` je Eintrag, Timer über
`async_track_point_in_utc_time`, Config-Flow ohne YAML) und `anysms` (eigene Ereignisse samt Logbuch-Beschreibung).
Aus Home Assistant Core: der Template-Schalter, dessen Dialog Aktionen über den Aktions-Wähler annimmt. Den
Auslöser-Wähler (`TriggerSelector`) und den Aktions-Wähler (`ActionSelector`) gibt es in `helpers/selector.py`
(geprüft im Paket `homeassistant`, Dezember 2026). Mindestversion und Testpaket: Home Assistant 2026.12.2 mit
`pytest-homeassistant==2026.12.2`, wie bei den anderen eigenen Integrationen.

## Goals / Non-Goals

**Goals:**
- Ein Zustandsautomat je Schalter mit drei Zuständen (aus, wartet, an), der sich vollständig testen lässt.
- Dieselben Bausteine wie eine Automation: Aktionen laufen über das Skript-Werkzeug von HA, Auslöser über die
  Trigger-Helfer, Templates über die Template-Verfolgung. Keine eigene Auswertung von Bedingungen.

**Non-Goals:**
- Kein Gerät je Schalter, keine zusätzlichen Entitäten (Zahl, Sensor), keine Dienste außer `turn_on`/`turn_off`.
- Keine Bedingungen vor dem Einschalten. Wer eine braucht, legt sie in die Ein-Aktion.

## Decisions

**Zustand intern, nach außen `on`/`off`.** Der Schalter kennt `off`, `waiting` und `on`. Nach außen ist `waiting` ein
`on` mit Attribut `waiting: true` und eigenem Symbol (Spec `switch-confirmation`). Alternative „eigener Zustand
`waiting`“ geht bei einem `switch` nicht, und ein `select` taugt nicht als Kachel zum Schalten.

**Speichern in `Store` statt `RestoreEntity`.** Jeder Wechsel schreibt Zustand, `ends_at`, `confirm_until` und den
Zeitpunkt des letzten Wechsels (für die Sperrzeit) sofort in `Store(confirm_switch.<entry_id>)`. `RestoreEntity`
sichert nur beim Herunterfahren und alle 15 min; nach einem Stromausfall wäre der Stand alt. So macht es auch run_timer.

**Aktionen über `helpers.script.Script`.** Je Aktion ein `Script` mit `script_mode=parallel`, gestartet mit dem Kontext
des Aufrufs (`turn_on`/`turn_off`) bzw. einem eigenen Kontext für Ablauf. Auslöser und Frist sind schon vor der
Ein-Aktion angemeldet, damit auch ein sehr schneller Bericht zählt. Der Aufruf wartet auf das Ende der Aktion und
schaltet zurück, wenn sie mit einem Fehler endet (Spec `switch-control`); ein abgelehnter Versand fällt so sofort auf,
nicht erst am Ende der Frist. Die Aktionen laufen in der validierten Form (`async_validate_actions_config`), wie bei den
Template-Entitäten von Core.

**Bestätigung per Auslöser über `async_initialize_triggers`.** Der Auslöser wird nur für die Wartezeit angemeldet und
danach wieder abgemeldet, auch nach einem Neustart mit Restfrist. Gespeichert wird die Liste, die der
`TriggerSelector` liefert; geprüft beim Speichern mit `async_validate_trigger_config`.

**Bestätigung per Template über `async_track_template_result`.** Das Template ist für die Lebensdauer des Eintrags
angemeldet, nicht nur in der Wartezeit, weil es den Zustand auch danach führt. Ausgewertet werden nur Wechsel
(falsch → wahr, wahr → falsch), damit ein Template, das wahr bleibt, nach dem Ablauf der Laufzeit nicht sofort wieder
einschaltet. Beim Speichern prüft der Template-Wähler nur, ob es sich parsen lässt; ein Fehler beim Rendern zur
Laufzeit wird geloggt und zählt nicht als Wechsel. Wechsel während des Starts zählen nicht, weil Quellen noch laden;
nach dem Start wird der Wert mit dem vor dem Neustart gespeicherten verglichen.

**Sperrzeit als Zeitstempel.** Ein Aufruf innerhalb von `lock_seconds` Sekunden nach dem letzten Wechsel wird ignoriert.
Kein eigener Timer nötig.

**Logbuch über ein eigenes Ereignis.** Die Integration feuert `confirm_switch_changed` (`entity_id`, `reason`) mit dem
Kontext des Auslösers; `logbook.py` beschreibt es mit übersetztem Grund. So macht es anysms. Alternative
`logbook.log`: hängt nicht am Kontext und lässt sich nicht übersetzen.

**Symbole über die Eigenschaft `icon`.** Die drei Pflichtfelder liefern das Symbol je Zustand. Übersetzungen per
`icons.json` reichen nicht, weil sie keine frei gewählten Symbole je Eintrag kennen. Ein Symbol, das jemand in den
Entitätseinstellungen setzt, gewinnt wie überall in HA.

**Optionsdialog in zwei Schritten.** Schritt 1: Laufzeit, Sperrzeit, drei Aktionen, Symbole, Art der Bestätigung.
Schritt 2 nur bei Auslöser oder Template: das Feld dazu und die Frist. So bleibt der Dialog ohne Bestätigung kurz.

## Risks / Trade-offs

- [Ein Bericht trifft während eines Neustarts ein und geht verloren] → Schalter springt nach der Frist zurück, obwohl die
  Heizung läuft. Bewusst hingenommen; der Logbuch-Eintrag „zurück ohne Bestätigung“ macht es sichtbar.
- [Der Aktions-Wähler im Optionsdialog verhält sich anders als im Automations-Editor] → früh im Live-Test auf der Testinstanz
  prüfen (Aufgabe 2.4), notfalls Aktionen als YAML-Textfeld.
- [Neue HA-Version ändert die Trigger-Helfer] → GitHub Actions gegen die gepinnte Version, Pin bei jedem Ausrollen
  nachziehen wie bei run_timer.
- [Die Ein-Aktion hängt lange] → Wartezeit beginnt erst danach; die Frist schützt nicht. Hingenommen, weil die
  Aktionen kurze Dienstaufrufe sind.

## Migration Plan

Neues Repo, nichts zu migrieren. Ausrollen per HACS/Marketplace als Custom Repository; welche Schalter einer
Installation es ersetzt und in welcher Reihenfolge, steht außerhalb des Repos. Rückweg: Eintrag löschen, Integration
entfernen.

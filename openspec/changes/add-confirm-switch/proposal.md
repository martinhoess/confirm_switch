# Proposal

## Why

Manche Schalter in Home Assistant gibt es nur für die Logik: Sie lösen etwas aus, warten auf eine Rückmeldung von außen
und gehen nach einer Zeit wieder aus. Heute braucht jeder davon einen Helfer, eine Automation oder einen Node-RED-Ablauf
und oft noch einen Laufzeit-Eintrag, verteilt auf mehrere Stellen. Ein zweiter Druck auf die Kachel kann dabei Geld
kosten, etwa eine SMS, die gleich wieder ausschaltet. `confirm_switch` bündelt das in einer Entität, die sich ganz im
Einrichtungsdialog einstellen lässt.

## What Changes

- Neue Integration `confirm_switch`: ein Eintrag je Schalter, jeder Eintrag liefert eine `switch`-Entität ohne Gerät
  dahinter.
- Im Einrichtungs- und Optionsdialog: Name, Laufzeit, Sperrzeit, Aktion beim Einschalten, Aktion beim Ausschalten,
  Aktion bei Ablauf, Bestätigung per Auslöser oder Template mit Frist, je ein Symbol für an, aus und „wartet“.
- Einschalten führt die Ein-Aktion aus. Ist eine Bestätigung eingestellt, steht der Schalter bis zu ihrem Eintreffen auf
  „an“ mit Warte-Symbol, ignoriert jeden Druck und springt zurück, wenn die Frist ohne Bestätigung abläuft.
- Ausschalten über die Entität (Kachel, Sprache, HomeKit, Automation) führt die Aus-Aktion aus. Ablauf der Laufzeit führt
  stattdessen die Ablauf-Aktion aus, der Rücksprung ohne Bestätigung keine Aktion.
- Eine Bestätigung per Template führt den Zustand auch danach: Wird es falsch, geht der Schalter aus, wird es wahr, geht
  er an, jeweils ohne Aktion.
- Laufzeit, Wartezeit und Zustand überstehen einen Neustart von Home Assistant.
- Logbuch-Einträge mit Grund (ignoriert, zurückgesprungen, abgelaufen) und Attribute für Restzeit und Wartezustand.
- Nicht Teil davon: echte Geräte (bleiben bei run_timer), Vorplanen (über einen run_timer-Eintrag mit Laufzeit 0),
  YAML-Konfiguration, eigene Lovelace-Karte.

## Capabilities

### New Capabilities

- `switch-setup`: Anlegen und Ändern eines Schalters im Dialog, Pflicht- und optionale Felder, Prüfung der Eingaben,
  Symbole, Name und Entität.
- `switch-control`: Ein- und Ausschalten, die drei Aktionen, Sperrzeit, Laufzeit mit Ablauf, Verhalten nach einem
  Neustart, Logbuch und Attribute.
- `switch-confirmation`: Warten auf eine Bestätigung per Auslöser oder Template, Frist und Rücksprung, Ignorieren von
  Drücken in der Wartezeit, Nachführen des Zustands durch das Template.

### Modified Capabilities

Keine (neues Repo).

## Impact

- Neues Repo `martinhoess/confirm_switch` (GitHub, öffentlich, WTFPL) mit `custom_components/confirm_switch`, Tests mit
  `pytest-homeassistant`, GitHub Actions (hassfest, HACS, pytest).
- Keine neuen Abhängigkeiten außer Home Assistant selbst; Mindestversion 2026.12.2.
- Die Umstellung bestehender Schalter einer Installation gehört zum Ausrollen dort und steht nicht im Repo.

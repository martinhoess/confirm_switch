# Spec Delta

## Purpose

Legt fest, wie ein Schalter von confirm_switch im Dialog von Home Assistant angelegt und geändert wird, welche Felder es
gibt und welche Entität daraus entsteht.

## ADDED Requirements

### Requirement: Ein Eintrag je Schalter
Die Integration SHALL je Konfigurationseintrag genau eine `switch`-Entität anlegen. Ein Eintrag entsteht über
„Integration hinzufügen“ und lässt sich wie jeder andere umbenennen, neu laden und löschen. YAML-Konfiguration SHALL NOT
unterstützt werden.

#### Scenario: Schalter anlegen
- **WHEN** jemand die Integration mit dem Namen „Pause Test“ und gültigen Pflichtfeldern hinzufügt
- **THEN** gibt es einen Eintrag „Pause Test“ und eine Entität `switch.pause_test` im Zustand `off`
- **AND** Beleg: pytest `tests/test_config_flow.py`

#### Scenario: Schalter löschen
- **WHEN** der Eintrag gelöscht wird
- **THEN** verschwindet die Entität, und keine Aktion des Schalters läuft mehr an
- **AND** Beleg: pytest `tests/test_init.py`

### Requirement: Felder des Dialogs
Der Dialog SHALL diese Felder anbieten: Name, Laufzeit in Minuten (0 = ohne Ablauf), Sperrzeit in Sekunden (Standard 0),
Aktion beim Einschalten, Aktion beim Ausschalten, Aktion bei Ablauf, Art der Bestätigung (keine, Auslöser, Template)
mit Auslöser bzw. Template und Frist, sowie je ein Symbol für an, aus und wartet. Die drei Aktionen SHALL optional sein,
die drei Symbole Pflicht.

#### Scenario: Ohne Symbol
- **WHEN** jemand den Dialog ohne Symbol für „wartet“ absendet
- **THEN** zeigt der Dialog einen Fehler am Feld und legt nichts an
- **AND** Beleg: pytest `tests/test_config_flow.py`

#### Scenario: Aktionen leer
- **WHEN** jemand alle drei Aktionen leer lässt
- **THEN** entsteht der Schalter trotzdem und schaltet ohne Aktion
- **AND** Beleg: pytest `tests/test_config_flow.py`

### Requirement: Bestätigung braucht Frist
Wählt jemand eine Bestätigung per Auslöser oder Template, SHALL der Dialog das passende Feld und eine Frist in Minuten
(größer als 0) verlangen. Ein ungültiges Template oder ein Auslöser, den Home Assistant nicht annimmt, SHALL als Fehler
am Feld gemeldet werden.

#### Scenario: Template fehlerhaft
- **WHEN** jemand als Bestätigung das Template `{{ states( }}` einträgt
- **THEN** meldet der Dialog einen Fehler am Template-Feld und speichert nichts
- **AND** Beleg: pytest `tests/test_config_flow.py`

#### Scenario: Frist fehlt
- **WHEN** jemand einen Auslöser als Bestätigung wählt und die Frist auf 0 setzt
- **THEN** meldet der Dialog einen Fehler an der Frist
- **AND** Beleg: pytest `tests/test_config_flow.py`

### Requirement: Ändern über Konfigurieren
Alle Felder außer dem Namen SHALL sich über „Konfigurieren“ ändern lassen. Eine Änderung SHALL den Eintrag neu laden und
ab dem nächsten Schalten gelten; ein laufender Schalter SHALL dabei seinen Zustand behalten.

#### Scenario: Laufzeit ändern, während er an ist
- **WHEN** der Schalter an ist und jemand die Laufzeit von 20 auf 30 min ändert
- **THEN** bleibt er an, das bisherige Ende gilt weiter, und das nächste Einschalten nimmt 30 min
- **AND** Beleg: pytest `tests/test_config_flow.py`

#### Scenario: Template ändern, während er an ist
- **WHEN** der Schalter mit Template-Bestätigung an ist und jemand ein Template einträgt, das gerade falsch ist
- **THEN** bleibt er an; erst ein späterer Wechsel des neuen Templates führt ihn nach
- **AND** Beleg: pytest `tests/test_config_flow.py`

### Requirement: Symbol nach Zustand
Die Entität SHALL das eingestellte Symbol für an, für aus und für wartet zeigen, je nach ihrem Zustand.

#### Scenario: Symbol beim Warten
- **WHEN** der Schalter eingeschaltet ist und auf die Bestätigung wartet
- **THEN** zeigt die Entität das Symbol für „wartet“, nach der Bestätigung das für „an“
- **AND** Beleg: pytest `tests/test_switch.py`

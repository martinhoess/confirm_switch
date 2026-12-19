# Spec Delta

## Purpose

Legt fest, wie ein Schalter von confirm_switch nach dem Einschalten auf eine Bestätigung von außen wartet, was in der
Wartezeit gilt und wie ein Template den Zustand danach weiterführt.

## ADDED Requirements

### Requirement: Warten auf die Bestätigung
Ist eine Bestätigung eingestellt, SHALL der Schalter nach dem Einschalten auf `on` stehen, `waiting` auf `true` setzen
und auf die Bestätigung warten, höchstens bis zum Ende der Frist. Ohne eingestellte Bestätigung SHALL er sofort als
bestätigt gelten.

#### Scenario: Bestätigung per Auslöser
- **WHEN** der Auslöser ein Ereignis `test_status` mit `status: delivered` ist und dieses Ereignis 90 s nach dem
  Einschalten kommt
- **THEN** steht der Schalter auf `on`, `waiting` wird `false`, und die Laufzeit beginnt
- **AND** Beleg: pytest `tests/test_confirmation.py`

#### Scenario: Bestätigung per Template
- **WHEN** das Template während der Wartezeit von falsch auf wahr wechselt
- **THEN** gilt der Schalter als bestätigt
- **AND** Beleg: pytest `tests/test_confirmation.py`

#### Scenario: Template schon wahr
- **WHEN** das Template beim Einschalten schon wahr ist
- **THEN** gilt der Schalter sofort als bestätigt
- **AND** Beleg: pytest `tests/test_confirmation.py`

### Requirement: Auslöser nur in der Wartezeit
Ein Auslöser SHALL nur während der Wartezeit zählen. Kommt er, während der Schalter aus oder schon bestätigt ist, SHALL
er nichts ändern.

#### Scenario: Auslöser ohne Einschalten
- **WHEN** das Ereignis des Auslösers kommt, während der Schalter aus ist
- **THEN** bleibt er aus, und keine Aktion läuft
- **AND** Beleg: pytest `tests/test_confirmation.py`

### Requirement: Rücksprung ohne Bestätigung
Kommt bis zum Ende der Frist keine Bestätigung, SHALL der Schalter auf `off` gehen, ohne Aus- oder Ablauf-Aktion.

#### Scenario: Frist abgelaufen
- **WHEN** die Frist 5 min beträgt und keine Bestätigung kommt
- **THEN** steht der Schalter nach 5 min auf `off`, keine Aus- oder Ablauf-Aktion lief, und das Logbuch nennt
  „zurück ohne Bestätigung“
- **AND** Beleg: pytest `tests/test_confirmation.py`

### Requirement: Drücke in der Wartezeit
Während der Wartezeit SHALL der Schalter jedes `turn_off` und `turn_on` ignorieren und das ins Logbuch schreiben.

#### Scenario: Ausschalten beim Warten
- **WHEN** der Schalter wartet und ein Benutzer ihn ausschaltet
- **THEN** bleibt er an und wartet weiter, die Aus-Aktion läuft nicht
- **AND** Beleg: pytest `tests/test_confirmation.py`

#### Scenario: Ausschalten nach der Bestätigung
- **WHEN** der Schalter bestätigt ist und ein Benutzer ihn ausschaltet
- **THEN** geht er aus, und die Aus-Aktion läuft
- **AND** Beleg: pytest `tests/test_confirmation.py`

### Requirement: Template führt den Zustand
Bei einer Bestätigung per Template SHALL der Schalter auch nach der Wartezeit dem Template folgen: Wechselt es von wahr
auf falsch, während er an ist, SHALL er ohne Aktion ausgehen. Wechselt es von falsch auf wahr, während er aus ist, SHALL
er ohne Ein-Aktion angehen und als bestätigt gelten; eine Laufzeit beginnt dann ebenfalls.

#### Scenario: Von außen ausgeschaltet
- **WHEN** der Schalter bestätigt an ist und das Template falsch wird
- **THEN** steht er auf `off`, und weder Aus- noch Ablauf-Aktion lief
- **AND** Beleg: pytest `tests/test_confirmation.py`

#### Scenario: Von außen eingeschaltet
- **WHEN** der Schalter aus ist und das Template wahr wird
- **THEN** steht er auf `on`, und die Ein-Aktion lief nicht
- **AND** Beleg: pytest `tests/test_confirmation.py`

### Requirement: Warten übersteht einen Neustart
Startet Home Assistant während der Wartezeit neu, SHALL der Schalter nach dem Start mit der restlichen Frist weiter
warten. Eine Bestätigung, die während des Stillstands kam, SHALL dabei verloren gehen dürfen; ein Template SHALL nach
dem Start ausgewertet werden. Wechsel des Templates während des Starts SHALL NOT zählen; stattdessen SHALL der Wert
nach dem Start mit dem vor dem Neustart gespeicherten verglichen werden, und nur ein Unterschied führt den Zustand nach.

#### Scenario: Neustart beim Warten
- **WHEN** die Frist 5 min beträgt und Home Assistant nach 1 min neu startet
- **THEN** wartet der Schalter nach dem Start weiter und springt 5 min nach dem Einschalten zurück, wenn nichts kommt
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Quelle lädt erst beim Start
- **WHEN** der Schalter aus ist, das Template vor dem Neustart wahr war und seine Quelle erst während des Starts geladen wird,
  auch erst beim Ereignis `homeassistant_start` wie Template-Sensoren und Gruppen
- **THEN** bleibt der Schalter aus
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Template wirft beim Start noch einen Fehler
- **WHEN** der Schalter an war, das Template vor dem Neustart wahr war, beim Start einen Fehler wirft, solange seine Quelle
  lädt, und danach falsch ist
- **THEN** vergleicht er das erste gültige Ergebnis mit dem gespeicherten Wert und geht ohne Aktion aus
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Frist im Stillstand abgelaufen, Template erst später gültig
- **WHEN** der Schalter wartete, die Frist im Stillstand endete und das Template beim Start einen Fehler wirft und erst
  danach wahr ist
- **THEN** geht er ohne Aktion aus und bleibt aus
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Template im Stillstand falsch geworden
- **WHEN** der Schalter an war, das Template vor dem Neustart wahr war und nach dem Start falsch ist
- **THEN** geht er ohne Aktion aus
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Auslöser nach dem Neustart
- **WHEN** der Schalter nach einem Neustart weiter wartet und dann das Ereignis des Auslösers kommt
- **THEN** gilt er als bestätigt
- **AND** Beleg: pytest `tests/test_restore.py`

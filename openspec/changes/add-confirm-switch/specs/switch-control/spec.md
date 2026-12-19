# Spec Delta

## Purpose

Legt fest, was beim Ein- und Ausschalten eines Schalters von confirm_switch geschieht: welche Aktion wann läuft, wie
Sperrzeit und Laufzeit wirken und was nach einem Neustart von Home Assistant gilt.

## ADDED Requirements

### Requirement: Einschalten führt die Ein-Aktion aus
`switch.turn_on` auf einen ausgeschalteten Schalter SHALL ihn auf `on` setzen und die Aktion beim Einschalten ausführen,
mit dem Kontext des Aufrufs. Ein `turn_on` auf einen eingeschalteten Schalter SHALL nichts tun.

#### Scenario: Einschalten
- **WHEN** ein Benutzer den ausgeschalteten Schalter einschaltet
- **THEN** steht er auf `on`, und die Ein-Aktion lief genau einmal
- **AND** Beleg: pytest `tests/test_switch.py`

#### Scenario: Zweites Einschalten
- **WHEN** der Schalter an ist und erneut `turn_on` kommt
- **THEN** läuft die Ein-Aktion kein zweites Mal
- **AND** Beleg: pytest `tests/test_switch.py`

### Requirement: Fehlgeschlagene Ein-Aktion
Scheitert die Ein-Aktion mit einem Fehler, SHALL der Schalter sofort auf `off` zurückgehen, ohne die Aus-Aktion
auszuführen, und den Grund ins Logbuch schreiben.

#### Scenario: Aktion wirft Fehler
- **WHEN** die Ein-Aktion einen Dienst aufruft, der mit einem Fehler endet
- **THEN** steht der Schalter danach auf `off`, die Aus-Aktion lief nicht, und das Logbuch nennt den Fehler
- **AND** Beleg: pytest `tests/test_switch.py`

### Requirement: Ausschalten führt die Aus-Aktion aus
Jedes `switch.turn_off` auf einen eingeschalteten, bestätigten Schalter SHALL ihn auf `off` setzen und die Aktion beim
Ausschalten ausführen, egal wer es aufruft (Benutzer, Automation, Sprache, HomeKit). Ein `turn_off` auf einen
ausgeschalteten Schalter SHALL nichts tun.

#### Scenario: Ausschalten durch eine Automation
- **WHEN** eine Automation den eingeschalteten Schalter ausschaltet
- **THEN** steht er auf `off`, und die Aus-Aktion lief genau einmal
- **AND** Beleg: pytest `tests/test_switch.py`

### Requirement: Sperrzeit
Ist eine Sperrzeit größer als 0 eingestellt, SHALL der Schalter nach jedem Wechsel zwischen an und aus für diese Dauer
jedes `turn_on` und `turn_off` ignorieren und das ins Logbuch schreiben, auch nach Ablauf, Rücksprung und Nachführen
durch das Template. Die Bestätigung ist kein solcher Wechsel.

#### Scenario: Doppeldruck
- **WHEN** die Sperrzeit 3 s beträgt und 1 s nach dem Einschalten ein `turn_off` kommt
- **THEN** bleibt der Schalter an, die Aus-Aktion läuft nicht, und das Logbuch nennt „ignoriert, Sperrzeit“
- **AND** Beleg: pytest `tests/test_switch.py`

#### Scenario: Druck kurz nach dem Ablauf
- **WHEN** die Sperrzeit 3 s beträgt und 1 s nach dem Ablauf der Laufzeit ein `turn_on` kommt
- **THEN** bleibt der Schalter aus, und die Ein-Aktion läuft nicht
- **AND** Beleg: pytest `tests/test_switch.py`

#### Scenario: Druck nach dem Rücksprung
- **WHEN** die Sperrzeit 3 s beträgt, die Ein-Aktion 5 s dauert und dann mit einem Fehler endet, und 1 s nach dem
  Rücksprung ein `turn_on` kommt
- **THEN** bleibt der Schalter aus, und das Logbuch nennt „ignoriert, Sperrzeit“
- **AND** Beleg: pytest `tests/test_switch.py`

#### Scenario: Nach der Sperrzeit
- **WHEN** die Sperrzeit 3 s beträgt und 4 s nach dem Einschalten ein `turn_off` kommt
- **THEN** geht der Schalter aus, und die Aus-Aktion läuft
- **AND** Beleg: pytest `tests/test_switch.py`

### Requirement: Laufzeit und Ablauf
Bei einer Laufzeit größer als 0 SHALL der Schalter nach deren Ende auf `off` gehen und statt der Aus-Aktion die Aktion
bei Ablauf ausführen. Die Laufzeit SHALL mit dem Einschalten beginnen, bei eingestellter Bestätigung erst mit deren
Eintreffen. Bei Laufzeit 0 SHALL er an bleiben, bis jemand ausschaltet.

#### Scenario: Ablauf
- **WHEN** die Laufzeit 20 min beträgt und der Schalter ohne Bestätigung eingeschaltet wurde
- **THEN** steht er nach 20 min auf `off`, die Ablauf-Aktion lief einmal, die Aus-Aktion nicht
- **AND** Beleg: pytest `tests/test_switch.py`

#### Scenario: Laufzeit ab Bestätigung
- **WHEN** die Bestätigung 2 min nach dem Einschalten kommt und die Laufzeit 20 min beträgt
- **THEN** geht der Schalter 22 min nach dem Einschalten aus
- **AND** Beleg: pytest `tests/test_confirmation.py`

### Requirement: Attribute für die Anzeige
Die Entität SHALL als Attribute zeigen, ob sie wartet (`waiting`), wann die Laufzeit endet (`ends_at`) und wann die Frist
der Bestätigung endet (`confirm_until`); ein Attribut ohne Wert SHALL `null` sein.

#### Scenario: Ende sichtbar
- **WHEN** der Schalter mit 20 min Laufzeit eingeschaltet wird
- **THEN** zeigt `ends_at` Zeitpunkt des Einschaltens plus 20 min, `waiting` ist `false`
- **AND** Beleg: pytest `tests/test_switch.py`

### Requirement: Neustart von Home Assistant
Zustand, Ende der Laufzeit und Frist SHALL einen Neustart überstehen. Ist die Laufzeit während des Stillstands
abgelaufen, SHALL der Schalter nach dem Start ausgehen und die Ablauf-Aktion ausführen. Ist die Frist abgelaufen, SHALL
er ohne Aktion ausgehen. Sonst SHALL er mit der Restzeit weiterlaufen bzw. weiter warten.

#### Scenario: Neustart mitten in der Laufzeit
- **WHEN** der Schalter mit 20 min Laufzeit läuft und Home Assistant nach 5 min neu startet
- **THEN** ist er nach dem Start an und geht 20 min nach dem Einschalten aus, mit Ablauf-Aktion
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Laufzeit im Stillstand abgelaufen
- **WHEN** das Ende der Laufzeit in die Zeit fällt, in der Home Assistant aus war
- **THEN** geht der Schalter gleich nach dem Start aus, und die Ablauf-Aktion läuft einmal
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Laufzeit abgelaufen und Template falsch geworden
- **WHEN** der Schalter mit Template-Bestätigung an war, seine Laufzeit im Stillstand endete und das Template nach dem
  Start falsch ist
- **THEN** geht er mit Ablauf-Aktion aus, und das Logbuch nennt „abgelaufen“
- **AND** Beleg: pytest `tests/test_restore.py`

#### Scenario: Laufzeit abgelaufen und Template wahr geworden
- **WHEN** der Schalter mit Template-Bestätigung an war, seine Laufzeit im Stillstand endete und das Template vor dem
  Neustart falsch, nach dem Start wahr ist
- **THEN** geht er mit Ablauf-Aktion aus und bleibt aus
- **AND** Beleg: pytest `tests/test_restore.py`

### Requirement: Logbuch mit Grund
Ein- und Ausschalten SHALL als normaler Zustandswechsel im Logbuch stehen. Zusätzlich SHALL die Integration mit Grund
ins Logbuch schreiben: bestätigt, abgelaufen, zurück ohne Bestätigung, Ein-Aktion fehlgeschlagen, ignoriert (Sperrzeit
oder wartet), ein- oder ausgeschaltet durch das Template.

#### Scenario: Rücksprung im Logbuch
- **WHEN** der Schalter mangels Bestätigung zurückspringt
- **THEN** steht im Logbuch des Schalters „zurück ohne Bestätigung“
- **AND** Beleg: pytest `tests/test_logbook.py`

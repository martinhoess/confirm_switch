# Tasks

## 1. Gerüst

- [x] 1.1 `manifest.json` (Domain `confirm_switch`, Version 0.1.0, `config_flow: true`, `integration_type: helper`), `hacs.json` (Mindestversion 2026.12.2), `requirements_test.txt` mit `pytest-homeassistant==2026.12.2`, `.github/workflows/validate.yml` nach dem Muster von run_timer; belegt, wenn `pytest` ohne Tests leer durchläuft und hassfest lokal „Invalid integrations: 0“ meldet
- [x] 1.2 `.claude/verify.md` mit Testaufruf, hassfest-Aufruf und Deploy-Weg; belegt, wenn `mother` den Testaufruf aus der Datei ausführt

## 2. Einrichtung (Spec `switch-setup`)

- [x] 2.1 Config-Flow: Name, Laufzeit, Sperrzeit, drei Aktionen (`ActionSelector`), drei Symbole (`IconSelector`, Pflicht), Art der Bestätigung; zweiter Schritt mit Auslöser (`TriggerSelector`) oder Template und Frist; belegt mit `tests/test_config_flow.py` (Szenarien „Schalter anlegen“, „Ohne Symbol“, „Aktionen leer“, „Template fehlerhaft“ als Fehler des Template-Wählers am Feld, „Frist fehlt“)
- [x] 2.2 Optionsdialog mit denselben Feldern außer dem Namen, Neuladen des Eintrags, laufender Zustand bleibt; belegt mit `tests/test_config_flow.py` (Szenarien „Laufzeit ändern, während er an ist“, „Template ändern, während er an ist“)
- [x] 2.3 Übersetzungen en und de für Dialog, Fehler und Logbuch-Gründe; belegt, wenn hassfest ohne Fehler durchläuft und `tests/test_config_flow.py` die deutschen Feldnamen findet
- [ ] 2.4 Früher Live-Test: Ordner auf die Testinstanz kopieren, einen Schalter mit Aktion und Auslöser im Dialog anlegen und wieder öffnen; belegt, wenn Aktion und Auslöser nach dem Wiederöffnen unverändert im Dialog stehen (Risiko aus design.md)

## 3. Schalten (Spec `switch-control`)

- [x] 3.1 Schalter-Entität mit Zustand aus/wartet/an, Ein-Aktion mit Kontext, Rücksprung bei Fehler der Ein-Aktion, Aus-Aktion bei jedem `turn_off`; belegt mit `tests/test_switch.py` (Szenarien „Einschalten“, „Zweites Einschalten“, „Aktion wirft Fehler“, „Ausschalten durch eine Automation“)
- [x] 3.2 Sperrzeit; belegt mit `tests/test_switch.py` (Szenarien „Doppeldruck“, „Druck kurz nach dem Ablauf“, „Druck nach dem Rücksprung“, „Nach der Sperrzeit“)
- [x] 3.3 Laufzeit, Ablauf mit Ablauf-Aktion, Attribute `waiting`, `ends_at`, `confirm_until`, Symbol je Zustand; belegt mit `tests/test_switch.py` (Szenarien „Ablauf“, „Ende sichtbar“, „Symbol beim Warten“)
- [x] 3.4 Speichern in `Store` bei jedem Wechsel und Wiederherstellen nach dem Start samt Nachholen eines verpassten Ablaufs; belegt mit `tests/test_restore.py` (Szenarien „Neustart mitten in der Laufzeit“, „Laufzeit im Stillstand abgelaufen“, „Laufzeit abgelaufen und Template falsch geworden“, „Laufzeit abgelaufen und Template wahr geworden“)
- [x] 3.5 Ereignis `confirm_switch_changed` und `logbook.py` mit übersetztem Grund; Entfernen des Eintrags räumt Timer, Listener und `Store` auf; belegt mit `tests/test_logbook.py` und `tests/test_init.py` (Szenarien „Rücksprung im Logbuch“, „Schalter löschen“)

## 4. Bestätigung (Spec `switch-confirmation`)

- [x] 4.1 Bestätigung per Auslöser, angemeldet nur in der Wartezeit, Frist mit Rücksprung ohne Aktion, Drücke in der Wartezeit ignoriert; belegt mit `tests/test_confirmation.py` (Szenarien „Bestätigung per Auslöser“, „Auslöser ohne Einschalten“, „Frist abgelaufen“, „Ausschalten beim Warten“, „Ausschalten nach der Bestätigung“, „Laufzeit ab Bestätigung“)
- [x] 4.2 Bestätigung per Template mit Auswertung der Wechsel, Nachführen des Zustands ohne Aktion; belegt mit `tests/test_confirmation.py` (Szenarien „Bestätigung per Template“, „Template schon wahr“, „Von außen ausgeschaltet“, „Von außen eingeschaltet“)
- [x] 4.3 Weiter warten nach einem Neustart mit Restfrist, Auslöser neu anmelden, Template nach dem Start mit dem gespeicherten Wert vergleichen, Wechsel während des Starts nicht zählen; belegt mit `tests/test_restore.py` (Szenarien „Neustart beim Warten“, „Auslöser nach dem Neustart“, „Quelle lädt erst beim Start“, „Template wirft beim Start noch einen Fehler“, „Frist im Stillstand abgelaufen, Template erst später gültig“, „Template im Stillstand falsch geworden“)

## 5. Doku und Abnahme

- [ ] 5.1 README (englisch) mit Installation, Feldern, Beispielen „Pause für eine Automation“ und „Befehl mit Zustellbericht“ ohne Daten der eigenen Installation; belegt, wenn ein Leser die beiden Beispiele aus dem README im Dialog nachbauen kann (Prüfung im Live-Test 5.2)
- [ ] 5.2 Live-Test auf der Testinstanz: Pause mit 1 min Laufzeit (Ein-, Ablauf-Aktion, Logbuch), Rücksprung ohne Bestätigung mit einem Test-Ereignis, Neustart während der Laufzeit; belegt durch die Logbuch-Einträge der drei Läufe
- [ ] 5.3 Review mit `ash`, Findings beheben, `mother` auf `.claude/verify.md` grün, `ripley` danach; belegt durch deren Berichte ohne offene 🔴/🟡

## Workflow follow-up

- GitHub-Repo `martinhoess/confirm_switch` anlegen und pushen, sobald 5.3 grün ist; Release 0.1.0 mit Tag.
- Auf der eigenen Instanz per Marketplace installieren und die vorgesehenen Schalter umstellen (Ablauf außerhalb des Repos).
- Change archivieren, nachdem `mother` grün gemeldet hat.

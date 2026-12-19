# confirm_switch — Verify-Kontrakt

Diese Datei sagt Prüf-Agents (`mother`, `jones`, `ash`), was in diesem Repo gilt.
Was hier nicht steht, wird nicht geraten. Öffentliches Repo: nichts aus der eigenen Installation.

## Prüfen (führt `mother` aus)

```bash
uv run -q --python 3.14 --no-project --with-requirements requirements_test.txt python -m pytest -q -p no:cacheprovider
```

- `requirements_test.txt` pinnt `pytest-homeassistant==2026.12.2` (Paketversion = HA-Version), `hacs.json` →
  `homeassistant` ist dieselbe Mindestversion. Ändert sich eins, ziehen beide im selben Commit mit.
- Python 3.14, `uv` baut eine Wegwerf-Umgebung. `pytest.ini` braucht `-p no:respx`.
- Die Aktionen der Tests sind Testdienste (`test.on`, `test.off`, `test.expire`), es wird nichts Echtes geschaltet.
- Stand 2026-12-19: 61 grün (HA 2026.12.2).
- `hassfest` lokal (Beleg 2026-12-19: „Invalid integrations: 0“), Core-Skripte im Tag der Testversion:

  ```bash
  git clone -q --depth 1 --branch 2026.12.2 --filter=blob:none --sparse https://github.com/home-assistant/core.git <tmp>/core
  git -C <tmp>/core sparse-checkout set script packages/hassfest
  cd <tmp>/core && PYTHONPATH=packages/hassfest uv run -q --python 3.14 --no-project --with-requirements <repo>/requirements_test.txt \
    --with ruff --with tqdm python -m script.hassfest --integration-path <repo>/custom_components/confirm_switch
  ```

- GitHub Actions (`.github/workflows/validate.yml`): hassfest, HACS-Prüfung, pytest.

## Deploy (führt niemand automatisch aus)

- Version: `custom_components/confirm_switch/manifest.json` → `version`; vor jedem Ausrollen hochzählen.
- Weg: GitHub-Release mit Tag = Version, Installation per HACS/Marketplace als Custom Repository. Eine neue
  Integration braucht beim ersten Mal einen Neustart von Home Assistant, Updates ebenfalls.
- Zielinstanz und Umstellung bestehender Schalter stehen im Wiki `confirm_switch` (öffentliches Repo: hier nur das
  Allgemeine).
- Beleg, dass der Stand läuft: jeder confirm_switch-Eintrag im Zustand `loaded` (Config-Entries-API) und
  `/config/custom_components/confirm_switch/manifest.json` mit der erwarteten `version`.

# HydroColumn Home Assistant Integration

This repository contains the standalone Home Assistant custom integration for
HydroColumn controllers.

## Invariants

- Use only the controller's authenticated HTTP API with the `X-Hydro-Key`
  header. Do not add MQTT or Digest-authenticated flows.
- Never log, diagnose, export, or commit API keys or live network identifiers.
- Keep all controller requests serialized. The default live interval is 60
  seconds; config is refreshed every 10 minutes and usage every 30 minutes.
- Do not poll controller history or operational logs. Home Assistant Recorder
  and Logbook own HA-side history.
- The only controller mutations are the Battery Backup Mode, nutrient automatic
  dosing, and pH automatic dosing switches.
- Relay state is output intent, not observed physical device state.
- Dashboard exports resolve entity IDs from stable unique IDs at export time,
  omit unresolved entities, and never edit Home Assistant configuration files.
- The dashboard may use the integration's own bundled `hydrocolumn-*` Lovelace
  cards (served and injected by the integration itself) but must not depend on
  any third-party (HACS) frontend card. Those cards render only entity state and
  Recorder history — they never contact the controller.

## Release

- Keep `manifest.json` and `pyproject.toml` versions synchronized.
- Use PEP 440 prerelease versions such as `0.1.0b0`.
- Run Ruff, compileall, pytest, Hassfest, and HACS validation before release.

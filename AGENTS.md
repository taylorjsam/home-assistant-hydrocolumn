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

## Maintainer documentation

- Read `ARCHITECTURE.md` before making non-trivial controller, entity,
  dashboard-export, bundled-card, or responsive-layout changes. It records the
  data flow, source-of-truth files, mobile/desktop layout constraints, frontend
  caching behavior, and safe change playbooks.
- Keep `ARCHITECTURE.md` and `README.md` accurate when a user-visible contract
  or maintainer workflow changes. Keep the detailed build record in
  `FIRMWARE_BUILDS.md`; it is release history, not a place for secrets or live
  network details.

## Release

- Keep `manifest.json` and `pyproject.toml` versions synchronized.
- Use PEP 440 prerelease versions such as `0.1.0b0`.
- Run Ruff, compileall, pytest, Hassfest, and HACS validation before release.

<!-- firmware-build-log-guidance:start -->
## Integration build log workflow

- The canonical integration build ID is the `version` in
  `custom_components/hydrocolumn/manifest.json`, mirrored exactly in
  `pyproject.toml` and `uv.lock`. Preserve the existing PEP 440 prerelease
  format, currently `0.1.0bN`.
- Every intentional repository change requires one new build ID, including
  integration code, bundled frontend assets, dashboard exports, documentation,
  tests, and tooling. Before making the change, inspect the current ID and
  `FIRMWARE_BUILDS.md`, then select the next unused ID; never reuse an ID.
- In the same change, update all three version locations, add the matching
  user-facing `FIRMWARE_BUILDS.md` entry, and verify version parity and that
  the log contains the new build heading. Preserve existing build history and
  unrelated worktree changes.
- Keep build notes concise and operator-facing. For security work, describe
  the protection or required safe action without exposing routes, commands,
  authentication/token details, bypass mechanics, payloads, secrets, private
  infrastructure, or targetable deployment information. Redaction alone does
  not remediate an exposed secret: notify the operator so it can be rotated
  and repository history assessed.
<!-- firmware-build-log-guidance:end -->

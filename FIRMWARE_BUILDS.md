# HydroColumn Integration Builds

This file tracks released integration builds by the canonical `version` value
in `custom_components/hydrocolumn/manifest.json`, mirrored in `pyproject.toml`
and `uv.lock`. Entries are ordered newest first and are concise, operator-facing
release notes.

## Rules

- Advance the build ID and add its matching entry in every intentional
  repository change. Never reuse a build ID.
- Keep the version in `manifest.json`, `pyproject.toml`, and `uv.lock` exactly
  synchronized.
- Preserve historical entries; correct them only when recorded facts are wrong.
- Describe security work by outcome and safe operator action. Do not publish
  protected routes, commands, authentication or token formats, missing checks,
  bypass conditions, payloads, secrets, private infrastructure, or targetable
  deployment details.
- If a secret is discovered, rotate it and assess repository history; removing
  it from this file alone is not remediation.

## 0.1.0b8 - 2026-12-28

### Fixed

- Restored weekly compatibility tests after a test dependency changed.
  Installed integrations and controller behavior are unaffected.

## 0.1.0b7 - 2026-12-16

### Changed

- Listed HydroColumn under Garden & plants and added recurring compatibility
  checks for newer Home Assistant releases. Controller behavior is unchanged.

## 0.1.0b6 - 2026-12-16

### Fixed

- Show controller health problems and discard readings mixed across a restart.
- Report when a switch change cannot be confirmed. Check the controller before
  trying again.
- Refresh pump details even when the pump stays idle, and limit retries when
  Home Assistant history is unavailable.
- Keep controller identifiers out of polling logs.

## 0.1.0b5 - 2026-12-16

### Fixed

- Made the automated HTTPS verification test work on Linux runners.
  Controller behavior is unchanged.

## 0.1.0b4 - 2026-12-16

### Changed

- Added secure controller discovery and automatic certificate setup. Update
  controller firmware to `v0.1.264-b` or later and confirm the fingerprint
  in Home Assistant once to reconnect an existing installation.

## 0.1.0b3 - 2026-08-07

### Added

- Added a maintainer guide covering safe controller changes, entity contracts,
  dashboard export/layout, bundled cards, frontend caching, validation, and
  release handoff.

## 0.1.0b2 - 2026-08-07

### Added

- Established the integration build history and mandatory build-ID workflow.

### Fixed

- Kept nutrient-reserve bars live while avoiding unnecessary Recorder history requests.
- Improved dashboard feedback for rejected control changes and retry behavior for
  bundled card registration.
- Made dashboard exports resilient to controller renames and temporary entity
  unavailability.
- Prevented controller connection errors from exposing network addresses.

### Notes

- Earlier build history was not reconstructed when this log was introduced.

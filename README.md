# HydroColumn for Home Assistant

A local, API-key authenticated Home Assistant integration for HydroColumn-4
hydroponic controllers by VerdureIQ.

It is deliberately monitoring-first. Home Assistant can read controller state,
record long-term sensor history, and display an exported HydroColumn dashboard.
The only controller controls exposed are:

- Battery Backup Mode
- Nutrient automatic dosing
- pH automatic dosing

The integration does **not** use MQTT, request the controller's web password, run
dosing pumps directly, clear faults, refill bottles, calibrate sensors, or expose
destructive controller operations.

## Requirements

- Home Assistant 2026.6 or newer
- HydroColumn firmware `v0.1.253-b` or newer
- Home Assistant and the controller able to reach each other on the local network
- One permanent HydroColumn API token

In the HydroColumn web interface, open **Settings → API Access**, create a named
permanent token such as `Home Assistant`, and copy its 32-character value when it
is shown. HydroColumn stores only a one-way digest and cannot display the token
again.

The controller currently serves HTTP on the local LAN. Do not expose it through a
public tunnel. Prefer a DHCP reservation or local DNS name when `.local` multicast
does not cross your network or VLAN boundaries.

## Installation

### HACS custom repository

1. In HACS, add `https://github.com/taylorjsam/home-assistant-hydrocolumn` as a
   custom **Integration** repository.
2. Download **HydroColumn** and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**, then select
   **HydroColumn**.
4. Select the discovered controller or enter its IP address, hostname, or root
   URL—such as `192.168.1.42` or `hydrocolumn-f61b44.local`—and paste the
   permanent token. No username or web password is requested.

### Manual

Copy `custom_components/hydrocolumn` into Home Assistant's
`config/custom_components/` directory, restart Home Assistant, and use the same
UI setup flow.

## Controller load

The default low-load profile sends requests serially and never has more than one
request in flight per controller:

| Data | Endpoint cadence |
|---|---:|
| Live sensors + status | Every 60 seconds (two sequential requests) |
| Configuration/bottle state | Every 10 minutes |
| 24-hour usage rollup | Every 30 minutes |

This is about 128 requests/hour in steady state. The live interval can be changed
to 15, 30, 60, 120, or 300 seconds from the integration's options. Slow data
keeps its fixed cadence. Controller `/api/history` and persistent `logs.*` are
never polled; Home Assistant Recorder and Logbook provide HA-side history.

## Entities

The controller device includes:

- EC, pH, air/water temperature, humidity, reservoir volume and percentage
- Flood, low-water, water-level sensor, active-fault, and chemistry freshness
- Grow-light and circulation **output intent** (physical three-way overrides are
  not observable by the ESP32)
- Controller/dosing/chemistry status and automatic-dosing readiness
- Remaining volume and percentage for Micro, Gro, Bloom, pH Down, and pH Up
- Channel-owned pump status and last-dose context
- 24-hour water, automatic-dose, refill, and runtime rollups
- Disabled-by-default diagnostics for firmware, uptime, memory, reset reason,
  ADC, warmup, IP, and mDNS state

Primary numerical measurements use Home Assistant device/state classes so
Recorder can build statistics. Rolling 24-hour aggregates intentionally do not
claim to be lifetime totals.

## Dashboard export

Press **Export dashboard** on the HydroColumn device. The integration writes a
stable YAML file under `config/dashboards/` with the installation's current
entity IDs and creates a persistent notification containing the exact
`configuration.yaml` registration block.

The generated dashboard has two views, laid out with Home Assistant's grouped
**sections**:

- **At a glance** — a status banner, a responsive row of live-metric tiles (EC,
  pH, water/air temperature, humidity, reservoir level) each with a sparkline and
  24-hour range, the nutrient bottles as refill-aware level bars, and the system
  status chips (grow light, circulation, dosing, flood, the three controls, and
  the dosing pumps)
- **Details** — HydroColumn-styled native history graphs (EC, pH, temperature,
  humidity) with native hover and click-through, plus styled 24-hour usage and
  controller summaries

The health banner, sparkline tiles, system summary, level bars, pump list, switches,
and Details wrappers are rendered by small `hydrocolumn-*` Lovelace cards that
**ship with the integration and load themselves** — there is no HACS package or
dashboard resource to install. They only read entity state and Home Assistant
Recorder history; they never contact the controller. The Details wrappers host
Home Assistant's built-in history graph and entity cards internally, preserving
their native hover, more-info, and Recorder behavior while applying the forest
surface and stable per-metric graph colors.

To match HydroColumn's dark-forest look, copy the bundled theme
[`hydrocolumn-theme.yaml`](custom_components/hydrocolumn/dashboards/hydrocolumn-theme.yaml)
into `config/themes/` — the views set `theme: hydrocolumn`, so the palette applies
automatically once the theme is installed.

The export button overwrites the same deterministic file when run again. It
never edits `configuration.yaml` and omits cards for entities that are disabled
or not registered.

## Troubleshooting

- **Invalid authentication:** revoke the old token if appropriate, create a new
  permanent token, and complete the integration's reauthentication flow.
- **`.local` stopped resolving:** reconfigure the entry with a reserved IP or
  local DNS URL. The controller can remain healthy even when multicast discovery
  is unavailable.
- **Controller unavailable:** verify direct access from the Home Assistant host.
  A transient timeout is not treated as a controller reboot.
- **A dosing switch was rejected:** HydroColumn may return a conflict while a
  chemistry/pump transaction is active or circulation is safety-locked. Resolve
  the condition and try again; the persisted controller switch is left unchanged.

Download integration diagnostics from the device page when opening an issue.
Credentials and network identifiers are redacted.

## Development

For the architecture, dashboard/card contracts, responsive-layout rules, safe
change playbooks, and release handoff checklist, read the maintainer
[architecture guide](ARCHITECTURE.md). Build history and the required build-ID
workflow live in [FIRMWARE_BUILDS.md](FIRMWARE_BUILDS.md).

```bash
uv sync --dev
uv run ruff check .
uv run python -m compileall custom_components/hydrocolumn tests
uv run pytest
```

Licensed under the [MIT License](LICENSE).

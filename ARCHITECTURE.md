# HydroColumn integration maintainer guide

This guide is the handoff document for maintainers and coding agents. Read it
before changing the controller integration, dashboard exporter, bundled cards,
or release metadata. It describes the implemented system and the constraints
that keep it safe, low-load, and responsive on desktop and mobile.

The user-facing setup and troubleshooting guide is in [README.md](README.md).
The build history is in [FIRMWARE_BUILDS.md](FIRMWARE_BUILDS.md). Repository
invariants that must never be relaxed are in [AGENTS.md](AGENTS.md).

## System boundaries

HydroColumn is a monitoring-first, local Home Assistant integration. Its
runtime has three deliberately separate layers:

```text
HydroColumn controller
  authenticated HTTPS API
        │  one serialized client per config entry
        ▼
HydroColumnApiClient → HydroColumnCoordinator → HA entities / device registry
                                                 │
                                                 ├─ Home Assistant Recorder
                                                 │    (all graph history)
                                                 ▼
Dashboard exporter → generated YAML → bundled hydrocolumn-* Lovelace cards
                                      → HA native cards for graphs/entity lists
```

The frontend never calls the controller. It reads only `hass.states`, invokes
normal Home Assistant switch services, and—only for sparkline cards—uses the
Home Assistant Recorder history WebSocket endpoint. Native graphs are hosted
inside a styled wrapper so native hover, legend, more-info, and Recorder
behavior stay intact.

### Non-negotiable safety and behavior rules

- Use only the controller's authenticated HTTPS API with `X-Hydro-Key`. Do not
  add MQTT, Digest authentication, or a second controller transport.
- Never log, export, diagnose, commit, or include in fixtures an API key,
  real controller address, or other live network identifier.
- The only supported controller writes are Battery Backup Mode, nutrient
  automatic dosing, and pH automatic dosing. Adding another write requires an
  explicit product/safety decision; do not infer that authorization.
- Relay fields are controller **output intent**, not observed physical relay
  state. Keep that wording in entity names, dashboard labels, and docs.
- Controller requests must remain serialized. Do not add parallel fetches,
  background polling, retries that overlap requests, controller history polls,
  or controller log polls.
- Home Assistant Recorder and Logbook own Home Assistant-side history. The
  controller is never queried for charts or operational logs.
- Dashboard exports resolve installed entity IDs from stable integration unique
  IDs at export time, omit unresolved/disabled entries, overwrite only their
  deterministic exported YAML, and never edit `configuration.yaml`.
- Dashboard cards must be integration-bundled `hydrocolumn-*` cards or Home
  Assistant built-ins. Do not introduce a HACS frontend-card dependency.

## Code map

| Area | Primary files | Responsibility and change boundary |
|---|---|---|
| Integration lifecycle | `__init__.py`, `manifest.json` | Creates the client/coordinator, refreshes first, registers the card module, then forwards entity platforms. `frontend` and `http` are required after-dependencies. |
| Controller contract | `api.py`, `const.py`, `tls.py` | Validates HTTPS URLs and device certificates, authenticates requests, serializes API calls and checks required firmware fields. |
| Setup and options | `config_flow.py`, `translations/en.json` | Manual and Zeroconf setup, reauthentication, reconfiguration, and allowed live-poll interval choices. |
| Coordinated data | `coordinator.py`, `models.py` | Fetches live and slow data on their separate cadences, keeps slow data when it is temporarily stale, and serializes writes. |
| Entity model | `entity.py`, `sensor.py`, `binary_sensor.py`, `switch.py`, `button.py` | Stable unique IDs, HA device metadata, monitoring entities, exactly three switches, and the dashboard-export button. |
| Diagnostics | `diagnostics.py` | Exports only redacted config and coordinator state. Add sensitive topology fields to `TO_REDACT` before exposing them anywhere. |
| Dashboard builder | `dashboard.py` | Resolves registry IDs and produces two responsive, generated Lovelace views. This is the source of truth for exported dashboard structure. |
| Dashboard examples | `custom_components/hydrocolumn/dashboards/`, `dashboards/` | The bundled dashboard file is a reference template. The root dashboard copy is a manual fallback with `REPLACE_` placeholders. Keep each accurate for its stated use; they are not mechanically generated copies. |
| Frontend registration | `frontend.py` | Serves the local card script and injects it once per Home Assistant runtime, with retry-safe static-path and script-injection steps. |
| Bundled cards | `frontend/hydrocolumn-cards.js` | Shadow-DOM visual system, responsive cards, native-card wrappers, safe switch actions, Recorder sparklines, card registration, and spacing hook. |
| Theme | `dashboards/hydrocolumn-theme.yaml` and bundled copy | Optional dark-forest Home Assistant theme. It is not required for card behavior. |
| Regression coverage | `tests/` | Contract tests for API safety, setup, coordinator scheduling, entities, diagnostics, dashboards, frontend lifecycle, and metadata. |

## Runtime data flow

### Setup and identity

1. `config_flow.py` accepts manual setup or a filtered `_https._tcp.local.`
   advertisement. Rediscovery cannot change an existing entry. The flow
   retrieves the public CA, asks for fingerprint confirmation and validates
   status through the same HTTPS client used at runtime.
2. Status must contain the fields declared in `REQUIRED_STATUS_FIELDS` and a
   non-empty immutable controller `device_id`. Missing contract fields are a
   firmware-compatibility failure, not a best-effort setup.
3. The config entry uses the controller `device_id` as its unique ID. On
   reauthentication or reconfiguration, the returned identity must match the
   existing entry.
4. `async_setup_entry` builds one API client and one coordinator, waits for the
   first coordinated refresh, registers bundled frontend assets, then creates
   sensor, binary-sensor, switch, and button entities.

Do not derive stable identity from a friendly name, a network address, or an
entity ID. Friendly names and entity IDs are intentionally mutable.

### Certificate trust

The only plaintext request is the bounded, credential-free download of
`/certificate.crt` on port 80. Treat the result as untrusted. The firmware
names the root `<device-id>.local HydroColumn Root CA`. The flow displays
its SHA-256 fingerprint and retains the same certificate for verification.
Check the expected device ID from discovery or an existing entry before
using a saved token. Save the CA only after authenticated status matches.

The entry's TLS context trusts only that CA. The HTTPS client verifies the
server's DNS name `<device-id>.local` even when routing by IP. Renewed server
certificates work under the same CA. A changed CA requires explicit confirmation
through reconfiguration. Token replacement uses existing trust. Entries without
a CA enter Home Assistant's reauthentication flow before polling can begin.
Keep CA material and firmware fingerprint fields out of diagnostics.

### Polling and request serialization

`HydroColumnApiClient` shares a per-device `asyncio.Lock` across flow validation,
coordinator updates and control writes.

| Data group | Normal cadence | Behavior if temporarily unavailable |
|---|---:|---|
| Live sensors and status | Configurable; 60 seconds by default | The coordinator update fails normally so HA marks dependent data stale/unavailable. |
| Configuration and bottle state | Every 10 minutes | The last successful value is retained and marked `config_stale`. |
| Read-only 24-hour usage rollup | Every 30 minutes | The last successful value is retained and marked `usage_stale`. |

The supported live intervals are defined in `SCAN_INTERVAL_OPTIONS`. Slow
cadences are fixed. Do not make config/usage calls on every state update merely
to make a card appear more immediate.

When both live responses report boot IDs, compare `sensors.control_boot_id`
with `status.control_health.boot_id` before starting slow reads. Reject a
mismatch as a failed update; let the next scheduled poll recover. Never pair
pre-restart readings with post-restart status or add a retry loop.

`HydroColumnSnapshot` is the coordinator's single shared view of `sensors`,
`status`, `config`, and `usage`. Add new response data there first, then add
entity extraction functions which safely tolerate incomplete dictionaries or
lists. `value_at`, `list_value`, and `solution_usage` in `models.py` exist to
avoid unsafe response-shape assumptions.

### Errors, privacy, and controller writes

`api.py` separates authentication, connectivity, request-rejection, and
unsupported-firmware errors. Connection errors deliberately use generic text;
they must not expose URLs, addresses, or the underlying transport exception.
HA logs the coordinator name, so use the integration domain only. Keep raw
controller rejection text out of poll errors and debug tracebacks.

`HydroColumnCoordinator.async_set_boolean` is the only write path. It takes a
field from `SWITCH_FIELDS`, holds a separate mutation lock, performs the
serialized API request, and immediately refreshes. HA can retain cached data
after a failed or skipped refresh. Require a successful new snapshot with the
exact requested boolean before returning success; never replay a write to
resolve ambiguous results. The switch card never sends controller requests directly:
it calls the ordinary Home Assistant `switch` service and receives a normal
entity update or a visible HA notification on rejection.

When adding a field to diagnostics, first decide whether it is sensitive. The
diagnostic snapshot, entry data, and nested structures all pass through
`TO_REDACT`; update that set and `tests/test_diagnostics.py` together.

## Entity contract

Every entity inherits `HydroColumnEntity` and has this stable unique-ID shape:

```text
<controller device_id>_<entity key>
```

The entity registry may rename the Home Assistant `entity_id`; that is expected.
The dashboard exporter intentionally converts stable unique IDs to the current
registered entity IDs only at export time.

Use these patterns when changing entities:

- Add ordinary sensors through `SENSOR_DESCRIPTIONS`, supplying a safe
  `value_fn`, HA device/state class, unit, icon, and precision when applicable.
- Add binary sensors through `BINARY_SENSOR_DESCRIPTIONS`, returning `None`
  when source data is absent so Home Assistant correctly reports unavailable.
- Keep diagnostic and network-facing data disabled by default. Network-facing
  values are also redacted from diagnostics.
- Solution entities are role-based, not position-labelled. Their keys use
  `solution_<role>_<kind>` and their list index is an implementation detail.
- Pump entities are channel-based and include sparse operating context as extra
  attributes. Do not promote a missing pump to an assumed state.
- Do not add a switch without explicit authorization. Existing switch keys
  exactly match `SWITCH_FIELDS` and the allowed API write fields.

The controller status sensor is a derived health state. It considers reported
faults, water-level sensor errors, alerts, and Battery Backup Mode. When
`status.control_health` is present, expose its state as `control_state`.
Stalled, unsupervised and recovery states are faults. Other non-running or
malformed reports are warnings unless a fault takes priority. Older firmware
without this object keeps the existing status rules. The dashboard banner
uses this entity plus the flood binary sensor.

## Dashboard export and responsive layout

### Export mechanics

The Export dashboard button is explicit because Home Assistant integrations
cannot safely alter a user's `configuration.yaml`. On press it:

1. obtains the device and entity registries;
2. maps enabled entities for the matching device from integration unique ID to
   the installation's current entity ID;
3. builds ordered YAML through `build_dashboard_config`;
4. writes the deterministic filename under the user's `config/dashboards/`;
5. shows the exact manual registration block in a persistent notification.

The output file and sidebar key are based on the immutable controller identity,
not its display name, so renaming a controller does not leave orphan dashboard
files. An entity may be temporarily `unavailable` and still be safely exported
if it remains enabled and registered. Disabled or unknown entities are omitted,
so an incomplete installation yields a smaller usable dashboard rather than a
broken card.

### Layout rule that protects desktop and mobile

The At a glance view uses **one** `sections` grid that spans both columns. Inside
it are two independent built-in `vertical-stack` cards:

```text
spanning sections grid
├─ left vertical stack: status → stats → system summary → three switches
└─ right vertical stack: nutrient reserves → dosing pumps
```

This shape is deliberate. Separate sections in Home Assistant's Sections
Z-grid can synchronize row heights, creating a large blank area below a shorter
column. The independent stacks keep the pump card directly under nutrient
reserves on desktop; the spanning section naturally collapses to a single
column on narrow screens.

Do not replace those stacks with side-by-side grids or add empty spacer cards to
solve vertical placement. If cards should be farther apart, set the custom
card's `spacing_after` configuration through `_vertical_stack`; the frontend
turns that into external host margin. Do not add padding or a margin inside a
card when the desired gap is between cards.

`MAIN_CARD_SPACING` in `dashboard.py` is the exported inter-card spacing source
of truth. `_vertical_stack` applies it only to non-final bundled cards, so no
unwanted trailing gap appears at the end of a stack.

### Dashboard builder conventions

- Build optional cards through `_cards`; every builder returns `None` when the
  required entity IDs are unresolved.
- Keep current dashboard colors in the dashboard constants. Metric color is a
  stable identity, while nutrient-bar fill color represents level severity.
- Use concise system labels (`Lights`, `Pump`, `Dosing`) because the summary is
  intentionally three-wide even on mobile.
- Keep safety confirmations on all three switch items. They are product copy,
  not decoration.
- The Details view uses `hydrocolumn-history` and `hydrocolumn-entities`
  wrappers. Do not replace its graphs with the legacy custom chart if native
  hover/legend/more-info interaction is required.
- Update the reference and manual fallback YAML when a user-visible exporter
  schema changes. Preserve their different opening comments and placeholder
  behavior.

## Bundled Lovelace frontend

### Registration and browser caching

`frontend.py` serves `hydrocolumn-cards.js` from a local static path and injects
the versioned script URL with `?v=<integration version>`. It stores runtime
flags in `hass.data[DOMAIN]` and protects registration with a lock.

Registration is intentionally two-stage:

1. register the static module path;
2. inject the versioned script URL.

Only mark each stage complete after it succeeds. A static-path failure must
retry both steps; an injection failure retries only injection. `tests/test_frontend.py`
covers this behavior. When a frontend asset changes, advance the integration
build ID so the asset URL changes, restart Home Assistant, and use a hard
browser refresh if a cached module remains visible.

### Card catalog and configuration

| Card type | Main configuration | Reads Recorder history? | Interaction |
|---|---|---:|---|
| `hydrocolumn-status` | `entity`, optional `flood_entity` | No | Opens controller-status more-info. |
| `hydrocolumn-stat` | `entity`, optional `name`, `digits`, `color`, `hours` | Yes | Read-only metric tile. |
| `hydrocolumn-stats` | `metrics[]`, optional `hours` | Yes | Responsive metric-tile group. |
| `hydrocolumn-bars` | `bars[]` (`value`, optional `secondary`, `name`, `color`), thresholds | No | Live bottle levels only. |
| `hydrocolumn-pumps` | `entities[]`, optional `title` | No | Each row opens pump more-info. |
| `hydrocolumn-system` | `entities[]` with labels/icons/colors | No | Each item opens entity more-info. |
| `hydrocolumn-switches` | `entities[]` with color and optional confirmation | No | Confirmation, normal HA `switch` service, visible failure notification. |
| `hydrocolumn-history` | `title`, `hours_to_show`, `entities[]` | Native card owns it | Wraps Home Assistant's native history graph. |
| `hydrocolumn-entities` | optional `title`, `entities[]` | Native card owns it | Wraps Home Assistant's native entities card. |
| `hydrocolumn-chart` | `series[]`, optional `title`, `hours` | Yes | Legacy custom SVG chart; not used by the exported Details view. |

The JavaScript is plain browser code in an IIFE because it is delivered as an
integration asset. Keep it dependency-free unless the integration explicitly
starts bundling a build pipeline. All dynamic text and entity-derived values
must pass through the existing HTML escaping helper before being inserted into
the Shadow DOM.

### State versus history: an important load rule

`HCBase` separates `_entities()` from `_historyEntities()`:

- `_entities()` controls re-rendering when current Home Assistant state changes.
  Pump rows also track the displayed attributes in `_sigOf()`: a complete
  dose may occur between two idle readings.
- `_historyEntities()` opts a card into the Recorder WebSocket request.
- Request minimal Recorder responses without attributes. Wait two minutes after
  each completed request, including failures, before requesting history again.
  Keep cached history and live values visible during that interval.

Only `hydrocolumn-stat`, `hydrocolumn-stats`, and the legacy chart override
`_historyEntities()`. Nutrient bars, pumps, system status, and switches must
remain live-state-only. In particular, a changing bottle percentage or
remaining-volume value must re-render immediately without creating Recorder
traffic; `test_bars_card_refreshes_without_recorder_history` enforces this.

For native graphs, `HCNativeCard` delegates to Home Assistant's `loadCardHelpers`
and creates a `history-graph` card inside a styled surface. Preserve that wrapper
instead of reproducing a graph in SVG when native hover/cursor values, legends,
click-through, and Recorder behavior matter.

### Styling and responsiveness

The shared palette and CSS are at the top of `hydrocolumn-cards.js`. Custom
cards render inside open Shadow DOM and use container queries, not viewport
width, so they work both in a full desktop column and a narrow mobile stack.

- The system and switch cards are fixed three-column summaries by design.
  Labels must remain short enough to avoid truncation.
- Metric tiles use auto-fit columns and collapse naturally.
- Mobile-specific changes belong in the existing `@container(max-width:420px)`
  block unless a component needs a different justified threshold.
- `spacing_after` is a layout-only option implemented by `applySpacing`; it
  sets `marginBlockEnd` on the custom-card host. Use it for gaps **between**
  cards, not padding inside card surfaces.
- Preserve `getCardSize()` estimates when changing a card's visual height; they
  help Home Assistant place cards predictably.
- Clickable visual rows dispatch `hass-more-info`. Preserve keyboard handling
  for elements that behave as buttons.

## Safe change playbooks

### Add or change read-only controller data

1. Confirm it belongs to the allowed authenticated HTTPS contract and does not
   require a new poll, controller history, or controller log call.
2. Add safe parsing in the API/coordinator snapshot path; preserve the one
   request lock and slow-data cadence.
3. Add an entity with a stable key, suitable HA metadata, and `None` for
   incomplete data. Consider whether it should be disabled by default.
4. Extend dashboard mapping/export only if the data earns a place in the UI.
   Every generated card must tolerate an omitted entity.
5. Add tests for normal, missing, and safety-relevant failure behavior.
6. If it appears in diagnostics, redact sensitive fields before export.

### Change a dashboard card or layout

1. Start in `dashboard.py`; it is the export source of truth.
2. Determine the smallest affected stack, card builder, and bundled card
   configuration. Preserve the two independent vertical stacks.
3. Use `spacing_after` for exterior vertical gaps. Do not use padding to fake
   a gap between cards and do not add blank card shells.
4. Update the two dashboard templates if the schema/layout users can copy
   changes. Keep placeholders and the stated role of each file.
5. Add/adjust `tests/test_dashboard.py` assertions for card order, colors,
   sections, omitted entities, and spacing where relevant.
6. Manually check both a desktop-width view and a narrow mobile-width view.

### Change or add a bundled card

1. Keep controller access out of the browser code; use entity state, normal HA
   services, and Recorder only where the card truly needs history.
2. Validate required configuration in `setConfig`, derive all entity IDs from
   it, and make missing/unknown/unavailable states readable.
3. Escape entity-derived labels and values. Use the shared shell/palette and
   preserve accessible button semantics.
4. For a state-only card, do not override `_historyEntities()`. For a history
   card, batch only the entities it needs and keep the two-minute cache.
5. Register the card in `CARDS`, add a frontend test, and update the dashboard
   builder/template if it will be exported.
6. For custom interactions, use `hass-more-info`, `hass-notification`, and
   `hass.callService` rather than direct network calls.

### Change a controller control

This is exceptional. The existing product boundary permits only the three
declared boolean switches. Do not implement another mutation unless the user
explicitly expands that boundary and supplies the safety semantics. If approved,
make it a coordinator-mediated, serialized operation; give it an HA entity
with confirmation copy; surface service rejection; and test that the controller
state is refreshed afterward.

## Tests and validation

Run from the repository root with Node.js 24 and uv:

```bash
node --check custom_components/hydrocolumn/frontend/hydrocolumn-cards.js
uv sync --locked --dev
uv run --locked ruff check .
uv run --locked python -m compileall custom_components/hydrocolumn tests
uv run --locked pytest
```

The release checklist in `AGENTS.md` additionally requires Hassfest and HACS
validation before release. Those checks are supplied by the repository's GitHub
workflows; do not claim they passed locally unless they were actually run.

All three workflows run on pull requests and pushes to `main` and tags. Do
not enable unrestricted branch pushes as well: that duplicates PR runs.
The Tests workflow installs Node explicitly and checks the card module before
pytest, since the local card tests can skip if Node is missing. Use `uv lock`
when intentionally updating dependencies; CI rejects stale lockfiles.

On Mondays at 08:23 UTC and manual dispatch, Tests also imports every integration
module against stable Home Assistant, then runs pytest with a separately resolved
dev environment. The pytest helper pins an exact Home Assistant version which
may lag stable. Check the install log for the tested pair. These probes leave
the locked environment and committed dependency versions unchanged.

Dependabot groups GitHub Actions version updates monthly. Review and merge
them manually, preserving the build-ID workflow and action version comments.

Use focused tests while iterating:

```bash
uv run --locked pytest tests/test_dashboard.py
uv run --locked pytest tests/test_frontend.py
uv run --locked pytest tests/test_api.py tests/test_coordinator.py
```

For UI work, also validate in a real Home Assistant instance:

1. restart Home Assistant after changing Python or bundled frontend files;
2. press **Export dashboard** to regenerate YAML rather than editing an old
   export by hand;
3. hard-refresh the browser if the versioned module appears cached;
4. check both desktop and mobile stacking, then test native graph hover and a
   rejected switch action;
5. ensure no frontend card performs a direct controller request.

## Build and documentation workflow

Every intentional repository change, including tests and documentation, advances
the PEP 440 prerelease build ID. The same version must be identical in:

- `custom_components/hydrocolumn/manifest.json`
- `pyproject.toml`
- `uv.lock`

Add the matching newest-first entry to `FIRMWARE_BUILDS.md`, keep the notes
operator-facing, and do not rewrite older history. The manifest test verifies
version parity and the presence of the matching log heading. Before handoff,
also run `git diff --check` and inspect `git status --short` so unrelated
worktree changes are not overwritten or silently included.

Keep this guide current whenever an architectural boundary, entity/export
contract, card configuration, caching behavior, validation command, or release
workflow changes. A future agent should be able to start from this file,
`AGENTS.md`, and the focused tests without relying on chat history.

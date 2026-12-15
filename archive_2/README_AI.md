# Independent Genesis subsystem recording

One source tree contains reusable tools plus Cryo, Microwave, Magnet and ssRF
recorders. Every subsystem runs in its own process with independent PVs, save
interval, history controls, lock, server port and output directory. The source
folder may be renamed or moved: imports are relative and the launcher resolves
its own location. It does not import the existing Genesis `archive` package.

## Install and run

Use a Python environment with the dependencies from `requirements.txt` installed.
From this directory (any name):

```sh
python -m pip install -r requirements.txt
python run.py cryo list
python run.py cryo run
```

`run` records in the foreground and automatically opens the unified archive GUI
once the recorder is ready. Ctrl+C stops recording cleanly; the shared GUI stays
open. `start` opens the same GUI after startup; `all start` opens it once after
all recorders are ready. Managed children suppress their own GUI launch.

For recording without a desktop, append `--no-gui` to `run` or `start`:

```sh
python run.py cryo run --no-gui
python run.py all start --no-gui
```

If Phoebus or Java is unavailable, recording continues and a warning is printed.
GUI output goes to `archive_gui.log` under the selected data root. The launcher
loads the archive connection settings in an independent Phoebus process.
`status`, `stop` and `list` never open a GUI. Managed recording:

```sh
python run.py cryo start
python run.py cryo status
python run.py cryo stop
python run.py all start
python run.py all status
python run.py all stop
```

All commands also work by absolute path, from any working directory:

```sh
python /path/to/recording/run.py microwave start
```

Use `--settings /path/to/settings.yaml` for a single subsystem's custom profile.
`--data-root /path/to/shared-data` overrides the settings path; the
`GENESIS_DATA_ROOT` environment variable can also override it. For a local test:

```sh
python run.py cryo run --data-root /tmp/genesis-data
```

The default (`data_root: genesis` in each `settings.yaml`) is the Genesis data
folder, as the Genesis checkout defines it in `archive/data_paths.py`:
`$GENESIS_DATA_ROOT`, else `<checkout>-local_data/` beside the checkout (on the
DAQ, `~/UNH-Genesis-Control-local_data/`). Each subsystem writes to its own
folder there (`cryo/`, `microwave/`, `magnet/`, `ssrf/`), beside Genesis's
`archive/`, `logs/` and `runtime/`, and `stop.sh` copies it with the rest
(Elena Long, 2026-12-08). A copy of this package outside a Genesis checkout
needs `--data-root` or `GENESIS_DATA_ROOT`. The recorder does not change
permissions.
Its processes only monitor instrument PVs; they never send hardware commands.
No instrument IOC is started by this launcher.

## Files and rates

Each subsystem contains `settings.yaml`, `pvs.yaml` and `recorder.py`. Settings
have explicit startup defaults (initially one second for each), the CA input
addresses and a unique control server port. Change `save_interval_s` independently
for each subsystem, or write its `SaveInterval` PV at runtime. Units are seconds
between saves: 5 means save every five seconds. Values must be finite and positive.
Live changes are not persisted to settings and reset on restart.

| Subsystem | Control PV prefix | CA server port | Output subdirectory |
|---|---|---|---|
| Cryo | UNH:GEN:CRYO:ARCH | 5140 | cryo/ |
| Microwave | UNH:GEN:MW:ARCH | 5141 | microwave/ |
| Magnet | UNH:GEN:MAG:ARCH | 5142 | magnet/ |
| ssRF | UNH:GEN:SSRF:ARCH | 5143 | ssrf/ |

Under each prefix: `SaveInterval` (writable normal interval, seconds) and
`EffectiveInterval` (read-only actual scheduled interval). A faster save rate
does not increase the sensor/IOC update rate. All timestamps are UTC. One CSV
per process run uses `<subsystem>_<UTC timestamp>_<pid>_<unique suffix>.csv`.
Each row contains timestamp_utc and the selected PV values, with no quality
columns. Unavailable and nonfinite readings become empty cells. Unchanged
connected readings repeat the last value. PV lists are loaded only at startup;
restart after editing them. A lock prevents two recorders using the same output.
Independent output roots can still create deliberate duplicate recordings.

The Cryo/Microwave/Magnet selections follow the requested reduced PV lists.
Planned Cryo T2/T4/T5 thermometer pairs are commented until their IOCs exist.
ssRF's initial periodic list is a small editable set of source/recipe state
readbacks; its burn parameter PV map is separate from that snapshot list.

## ssRF burn log and embedded waveforms

ssRF has BOTH periodic CSV snapshots and an independently triggered JSONL burn
stream under `ssrf/burns/`, labeled `ssrf_burns_<UTC timestamp>_...jsonl`.
The save-interval PV changes periodic snapshots only, never burn triggering.
Each accepted RUNNING transition captures the latest available burn parameters
and recipe session ID and generates a unique burn ID. Parameters are copied and
retained even if PVs subsequently change. Repeated RUNNING updates do not start
another burn. COMPLETE, FAILED, CLEANUP_FAILED and ABORTED finish it. Connection
loss or recorder shutdown produces an interrupted outcome, never success.

For durability, an append-only `burn_started` record contains parameters and the
full waveform, followed by a `burn_finished` record containing the same burn ID,
parameters and full waveform plus end time/outcome. These are two events for one
burn, not two burns. The GUI groups them by burn ID and uses the latest event.
There are no separate waveform files. No placeholder-identification fields are
saved. Missing parameters appear as null. A reconstruction error is saved as
`waveform_error` with waveform=null so the burn attempt is not silently lost.
The log is flushed and synced at each burn boundary.

At each RUNNING transition the configured `burn_logging.waveform_snapshot_pvs`
are read through Channel Access. This captures the existing generator's final
normalized ARB from `WGEN:WAVEFORM_CMD` using reads only. A valid, stable staging
ID and finite normalized samples are required. A missing recipe SESSION_ID does
not prevent this capture.

The two existing sequencer paths have different timing:

- Prepared burns load the ARB before RUNNING and publish a positive prepared ID.
- Inline burns (including cooldown simulation autopilot) enter RUNNING first,
  then load the staged ARB within the sequence. Their prepared ID stays zero.

A waveform that is staged but not yet loaded is saved immediately with
`representation=staged_arb_period`, `load_confirmed=false`, and a `load_status`.
Its voltage and timing use the burn's captured recipe settings, since WaveGen
readbacks may still describe an earlier load. This preserves the generated
waveform even for a failed or aborted load; it does not claim delivered RF.

At the terminal transition, the logger reads the IOC again. If the same staging
ID and exact same normalized samples are still present, and metadata are stable,
`WAVEFORM_READY=1`, and the loaded waveform ID is positive, the finish record can
upgrade to `load_confirmed=true` using the confirmed voltage/period readbacks.
A positive prepared ID must match the loaded ID; zero is valid for inline burns.
Already-confirmed start captures remain frozen. A new staging ID or different
samples never replace this burn's original waveform. The two append-only events
keep the same burn ID and samples; load-confirmation metadata may improve in
the finish record. These checks observe IOC state, not measured RF delivery.

If capture is unavailable, `ssrf/waveform_reconstruction.py` instead reads
`<session_data_root>/<recipe SESSION_ID>/waveform_data.npz`, written by the
repository's existing `ssrf_analysis/session_data.py` from the exact plan passed
to `WaveformStager`. That plan is produced by `waveform_planner.py` in fit mode
or `operator_waveform.py` in operator mode. No generator is duplicated, and the
observer does not rerun a newer fitter snapshot or synthesize a fallback sine.

Set `burn_logging.session_data_root` to the recipe IOC's session product folder.
An absolute path is accepted; a relative path is resolved under the recorder's
`data_root`. The default is `archive/sessions/ssrf`. For session-file fallback, both processes must see the
same files; if their data roots differ, configure an explicit shared path.

The embedded `values` are the generated physical voltages for ONE period,
with spacing `FM_PERIOD_S / sample_count`. `normalized_samples` preserves the
ARB payload, and `repeats` records `FM_REPEATS` separately. Samples are not
resampled to fit the display: `sample_count` must match the saved array length
(normally 8192). Older products without an embedded period use the captured
`FM_PERIOD_S`; newer products are checked against it. Missing/disconnected PVs,
missing or malformed products, and mismatched periods result in
`waveform_error` if neither capture nor session-file fallback succeeds, never a
fabricated waveform. This records the generated plan,
not measured RF delivery or proof that a particular hardware waveform ID was
loaded. All waveform access is read-only.

### What was learned from the existing ssRF event code

The existing recipe IOC creates its session during preparation, before execution,
and periodically samples EXECUTION_STATE. This implementation observes that PV
with a CA subscription, logging executions rather than preparations. Continuous
burn cycles are handled by repeated RUNNING/terminal transitions.

CA monitoring is an observation adapter, not an authoritative execution journal:
it can miss events while disconnected, and its parameter monitors are not an
atomic snapshot of the sequencer. If started mid-burn, it captures only the
observed portion; timestamps are logger receipt times rather than physical RF
edges. It does not infer unobserved burns or claim measured RF delivery.
A logger restart cannot reliably identify a continuation without a sequencer
burn ID. Do not run two burn observers for the same execution stream.

For stronger guarantees, connect sequencer execution boundaries directly to
`BurnLogger.start(parameters, session_id)` and `finish(outcome, reason)` with the
captured execution parameters. That direct interface is provided; existing
sequencer code is not modified by this new folder. Short manual RF operations
outside sequenced burns are not automatically classified as burns.

The original semantic event logger API is preserved inside `ssrf/recipe_events.py`
and re-exported from `ssrf/event_logger.py` for later recipe/fitter integration.
It has package-relative path helpers and scientific scalar handling. Existing
recipe/fitter imports have not been redirected; optional semantic events are
not automatically duplicated by the standalone recorder.

## Future Cryo magnet-fill sampling

`cryo/settings.yaml` includes an OFF-by-default magnet_fill block. Later, supply
the real active_pv and set enabled:true. active_value defaults to 1. interval_s
sets the faster interval; settling_time_s keeps it fast briefly after filling
ends to prevent switching rapidly. The entire Cryo row is saved more often.
`EffectiveInterval` reports the scheduled interval while `SaveInterval` remains
the operator's normal interval. The faster of normal/fill intervals is used.

Unknown/disconnected fill status follows unavailable_policy (`fast` by default,
`normal` optionally). When disabled, no fill-status PV is subscribed. An enabled
configuration without an active_pv is rejected. Fill status has no influence on
hardware; it changes file sampling only.

## Phoebus history GUI

The `run` and `start` commands open the GUI automatically unless `--no-gui` is supplied.
To open it separately, use `bash gui/open_archive.sh` from this folder. The launcher
starts a separate Phoebus process with the archive connection settings and an
isolated temporary profile, leaving simulator and hardware displays untouched.
It detects a local Phoebus installation; set `PHOEBUS_HOME` to choose another.
Use `bash gui/open_archive.sh --dry-run` to inspect its command without opening
anything. Java must be available in PATH or JAVA_HOME.

The launcher opens **`gui/overview.bob`** in Phoebus Display Runtime. This is one archiving
screen: all four recorder intervals and effective intervals appear at the top,
all four channel/history plots are in the middle, and the saved ssRF burn
waveform is at the bottom. Channel dropdowns contain the configured PV lists
and allow typing a channel name. No separate subsystem window is required.
Old `cryo.bob`, `microwave.bob`, `magnet.bob`, `ssrf.bob` and `ssrf_burns.bob`
bookmarks embed this same unified display.

Opening a .bob file alone does not load its adjacent .properties file.
An existing simulator Phoebus searches simulator ports, so the archive GUI can
remain disconnected even while CSV recording works. The launcher explicitly
loads `gui/phoebus.properties`, covering archive ports 5140-5143 for both the
legacy CA and newer Jackie CA providers. Regenerating displays also regenerates
these addresses from each recorder's `server_port` setting. If running Phoebus
on a different computer, replace localhost with the recorder host.

In an already configured Phoebus instance, the .bob file can be opened directly. In a history panel, select a channel, enter
Hours and End: hours ago (0=now), then Load history. Each panel reads its
recorder's CSVs and shows up to the latest 10,000 rows in the requested window.
UTC endpoints appear below each plot; x is hours relative to the endpoint.
Blank readings create gaps. Reads happen in a worker thread, on request.

For burn waveforms, index 0 is the most recent burn, index 1 the previous, etc.
Load burn shows the burn ID, start timestamp, outcome and saved voltage against
time in seconds. Recorders must be running to serve their saved-data PVs;
GUI clients share selection controls. This display writes only archive controls,
never instrument or sequencer controls.

After changing PV lists or control prefixes, run `python gui/build_displays.py`
from this folder. Widget versions are specific to their Phoebus type: labels
and text readouts use 2.0.0, while text entry, actions and plots use 3.0.0.
The former generator incorrectly assigned 3.0.0 to every widget, causing
Phoebus to report model-loading errors.

Validate the generated models with the installed Phoebus libraries, without
starting PV connections or a GUI:

```sh
java -cp "$PHOEBUS_HOME/lib/*" gui/ValidateModels.java gui/*.bob
```

Set `PHOEBUS_HOME` to your Phoebus installation directory. The model-reader
regression test uses that location, or the standard CSS_Phoebus installation
on macOS when available. It checks actual model loading, beyond XML syntax.

Large burn windows are read on demand; the initial implementation scans the
burn log files and is intended for modest volumes, without an indexing service.

## Deployment boundaries

This folder is additive. Existing launchers, current master/per-PV recorders and
existing ssRF recipe imports are untouched. Starting these recorders does not
stop existing writers. Switch launchers deliberately when deploying; do not run
both generations if duplicate recordings are unwanted. Before replacing the
existing `archive` directory, migrate its remaining external imports/data-path
helpers too; renaming this source folder alone does not update other applications.

Tests live under `tests/`: `python -m pytest tests`. The end-to-end test launches
four independent recorders and one fake instrument IOC on private loopback ports,
with temporary output paths. It never uses lab addresses. No live hardware or
visual Phoebus acceptance is implied by those tests.

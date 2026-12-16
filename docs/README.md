# Genesis documents: where to find things

## Start here

| To... | Read |
|---|---|
| **Start the live system** for a cool-down (one command) | [`Cooldown-Quick-Start-Guide.md`](../Cooldown-Quick-Start-Guide.md), at the top of the repository |
| Start the live system **by hand**, step by step | [`STARTUP_INSTRUCTIONS.md`](../STARTUP_INSTRUCTIONS.md), at the top of the repository |
| **Start the simulation** (practise a cool-down; nothing touches hardware) | [`START_THE_SIMULATION.md`](START_THE_SIMULATION.md) |

The scripts behind them have their own READMEs:
[`start_cooldown/`](../start_cooldown/README.md) (live) and
[`start_cooldown_sim/`](../start_cooldown_sim/README.md) (simulation).

## Everything else, by subject

### [`operations/`](operations/): running the lab day to day
- [`GENESIS_OPERATOR_OVERVIEW.md`](operations/GENESIS_OPERATOR_OVERVIEW.md): operator quick reference
- [`GENESIS_COMMANDS.md`](operations/GENESIS_COMMANDS.md): command cheat sheet (`genesisctl.sh` and friends)
- [`GENESIS_GIT_FORK_CLONE_AND_RUN_GUIDE.md`](operations/GENESIS_GIT_FORK_CLONE_AND_RUN_GUIDE.md): first-time GitHub, Ubuntu, fork, clone and run

### [`panopticon/`](panopticon/): the overview screen
- [`PANOPTICON_QUICK_START.md`](panopticon/PANOPTICON_QUICK_START.md): what is on the Panopticon and how to use it
- [`GENESIS_PANOPTICON_OPERATOR_RUNBOOK.md`](panopticon/GENESIS_PANOPTICON_OPERATOR_RUNBOOK.md): the full live operator runbook
- [`PANOPTICON_UBUNTU_HANDOFF.md`](panopticon/PANOPTICON_UBUNTU_HANDOFF.md): Ubuntu integration handoff

### [`cryo/`](cryo/): cryogenics
- [`CRYO_T1_T3_CALIBRATION.md`](cryo/CRYO_T1_T3_CALIBRATION.md): target-stick T1 / T3 thermometer calibration

### [`magnet/`](magnet/): the superconducting magnet
- [`COOLDOWN_SIM_MAGNET_PREP.md`](magnet/COOLDOWN_SIM_MAGNET_PREP.md): the magnet power supply in Genesis

### [`microwave/`](microwave/): microwaves (Vaunix, UCA supply, supervisor, robot)
- [`MICROWAVE_PHYSICAL_OPERATION.md`](microwave/MICROWAVE_PHYSICAL_OPERATION.md): starting and running the physical microwave stack
- [`MICROWAVE_RF_OPERATION.md`](microwave/MICROWAVE_RF_OPERATION.md): deliberate RF operation
- [`MICROWAVE_SUPERVISOR_GENESIS.md`](microwave/MICROWAVE_SUPERVISOR_GENESIS.md): the microwave supervisor
- [`MICROWAVE_PHASE1_CLOSEOUT.md`](microwave/MICROWAVE_PHASE1_CLOSEOUT.md): Phase-I closeout record

### [`nmr/`](nmr/): NMR and the online fitter
- [`PYNMR_FITTER_TESTSIM_QUICK_START.md`](nmr/PYNMR_FITTER_TESTSIM_QUICK_START.md): PyNMR TestSim to the Genesis online fitter
- [`nmr_dual_source_commissioning.md`](nmr/nmr_dual_source_commissioning.md): dual-source (LabVIEW / PyNMR) commissioning
- [`genesis_nmr_dual_monitor_2026_10_13.md`](nmr/genesis_nmr_dual_monitor_2026_10_13.md): dual read-only monitor (2026-10-13)
- [`nmr_pynmr_live_feed_acceptance_2026_10_12.md`](nmr/nmr_pynmr_live_feed_acceptance_2026_10_12.md): live PyNMR feed acceptance (2026-10-12)

### [`ssrf/`](ssrf/): ssRF hole burning
- [`SSRF_OPERATOR_QUICK_START.md`](ssrf/SSRF_OPERATOR_QUICK_START.md): operator quick start
- [`SSRF_OPERATOR_MODES_20261019.md`](ssrf/SSRF_OPERATOR_MODES_20261019.md): fit-gated, operator-reference and continuous cycles
- [`SSRF_FINAL_PHYSICAL_OPERATION.md`](ssrf/SSRF_FINAL_PHYSICAL_OPERATION.md): physical source-control operation
- [`SSRF_PHYSICAL_COMMISSIONING.md`](ssrf/SSRF_PHYSICAL_COMMISSIONING.md): physical commissioning
- [`SSRF_EXECUTION_AUTHORIZATION.md`](ssrf/SSRF_EXECUTION_AUTHORIZATION.md): execution authorization
- [`SSRF_DATA_LOGGING.md`](ssrf/SSRF_DATA_LOGGING.md): what ssRF records and where
- [`SSRF_FITTER_INTEGRATION.md`](ssrf/SSRF_FITTER_INTEGRATION.md) and [`SSRF_FITTER_INTERFACE_PLAN.md`](ssrf/SSRF_FITTER_INTERFACE_PLAN.md): the fitter connection
- [`SSRF_FAULT_INJECTION.md`](ssrf/SSRF_FAULT_INJECTION.md): simulator fault-injection validation
- [`SSRF_PHASE1_CLOSEOUT.md`](ssrf/SSRF_PHASE1_CLOSEOUT.md): Phase-I closeout record
- [`ssrf_pynmr_session_2026_10_16.md`](ssrf/ssrf_pynmr_session_2026_10_16.md): ssRF / PyNMR session notes (2026-10-16)
- [`SSRF_PHYSICAL_NO_RF_DEMO.md`](ssrf/SSRF_PHYSICAL_NO_RF_DEMO.md): no-RF demo (superseded; kept for the record)

### [`archiving/`](archiving/): recorded data
- [`ARCHIVER_PV_COMPARISON.md`](archiving/ARCHIVER_PV_COMPARISON.md): every PV the master archiver and archive_2 record, with what it is
- [`ARCHIVE_2_COVERAGE_GAPS.md`](archiving/ARCHIVE_2_COVERAGE_GAPS.md): what archive_2 does not record
- [`MASTER_ARCHIVER_OPERATOR.md`](archiving/MASTER_ARCHIVER_OPERATOR.md), [`MASTER_ARCHIVER_FILE_FORMAT.md`](archiving/MASTER_ARCHIVER_FILE_FORMAT.md), [`MASTER_ARCHIVER_PV_CATALOG.md`](archiving/MASTER_ARCHIVER_PV_CATALOG.md): the master archiver (retired 2026-12-14; its past files are kept)
- archive_2 itself (Ben's recorder, the one that runs now): [`archive_2/README.md`](../archive_2/README.md)

### [`simulation/`](simulation/): the simulated cool-down in depth
- [`COOLDOWN_SIM.md`](simulation/COOLDOWN_SIM.md): the full reference (interactive and regression runs)
- [`COOLDOWN_SIM_OPEN_QUESTIONS.md`](simulation/COOLDOWN_SIM_OPEN_QUESTIONS.md): open questions for Ells
- [`COOLDOWN_SIM_CHANNEL_MAP.md`](simulation/COOLDOWN_SIM_CHANNEL_MAP.md): channel map (LabVIEW record to Genesis PV)
- [`COOLDOWN_SIM_PROGRESS.md`](simulation/COOLDOWN_SIM_PROGRESS.md) and [`COOLDOWN_SIM_CHANGELOG.md`](simulation/COOLDOWN_SIM_CHANGELOG.md): progress log and changelog

### [`development/`](development/): for people changing Genesis
- [`DEVELOPER_GUIDE.md`](development/DEVELOPER_GUIDE.md): developer and safety guide
- [`GENESIS_PHASE1_INTEGRATION_ARCHITECTURE.md`](development/GENESIS_PHASE1_INTEGRATION_ARCHITECTURE.md): Phase-I architecture

Put new documents in the folder for their subject, and add a line here.

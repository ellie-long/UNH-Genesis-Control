# What the master archiver recorded that `archive_2` does not

Written 2026-12-14, when Ben's `archive_2` superseded Utsav's master archiver
(`archive.master_service`) in `start_cooldown/start.sh` (Ells). This is the
record of what stopped being recorded, for Ells to check later: add a PV to
`archive_2/<subsystem>/pvs.yaml` to record it again. Regenerate this list
by comparing `archive.master_registry.build_registry()` with those lists.

- Master archiver: **460 PVs** (Cryo 171, ssRF 97, Microwave 124, Magnet 68),
  a snapshot every 1 s plus every update as it arrives, with quality, age and
  receive / source times for each reading; split by UTC day.
- `archive_2`: **108 PVs** (Cryo 64, ssRF 17, Microwave 17, Magnet 10),
  every one also in the master; the value only, every 60 s; one CSV per
  subsystem per start (question 106); plus the full ssRF burn waveforms,
  which the master did not record.
- **Not recorded any more: 352 PVs** (Cryo 107, ssRF 80, Microwave 107, Magnet 58).

## The ones that matter most

- [ ] **Polarization: nothing from the online fitter** (`UNH:GEN:SSRF:FIT:*`):
      P (fit and area), Q (fit and equilibrium), reduced chi-squared, mode,
      material, calibrated, last fit time, fitter / publisher up. The trend
      history's restart cache keeps only the plot window, not a record.
- [ ] **Magnet state:** QUENCH, STATE, OPERATION, PERMIT and PERMIT_REASON,
      SWEEP_RATE, SETPOINT, STATUS / SYSTEM / ACTIVITY / HEATER words,
      EXPERT, TRIP_CURRENT, SAFE_NEG / SAFE_POS (R21 / R22), NMR_D / NMR_P,
      HELIUM_LEVEL as the magnet IOC reads it, the fringe-calibration fit.
      (Kept: currents, FIELD, HEATER_ON, inductances, TARGET_CURRENT.)
- [ ] **UCA supply:** output on / off (OUTPUT_RBV), the voltage set point and
      OVP / OCP, COMM. (Kept: the measured voltage, VMEAS.)
- [ ] **Microwave supervisor:** RF enable / state, Magic +/- , the material and
      dopant it uses; and all 27 robot (PCL602) PVs.
- [ ] **ssRF:** the interlocks, the RF and NMR switch states, the waveform
      generator, most of the sequencer.
- [ ] **Validity of every reading:** the `_Status`, COMM and heartbeat PVs
      (cryo, magnet, microwave). `archive_2` records values only, so a stale
      or disconnected reading cannot be told from a good one.
- [ ] **Timing:** 60 s samples instead of every update; short events (a
      quench, a pressure spike, a burn's effect on the cryo) can fall between
      samples.
- [ ] **LabVIEW-format records:** `cooldown_sim/data/genesis_to_labview.py`
      (the McClellan fits' `data_record` files) reads only the master
      archiver's files; new cool-downs cannot be converted until it reads
      `archive_2` (or the master runs again).

2026-12-15: `Pump_Unit` (the TPG 262's display unit) was added to
`archive_2/cryo/pvs.yaml`, so its pump and OVC pressures say whether they are
mbar or Torr, and the Panopticon's trend refill can convert them. Ben's PR #6
also retired the cryo and microwave stacks' own archivers; the Panopticon's
trends now refill from `archive_2` after a restart (one point a minute).

The master archiver itself is unchanged in the repository: `python -m
archive.master_service start` still runs it by hand, and its past sessions
under `<data root>/archive/master/` are kept.

## Every PV no longer recorded, by IOC

### UNH:GEN:CRYO:ALARM (Cryo, 9)

`Alarm_First`, `Alarm_Latch`, `Alarm_LatchAt`, `Alarm_LatchPV`, `Alarm_Major`, `Alarm_Missing`, `Alarm_Scanned`, `Alarm_Worst`, `MAN:alarm_summary_time`

### UNH:GEN:CRYO:CELL (Cryo, 5)

`COMM`, `Cell_IDN`, `Cell_Status`, `Cell_VapStatus`, `MAN:mks902b_time`

### UNH:GEN:CRYO:COLDBOARD (Cryo, 10)

`COMM`, `Coldboard_CC`, `Coldboard_CI`, `Coldboard_CVCC`, `Coldboard_Conn`, `Coldboard_IDN`, `Coldboard_Mode`, `Coldboard_PI`, `Coldboard_VC`, `MAN:siglent_coldboard_time`

### UNH:GEN:CRYO:FIELD (Cryo, 4)

`COMM`, `Fringe_IDN`, `Fringe_Unit`, `MAN:ls455_time`

### UNH:GEN:CRYO:FLOW (Cryo, 9)

`LEFT:COMM`, `LEFT:LPump_Status`, `LEFT:MAN:flowmeter_left_time`, `RIGHT:COMM`, `RIGHT:MAN:flowmeter_pi_time`, `RIGHT:RPump_Status`, `SEP:COMM`, `SEP:MAN:flowmeter_sep_time`, `SEP:SepFlow_Status`

### UNH:GEN:CRYO:FRIDGE (Cryo, 17)

`COMM`, `F10_Status`, `F11_Status`, `F1_Status`, `F2_Status`, `F3_Status`, `F4_Status`, `F5_Status`, `F6_Status`, `F7_Status`, `F8_Status`, `F9_Status`, `LHE:COMM`, `LHE:Fridge_IDN`, `LHE:Fridge_Status`, `LHE:MAN:lhe_fridge_time`, `MAN:ls224_fridge_time`

### UNH:GEN:CRYO:ION (Cryo, 4)

`COMM`, `MAN:ionivac_time`, `PUMP:COMM`, `PUMP:MAN:ionivac_pump_time`

### UNH:GEN:CRYO:MAG (Cryo, 12)

`COMM`, `LHE:COMM`, `LHE:MAN:lhe_magnet_time`, `LHE:Magnet_Status`, `M1_Status`, `M2_Status`, `M3_Status`, `M4_Status`, `M5_Status`, `MAN:ls224_magnet_time`, `T1_Status`, `T3_Status`

### UNH:GEN:CRYO:SAFE (Cryo, 12)

`CB_Permit`, `Data_Permit`, `MAN:safety_interlock_time`, `Safe_Enforce`, `Safe_Fault`, `Safe_Limits`, `Safe_Permit`, `Safe_Reason`, `Safe_Stale`, `Safe_State`, `Safe_Trips`, `Vac_Permit`

### UNH:GEN:CRYO:SAVE (Cryo, 8)

`MAN:save_restore_time`, `SR_Auto`, `SR_Count`, `SR_Failed`, `SR_File`, `SR_Last`, `SR_Restore_Enables`, `SR_Status`

### UNH:GEN:CRYO:STATE (Cryo, 8)

`MAN:target_status_time`, `auto`, `conditions`, `material`, `production`, `state_applied`, `status`, `unmet`

### UNH:GEN:CRYO:VAC (Cryo, 9)

`COMM`, `LOW:COMM`, `LOW:MAN:manometer_low_time`, `LOW:Mano_Status`, `LOW:Mano_VapStatus`, `MAN:tpg262_time`, `OVC_Status`, `Pump_IDN`, `Pump_Status`

### UNH:GEN:MAG (Magnet, 57)

`ACTIVITY`, `BUSY`, `CAL_EQUATION`, `CAL_N`, `CAL_OFFSET`, `CAL_RMS`, `CAL_SLOPE`, `CLAMPED`, `COMM`, `CONTROL`, `CURRENT_DIFFERENCE`, `ERROR`, `EXPERT`, `FIELD_OFFSET`, `FIELD_SLOPE`, `FIELD_SOURCE`, `FRINGE_FIELD_G`, `FRINGE_FIELD_T`, `HEATER`, `HEATER_CURRENT_STATE`, `HEATER_MA`, `HEATER_OFF_PROGRESS`, `HEATER_PROGRESS`, `HELIUM_LEVEL`, `HELIUM_LOW_WARNING`, `IGNORE_INDUCTANCE`, `INDUCTANCE_CHECK`, `LAST_EVENT`, `LAST_OK`, `LEAD_RES`, `LIMITS`, `MOTION`, `NMR_D`, `NMR_P`, `OPERATION`, `PERMIT`, `PERMIT_REASON`, `QUENCH`, `R20_MEANING`, `RESOLUTION`, `SAFE_NEG`, `SAFE_POS`, `SETPOINT`, `STATE`, `STATUS`, `SWEEP_RATE`, `SYSTEM`, `SYSTEM_CHECK_STATE`, `TARGET_FIELD`, `TARGET_NMR`, `TARGET_NUCLEUS`, `TO_ZERO`, `TRIP_CURRENT`, `VERSION`, `WRITE_ENABLED`, `XMN`, `XMN_MEANING`

### UNH:GEN:MAG:MAN (Magnet, 1)

`ips120_time`

### UNH:GEN:MW:PS (Microwave, 16)

`COMM`, `ERROR`, `IMEAS`, `ISET_CMD`, `ISET_RBV`, `MAN:spd1305x_time`, `MODE_RBV`, `OCP_CMD`, `OCP_RBV`, `OUTPUT_CMD`, `OUTPUT_RBV`, `OVP_CMD`, `OVP_RBV`, `PMEAS`, `VSET_CMD`, `VSET_RBV`

### UNH:GEN:MW:ROBOT (Microwave, 27)

`COMM_STATUS`, `CONTROLLER_ERROR`, `CONTROL_MODE`, `ESTOP`, `JOYSTICK_ACTIVE`, `JOYSTICK_CONNECTED`, `LAST_ERROR`, `MAN:pcl602_time`, `MOTION_INHIBITED`, `SIMULATION`, `SPEED_MODE`, `X_BUSY`, `X_CM`, `X_LIMITS`, `X_MACHINE_CM`, `X_MOTOR_ENABLE`, `X_POSITION_FRESH`, `X_REFERENCED`, `X_SOFT_LIMITS_ENABLED`, `Y_BUSY`, `Y_CM`, `Y_LIMITS`, `Y_MACHINE_CM`, `Y_MOTOR_ENABLE`, `Y_POSITION_FRESH`, `Y_REFERENCED`, `Y_SOFT_LIMITS_ENABLED`

### UNH:GEN:MW:SCOPE (Microwave, 3)

`MAN:siglent_sds814x_time`, `SIG_Comm_Status`, `SIG_Data_Valid`

### UNH:GEN:MW:SRC (Microwave, 25)

`MAN:vaunix_lms_time`, `MW_CONTROL_OWNED`, `MW_CONTROL_SESSION`, `MW_Connected`, `MW_FC`, `MW_FI`, `MW_Lock`, `MW_PWRC`, `MW_RF`, `MW_RF_CMD`, `MW_RF_DONE_TIME`, `MW_RF_ERROR`, `MW_RF_READY`, `MW_RF_STATE`, `MW_RF_TIME`, `MW_RF_VALID`, `MW_Ref`, `MW_Simulation`, `MW_SweepEndC`, `MW_SweepExternalTrigger`, `MW_SweepRun`, `MW_SweepStartC`, `MW_SweepStepC`, `MW_SweepTimeC`, `MW_TestMode`

### UNH:GEN:MW:SUP (Microwave, 36)

`CentralFrequency`, `ControlOwned`, `Dopant`, `ExpertLock`, `ExpertMode`, `ExpertStatus`, `ExpertUnlock`, `FrequencyLimitHigh`, `FrequencyLimitLow`, `FrequencyLimits`, `InterlockMessage`, `LastError`, `MAN:microwave_supervisor_time`, `MagicMinus`, `MagicPlus`, `OutputFrequency`, `OutputFrequencyRBV`, `RFActual`, `RFEnable`, `RFPermissive`, `RFState`, `RFValid`, `Simulation`, `SweepCancel`, `SweepCurrentFrequency`, `SweepError`, `SweepPoint`, `SweepProgress`, `SweepStartCommand`, `SweepState`, `SweepStopCommand`, `SweepTotal`, `SystemConnected`, `UCAConnected`, `UCAVoltage`, `VaunixConnected`

### UNH:GEN:SSRF:FIT (ssRF, 12)

`CALIBRATED`, `FITTER_UP`, `LAST_OK`, `LAST_TS`, `MATERIAL_RBV`, `MODE_RBV`, `PUBLISHER_CONNECTED`, `P_AREA`, `P_FIT`, `Q_EQ`, `Q_FIT`, `RED_CHISQ`

### UNH:GEN:SSRF:GEN (ssRF, 10)

`COMM`, `ERROR`, `FM_SOURCE_RBV`, `SWEEP_ARM_RBV`, `SWEEP_DWELL_RBV`, `SWEEP_SHAPE_RBV`, `SWEEP_START_RBV`, `SWEEP_STEP_RBV`, `SWEEP_STOP_RBV`, `WRITE_ENABLED`

### UNH:GEN:SSRF:ILK (ssRF, 11)

`INPUTS_OK`, `INTERLOCK_OK`, `NMR_CONNECT_PERMIT`, `NMR_PATH_OFF`, `REASON`, `RF_ENABLE_PERMIT`, `RF_OFF`, `SSRF_CONNECT_PERMIT`, `SSRF_PATH_OFF`, `SSRF_PATH_ON`, `STATE`

### UNH:GEN:SSRF:NMR_SW (ssRF, 5)

`COMM`, `ERROR`, `MASK_RBV`, `STATE_RBV`, `WRITE_ENABLED`

### UNH:GEN:SSRF:RECIPE (ssRF, 11)

`ARCHIVE_STATUS`, `CURRENT_POLARIZATION`, `FITTER_CONNECTED`, `FIT_AGE_S`, `FIT_TYPE`, `LATEST_FIT_VALID`, `MATERIAL`, `OBJECTIVE_RBV`, `PLAN_VALID`, `REFERENCE_POLARIZATION`, `STATE`

### UNH:GEN:SSRF:RF_SW (ssRF, 5)

`COMM`, `ERROR`, `MASK_RBV`, `STATE_RBV`, `WRITE_ENABLED`

### UNH:GEN:SSRF:SEQ (ssRF, 14)

`EXECUTION_ARMED`, `EXECUTION_ENABLED`, `MANUAL_LEVEL_DBM`, `PARAMETERS_OK`, `PREPARED`, `PREPARE_STATE`, `READY`, `REASON`, `STATE`, `SWEEP_DWELL_MS`, `SWEEP_STEP_DB`, `WAVEFORM_STAGE_ID`, `WAVEFORM_STAGE_POINTS`, `WAVEFORM_STAGE_STATE`

### UNH:GEN:SSRF:WGEN (ssRF, 12)

`ARB_POINTS_RBV`, `COMM`, `ERROR`, `OUTPUT_RBV`, `PERIOD_RBV`, `VHIGH_RBV`, `VLOW_RBV`, `WAVEFORM_ID`, `WAVEFORM_POINTS`, `WAVEFORM_READY`, `WAVEFORM_STAGE_ID`, `WRITE_ENABLED`

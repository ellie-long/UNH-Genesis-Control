# PVs recorded by the master archiver and by archive_2

Generated 2026-12-16 from `archive.master_registry.build_registry()` and `archive_2/<subsystem>/pvs.yaml`. Descriptions are each record's DESC in the IOC settings, or (marked †) written from the code where the record has none.

- **460 PVs** in all. **Master archiver: 460.** **archive_2: 108**, every one of them also in the master. **Master only: 352.** archive_2 only: 0.
- **Stack archiver** column: the 268 PVs that came from the cryo and ssRF stacks' own archiver lists (`configs/target_physical/archiver`, `configs/ssrf_physical/archiver`). The master read those lists and recorded these too. The cryo stack archiver ran with every cool-down until Ben's PR #6 retired it; the ssRF one runs only from Utsav's `scripts/start_ssrf_physical.sh`, never from `start.sh`.
- Master: every update plus a 1 s snapshot, with quality and times. archive_2: the value only, every 60 s, plus the full ssRF burn waveforms (not PVs, so not listed).

| Subsystem | Master | archive_2 | Master only |
|---|---:|---:|---:|
| Cryo | 171 | 64 | 107 |
| Magnet | 68 | 10 | 58 |
| Microwave | 124 | 17 | 107 |
| ssRF | 97 | 17 | 80 |
| **All** | **460** | **108** | **352** |

## Cryo

### `UNH:GEN:CRYO:ALARM`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `Alarm_Count` | Cryo PVs in MINOR or worse | ✓ | ✓ | ✓ |
| `Alarm_First` | First PV at worst severity | ✓ |  | ✓ |
| `Alarm_Latch` | Worst severity since acknowledge | ✓ |  | ✓ |
| `Alarm_LatchAt` | Time alarm latch was raised | ✓ |  | ✓ |
| `Alarm_LatchPV` | PV which raised alarm latch | ✓ |  | ✓ |
| `Alarm_Major` | Cryo PVs in MAJOR or INVALID | ✓ |  | ✓ |
| `Alarm_Missing` | Number of unreadable Cryo PVs | ✓ |  | ✓ |
| `Alarm_Scanned` | Number of Cryo PVs scanned | ✓ |  | ✓ |
| `Alarm_Worst` | Worst current Cryo severity | ✓ |  | ✓ |
| `MAN:alarm_summary_time` | Heartbeat: last update time of the cryo alarm summary IOC † | ✓ |  | ✓ |

### `UNH:GEN:CRYO:CELL`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, MKS 902B cell pressure gauge † | ✓ |  | ✓ |
| `Cell_IDN` | MKS 902B device type and serial | ✓ |  | ✓ |
| `Cell_PI` | MKS 902B piezo pressure | ✓ | ✓ | ✓ |
| `Cell_Status` | MKS 902B reply status | ✓ |  | ✓ |
| `Cell_VapPhase` | He-II / He-I, from the lambda point | ✓ | ✓ | ✓ |
| `Cell_VapStatus` | Vapor pressure conversion status | ✓ |  | ✓ |
| `Cell_VapT` | He-4 vapor pressure temperature (Hi) | ✓ | ✓ | ✓ |
| `MAN:mks902b_time` | Heartbeat: last update time of the mks902b IOC † | ✓ |  | ✓ |

### `UNH:GEN:CRYO:COLDBOARD`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, cold board supply (Siglent SPD) † | ✓ |  | ✓ |
| `Coldboard_CC` | Cold board supply current limit | ✓ |  | ✓ |
| `Coldboard_CI` | Cold board supply measured current | ✓ |  | ✓ |
| `Coldboard_CVCC` | Cold board supply regulation mode | ✓ |  | ✓ |
| `Coldboard_Conn` | Cold board supply connected † | ✓ |  | ✓ |
| `Coldboard_IDN` | Cold board supply identification | ✓ |  | ✓ |
| `Coldboard_Mode` | Cold board supply output enable | ✓ |  | ✓ |
| `Coldboard_PI` | Cold board supply measured power | ✓ |  | ✓ |
| `Coldboard_VC` | Cold board supply voltage setpoint | ✓ |  | ✓ |
| `Coldboard_VI` | Cold board supply measured voltage | ✓ | ✓ | ✓ |
| `MAN:siglent_coldboard_time` | Heartbeat: last update time of the siglent_coldboard IOC † | ✓ |  | ✓ |

### `UNH:GEN:CRYO:FIELD`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, LS455 fringe-field gaussmeter † | ✓ |  | ✓ |
| `Fringe_Field` | Fringe field, instrument unit | ✓ | ✓ | ✓ |
| `Fringe_FieldT` | Fringe field in tesla | ✓ | ✓ | ✓ |
| `Fringe_IDN` | Lake Shore 455 identification | ✓ |  | ✓ |
| `Fringe_Unit` | Gaussmeter display unit | ✓ |  | ✓ |
| `MAN:ls455_time` | Heartbeat: last update time of the ls455 IOC † | ✓ |  | ✓ |

### `UNH:GEN:CRYO:FLOW`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `LEFT:COMM` | Communication status, left pump flowmeter † | ✓ |  | ✓ |
| `LEFT:LPump_Raw` | Left pump flow, as reported | ✓ | ✓ | ✓ |
| `LEFT:LPump_SLM` | Left pump flow, uncorrected | ✓ | ✓ | ✓ |
| `LEFT:LPump_Status` | Left pump flowmeter status | ✓ |  | ✓ |
| `LEFT:MAN:flowmeter_left_time` | Heartbeat: last update time of the flowmeter_left IOC † | ✓ |  | ✓ |
| `RIGHT:COMM` | Communication status, right pump flowmeter † | ✓ |  | ✓ |
| `RIGHT:MAN:flowmeter_pi_time` | Heartbeat: last update time of the right pump flowmeter IOC † | ✓ |  | ✓ |
| `RIGHT:RPump_Raw` | Right pump flow, as reported | ✓ | ✓ | ✓ |
| `RIGHT:RPump_SLM` | Right pump flow, corrected | ✓ | ✓ | ✓ |
| `RIGHT:RPump_Status` | Right pump flowmeter status | ✓ |  | ✓ |
| `SEP:COMM` | Communication status, separator flowmeter † | ✓ |  | ✓ |
| `SEP:MAN:flowmeter_sep_time` | Heartbeat: last update time of the flowmeter_sep IOC † | ✓ |  | ✓ |
| `SEP:SepFlow_Raw` | Separator flow, as the meter reports | ✓ | ✓ | ✓ |
| `SEP:SepFlow_SLM` | Separator flow, Raw x correction factor | ✓ | ✓ | ✓ |
| `SEP:SepFlow_Status` | Separator flowmeter status | ✓ |  | ✓ |

### `UNH:GEN:CRYO:FRIDGE`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, LS224 fridge thermometry † | ✓ |  | ✓ |
| `F10_RI` | Fridge F10 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F10_Status` | Fridge F10 reading status † | ✓ |  | ✓ |
| `F10_TI` | Fridge F10 temperature | ✓ | ✓ | ✓ |
| `F11_RI` | Fridge F11 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F11_Status` | Fridge F11 reading status † | ✓ |  | ✓ |
| `F11_TI` | Fridge F11 temperature (CCCS sensor) | ✓ | ✓ | ✓ |
| `F1_RI` | Fridge F1 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F1_Status` | Fridge F1 reading status † | ✓ |  | ✓ |
| `F1_TI` | Fridge F1 temperature | ✓ | ✓ | ✓ |
| `F2_RI` | Fridge F2 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F2_Status` | Fridge F2 reading status † | ✓ |  | ✓ |
| `F2_TI` | Fridge F2 temperature | ✓ | ✓ | ✓ |
| `F3_RI` | Fridge F3 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F3_Status` | Fridge F3 reading status † | ✓ |  | ✓ |
| `F3_TI` | Fridge F3 temperature | ✓ | ✓ | ✓ |
| `F4_RI` | Fridge F4 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F4_Status` | Fridge F4 reading status † | ✓ |  | ✓ |
| `F4_TI` | Fridge F4 temperature | ✓ | ✓ | ✓ |
| `F5_RI` | Fridge F5 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F5_Status` | Fridge F5 reading status † | ✓ |  | ✓ |
| `F5_TI` | Fridge F5 temperature | ✓ | ✓ | ✓ |
| `F6_RI` | Fridge F6 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F6_Status` | Fridge F6 reading status † | ✓ |  | ✓ |
| `F6_TI` | Fridge F6 temperature | ✓ | ✓ | ✓ |
| `F7_RI` | Fridge F7 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F7_Status` | Fridge F7 reading status † | ✓ |  | ✓ |
| `F7_TI` | Fridge F7 temperature | ✓ | ✓ | ✓ |
| `F8_RI` | Fridge F8 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F8_Status` | Fridge F8 reading status † | ✓ |  | ✓ |
| `F8_TI` | Fridge F8 temperature | ✓ | ✓ | ✓ |
| `F9_RI` | Fridge F9 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `F9_Status` | Fridge F9 reading status † | ✓ |  | ✓ |
| `F9_TI` | Fridge F9 temperature | ✓ | ✓ | ✓ |
| `LHE:COMM` | Communication status, AMI fridge LHe level meter † | ✓ |  | ✓ |
| `LHE:Fridge_IDN` | AMI 1700 identity | ✓ |  | ✓ |
| `LHE:Fridge_LI` | Fridge space LHe level | ✓ | ✓ | ✓ |
| `LHE:Fridge_Raw` | Fridge level, as reported | ✓ | ✓ | ✓ |
| `LHE:Fridge_Status` | Fridge level probe status | ✓ |  | ✓ |
| `LHE:MAN:lhe_fridge_time` | Heartbeat: last update time of the lhe_fridge IOC † | ✓ |  | ✓ |
| `MAN:ls224_fridge_time` | Heartbeat: last update time of the ls224_fridge IOC † | ✓ |  | ✓ |

### `UNH:GEN:CRYO:ION`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, IONIVAC gauge † | ✓ |  | ✓ |
| `Ion_PI` | IONIVAC combination gauge pressure | ✓ | ✓ | ✓ |
| `Ion_Raw` | IONIVAC raw telegram count | ✓ | ✓ | ✓ |
| `MAN:ionivac_time` | Heartbeat: last update time of the ionivac IOC † | ✓ |  | ✓ |
| `PUMP:COMM` | Communication status, pump-cart IONIVAC gauge † | ✓ |  | ✓ |
| `PUMP:Ion_PI` | Pump-cart Ionivac pressure | ✓ | ✓ | ✓ |
| `PUMP:Ion_Raw` | IONIVAC raw telegram count | ✓ | ✓ | ✓ |
| `PUMP:MAN:ionivac_pump_time` | Heartbeat: last update time of the ionivac_pump IOC † | ✓ |  | ✓ |

### `UNH:GEN:CRYO:MAG`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, LS224 magnet thermometry † | ✓ |  | ✓ |
| `LHE:COMM` | Communication status, AMI magnet LHe level meter † | ✓ |  | ✓ |
| `LHE:MAN:lhe_magnet_time` | Heartbeat: last update time of the lhe_magnet IOC † | ✓ |  | ✓ |
| `LHE:Magnet_LI` | Magnet space LHe level | ✓ | ✓ | ✓ |
| `LHE:Magnet_Raw` | Magnet level, as reported | ✓ | ✓ | ✓ |
| `LHE:Magnet_Status` | Magnet level probe status | ✓ |  | ✓ |
| `M1_RI` | Magnet M1 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `M1_Status` | Magnet M1 reading status † | ✓ |  | ✓ |
| `M1_TI` | Magnet M1 temperature (CCS2 sensor) | ✓ | ✓ | ✓ |
| `M2_RI` | Magnet M2 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `M2_Status` | Magnet M2 reading status † | ✓ |  | ✓ |
| `M2_TI` | Magnet M2 temperature | ✓ | ✓ | ✓ |
| `M3_RI` | Magnet M3 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `M3_Status` | Magnet M3 reading status † | ✓ |  | ✓ |
| `M3_TI` | Magnet M3 temperature | ✓ | ✓ | ✓ |
| `M4_RI` | Magnet M4 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `M4_Status` | Magnet M4 reading status † | ✓ |  | ✓ |
| `M4_TI` | Magnet M4 temperature | ✓ | ✓ | ✓ |
| `M5_RI` | Magnet M5 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `M5_Status` | Magnet M5 reading status † | ✓ |  | ✓ |
| `M5_TI` | Magnet M5 temperature | ✓ | ✓ | ✓ |
| `MAN:ls224_magnet_time` | Heartbeat: last update time of the ls224_magnet IOC † | ✓ |  | ✓ |
| `T1_RI` | Target cup T1 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `T1_Status` | Target cup T1 reading status † | ✓ |  | ✓ |
| `T1_TI` | Target cup T1 (Cernox, stick 2) | ✓ | ✓ | ✓ |
| `T3_RI` | Target cup T3 sensor resistance (raw) † | ✓ | ✓ | ✓ |
| `T3_Status` | Target cup T3 reading status † | ✓ |  | ✓ |
| `T3_TI` | Target cup T3 (Cernox, stick 2) | ✓ | ✓ | ✓ |

### `UNH:GEN:CRYO:SAFE`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `CB_Permit` | Safe to power the cold board | ✓ |  | ✓ |
| `Data_Permit` | Readings behind permits are fresh | ✓ |  | ✓ |
| `MAN:safety_interlock_time` | Heartbeat: last update time of the cryo safety interlock IOC † | ✓ |  | ✓ |
| `Safe_Enforce` | Enforce or report-only mode | ✓ |  | ✓ |
| `Safe_Fault` | Latched Cryo safety trip | ✓ |  | ✓ |
| `Safe_Limits` | Safety-limit configuration state | ✓ |  | ✓ |
| `Safe_Permit` | All Cryo safety permits | ✓ |  | ✓ |
| `Safe_Reason` | First unsafe condition | ✓ |  | ✓ |
| `Safe_Stale` | Watched readings not updating | ✓ |  | ✓ |
| `Safe_State` | Cryo safety interlock state | ✓ |  | ✓ |
| `Safe_Trips` | Safety trips since IOC start | ✓ |  | ✓ |
| `Vac_Permit` | Vacuum good enough to add heat | ✓ |  | ✓ |

### `UNH:GEN:CRYO:SAVE`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `MAN:save_restore_time` | Heartbeat: last update time of the save/restore IOC † | ✓ |  | ✓ |
| `SR_Auto` | Snapshot automatically | ✓ |  | ✓ |
| `SR_Count` | PVs saved or restored | ✓ |  | ✓ |
| `SR_Failed` | PVs that could not be read or written | ✓ |  | ✓ |
| `SR_File` | Snapshot to restore | ✓ |  | ✓ |
| `SR_Last` | Time of last snapshot | ✓ |  | ✓ |
| `SR_Restore_Enables` | Permit restoring enable states | ✓ |  | ✓ |
| `SR_Status` | Result of last save or restore | ✓ |  | ✓ |

### `UNH:GEN:CRYO:STATE`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `MAN:target_status_time` | Heartbeat: last update time of the target state IOC † | ✓ |  | ✓ |
| `auto` | Allow automatic state advance | ✓ |  | ✓ |
| `conditions` | All selected-state conditions met | ✓ |  | ✓ |
| `material` | Target material | ✓ |  | ✓ |
| `production` | State actually satisfied now | ✓ |  | ✓ |
| `state_applied` | Last target-state page applied | ✓ |  | ✓ |
| `status` | Intended target state | ✓ |  | ✓ |
| `unmet` | First condition not met | ✓ |  | ✓ |

### `UNH:GEN:CRYO:VAC`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Communication status, TPG 262 vacuum gauges † | ✓ |  | ✓ |
| `LOW:COMM` | Communication status, low-range manometer † | ✓ |  | ✓ |
| `LOW:MAN:manometer_low_time` | Heartbeat: last update time of the manometer_low IOC † | ✓ |  | ✓ |
| `LOW:Mano_PI` | Manometer Low pressure | ✓ | ✓ | ✓ |
| `LOW:Mano_Raw` | Manometer Low raw line | ✓ | ✓ | ✓ |
| `LOW:Mano_Status` | Manometer Low line status | ✓ |  | ✓ |
| `LOW:Mano_VapPhase` | He-II / He-I, from the lambda point | ✓ | ✓ | ✓ |
| `LOW:Mano_VapStatus` | Vapor pressure conversion status | ✓ |  | ✓ |
| `LOW:Mano_VapT` | He-4 vapor pressure temperature | ✓ | ✓ | ✓ |
| `MAN:tpg262_time` | Heartbeat: last update time of the tpg262 IOC † | ✓ |  | ✓ |
| `OVC_PI` | TPG 262 gauge 2 pressure | ✓ | ✓ | ✓ |
| `OVC_Status` | TPG 262 gauge 2 sensor status | ✓ |  | ✓ |
| `Pump_IDN` | TPG 262 sensor types | ✓ |  | ✓ |
| `Pump_PI` | TPG 262 gauge 1 pressure | ✓ | ✓ | ✓ |
| `Pump_Status` | TPG 262 gauge 1 sensor status | ✓ |  | ✓ |
| `Pump_Unit` | TPG 262 display unit | ✓ | ✓ | ✓ |

## Magnet

### `UNH:GEN:MAG`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `ACTIVITY` | Activity (hold / to set / clamped) | ✓ |  |  |
| `BUSY` | An operation is running | ✓ |  |  |
| `CAL_EQUATION` | B_magnet from B_fringe (fit) | ✓ |  |  |
| `CAL_N` | Fringe calibration points | ✓ |  |  |
| `CAL_OFFSET` | B_magnet at zero fringe (fit) | ✓ |  |  |
| `CAL_RMS` | Fringe fit rms residual | ✓ |  |  |
| `CAL_SLOPE` | B_magnet per B_fringe (fit) | ✓ |  |  |
| `CLAMPED` | Supply output clamped | ✓ |  |  |
| `COMM` | Supply communication | ✓ |  |  |
| `CONTROL` | Local / remote control | ✓ |  |  |
| `CURRENT` | Supply demand current R0 | ✓ | ✓ |  |
| `CURRENT_DIFFERENCE` | Supply minus persistent current | ✓ |  |  |
| `CURRENT_MEAS` | Supply measured current R2 | ✓ | ✓ |  |
| `ERROR` | Active communication fault | ✓ |  |  |
| `EXPERT` | Expert mode (cryo interlocks bypassed) | ✓ |  |  |
| `FIELD` | Field from the NMR equation | ✓ | ✓ |  |
| `FIELD_OFFSET` | Field equation offset | ✓ |  |  |
| `FIELD_SLOPE` | Field equation slope | ✓ |  |  |
| `FIELD_SOURCE` | Current the field is computed from | ✓ |  |  |
| `FRINGE_FIELD_G` | Fringe field (LS455) | ✓ |  |  |
| `FRINGE_FIELD_T` | Fringe field (LS455) | ✓ |  |  |
| `HEATER` | Switch heater state | ✓ |  |  |
| `HEATER_CURRENT_STATE` | Switch heater verification | ✓ |  |  |
| `HEATER_MA` | Switch heater current R20 | ✓ |  |  |
| `HEATER_OFF_PROGRESS` | Switch heater OFF wait progress | ✓ |  |  |
| `HEATER_ON` | Switch heater on (switch open) | ✓ | ✓ |  |
| `HEATER_PROGRESS` | Switch heater ON wait progress | ✓ |  |  |
| `HELIUM_LEVEL` | Magnet LHe level (AMI 135) | ✓ |  |  |
| `HELIUM_LOW_WARNING` | Magnet LHe below the floor | ✓ |  |  |
| `IGNORE_INDUCTANCE` | Operator bypass of the R24 check | ✓ |  |  |
| `INDUCTANCE` | Magnet inductance stored R24 | ✓ | ✓ |  |
| `INDUCTANCE_CHECK` | R24 inductance check result | ✓ |  |  |
| `INDUCTANCE_MEAS` | Inductance seen while ramping | ✓ | ✓ |  |
| `LAST_EVENT` | Latest magnet event | ✓ |  |  |
| `LAST_OK` | Last good read (epoch s) | ✓ |  |  |
| `LEAD_RES` | Lead resistance stored R23 | ✓ |  |  |
| `LIMITS` | Voltage / current limit flags | ✓ |  |  |
| `MAGNET_CURRENT` | Current in the magnet (both modes) | ✓ | ✓ |  |
| `MOTION` | Sweep motion | ✓ |  |  |
| `NMR_D` | Deuteron NMR frequency at FIELD | ✓ |  |  |
| `NMR_P` | Proton NMR frequency at FIELD | ✓ |  |  |
| `OPERATION` | Operation in progress | ✓ |  |  |
| `PERMIT` | Cryo permit for moves away from 0 A | ✓ |  |  |
| `PERMIT_REASON` | Why the permit is blocked | ✓ |  |  |
| `PERSISTENT_CURRENT` | Persistent magnet current R16 | ✓ | ✓ |  |
| `QUENCH` | Supply reports a quench | ✓ |  |  |
| `R20_MEANING` | What R20 reports | ✓ |  |  |
| `RESOLUTION` | Supply current step in use | ✓ |  |  |
| `SAFE_NEG` | Safe current limit negative R21 | ✓ |  |  |
| `SAFE_POS` | Safe current limit positive R22 | ✓ |  |  |
| `SETPOINT` | Target current R5 | ✓ |  |  |
| `STATE` | Magnet operation state | ✓ |  |  |
| `STATUS` | IPS status word X | ✓ |  |  |
| `SWEEP_RATE` | Current sweep rate R6 | ✓ |  |  |
| `SYSTEM` | System status (quench / fault) | ✓ |  |  |
| `SYSTEM_CHECK_STATE` | System checks summary | ✓ |  |  |
| `TARGET_CURRENT` | Requested target current | ✓ | ✓ |  |
| `TARGET_FIELD` | Requested target field | ✓ |  |  |
| `TARGET_NMR` | Requested target NMR frequency | ✓ |  |  |
| `TARGET_NUCLEUS` | Nucleus of the NMR target | ✓ |  |  |
| `TO_ZERO` | Ramp the magnet to 0 A (always allowed) | ✓ |  |  |
| `TRIP_CURRENT` | Current at the last trip R17 | ✓ |  |  |
| `VERSION` | Supply version string | ✓ |  |  |
| `VOLTAGE` | Supply output voltage R1 | ✓ | ✓ |  |
| `WRITE_ENABLED` | Hardware writes allowed | ✓ |  |  |
| `XMN` | Status system and limit digits | ✓ |  |  |
| `XMN_MEANING` | Status system and limit meaning | ✓ |  |  |

### `UNH:GEN:MAG:MAN`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `ips120_time` | Heartbeat: last update time of the ips120 IOC † | ✓ |  |  |

## Microwave

### `UNH:GEN:MW:PS`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | Instrument communication status | ✓ |  |  |
| `ERROR` | Last IOC or instrument error | ✓ |  |  |
| `IMEAS` | Measured output current | ✓ |  |  |
| `ISET_CMD` | Current limit command | ✓ |  |  |
| `ISET_RBV` | Current limit readback | ✓ |  |  |
| `MAN:spd1305x_time` | Heartbeat: last update time of the spd1305x IOC † | ✓ |  |  |
| `MODE_RBV` | CV or CC mode readback | ✓ |  |  |
| `OCP_CMD` | Overcurrent protection command | ✓ |  |  |
| `OCP_RBV` | Overcurrent protection readback | ✓ |  |  |
| `OUTPUT_CMD` | Output enable command | ✓ |  |  |
| `OUTPUT_RBV` | Output state readback | ✓ |  |  |
| `OVP_CMD` | Overvoltage protection command | ✓ |  |  |
| `OVP_RBV` | Overvoltage protection readback | ✓ |  |  |
| `PMEAS` | Measured output power | ✓ |  |  |
| `VMEAS` | Measured output voltage | ✓ | ✓ |  |
| `VSET_CMD` | Voltage setpoint command | ✓ |  |  |
| `VSET_RBV` | Voltage setpoint readback | ✓ |  |  |

### `UNH:GEN:MW:ROBOT`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM_STATUS` | PCL602 shim communication | ✓ |  |  |
| `CONTROLLER_ERROR` | PCL602 controller error code | ✓ |  |  |
| `CONTROL_MODE` | Disabled EPICS or Joystick control | ✓ |  |  |
| `ESTOP` | Software stop-all action | ✓ |  |  |
| `JOYSTICK_ACTIVE` | Robot joystick in control † | ✓ |  |  |
| `JOYSTICK_CONNECTED` | Robot joystick connected † | ✓ |  |  |
| `LAST_ERROR` | Last robot IOC error | ✓ |  |  |
| `MAN:pcl602_time` | Heartbeat: last update time of the pcl602 IOC † | ✓ |  |  |
| `MOTION_INHIBITED` | Robot motion disabled (control enabled / motion disabled) † | ✓ |  |  |
| `SIMULATION` | Genesis robot simulation state | ✓ |  |  |
| `SPEED_MODE` | Robot speed profile | ✓ |  |  |
| `X_BUSY` | X motion state | ✓ |  |  |
| `X_CM` | X user position | ✓ |  |  |
| `X_LIMITS` | X limit switches (0-3) † | ✓ |  |  |
| `X_MACHINE_CM` | X machine position | ✓ |  |  |
| `X_MOTOR_ENABLE` | X motor enable | ✓ |  |  |
| `X_POSITION_FRESH` | X position freshness | ✓ |  |  |
| `X_REFERENCED` | X reference state | ✓ |  |  |
| `X_SOFT_LIMITS_ENABLED` | X software travel-limit state | ✓ |  |  |
| `Y_BUSY` | Y motion state | ✓ |  |  |
| `Y_CM` | Y user position | ✓ |  |  |
| `Y_LIMITS` | Y limit switches (0-3) † | ✓ |  |  |
| `Y_MACHINE_CM` | Y machine position | ✓ |  |  |
| `Y_MOTOR_ENABLE` | Y motor enable | ✓ |  |  |
| `Y_POSITION_FRESH` | Y position freshness | ✓ |  |  |
| `Y_REFERENCED` | Y reference state | ✓ |  |  |
| `Y_SOFT_LIMITS_ENABLED` | Y software travel-limit state | ✓ |  |  |

### `UNH:GEN:MW:SCOPE`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `MAN:siglent_sds814x_time` | Heartbeat: last update time of the siglent_sds814x IOC † | ✓ |  |  |
| `SIG_Comm_Status` | Scope SCPI connected | ✓ |  |  |
| `SIG_Data_Valid` | CH1 mean measurement valid | ✓ |  |  |
| `SIG_VI` | CH1 Simple MEAN voltage | ✓ | ✓ |  |

### `UNH:GEN:MW:SRC`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `MAN:vaunix_lms_time` | Heartbeat: last update time of the vaunix_lms IOC † | ✓ |  |  |
| `MW_CONTROL_OWNED` | Exclusive remote control lease owned | ✓ |  |  |
| `MW_CONTROL_SESSION` | Safe control acquisition generation | ✓ |  |  |
| `MW_Connected` | Vaunix shim communication status | ✓ |  |  |
| `MW_FC` | Synthesizer frequency command | ✓ |  |  |
| `MW_FI` | Synthesizer frequency readback | ✓ |  |  |
| `MW_Lock` | PLL lock status | ✓ |  |  |
| `MW_OutFI` | Microwave output frequency readback | ✓ | ✓ |  |
| `MW_PWRC` | Source power command | ✓ |  |  |
| `MW_PWRI` | Source power readback | ✓ | ✓ |  |
| `MW_RF` | Legacy OFF-only command; not readback | ✓ |  |  |
| `MW_RF_CMD` | Supervised RF command | ✓ |  |  |
| `MW_RF_DONE_TIME` | Last RF command completion time | ✓ |  |  |
| `MW_RF_ERROR` | RF command or confirmation error | ✓ |  |  |
| `MW_RF_RBV` | Vendor-derived RF actual state | ✓ | ✓ |  |
| `MW_RF_READY` | Safe baseline verified for RF control | ✓ |  |  |
| `MW_RF_STATE` | UNKNOWN OFF or ON vendor RF state | ✓ |  |  |
| `MW_RF_TIME` | Last successful vendor RF read time | ✓ |  |  |
| `MW_RF_VALID` | Vendor RF readback validity | ✓ |  |  |
| `MW_Ref` | Reference source selection | ✓ |  |  |
| `MW_Simulation` | Genesis local simulation state | ✓ |  |  |
| `MW_SweepActive` | Hardware sweep active state | ✓ | ✓ |  |
| `MW_SweepBidirectional` | Bidirectional sweep enable | ✓ | ✓ |  |
| `MW_SweepDirection` | Sweep direction | ✓ | ✓ |  |
| `MW_SweepEndC` | Sweep end frequency command | ✓ |  |  |
| `MW_SweepEndI` | Sweep end frequency readback | ✓ | ✓ |  |
| `MW_SweepExternalTrigger` | External-trigger sweep enable | ✓ |  |  |
| `MW_SweepRepeat` | Sweep repeat enable | ✓ | ✓ |  |
| `MW_SweepRun` | Hardware sweep run command | ✓ |  |  |
| `MW_SweepStartC` | Sweep start frequency command | ✓ |  |  |
| `MW_SweepStartI` | Sweep start frequency readback | ✓ | ✓ |  |
| `MW_SweepStepC` | Sweep step command | ✓ |  |  |
| `MW_SweepStepI` | Sweep step readback | ✓ | ✓ |  |
| `MW_SweepTimeC` | Sweep dwell time command | ✓ |  |  |
| `MW_SweepTimeI` | Sweep dwell time readback | ✓ | ✓ |  |
| `MW_TestMode` | Vaunix vendor test-mode state | ✓ |  |  |

### `UNH:GEN:MW:SUP`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `CentralFrequency` | Central frequency for Magic calculation | ✓ |  |  |
| `ControlOwned` | Supervisor holds the Vaunix control lease † | ✓ |  |  |
| `Dopant` | Dopant selection | ✓ |  |  |
| `ExpertLock` | Back to the normal limits | ✓ |  |  |
| `ExpertMode` | Microwave Expert mode (wide limits) | ✓ |  |  |
| `ExpertStatus` | Last Expert mode change | ✓ |  |  |
| `ExpertUnlock` | Unlock Expert mode (confirmed) | ✓ |  |  |
| `FrequencyLimitHigh` | Active window high edge | ✓ |  |  |
| `FrequencyLimitLow` | Active window low edge | ✓ |  |  |
| `FrequencyLimits` | Active output frequency window | ✓ |  |  |
| `InterlockMessage` | RF permissive explanation | ✓ |  |  |
| `LastError` | Last supervisor error | ✓ |  |  |
| `MAN:microwave_supervisor_time` | Heartbeat: last update time of the microwave supervisor IOC † | ✓ |  |  |
| `MagicMinus` | Magic minus frequency action | ✓ |  |  |
| `MagicPlus` | Magic plus frequency action | ✓ |  |  |
| `OutputFrequency` | Microwave output frequency command | ✓ |  |  |
| `OutputFrequencyRBV` | Microwave output frequency readback | ✓ |  |  |
| `RFActual` | Microwave RF actually on/off (from the Vaunix) † | ✓ |  |  |
| `RFEnable` | Supervisor RF enable request | ✓ |  |  |
| `RFPermissive` | Software RF ON permissive | ✓ |  |  |
| `RFState` | RF state: UNKNOWN / OFF / ON † | ✓ |  |  |
| `RFValid` | RF on/off read-back is valid † | ✓ |  |  |
| `Simulation` | Supervisor simulation state | ✓ |  |  |
| `SweepCancel` | Cancel software sweep | ✓ |  |  |
| `SweepCurrentFrequency` | Current software sweep frequency | ✓ |  |  |
| `SweepDwell` | Software sweep dwell time | ✓ | ✓ |  |
| `SweepError` | Software sweep error | ✓ |  |  |
| `SweepPoint` | Current software sweep point | ✓ |  |  |
| `SweepProgress` | Software sweep progress | ✓ |  |  |
| `SweepStart` | Software sweep start frequency | ✓ | ✓ |  |
| `SweepStartCommand` | Start software sweep | ✓ |  |  |
| `SweepState` | Software sweep state | ✓ |  |  |
| `SweepStep` | Software sweep frequency step | ✓ | ✓ |  |
| `SweepStop` | Software sweep stop frequency | ✓ | ✓ |  |
| `SweepStopCommand` | Stop software sweep | ✓ |  |  |
| `SweepTotal` | Total software sweep points | ✓ |  |  |
| `SystemConnected` | Microwave subsystem connectivity | ✓ |  |  |
| `UCAConnected` | UCA power supply connectivity | ✓ |  |  |
| `UCAVoltage` | UCA measured voltage | ✓ |  |  |
| `VaunixConnected` | Vaunix source connectivity | ✓ |  |  |

## ssRF

### `UNH:GEN:SSRF:FIT`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `CALIBRATED` | Fitter has a calibration constant † | ✓ |  | ✓ |
| `FITTER_UP` | Online fitter running † | ✓ |  | ✓ |
| `LAST_OK` | Time of last good fit † | ✓ |  | ✓ |
| `LAST_TS` | Timestamp of the last fitted spectrum † | ✓ |  | ✓ |
| `MATERIAL_RBV` | Target material the fitter uses † | ✓ |  | ✓ |
| `MODE_RBV` | Fit mode (e.g. equilibrium) † | ✓ |  | ✓ |
| `PUBLISHER_CONNECTED` | PyNMR spectrum feed connected † | ✓ |  | ✓ |
| `P_AREA` | Vector polarization P, area method † | ✓ |  | ✓ |
| `P_FIT` | Vector polarization P, lineshape fit † | ✓ |  | ✓ |
| `Q_EQ` | Tensor polarization Q implied by P at equilibrium (one spin temperature) † | ✓ |  | ✓ |
| `Q_FIT` | Tensor polarization Q, lineshape fit † | ✓ |  | ✓ |
| `RED_CHISQ` | Fit reduced chi-squared † | ✓ |  | ✓ |

### `UNH:GEN:SSRF:GEN`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | SMC100A communication state | ✓ |  | ✓ |
| `ERROR` | Current SMC100A IOC or instrument fault | ✓ |  | ✓ |
| `FM_DEV_RBV` | FM deviation readback | ✓ | ✓ | ✓ |
| `FM_RBV` | FM enable readback | ✓ | ✓ | ✓ |
| `FM_SOURCE_RBV` | FM source readback | ✓ |  | ✓ |
| `FREQ_RBV` | RF carrier frequency readback | ✓ | ✓ | ✓ |
| `LEVEL_RBV` | RF output level readback | ✓ | ✓ | ✓ |
| `RF_RBV` | RF output state readback | ✓ | ✓ | ✓ |
| `SWEEP_ARM_RBV` | Power sweep arm state | ✓ |  | ✓ |
| `SWEEP_DWELL_RBV` | Power sweep dwell readback | ✓ |  | ✓ |
| `SWEEP_SHAPE_RBV` | Power sweep shape readback | ✓ |  | ✓ |
| `SWEEP_START_RBV` | Power sweep start level readback | ✓ |  | ✓ |
| `SWEEP_STEP_RBV` | Power sweep step readback | ✓ |  | ✓ |
| `SWEEP_STOP_RBV` | Power sweep stop level readback | ✓ |  | ✓ |
| `WRITE_ENABLED` | SMC100A hardware write permission | ✓ |  | ✓ |

### `UNH:GEN:SSRF:ILK`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `INPUTS_OK` | Required interlock inputs valid | ✓ |  | ✓ |
| `INTERLOCK_OK` | ssRF interlock safe state | ✓ |  | ✓ |
| `NMR_CONNECT_PERMIT` | Permit to connect NMR path | ✓ |  | ✓ |
| `NMR_PATH_OFF` | NMR path confirmed disconnected | ✓ |  | ✓ |
| `REASON` | Current interlock decision reason | ✓ |  | ✓ |
| `RF_ENABLE_PERMIT` | Permit to enable SMC RF | ✓ |  | ✓ |
| `RF_OFF` | SMC RF output confirmed off | ✓ |  | ✓ |
| `SSRF_CONNECT_PERMIT` | Permit to connect ssRF path | ✓ |  | ✓ |
| `SSRF_PATH_OFF` | ssRF path confirmed disconnected | ✓ |  | ✓ |
| `SSRF_PATH_ON` | ssRF path confirmed connected | ✓ |  | ✓ |
| `STATE` | Current ssRF interlock state | ✓ |  | ✓ |

### `UNH:GEN:SSRF:NMR_SW`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | NMR switch communication state | ✓ |  | ✓ |
| `ERROR` | Current NMR switch fault | ✓ |  | ✓ |
| `MASK_RBV` | NMR switch SWPORT mask | ✓ |  | ✓ |
| `STATE_RBV` | NMR switch confirmed route | ✓ |  | ✓ |
| `WRITE_ENABLED` | NMR switch write permission | ✓ |  | ✓ |

### `UNH:GEN:SSRF:RECIPE`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `ARCHIVE_STATUS` | JSON and session archive status | ✓ |  | ✓ |
| `CURRENT_POLARIZATION` | Latest fitted vector polarization | ✓ |  | ✓ |
| `FITTER_CONNECTED` | Fitter publisher connection | ✓ |  | ✓ |
| `FIT_AGE_S` | Age of latest fitter result | ✓ |  | ✓ |
| `FIT_TYPE` | Latest fitter analysis mode | ✓ |  | ✓ |
| `LATEST_FIT_VALID` | Latest calibrated fit usable | ✓ |  | ✓ |
| `MATERIAL` | Material from latest fitter result | ✓ |  | ✓ |
| `OBJECTIVE_RBV` | Selected burn objective | ✓ |  | ✓ |
| `PLAN_VALID` | Recipe plan generated successfully | ✓ |  | ✓ |
| `REFERENCE_POLARIZATION` | Calibration reference polarization | ✓ |  | ✓ |
| `SESSION_ID` | Current correlated burn session | ✓ | ✓ | ✓ |
| `STATE` | Burn recipe workflow state | ✓ |  | ✓ |

### `UNH:GEN:SSRF:RF_SW`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `COMM` | ssRF switch communication state | ✓ |  | ✓ |
| `ERROR` | Current ssRF switch fault | ✓ |  | ✓ |
| `MASK_RBV` | ssRF switch SWPORT mask | ✓ |  | ✓ |
| `STATE_RBV` | ssRF switch confirmed route | ✓ |  | ✓ |
| `WRITE_ENABLED` | ssRF switch write permission | ✓ |  | ✓ |

### `UNH:GEN:SSRF:SEQ`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `CARRIER_MHZ` | SMC carrier frequency | ✓ | ✓ | ✓ |
| `EXECUTION_ARMED` | One-shot runtime execution arm | ✓ |  | ✓ |
| `EXECUTION_ENABLED` | ssRF execution layer enabled state | ✓ |  | ✓ |
| `EXECUTION_REASON` | ssRF execution layer status reason | ✓ | ✓ | ✓ |
| `EXECUTION_STATE` | ssRF execution layer state | ✓ | ✓ | ✓ |
| `FM_DEV_KHZ` | SMC external FM deviation | ✓ | ✓ | ✓ |
| `FM_PERIOD_S` | Keysight waveform period | ✓ | ✓ | ✓ |
| `FM_REPEATS` | FM waveform repeats per burn | ✓ | ✓ | ✓ |
| `MANUAL_LEVEL_DBM` | SMC plain manual RF level | ✓ |  | ✓ |
| `PARAMETERS_OK` | Burn parameters valid | ✓ |  | ✓ |
| `PREPARED` | Source prepared and waveform loaded | ✓ |  | ✓ |
| `PREPARED_WAVEFORM_ID` | Loaded waveform identity | ✓ | ✓ | ✓ |
| `PREPARE_STATE` | Source preparation state | ✓ |  | ✓ |
| `READY` | Burn readiness status | ✓ |  | ✓ |
| `REASON` | Sequencer burn readiness reason | ✓ |  | ✓ |
| `START_LEVEL_DBM` | SMC sweep start level | ✓ | ✓ | ✓ |
| `STATE` | Sequencer burn readiness state | ✓ |  | ✓ |
| `SWEEP_DWELL_MS` | Derived SMC sweep dwell | ✓ |  | ✓ |
| `SWEEP_STEP_DB` | Derived SMC sweep step | ✓ |  | ✓ |
| `TARGET_LEVEL_DBM` | SMC target RF level | ✓ | ✓ | ✓ |
| `VHIGH_V` | Keysight waveform high voltage | ✓ | ✓ | ✓ |
| `VLOW_V` | Keysight waveform low voltage | ✓ | ✓ | ✓ |
| `WAVEFORM_STAGE_ID` | Verified sequencer staging counter | ✓ |  | ✓ |
| `WAVEFORM_STAGE_POINTS` | Points in most recent staging request | ✓ |  | ✓ |
| `WAVEFORM_STAGE_STATE` | Sequencer staging state | ✓ |  | ✓ |

### `UNH:GEN:SSRF:WGEN`

| PV | What it is | Master | archive_2 | Stack archiver |
|---|---|:-:|:-:|:-:|
| `ARB_POINTS_RBV` | Instrument-confirmed ARB point count | ✓ |  | ✓ |
| `COMM` | Keysight WaveGen communication state | ✓ |  | ✓ |
| `ERROR` | Current Keysight WaveGen fault | ✓ |  | ✓ |
| `OUTPUT_RBV` | WaveGen output state readback | ✓ |  | ✓ |
| `PERIOD_RBV` | FM waveform period readback | ✓ |  | ✓ |
| `VHIGH_RBV` | WaveGen high voltage readback | ✓ |  | ✓ |
| `VLOW_RBV` | WaveGen low voltage readback | ✓ |  | ✓ |
| `WAVEFORM_ID` | Successful waveform upload counter | ✓ |  | ✓ |
| `WAVEFORM_POINTS` | Number of staged waveform points | ✓ |  | ✓ |
| `WAVEFORM_READY` | Verified waveform upload state | ✓ |  | ✓ |
| `WAVEFORM_STAGE_ID` | IOC-memory waveform staging counter | ✓ |  | ✓ |
| `WRITE_ENABLED` | WaveGen hardware write permission | ✓ |  | ✓ |

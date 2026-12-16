# Panopticon: quick start

The Panopticon (`gui/genesis_panopticon.bob`) is a one-screen overview of the
UNH polarized-target system, in the style of the old LabVIEW DAQ overview. It
shows the magnet, fridge, shells and lab spaces; the target insert drawn to
scale with every thermometer; NMR and polarization; hole burning (ssRF); the
superconducting magnet; microwaves; EPR; and the slow sweep. It is a Phoebus
display: it runs inside Phoebus, connected to a running Genesis system or to
the cool-down simulator (`cooldown_sim`).

Without the lab hardware, run it against the simulator, as below. The
simulator never touches hardware: it refuses to start beside a live Genesis
stack and uses private loopback ports only.

## 1. Set up once

Follow the setup table in [COOLDOWN_SIM.md](../simulation/COOLDOWN_SIM.md) (section 1):

* **Python:** `conda env create -f environment.yml`, `conda activate
  genesis-p1`, `pip install -r requirements-dev.txt` (Windows, or Linux/WSL).
  Linux/WSL runs every part; native Windows runs everything except the
  POSIX-only ssRF sequencer.
* **Phoebus:** Java 21 and Phoebus 5.0.5 from
  github.com/ControlSystemStudio/phoebus/releases, unzipped into `~/phoebus/`
  (or set `PHOEBUS_BIN`).
* **Optional:** the [Spin-1-Rates-Fit](https://github.com/ellie-long/Spin-1-Rates-Fit)
  repository checked out next to this one (or `SPIN1_RATES_FIT_DIR`). It
  gives the rate-equation polarization model; without it the simulator uses a
  simpler phenomenological model.

Then check the host:

    python -m cooldown_sim guard      # exit 0 = safe to run here
    python -m cooldown_sim ports      # are the simulator's ports free?

## 2. Run it on the simulator

**Synthetic day (no data needed):**

    python -m cooldown_sim run --mode interactive --source synthetic --legs cryo,nmr,mw,ssrf

In a second terminal, once the first prints `Sim Control IOC up`:

    python -m cooldown_sim phoebus --screens panopticon,cryo,cryo_safety,mw,fitter

**A past cool-down instead** (needs the lab's cool-down records, which are not
in git: ask the UNH polarized-target group, then set `GENESIS_REPLAY_DATA` to
the folder of `*-Cooldown` directories):

    python -m cooldown_sim run --mode interactive --cooldown 2026-06 \
        --start "2026-06-17 16:00" --speed 30 --legs cryo,nmr,mw,ssrf --autopilot mw,fit

The session starts **paused**: press **Run** on the Sim Control screen. Sim
Control also lets you drive the microwaves (UCA voltage, Magic +/-), move the
NMR window, inject faults, quench the target and seek in time. `python -m
cooldown_sim ctl status` reports the sim time from a terminal; `ctl stop` ends
the session.

## 3. Using the screen

* **Size:** the screen is 1900 x 915 and fits a 1920 x 1080 monitor at 100 %
  with Phoebus maximized. On a smaller screen pick zoom **All** in the
  display's toolbar.
* **Plots:** each plot has a toolbar (zoom, pan, auto-scale, and a settings
  dialog to type axis limits). Ctrl + scroll wheel zooms without picking a
  tool. Trends come from the trend-history IOC (`UNH:GEN:HIST`), so they are
  full as soon as the screen opens; their x axes are minutes (or hours) back
  from now.
* **Larger plots:** **Pressures** and **Flows** in the Fridge Space header,
  **Level** and **Thermometry** in the Magnet Space header, and **Pressure**
  in the Shells Space header open those plots full size in a new tab (`genesis_panopticon_*.bob`), with a legend
  and each trace's reading now. To pop one out, drag its tab out of the
  Phoebus window (for example onto another monitor); the same toolbar zooms
  it.
* **Boil-off heat** (Flows view only): the total Roots flow (L + R, not the
  separator) x 59.5 mW/slm, as a number and against time. **Set baseline =
  now** just before turning a heat source on (microwaves, a burn); **Change
  since baseline** is then the heat it adds, after the flow settles
  (~15 s). The baseline is a number in the trend-history IOC, and is
  forgotten when that IOC restarts.
* **Buttons** in the top header open the Cryo, Microwave, ssRF, NMR-fitter
  and Magnet screens, and **Archive** Ben's archive_2 viewer (recording state,
  save rate, history, burns; `start.sh` opens it as a second tab). **Magnet** on the Superconducting Magnet card opens the
  magnet controller, and **Fridge** on the Fridge Space card the fridge
  screen.
* **Grey "not in Genesis yet" boxes** are LabVIEW-era readouts that Genesis
  does not have an instrument IOC for yet (Pirani, lab thermocouples, the EPR
  lock-in, coils and field sweep). The LHe levels, flowmeters, Manometer-Lo,
  magnet supply and SIG are live.
* **SIG** (the microwave power monitor; lower voltage = more power) is plotted
  against time in the EPR card's plot box, with its reading beside it, until
  the EPR is read (2026-12-16). It needs the optional SIG scope IOC, which
  `start.sh` tries to start last.
* **Slowsweep** drives the microwave supervisor's step-and-dwell sweep, the
  same as the Microwave screen: Start, Stop, Step (GHz) and Dwell (s), then
  Start sweep / Stop sweep. The supervisor refuses a sweep outside the
  frequency window; a sweep never turns RF on.
* **Frequency SP (GHz)** and **UCA voltage SP (V)** on the Microwaves card,
  each under its reading, set the microwave output frequency and the UCA
  supply's voltage. The frequency works as on the Operator Supervisor screen
  (the supervisor refuses one outside its window); the UCA voltage as the
  Setpoint on the Microwave and SPD1305X screens (the UCA IOC caps it at its
  max_voltage; it can be typed into only while the supply is connected). They
  replaced the UCA output indicator, which is on the Microwave screen's UCA
  card; RF state and RF permissive share the middle column.
* The slow sweep, these two setpoints and the Flows view's heat baseline are
  the only controls on this otherwise read-only screen.
* **Pressures are all in Torr.** The TPG 262 reads in whatever unit its front
  panel is set to (`Pump_Unit`); the trend-history IOC follows that unit and
  converts, so the Roots gauges show Torr either way (1 atm = 760 Torr).
* **Target material and dopant** are set on the Cryo Safety screen (Target
  Operating State card).

## 4. Regenerating the screen

The `.bob` file is generated; edit the generator, not the file:

    python tools/make_panopticon.py
    python -m pytest -q tests/cooldown_sim/test_cooldown_sim_panopticon.py

## On the live system

In the lab, open `gui/genesis_panopticon.bob` in the operator Phoebus like any
other Genesis screen. The trend plots need the trend-history IOC
(`logic_devices/trend_history.py`) running; until it is added to the IOC
manager they stay empty there.

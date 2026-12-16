# start_cooldown: the whole live system from one command

These scripts run Genesis on the lab's DAQ computer. They run in WSL
(Ubuntu) or Linux. They start the following:

- the cryo stack;
- the magnet supply;
- the NMR: PyNMR plus the Genesis online fitter;
- the trend history and Ben's archiver (`archive_2`; it supersedes the master archiver);
- Phoebus with the Panopticon;
- the microwaves.

The steps for a cool-down are in
[`Cooldown-Quick-Start-Guide.md`](../Cooldown-Quick-Start-Guide.md) at the
top of the repository. This file covers the details.

The folder was `scripts/live_laptop` until 2026-11-18.

| File | What it does |
|---|---|
| `start.sh` | Starts everything. Parts already running, PyNMR included, are left alone |
| `stop.sh` | Stops Genesis and copies the data. **It never stops PyNMR** |
| `update.sh` | Brings this copy up to the newest `elong` on GitHub, or says loudly that it didn't |
| `setup.sh` | One-time setup of a new computer; safe to re-run |
| `shims.sh` | Checks that the microwave Pi runs this copy's Vaunix and robot shims; prints the commands to update the Pi (never runs them) |
| `common.sh` | The folder layout and settings the other scripts share (read, not run) |
| `genesis_live_start.bat`, `genesis_live_stop.bat` | Windows double-click versions of `start.sh` and `stop.sh` |

## The folder layout

The scripts work out everything from where the repository is. Nothing in
them is tied to one computer. They expect two folders side by side in the
home folder:

```
~/UNH-Genesis-Control     this repository
~/jlab_pynmr              PyNMR (unh branch)
```

They find Python as follows:

- **Genesis:** the conda env `genesis-p1`, which Utsav's scripts expect.
  Failing that, `~/.venvs/genesis-p1`.
- **PyNMR:** the conda env `pynmr312`.

Each of these can be changed in `~/.genesis-live.env`. `setup.sh` writes
that file with every line commented out, and `common.sh` lists the
settings:

| Setting | Default |
|---|---|
| `PYNMR_DIR` | `jlab_pynmr` next to the repository, else `~/jlab_pynmr` |
| `PYNMR_CONDA_ENV` | `pynmr312` |
| `PYNMR_PROFILE` | none: PyNMR shows its profile dialog |
| `FITTER_MATERIAL` | `d-butanol` (it can also be changed on the fitter screen) |
| `DATA_COPY_DIR` | the Windows home folder (WSL) |
| `GENESIS_VENV` | conda `genesis-p1`, else `~/.venvs/genesis-p1` |

These scripts are for this copy. They edit two settings files in it (see
below) and stop Genesis's processes by name. Don't run them in a checkout
that is controlled some other way, such as the `main` worktree covered by
Utsav's operator runbook.

## Once per computer

In a WSL (Ubuntu) terminal:

```bash
cd ~ && git -c core.autocrlf=false clone -b elong https://github.com/ellie-long/UNH-Genesis-Control.git \
  && ~/UNH-Genesis-Control/start_cooldown/setup.sh
```

The clone has to be Linux-native, with LF line endings. Utsav's `.sh` scripts
fail from a Windows checkout.

`setup.sh` does the following:

- installs the Ubuntu packages, Genesis's Python packages and Phoebus 5.0.5;
- creates SSH keys for the two Raspberry Pis and installs them (you type
  each Pi's password);
- writes `~/.genesis-live.env`;
- checks that PyNMR and its conda env are where the scripts expect them.

By hand, once:

- **PyNMR.** Put `jlab_pynmr` (on its `unh` branch) next to
  `UNH-Genesis-Control`, with its conda env `pynmr312` (Python 3.12 or newer;
  see jlab_pynmr's `unh/README.md`). Its `unh/data_streamer.yaml` needs
  `enable: True` (the default since 2026-11-04) and `port: 8777`, which feed
  the Genesis fitter.
- **NMR network.** The JLab NMR FPGA (192.168.0.72) and its SMA100A
  (192.168.0.50) are on 192.168.0.x. The computer needs an address there
  with a **/24** mask, as well as its 192.168.1.x address. A /22 mask
  overlaps 192.168.1.x and breaks WSL's connections to the instruments. On a
  Windows Wi-Fi adapter, run this in an admin PowerShell:
  ```powershell
  New-NetIPAddress -InterfaceAlias "Wi-Fi" -IPAddress 192.168.0.232 -PrefixLength 24 -SkipAsSource $true
  ```
  To undo it: `Remove-NetIPAddress -IPAddress 192.168.0.232 -Confirm:$false`.
- **Other computers.** Stop Genesis and LabVIEW on any other computer that
  owns the instruments. Most serial-gateway ports allow only one connection.

## Every session

```bash
~/UNH-Genesis-Control/start_cooldown/update.sh   # only while Genesis is stopped
~/UNH-Genesis-Control/start_cooldown/start.sh    # or double-click genesis_live_start.bat
~/UNH-Genesis-Control/start_cooldown/stop.sh     # or genesis_live_stop.bat
```

`start.sh` checks the network and says if the copy is behind its origin.
Magnet control from Phoebus is enabled without asking (Ells, 2026-12-14);
`--magnet-read-only` leaves it off. It asks you one thing: when to start the
microwaves. Plug the Vaunix USB in first. Utsav's start then sets the UCA and
asks **you** to type READY.

After the microwaves it tries to start the optional SIG scope IOC (the
Panopticon's SIG value and plot). If that fails it prints `[WARN]` and the
command to try again (`scripts/genesisctl.sh mw-scope-start`), and the rest of
the start carries on (Ells, 2026-12-16). Its very last lines say whether SIG
is WORKING (its IOC is talking to the scope), started but not talking yet,
FAILED, or was not tried.

Options: `--no-pynmr`, `--no-phoebus`, `--no-microwaves`, `--magnet-read-only`. Run `start.sh`
again at any time to start whatever is missing.

### PyNMR

`start.sh` runs what the operators type by hand:

```bash
cd ~/jlab_pynmr
conda activate pynmr312
python pynmr_main.py
```

It runs it in a `screen` session called `pynmr`, from a shell with no other
environment active. With no `PYNMR_PROFILE` set, PyNMR shows its profile
dialog. `screen -r pynmr` shows its console; detach again with Ctrl-a d.
`logs/pynmr_live.log` keeps a copy.

`start.sh` first checks whether PyNMR is already running, either in that
session or started by hand from a terminal. If it is, it leaves PyNMR alone.

### Ben's subsystem archiver (`archive_2`, 2026-12-14)

`start.sh` (step 6) starts it; `stop.sh` (step 3) stops it, and each
recorder closes its files first. It supersedes Utsav's master archiver
(Ells, 2026-12-14), which `start.sh` no longer starts; `stop.sh` still stops
one left running from before. It writes one folder per subsystem (cryo,
microwave, magnet, ssrf) in the Genesis data folder, every 60 s (Ells; the
viewer can change the rate live), plus the ssRF burn waveforms. Since Ben's
PR #6 (2026-12-15) the cryo and microwave stacks' own archivers do not run
either: `archive_2` is the only recorder, and the Panopticon's trends refill
from it (one point a minute). If a recorder does not start, `start.sh` says
`[FAIL]` at step 6 and again at the end (and exits 1), but starts the rest;
`stop.sh` likewise goes on with the shutdown. Its viewer (recording state, the
save rate, history, burns) opens with the Panopticon, as a second tab in the
same Phoebus (Issue #9, Ben, 2026-12-16), and the Panopticon's **Archive**
button reopens it; `archive_2/gui/open_archive.sh` opens it on its own.
`python archive_2/run.py all status` says whether its four recorders are up.

It records 107 of the master archiver's 460 PVs: what it does not
(polarization among them) is listed in `docs/archiving/ARCHIVE_2_COVERAGE_GAPS.md`
(question 113).

### Stopping, and restarting Genesis under a running PyNMR

`stop.sh` stops Genesis: the microwaves first, through Utsav's stop, then
Phoebus, the fitter, the magnet IOC, the trend history, the archivers and
the cryo stack. **It never stops PyNMR.** Close PyNMR's window yourself when
you want it stopped; it may ask "Exit While Running?", which only a person
should answer.

So to restart only the Genesis DAQ, run `stop.sh`, then `start.sh`. PyNMR
keeps running throughout, and its streamer reconnects to the new fitter by
itself.

What comes back after a restart (2026-12-09):
- **The fitter's calibration.** Each Update Constants is saved under
  `<data root>/archive/events/ssrf/fitter_constants`, and the fitter reloads
  the newest one for its material. Its warning line says which.
- **The Panopticon's trends,** refilled from `archive_2`'s files (and the
  old cryo archiver's, from before 2026-12-15).
- **The Polarization plot and the Magnet tab's field trend,** from the trend
  history's restart cache (`<data root>/cache/trend_history`, one small file
  each, rewritten every minute). The time Genesis was down shows as a gap.

Not refilled: the data-browser plots on the cryo screens (they fill from
when the screen opens), and the fringe chart's fitted line (press Fit). `tests/test_start_cooldown_scripts.py` checks that nothing
`stop.sh` stops by can reach a running `pynmr_main.py`.

`stop.sh` also copies Genesis's data folder and logs. The data folder is
`~/UNH-Genesis-Control-local_data`, next to the repository; see
`archive/data_paths.py`. They go to `DATA_COPY_DIR`, which defaults to the
Windows home folder, as `Genesis_live_<date>`. This is a copy; the
originals stay. The cryo stop logs the cold-board output state but does
not refuse when it is ON (Ells, 2026-12-08): the supply is the NMR varactor
bias, Genesis never writes it, and stopping leaves it as it is. If the cryo
stop leaves cryo IOCs running for another reason, use
`stop.sh --cryo-readonly-kill`. It stops only the read-only cryo IOCs.

### When the microwaves are stuck (2026-12-10)

After a network drop the UCA supply's IOC kept running but could not reach
the supply (`*IDN?: [Errno 104] Connection reset by peer`). The Lab Brick,
robot, supervisor and microwave archiver IOCs had exited. Utsav's stop then
kept the two survivors, because it stops the microwave IOCs only after it
reads back RF off and the UCA at 5 V. `start.sh` skipped the microwaves
because their IOC manager was running. Power-cycling the UCA supply fixed
the supply.

**`stop.sh` stops them anyway (Ells, 2026-12-14).** Left running, they ended
in a reboot, which kills them without sending anything. When Utsav's stop
keeps the microwave IOCs, `stop.sh` says which part is down
(`tools/microwave_health.py --brief`), sends RF off and UCA 5.0 V where an
IOC still answers, stops them (`tools/microwave_clear.py`, then by session
name for anything left), and asks you to check the UCA's front panel and the
Lab Brick, since Genesis could not confirm them. It never switches the UCA
output off.

`start.sh` (when they are running) says which microwave IOC is down or
disconnected, and what to do. To get control back while Genesis stays up,
run `start_cooldown/microwave_clear.sh`. It:
1. shows the same check;
2. after you look at the UCA's front panel and type `CLEAR`, sends RF off and
   UCA 5.0 V where an IOC still answers, then stops the microwave IOCs. It
   never switches the UCA output off (that is no attenuation). A microwave
   archiver that does not close its files is left running, not killed;
3. asks the supply itself for `*IDN?`. If it does not answer, power-cycle
   it, with the VDI-175T off first, because the supply comes back with its
   output off;
4. offers to start the microwave stack again (you type READY there).

Nothing else is touched: the cryo, magnet, fitter, Phoebus and PyNMR stay up.

### Updating

The microwave Pi's two shims (Vaunix, robot) do not update with this copy.
When an update brings new shim code, `update.sh` says so with a `[NOTE]`;
`start_cooldown/shims.sh check` then shows what the Pi runs and prints the
commands to bring it up to date, for a person to run (not while the liquid
helium is in unless Ells says so). `start.sh` runs the same check before the
microwaves; the microwave start refuses an out-of-date Vaunix shim, while an
out-of-date robot shim only gets a warning.

`update.sh` refuses while Genesis, live or simulated, is running; PyNMR may
stay up. It first saves `start.sh`'s two settings edits to
`~/genesis-local-edits-<time>.patch` and puts the two files back.
`start.sh` re-applies them. Any other
local change stops the update without touching anything.

It updates `elong` (set `GENESIS_BRANCH` for another branch) and switches to
it if the copy is on a different branch. It ends with `[OK] up to date` only
when the copy is exactly the newest commit on GitHub; otherwise it prints
`[FAIL] NOT UPDATED` or `[FAIL] NOT UP TO DATE` and exits 1 (Issue #7).

## The two settings `start.sh` changes in this copy

These changes are not committed:

- **LS455 `tesla_scale` is set to 1.0.** The LS455 reports in tesla
  (`UNIT? = T`). The scale stays at 1.0 until the driver reads the unit
  itself.
- **Magnet `write_enabled` is set to true** (control from Phoebus), unless
  `start.sh --magnet-read-only`.

## The target material

The target material and dopant are chosen on the Cryo Safety screen. They
stay purple (undefined) until chosen. The magnet's NMR target frequency
follows the material chosen there.

The online fitter starts with `FITTER_MATERIAL`. You can change it on the
fitter screen.

## Ports

| Service | Port |
|---|---|
| Cryo IOCs | CA 5111-5129 (target state, material and dopant: 5120) |
| Trend history | CA 5130 |
| Magnet IOC | CA 5131 |
| Online fitter | CA 5100, PVA 5101; NMR sweeps from PyNMR or LabVIEW on 8777 |
| Microwave | CA 5094 (manager), 5066, 5069, 5085, 5087, 5095 |

## Screen sessions

Everything runs in detached `screen` sessions, so it outlives the terminal.
`screen -ls` lists them:

- **Genesis:**
  - `genesis-cryo-*`
  - `genesis-hist`
  - `genesis-magnet`
  - `genesis-fitter`
  - `genesis-phoebus`
  - `ioc-manager`, plus the microwave IOCs
- **PyNMR:** `pynmr`. It's not named `genesis-*` because it isn't part of
  Genesis, and the simulation's guard refuses every `genesis-*` session.

`screen -r <name>` attaches to one; detach again with Ctrl-a d.

## Known quirks

- **Restarting an IOC that Phoebus is watching** can leave Phoebus with dead
  connections and blank plots. Reopen Phoebus.
- **Magnet IOC stays disconnected.** Something else holds the supply's
  serial port, 5001 on 192.168.1.250. Usually that is another computer.
- **UCA supply.** On 2026-10-23 its socket port (5025) refused connections
  for hours while VXI-11 worked, then recovered (question 98).

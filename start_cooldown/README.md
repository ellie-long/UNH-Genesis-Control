# start_cooldown: the whole live system from one command

These scripts run Genesis on the lab's DAQ computer. They run in WSL
(Ubuntu) or Linux. They start the following:

- the cryo stack;
- the magnet supply;
- the NMR: PyNMR plus the Genesis online fitter;
- the trend history and the four subsystem recorders in `archive_2`;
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
| `update.sh` | Brings this copy up to the newest version of its branch |
| `setup.sh` | One-time setup of a new computer; safe to re-run |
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

`start.sh` checks the network and says if the copy is behind its origin. It
then asks you two things:

1. Whether to enable magnet control from Phoebus. Type `YES` to enable it;
   press Enter to keep the magnet read-only.
2. When to start the microwaves. Plug the Vaunix USB in first. Utsav's start
   then sets the UCA and asks **you** to type READY.

Options: `--no-pynmr`, `--no-phoebus`, `--no-microwaves`. Run `start.sh`
again at any time to start whatever is missing.

### Archiving

`start.sh` runs `archive_2/run.py all start`, which starts the cryo,
microwave, magnet, and ssRF recorders and automatically opens their archive
GUI. The archive GUI launches separately from the Panopticon; it also opens
when `--no-phoebus` skips the Panopticon. `stop.sh` runs
`archive_2/run.py all stop` so the recorders close their files cleanly.

The old master archiver and the old cryo/microwave PV loggers are no longer
started by these scripts. Hardware safety checks and shutdown procedures
remain in place, including cleanup of legacy subsystem loggers left running
from an earlier startup.

Recording locations come from `archive_2`'s subsystem settings (currently
`/home/shared/cooldown_data`), with `GENESIS_DATA_ROOT` taking precedence if
exported. Use the same settings and environment for start and stop. The new
recordings are not added to the existing shutdown data copy. The running
summary and update guard still check screen sessions; the detached recorders
do not appear there. Stop them before updating Genesis.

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

### Stopping, and restarting Genesis under a running PyNMR

`stop.sh` stops Genesis: the microwaves first, through Utsav's stop, then
Phoebus, the fitter, the magnet IOC, the trend history, the archiver and
the cryo stack. **It never stops PyNMR.** Close PyNMR's window yourself when
you want it stopped; it may ask "Exit While Running?", which only a person
should answer.

So to restart only the Genesis DAQ, run `stop.sh`, then `start.sh`. PyNMR
keeps running throughout, and its streamer reconnects to the new fitter by
itself. `tests/test_start_cooldown_scripts.py` checks that nothing
`stop.sh` stops by can reach a running `pynmr_main.py`.

`stop.sh` also copies Genesis's existing data folder and logs. The data folder is
`~/UNH-Genesis-Control-local_data`, next to the repository; see
`archive/data_paths.py`. They go to `DATA_COPY_DIR`, which defaults to the
Windows home folder, as `Genesis_live_<date>`. This is a copy; the
originals stay. If the cryo stop refuses because the cold-board output is
ON, use `stop.sh --cryo-readonly-kill`. It stops only the read-only cryo
IOCs; Genesis never writes the cold board.

### Updating

`update.sh` refuses while Genesis, live or simulated, is running; PyNMR may
stay up. It first saves `start.sh`'s two settings edits to
`~/genesis-local-edits-<time>.patch` and puts the two files back.
`start.sh` re-applies them, and asks about magnet writes again. Any other
local change stops the update without touching anything.

## The two settings `start.sh` changes in this copy

These changes are not committed:

- **LS455 `tesla_scale` is set to 1.0.** The LS455 reports in tesla
  (`UNIT? = T`). The scale stays at 1.0 until the driver reads the unit
  itself.
- **Magnet `write_enabled` is set to true**, but only if you type `YES`.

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

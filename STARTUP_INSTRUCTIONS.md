# Starting the whole Genesis system by hand

These are the steps that bring up the full live system by hand: cryo, the
magnet supply, microwaves, NMR (PyNMR plus the online fitter), the trend
history, the archiver and Phoebus with the Panopticon. They were first
worked out on a laptop on 2026-10-23 and 2026-10-24.

They assume the lab's DAQ computer layout: two folders side by side in the
home folder, `~/UNH-Genesis-Control` (Genesis) and `~/jlab_pynmr` (PyNMR,
conda env `pynmr312`), with Genesis in the conda env `genesis-p1`.

`start_cooldown/start.sh` does the same thing in one command (see
`Cooldown-Quick-Start-Guide.md`). Use this file when that script doesn't
work, or to see what it does.

Run every `bash` command in a **WSL (Ubuntu) terminal** unless it says
Windows.

## 0. Before you start

- **Only one computer may own the instruments.** Stop Genesis and LabVIEW on
  any other computer first. The serial servers (192.168.1.250, .251) and the
  Siglent supplies accept one connection per port. A port held elsewhere
  shows up as a connection that times out or is refused.
- **Network.** The computer is on the lab network as 192.168.1.x. For the
  NMR it also needs an address on 192.168.0.x with a **/24** mask (not /22:
  that overlaps 192.168.1.x and breaks WSL's connections to the
  instruments). On a Windows Wi-Fi adapter, in an **admin Windows PowerShell**:
  ```powershell
  New-NetIPAddress -InterfaceAlias "Wi-Fi" -IPAddress 192.168.0.232 -PrefixLength 24 -SkipAsSource $true
  ```
- **Check that the instruments answer** (WSL):
  ```bash
  for h in 192.168.1.12 192.168.1.250 192.168.1.251 192.168.1.19 192.168.1.23 192.168.1.24 192.168.0.72; do
    ping -c1 -W2 $h >/dev/null && echo "$h ok" || echo "$h NO REPLY"; done
  ```

## 1. One-time setup (skip any step already done)

```bash
sudo apt-get update && sudo apt-get install -y git screen curl lsof openjdk-21-jre libgtk-3-0 python3-venv
# a Linux-native clone: Utsav's .sh scripts fail from a Windows checkout (CRLF)
cd ~ && git -c core.autocrlf=false clone -b elong https://github.com/ellie-long/UNH-Genesis-Control.git
cd ~/UNH-Genesis-Control && conda env create -f environment.yml   # conda env genesis-p1
# Phoebus 5.0.5 for Linux, unpacked to ~/phoebus/product-5.0.5 (needs Java 21)
```

**Raspberry Pi SSH keys.** You'll type each Pi's password; never store it.
- **Cryo Pi (192.168.1.24, hostname `keysight`).** It runs the right-Roots
  flow and Manometer-Lo bridges. The key is restricted to the
  bridge-control command, like the lab machines' keys:
  ```bash
  ssh-keygen -t ed25519 -N "" -f ~/.ssh/genesis_cryo_pi_ed25519
  printf 'restrict,command="/home/unhpoltarg/genesis_cryo_bridges/ssh_control.sh" %s\n' \
    "$(cat ~/.ssh/genesis_cryo_pi_ed25519.pub)" | ssh unhpoltarg@192.168.1.24 'cat >> ~/.ssh/authorized_keys'
  ```
- **Microwave Pi (192.168.1.23, hostname `mmWaveRobot`).** It runs the Vaunix
  and robot shims. The key must have **no passphrase**, because the
  microwave script logs in non-interactively:
  ```bash
  ssh-keygen -t ed25519 -N "" -f ~/.ssh/genesis_mw_pi_ed25519
  printf '\nHost 192.168.1.23\n\tUser unhpoltarg\n\tIdentityFile ~/.ssh/genesis_mw_pi_ed25519\n\tIdentitiesOnly yes\n' >> ~/.ssh/config
  ssh-copy-id -i ~/.ssh/genesis_mw_pi_ed25519.pub unhpoltarg@192.168.1.23
  ```

**PyNMR.** `~/jlab_pynmr`, on its `unh` branch, with its conda env
`pynmr312` (Python 3.12 or newer; see its `unh/README.md`). To feed the
Genesis fitter, its `unh/data_streamer.yaml` needs `enable: True` (host
127.0.0.1, port 8777).

## 2. Every session: set up the terminal

```bash
~/UNH-Genesis-Control/start_cooldown/update.sh   # only while Genesis is stopped (a plain git pull
                                                 # refuses: the two lab settings edits below)
cd ~/UNH-Genesis-Control
conda activate genesis-p1                        # Utsav's scripts check for it
mkdir -p logs
```

**This lab's settings** in this copy (don't commit them):
- **LS455:** it reports in tesla, so its scale must be 1.0. Otherwise the
  fringe field reads 10,000x too small.
  ```bash
  sed -i 's/^  tesla_scale: 0.0001$/  tesla_scale: 1.0/' configs/target_physical/ls455/settings.yaml
  ```
- **Magnet supply control from Phoebus** (only if you want it; the default
  is read-only):
  ```bash
  sed -i 's/^  write_enabled: false$/  write_enabled: true/' configs/magnet_physical/ips120/settings.yaml
  ```

## 3. Start everything, in this order

**1. Cryo stack** (18 read-only IOCs and the Pi bridges; its own archiver no longer runs, `archive_2` records instead):
```bash
./scripts/cryo_physical.sh start      # ends with "CRYO STACK READY"
```

**2. Trend history** (fills the Panopticon's plots; CA 5130):
```bash
screen -dmS genesis-hist env EPICS_CAS_SERVER_PORT=5130 EPICS_PVAS_SERVER_PORT=5230 \
  bash -c "python -u master_ioc.py -s configs/target_physical/trend_history -i trend_history >> logs/trend_history_live.log 2>&1"
```

**3. Magnet supply IOC** (IPS120-10; CA 5131):
```bash
screen -dmS genesis-magnet env EPICS_CAS_SERVER_PORT=5131 EPICS_PVAS_SERVER_PORT=5231 \
  bash -c "python -u master_ioc.py -s configs/magnet_physical/ips120 -i ips120 >> logs/magnet_ips120_live.log 2>&1"
```

**4. Online NMR fitter** (CA 5100; receives PyNMR's sweeps on 8777; set
`--material` to the target's, or change it later on the fitter screen).
`--constants-dir` saves every Update Constants and reloads the newest for
the material at start; leave it off and the fitter starts on the preset:
```bash
screen -dmS genesis-fitter env EPICS_CAS_SERVER_PORT=5100 EPICS_PVA_SERVER_PORT=5101 EPICS_CA_MAX_ARRAY_BYTES=262144 \
  EPICS_CA_AUTO_ADDR_LIST=NO EPICS_CA_ADDR_LIST=127.0.0.1:5071 PYTHONPATH=$HOME/UNH-Genesis-Control \
  bash -c "python -u -m online_fitter.epics_run --material d-butanol --mode equilibrium --constants-dir $HOME/UNH-Genesis-Control-local_data/archive/events/ssrf/fitter_constants >> logs/genesis-fitter-live.log 2>&1"
```

**5. Archiver: Ben's `archive_2`** (read-only; Ells 2026-12-14: it supersedes
the master archiver, which is no longer started). Cryo, microwave, magnet and
ssRF CSVs every 60 s, and the ssRF burn waveforms, in one folder per subsystem
in `~/UNH-Genesis-Control-local_data`, next to the repository:
```bash
python archive_2/run.py all start --no-gui && python archive_2/run.py all status
```
Its viewer opens as a tab beside the Panopticon (step 7 below; the Panopticon's
**Archive** button reopens it), or on its own: `archive_2/gui/open_archive.sh`.

**6. PyNMR**, if it isn't already running. In a **new** WSL terminal, so no
other environment is active under it:
```bash
cd ~/jlab_pynmr
conda activate pynmr312
python pynmr_main.py                  # or -p Deuteron to skip its profile dialog
```
If PyNMR is already running, leave it: restarting Genesis doesn't need a
PyNMR restart, and its streamer reconnects to the fitter by itself.

**7. Phoebus with the Panopticon.** Run it in a screen session so it
survives closing the terminal:
```bash
screen -dmS genesis-phoebus bash -c "cd ~/UNH-Genesis-Control && java -jar ~/phoebus/product-5.0.5/product-5.0.5.jar \
  -settings configs/phoebus/panopticon_live.ini -resource file://$HOME/UNH-Genesis-Control/gui/genesis_panopticon.bob \
  -resource file://$HOME/UNH-Genesis-Control/archive_2/gui/overview.bob"
```

**8. Microwaves.** Last, and **you** answer its prompt. Plug the Vaunix USB
into the microwave Pi first. The start checks the Vaunix shim, then sets the
UCA to 5.0 V / 0.05 A / OVP 7.0 V / OCP 0.2 A. Then it asks you to type
**READY** once the VDI-175T green light is on, the UCA is at 5 V, and the
USB was connected after both.
```bash
./scripts/microwave_physical.sh start
```

**9. SIG scope** (optional), once the microwave stack is up. It gives the
Panopticon its SIG reading and plot; nothing else depends on it.
```bash
./scripts/genesisctl.sh mw-scope-start
./scripts/genesisctl.sh mw-scope-status       # Comm_Status and Data_Valid should be 1
```

## 4. Check that it's all up

```bash
screen -ls                                   # genesis-cryo-* (19), genesis-hist, -magnet, -fitter, -phoebus,
                                             # ioc-manager and mw_* (microwaves)
./scripts/cryo_physical.sh status
./scripts/microwave_physical.sh status
python -m archive.master_service status      # written_events rising, dropped_events 0
```

On the Panopticon:
- the trend plots fill;
- the magnet card shows the current and field;
- the NMR plot updates on each PyNMR event, about every 2 s.

## 5. Stop Genesis

Stopping Genesis never stops PyNMR: close PyNMR yourself, separately, when
you want it stopped. Stop its run first: it asks "Exit While Running?",
which only a person should answer.

1. Stop Genesis:
   ```bash
   ./scripts/microwave_physical.sh stop
   screen -S genesis-phoebus -X quit; screen -S genesis-fitter -X quit
   screen -S genesis-magnet -X quit;  screen -S genesis-hist -X quit
   python -m archive.master_service stop
   ./scripts/cryo_physical.sh stop
   ```
   - **If the cryo stop refuses with "Cold-board output is ON",** that's
     Utsav's guard. Genesis never writes to the cold board, so its read-only
     IOCs can be stopped directly with `screen -S <session> -X quit` (cold
     board first); the cold-board output stays as it is.
   - **Check for leftover IOC processes after quitting a screen session.**
     The IOC under it can keep running. Look with
     `pgrep -af "master_ioc|online_fitter"` and stop leftovers with `kill`.
2. Copy (never move) the data, for example to Windows:
   ```bash
   d=/mnt/c/Users/<your Windows user name>/Genesis_live_$(date +%F); mkdir -p "$d"
   cp -a ~/UNH-Genesis-Control-local_data ~/UNH-Genesis-Control/logs "$d"/
   ```

## 6. When something doesn't connect

- **Magnet IOC or LHe meter stays disconnected, and port 5001 or 23 times
  out.** Something else holds that serial-server port. Stop the other
  program. If nothing else is connected, power-cycle the TXI017 serial
  server. The magnet IOC reconnects by itself.
- **The UCA IOC refuses the supply** ("device voltage must be in [0, 5]").
  The supply's setpoint is above 5.0 V (it was 5.1 V once). Set it to
  5.000 V on the panel, with the output off, before the microwave start.
- **UCA port 5025 resets every connection while VXI-11 works.** Seen on
  2026-10-23; it cleared by the next day. See question 98 in
  `docs/simulation/COOLDOWN_SIM_OPEN_QUESTIONS.md`.
- **The microwave start stops at "Vaunix Pi service/version verification
  failed".** The Vaunix USB isn't plugged in, or SSH to 192.168.1.23 failed.
  Check with `ssh unhpoltarg@192.168.1.23 systemctl --user is-active vaunix-shim.service`.
- **Phoebus plots go blank after an IOC is restarted.** Close Phoebus and
  start it again (step 7). Reload Display isn't enough.
- **Right-Roots flow or Manometer-Lo blank.** Check the cryo Pi bridges:
  `./scripts/pi_cryo_bridges/ubuntu_control.sh status`, then `start`.
- **NMR FPGA (192.168.0.72) refuses connections.** Another computer is
  running PyNMR. Close it there.

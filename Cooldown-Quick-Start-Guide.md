# Cool-down Quick Start Guide

This guide starts the whole Genesis system for a cool-down with one command:

- the cryo stack and its Pi bridges
- the magnet supply
- the NMR: PyNMR plus the Genesis online fitter
- the trend history and Ben's archiver (`archive_2`, which supersedes the master archiver)
- Phoebus with the Panopticon
- the microwaves

It also covers how to practise first on the simulation.

The guide assumes the lab's DAQ computer, set up once (see
[Setting up a new computer](#setting-up-a-new-computer)). It has WSL
(Ubuntu) running, and two folders side by side in its home folder:

```
~/UNH-Genesis-Control     Genesis (this repository)
~/jlab_pynmr              PyNMR, run in its conda env pynmr312
```

Run the commands in a **WSL terminal**, or double-click the matching `.bat`
file.

| Folder | What it starts |
|---|---|
| [`start_cooldown/`](start_cooldown/README.md) | The live system, connected to the lab's equipment |
| [`start_cooldown_sim/`](start_cooldown_sim/README.md) | The same software and screens, with every instrument simulated |

## 1. Before you start

- **Only this computer may own the instruments.** Stop Genesis and LabVIEW
  on any other computer first. Most serial-gateway ports allow one
  connection.
- **Network.** The computer needs its 192.168.1.x address, and for the NMR an
  address on 192.168.0.x with a /24 mask (see
  [`start_cooldown/README.md`](start_cooldown/README.md)).
- **Vaunix.** Plug the Vaunix USB in before the microwaves start.

## 2. Bring the code up to date

Do this only while Genesis is stopped. PyNMR may stay running.

```bash
~/UNH-Genesis-Control/start_cooldown/update.sh
```

`start.sh` reminds you when the copy is behind.

## 3. Start everything: one command

```bash
~/UNH-Genesis-Control/start_cooldown/start.sh
```

Or double-click `start_cooldown\genesis_live_start.bat`.

The script checks that each instrument answers on the network. It then
starts everything in order and skips anything already running. Magnet
control from the Magnet screen is enabled without asking; `start.sh
--magnet-read-only` leaves it off. It stops to ask you one thing:

- **Start the microwaves now?** Press Enter, or type `skip`. Utsav's
  microwave start sets the UCA, then asks **you** to type `READY`. The
  script never answers a safety prompt for you.

After the microwaves it tries to start the SIG scope, for the Panopticon's SIG
reading and plot. If the scope doesn't start, the script prints `[WARN]` with
the command to try again, and carries on. The last thing it prints says
whether SIG is working, failed or wasn't tried.

**PyNMR.** If PyNMR isn't running yet, the script starts it the way you
would by hand:

```bash
cd ~/jlab_pynmr
conda activate pynmr312
python pynmr_main.py
```

If PyNMR is already running, whether started by hand or by an earlier
`start.sh`, it's left alone.

It ends with a list of what is running. If something failed, fix it and run
`start.sh` again; it only starts what is missing.

To leave a part out, use `--no-pynmr`, `--no-phoebus` or `--no-microwaves`.

## 4. Once it's up

- **Panopticon.** It opens about 20 s after the last step. A red box is an
  alarm; a purple box is a value not yet defined.
- **Target material and dopant.** Choose them on the **Cryo Safety**
  screen. They stay purple until you do. The magnet's NMR target frequency
  follows the material.
- **Fitter material.** The online fitter starts as `FITTER_MATERIAL`,
  `d-butanol` by default. You can change it on the fitter screen.
- **PyNMR.** If no profile is set, PyNMR's window asks for one; choose the
  one for the target's nucleus, for example **Deuteron**. Run the NMR from
  it as usual. It feeds the
  Genesis fitter on port 8777. Its console is in `screen -r pynmr`; detach
  with Ctrl-a d.

## 5. Stop Genesis

```bash
~/UNH-Genesis-Control/start_cooldown/stop.sh
```

Or double-click `start_cooldown\genesis_live_stop.bat`.

- **Order.** It stops the microwaves first, through Utsav's stop, which
  turns the RF off and puts the UCA at its safe baseline. Then it stops the
  rest of Genesis.
- **Data.** It copies the data to `Genesis_live_<date>` in your Windows home
  folder. This is a copy; the originals stay.
- **PyNMR keeps running.** Stopping Genesis never stops PyNMR. Close its
  window yourself when you want it stopped.
- **Cold board.** The cryo stop logs the cold-board output state but no
  longer refuses when it is ON: the supply is the NMR varactor bias and
  Genesis only reads it, so stopping leaves it as it is.
- **Cryo IOCs left running.** If the cryo stop leaves cryo IOCs running
  for some other reason, run `stop.sh --cryo-readonly-kill`.

### Restarting only Genesis

PyNMR can stay up while you restart the Genesis DAQ:

```bash
~/UNH-Genesis-Control/start_cooldown/stop.sh
~/UNH-Genesis-Control/start_cooldown/start.sh
```

`start.sh` finds PyNMR running and leaves it alone. PyNMR's streamer
reconnects to the new fitter by itself.

## Practise first: the simulation

The same software and screens, with nothing connected to hardware:

```bash
~/UNH-Genesis-Control/start_cooldown_sim/start.sh        # a cool-down from warm
~/UNH-Genesis-Control/start_cooldown_sim/stop.sh         # end it (writes its report)
```

Or double-click `start_cooldown_sim\genesis_sim_start.bat` and
`start_cooldown_sim\genesis_sim_stop.bat`.

The Sim Control, Panopticon and operator screens open in about a minute.
On Sim Control:

1. Press **Start Cool-down Sim**.
2. Press **Roots: On**.
3. Ramp the magnet.
4. Choose the material.
5. Turn the microwaves on at Magic + or Magic −.

To replay a past cool-down instead, run
`start_cooldown_sim/start.sh history --cooldown 2026-06 --start "2026-06-17 11:00"`.
This needs the cool-down records in `GENESIS_REPLAY_DATA`.

The simulation and the live Genesis can't run at the same time on one
computer; each refuses while the other runs. A running PyNMR doesn't stop
the simulation, which uses its own ports. The full walk-through is in
[`docs/SIMULATION_QUICK_START.md`](docs/SIMULATION_QUICK_START.md).

## If something goes wrong

| Symptom | What to do |
|---|---|
| `[WARN] ... not answering` at the start | That instrument is off, unplugged, or on another network. Check it, then run `start.sh` again |
| `[SKIP] no jlab_pynmr` or `no conda env pynmr312` | PyNMR isn't where the scripts look. Put it next to `UNH-Genesis-Control`, or set `PYNMR_DIR` / `PYNMR_CONDA_ENV` in `~/.genesis-live.env` |
| Magnet IOC stays disconnected | Something else holds the supply's serial port; stop Genesis or LabVIEW elsewhere |
| Blank plots after an IOC restart | Close Phoebus and run `start.sh` again (it reopens Phoebus) |
| The microwave stop keeps its IOCs | It couldn't confirm a safe state. Check the UCA and RF by hand before stopping them |
| `update.sh` says "other local changes" | Something besides the two lab settings was edited in the repository. Look at `git status` there |

- **Everything, step by step.** [`STARTUP_INSTRUCTIONS.md`](STARTUP_INSTRUCTIONS.md)
  covers the same start by hand.
- **Details.** The folder layout, settings, ports and `screen` sessions are
  in [`start_cooldown/README.md`](start_cooldown/README.md).

## Setting up a new computer

Once, in a WSL terminal:

```bash
cd ~ && git -c core.autocrlf=false clone -b elong https://github.com/ellie-long/UNH-Genesis-Control.git \
  && ~/UNH-Genesis-Control/start_cooldown/setup.sh
```

Then put `jlab_pynmr` (on its `unh` branch) next to it, with its conda env
`pynmr312`. `setup.sh` says what it found and what's still missing. The
rest, including the NMR network address, is in
[`start_cooldown/README.md`](start_cooldown/README.md).

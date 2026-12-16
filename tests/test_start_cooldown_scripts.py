"""start_cooldown/ and start_cooldown_sim/: the one-command start and stop.

Elena Long (2026-11-18).  The scripts work out everything from where the
repository is (the lab's DAQ computer: ~/UNH-Genesis-Control next to
~/jlab_pynmr, PyNMR in conda env pynmr312, Genesis in conda env genesis-p1),
and stopping Genesis must never stop PyNMR (Ells: "the user will have to close
that separately on their own, manually").  These tests use a made-up home
folder, never the computer's own.
"""

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = sorted((ROOT / "start_cooldown").glob("*.sh")) + sorted((ROOT / "start_cooldown_sim").glob("*.sh"))

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not shutil.which("bash") or not shutil.which("pgrep"),
    reason="needs bash and pgrep (Linux or WSL)")


def _bash(script, home, extra_env=None):
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "LANG": "C"}
    env.update(extra_env or {})
    out = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
    return dict(line.split("=", 1) for line in out.stdout.splitlines() if "=" in line)


def _lab_home(tmp_path, conda=True, pynmr=True):
    """A home folder laid out like the DAQ computer's."""
    home = tmp_path / "home"
    genesis = home / "UNH-Genesis-Control"
    shutil.copytree(ROOT / "start_cooldown", genesis / "start_cooldown")
    (genesis / ".git").mkdir()
    if pynmr:
        (home / "jlab_pynmr").mkdir(parents=True)
        (home / "jlab_pynmr" / "pynmr_main.py").write_text("")
    if conda:
        for path in ("miniconda3/bin/conda", "miniconda3/envs/genesis-p1/bin/python"):
            p = home / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("#!/bin/sh\n")
            p.chmod(0o755)
        (home / "miniconda3/envs/pynmr312").mkdir(parents=True)
    return home, genesis


SHOW = """source "{common}"
echo ROOT=$ROOT; echo VENV=$VENV; echo CONDA_BASE=$CONDA_BASE; echo SIM=$GENESIS_SIM_VENV
echo PYNMR=$(find_pynmr); echo PYNMR_ENV=$PYNMR_CONDA_ENV"""


def test_every_script_parses():
    assert len(SCRIPTS) >= 9
    for script in SCRIPTS:
        out = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
        assert out.returncode == 0, f"{script.name}: {out.stderr}"


@pytest.mark.parametrize("action", ["start", "stop"])
@pytest.mark.parametrize("recorder_result", [0, 1])
def test_subsystem_archive_commands_and_failures(tmp_path, action, recorder_result):
    """Exercise the actual shell steps without touching recorders or hardware.

    Ben (PR #6); fitted to the current step names (Elena Long, 2026-12-15): a
    recorder failure is a loud [FAIL] and archive_failed=1 (each script exits 1
    at its end), and the rest of the start-up or shutdown still runs."""
    genesis = tmp_path / "Genesis checkout"
    (genesis / "archive_2").mkdir(parents=True)
    marker = genesis / "arguments.txt"
    (genesis / "archive_2/run.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('|'.join(sys.argv[1:]))\n"
        f"raise SystemExit({recorder_result})\n"
    )
    text = (ROOT / "start_cooldown" / f"{action}.sh").read_text()
    if action == "start":
        block = text.split('step "6. Archiver', 1)[1]
        block = 'step "6. Archiver' + block.split("if ((want_pynmr)); then", 1)[0]
    else:
        block = text.split('step "3. Archiver', 1)[1]
        block = 'step "3. Archiver' + block.split('step "4. Cryo stack"', 1)[0]
    block += '\necho CONTINUED_AFTER_ARCHIVER\nexit "$archive_failed"\n'
    env = dict(os.environ, ROOT=str(genesis), PY=sys.executable)
    result = subprocess.run(
        ["bash", "-c", 'set -uo pipefail\nstep() { :; }\n' + block],
        env=env, capture_output=True, text=True, timeout=10,
    )
    # start-up is headless: the viewer opens on demand (Ells, 2026-12-14)
    assert marker.read_text() == ("all|start|--no-gui" if action == "start" else "all|stop")
    assert result.returncode == recorder_result
    assert ("[FAIL]" in result.stdout) == bool(recorder_result)
    assert "CONTINUED_AFTER_ARCHIVER" in result.stdout
    # and each whole script reports it again at its end with exit 1
    assert re.search(r'if \(\(archive_failed\)\); then.*?exit 1\nfi\n*$', text, re.S)


def test_legacy_logging_is_not_started_or_required_for_hardware_readiness():
    cryo = (ROOT / "scripts/cryo_physical.sh").read_text()
    for name in ("NAMES", "START_ORDER"):
        members = re.search(rf"^{name}=\(\n(.*?)^\)", cryo, re.M | re.S).group(1).split()
        assert "archiver" not in members
    verify = cryo.split("verify_epics_surface()", 1)[1].split("show_status()", 1)[0]
    assert "Archive_Status" not in verify
    microwave = (ROOT / "scripts/microwave_physical.sh").read_text()
    assert "manager_put archiver 1" not in microwave
    assert "enable_archiver" not in microwave
    assert "UNH:GEN:Archive_Status" not in microwave
    # start.sh never starts the master archiver; stop.sh only stops one left
    # running from before the switch (Elena Long, 2026-12-15)
    start = (ROOT / "start_cooldown/start.sh").read_text()
    stop = (ROOT / "start_cooldown/stop.sh").read_text()
    assert "-m archive.master_service" not in start
    assert "master_service start" not in stop
    assert 'if pgrep -f "archive[.]master_service" >/dev/null; then' in stop


@pytest.mark.parametrize("open_display, launches", [("archive_2/gui/overview.bob", True),
                                                  ("panopticon_live.ini", False)])
def test_archive_gui_does_not_prevent_panopticon_start(open_display, launches):
    text = (ROOT / "start_cooldown/start.sh").read_text()
    block = "if ((want_phoebus)); then" + text.split("if ((want_phoebus)); then", 1)[1]
    block = block.split("if ((want_microwaves)); then", 1)[0]
    script = '''set -uo pipefail
want_phoebus=1
ROOT=/test
PHOEBUS_JAR=/test/product-5.0.5.jar
step() { :; }
pgrep() { printf '%s\\n' "$OPEN_PROCESS" | grep -qE "$2"; }
screen() { echo LAUNCHED; }
''' + block
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                            env=dict(os.environ, OPEN_PROCESS=f"java -jar product-5.0.5.jar {open_display}"),
                            timeout=10)
    assert result.returncode == 0, result.stderr
    assert ("LAUNCHED" in result.stdout) is launches


def test_the_daq_computer_layout_is_found_from_the_repository_itself(tmp_path):
    home, genesis = _lab_home(tmp_path)
    got = _bash(SHOW.format(common=genesis / "start_cooldown" / "common.sh"), home)
    assert got["ROOT"] == str(genesis)
    assert got["CONDA_BASE"] == str(home / "miniconda3")
    assert got["VENV"] == str(home / "miniconda3/envs/genesis-p1")      # conda activate genesis-p1
    assert got["SIM"] == got["VENV"]                                    # no genesis-sim venv here
    assert got["PYNMR"] == str(home / "jlab_pynmr")                     # next to Genesis
    assert got["PYNMR_ENV"] == "pynmr312"


def test_without_conda_genesis_falls_back_to_its_venv_and_settings_override(tmp_path):
    home, genesis = _lab_home(tmp_path, conda=False, pynmr=False)
    (home / "elsewhere").mkdir()
    (home / "elsewhere" / "pynmr_main.py").write_text("")
    (home / ".genesis-live.env").write_text(f"PYNMR_DIR={home}/elsewhere\nPYNMR_CONDA_ENV=pynmr\n")
    got = _bash(SHOW.format(common=genesis / "start_cooldown" / "common.sh"), home)
    assert got["CONDA_BASE"] == ""
    assert got["VENV"] == str(home / ".venvs/genesis-p1")
    assert got["PYNMR"] == str(home / "elsewhere")
    assert got["PYNMR_ENV"] == "pynmr"


def _stop_patterns():
    """Every process pattern the stop scripts kill by."""
    text = (ROOT / "start_cooldown" / "stop.sh").read_text()
    pats = re.findall(r'quit_session\s+\S+\s+"([^"]+)"', text)
    pats += re.findall(r'pgrep -f "([^"]+)"', text)
    cryo = (ROOT / "scripts" / "cryo_physical.sh").read_text()
    pats += re.findall(r"'(\[[a-z]\][^']+)'", cryo)
    assert len(pats) >= 6
    return pats


def test_stopping_genesis_never_reaches_pynmr(tmp_path):
    home, genesis = _lab_home(tmp_path)
    # a stand-in PyNMR, started the way the operators do: python pynmr_main.py
    fake = home / "jlab_pynmr" / "pynmr_main.py"
    fake.write_text("import time\ntime.sleep(60)\n")
    proc = subprocess.Popen([sys.executable, str(fake)], cwd=fake.parent)
    try:
        time.sleep(0.3)
        common = genesis / "start_cooldown" / "common.sh"
        out = subprocess.run(["bash", "-c", f'source "{common}"; pynmr_running && echo RUNNING'],
                             env={"HOME": str(home), "PATH": os.environ["PATH"]},
                             capture_output=True, text=True, timeout=30)
        assert "RUNNING" in out.stdout, out.stderr
        for pat in _stop_patterns():
            hits = subprocess.run(["pgrep", "-f", pat], capture_output=True, text=True).stdout.split()
            assert str(proc.pid) not in hits, f"stop pattern {pat!r} would stop PyNMR"
        text = (ROOT / "start_cooldown" / "stop.sh").read_text().lower()
        for line in text.splitlines():
            if re.search(r"\b(kill|pkill|quit_session|-x quit)\b", line):
                assert "pynmr" not in line, line
        assert proc.poll() is None
    finally:
        proc.kill()


def test_pynmr_is_not_running_when_it_is_not(tmp_path):
    home, genesis = _lab_home(tmp_path)
    common = genesis / "start_cooldown" / "common.sh"
    out = subprocess.run(["bash", "-c", f'source "{common}"; pynmr_running && echo RUNNING || echo NOT'],
                         env={"HOME": str(home), "PATH": os.environ["PATH"]},
                         capture_output=True, text=True, timeout=30)
    if "RUNNING" in out.stdout:
        pytest.skip("a real PyNMR is running on this computer")
    assert "NOT" in out.stdout


@pytest.mark.parametrize("cmdline, counts", [
    ("python pynmr_main.py", True),                                      # as the operators type it
    ("python pynmr_main.py -p Deuteron", True),
    ("/home/lab/miniconda3/envs/pynmr312/bin/python pynmr_main.py", True),
    ("python3.12 -u /home/lab/jlab_pynmr/pynmr_main.py", True),
    ("python ./pynmr_main.py", True),
    ("bash -c cd ~/jlab_pynmr && python pynmr_main.py", False),          # the shell around it
    ("vim pynmr_main.py", False),
    ("grep pynmr_main.py notes.txt", False),
    ("python pynmr_main.py.bak", False),
])
def test_what_counts_as_a_running_pynmr(cmdline, counts):
    common = (ROOT / "start_cooldown" / "common.sh").read_text()
    pattern = re.search(r'pgrep -f "([^"]+)" >/dev/null\n}', common).group(1)
    hit = subprocess.run(["grep", "-qE", pattern], input=cmdline, text=True).returncode == 0
    assert hit is counts


def _pynmr_step():
    """start.sh's PyNMR step, on its own."""
    text = (ROOT / "start_cooldown" / "start.sh").read_text()
    start = text.index("if ((want_pynmr)); then")
    end = text.index("if ((want_phoebus)); then")
    return text[start:end]


@pytest.mark.skipif(not shutil.which("screen"), reason="needs screen")
def test_start_runs_pynmr_as_by_hand_and_leaves_a_running_one_alone(tmp_path):
    home, genesis = _lab_home(tmp_path)
    (genesis / "logs").mkdir()
    # a stand-in conda: `conda activate ENV` puts ENV's bin first, as the real one does
    (home / "miniconda3/etc/profile.d").mkdir(parents=True)
    (home / "miniconda3/etc/profile.d/conda.sh").write_text(
        'conda() { [ "$1" = activate ] && export CONDA_DEFAULT_ENV="$2" '
        'PATH="$HOME/miniconda3/envs/$2/bin:$PATH"; }\n')
    py = home / "miniconda3/envs/pynmr312/bin/python"
    py.parent.mkdir(parents=True)
    py.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    py.chmod(0o755)
    marker = tmp_path / "pynmr_started.txt"
    (home / "jlab_pynmr" / "pynmr_main.py").write_text(
        "import os, sys, time\n"
        f"open({str(marker)!r}, 'w').write(os.getcwd() + '|' + os.environ.get('CONDA_DEFAULT_ENV', '')"
        " + '|' + ' '.join(sys.argv[1:]))\n"
        "time.sleep(60)\n")
    screens = tmp_path / "screens"                     # private: never sees a real session
    screens.mkdir(mode=0o700)
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "SCREENDIR": str(screens),
           "CONDA_DEFAULT_ENV": "genesis-p1", "CONDA_PREFIX": "/elsewhere"}   # must not stack
    common = genesis / "start_cooldown" / "common.sh"
    if subprocess.run(["bash", "-c", f'source "{common}"; pynmr_running'], env=env).returncode == 0:
        pytest.skip("a real PyNMR is running on this computer")
    script = (f'source "{common}"\nstep() {{ echo "== $*"; }}\nwant_pynmr=1\n' + _pynmr_step())
    try:
        first = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)
        assert "[STARTED]" in first.stdout, first.stdout + first.stderr
        for _ in range(50):
            if marker.exists() and marker.read_text():
                break
            time.sleep(0.1)
        cwd, active, args = marker.read_text().split("|")
        assert cwd == str(home / "jlab_pynmr")         # cd ~/jlab_pynmr
        assert active == "pynmr312"                    # conda activate pynmr312
        assert args == ""                              # python pynmr_main.py (PyNMR asks the profile)
        again = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)
        assert "[UP] already running" in again.stdout, again.stdout + again.stderr
    finally:
        subprocess.run(["screen", "-S", "pynmr", "-X", "quit"], env=env, capture_output=True)


def test_pynmr_session_is_not_named_like_genesis():
    """The simulation's guard refuses every genesis-* screen session; PyNMR is not Genesis."""
    from cooldown_sim.guard import LIVE_SESSION_PREFIXES
    start = (ROOT / "start_cooldown" / "start.sh").read_text()
    name = re.search(r"-dmS (\S+) \\\n\s+env -u CONDA", start).group(1)
    assert name == "pynmr" and not name.startswith(LIVE_SESSION_PREFIXES)
    sim = (ROOT / "start_cooldown_sim" / "start.sh").read_text()
    assert "screen -dmS cooldown-sim" in sim and not "cooldown-sim".startswith(LIVE_SESSION_PREFIXES)


def test_ben_archive_2_supersedes_the_master_archiver():
    # Ells (2026-12-14): only archive_2 runs, headless (viewer on demand);
    # stop.sh stops it so its files are closed, and still stops a master
    # archiver left running from before the change
    start = (ROOT / "start_cooldown" / "start.sh").read_text(encoding="utf-8")
    stop = (ROOT / "start_cooldown" / "stop.sh").read_text(encoding="utf-8")
    assert '"$PY" "$ROOT/archive_2/run.py" all start --no-gui' in start
    assert "master_service start" not in start
    assert "archive_2/gui/open_archive.sh" in start
    assert '"$PY" "$ROOT/archive_2/run.py" all stop' in stop
    assert "archive.master_service stop" in stop
    import yaml
    for sub in ("cryo", "microwave", "magnet", "ssrf"):
        cfg = yaml.safe_load((ROOT / "archive_2" / sub / "settings.yaml").read_text(encoding="utf-8"))
        assert cfg["save_interval_s"] == 60.0, sub              # question 106


def test_magnet_control_is_on_without_a_prompt(tmp_path):
    # Ells (2026-12-14): no "Type YES" for magnet writes; --magnet-read-only opts out
    start = (ROOT / "start_cooldown" / "start.sh").read_text(encoding="utf-8")
    assert "Type YES" not in start and "--magnet-read-only) magnet_read_only=1" in start
    block = start[start.index("if grep -q \"^  write_enabled: false\""):start.index('step "2. Cryo stack')]
    assert "read " not in block                                 # nothing waits for a person
    settings = tmp_path / "configs" / "magnet_physical" / "ips120" / "settings.yaml"
    settings.parent.mkdir(parents=True)
    for flag, expect in ((0, "  write_enabled: true "), (1, "  write_enabled: false\n")):
        settings.write_text("ips120:\n  write_enabled: false\n", encoding="utf-8")
        out = subprocess.run(["bash", "-c", f"magnet_read_only={flag}\n{block}"], cwd=tmp_path,
                             capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        assert expect in settings.read_text(encoding="utf-8"), (flag, settings.read_text())
    # read-only after an earlier session enabled it puts it back to false
    settings.write_text("ips120:\n  write_enabled: true               # LIVE: control from Phoebus; "
                        "not committed\n", encoding="utf-8")
    subprocess.run(["bash", "-c", f"magnet_read_only=1\n{block}"], cwd=tmp_path, check=True,
                   capture_output=True)
    assert "  write_enabled: false\n" in settings.read_text(encoding="utf-8")


# --- update.sh (Issue #7, Ben; Elena Long 2026-12-16) -------------------------
# It must end [OK] only when the copy is exactly origin's newest elong, and say
# [FAIL] (exit 1) otherwise.  Real git repositories in a made-up home folder.

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}


def _git(cwd, *args):
    env = {**os.environ, **GIT_ENV, "HOME": str(cwd)}
    return subprocess.run(["git", "-c", "init.defaultBranch=main", "-c", "core.autocrlf=false",
                           *args], cwd=cwd, env=env, check=True, capture_output=True,
                          text=True).stdout.strip()


def _commit(repo, name):
    (repo / f"{name}.txt").write_text(name)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", name)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def lab_clone(tmp_path):
    """origin (bare) with main and elong; ~/UNH-Genesis-Control cloned on elong."""
    if not shutil.which("git"):
        pytest.skip("needs git")
    work = tmp_path / "work"
    work.mkdir()
    _git(work, "init", "-q")
    shutil.copytree(ROOT / "start_cooldown", work / "start_cooldown")
    for f in ("configs/target_physical/ls455/settings.yaml",
              "configs/magnet_physical/ips120/settings.yaml"):
        (work / f).parent.mkdir(parents=True, exist_ok=True)
        (work / f).write_text("x: 1\n")
    (work / "requirements.txt").write_text("")
    _commit(work, "first")
    _git(work, "branch", "elong")
    origin = tmp_path / "origin.git"
    _git(tmp_path, "clone", "-q", "--bare", str(work), str(origin))
    _git(work, "remote", "add", "origin", str(origin))
    home = tmp_path / "home"
    home.mkdir()
    clone = home / "UNH-Genesis-Control"
    _git(home, "clone", "-q", "-b", "elong", str(origin), str(clone))
    _git(work, "checkout", "-q", "elong")
    return work, clone


def _push_new_elong(work, n=2):
    for i in range(n):
        head = _commit(work, f"new{i}")
    _git(work, "push", "-q", "origin", "elong")
    return head


def _update(clone, **env):
    run_env = {"HOME": str(clone.parent), "PATH": "/usr/bin:/bin", "LANG": "C", **GIT_ENV, **env}
    return subprocess.run(["bash", str(clone / "start_cooldown/update.sh")], env=run_env,
                          capture_output=True, text=True, timeout=60)


def test_update_brings_elong_to_origins_newest(lab_clone):
    work, clone = lab_clone
    newest = _push_new_elong(work)
    out = _update(clone)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "[OK]   up to date: elong = origin/elong" in out.stdout
    assert _git(clone, "rev-parse", "HEAD") == newest
    assert str(clone) in out.stdout                      # says which copy it updated


def test_update_moves_a_copy_on_another_branch_to_elong(lab_clone):
    work, clone = lab_clone
    _git(clone, "checkout", "-q", "main")
    newest = _push_new_elong(work)
    out = _update(clone)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "on main, not elong: switching it to elong" in out.stdout
    assert _git(clone, "branch", "--show-current") == "elong"
    assert _git(clone, "rev-parse", "HEAD") == newest


def test_update_can_keep_another_branch_on_request(lab_clone):
    work, clone = lab_clone
    _git(clone, "checkout", "-q", "main")
    _push_new_elong(work)
    out = _update(clone, GENESIS_BRANCH="main")
    assert out.returncode == 0, out.stdout + out.stderr
    assert _git(clone, "branch", "--show-current") == "main"


def test_update_fetches_elong_even_if_the_clone_only_fetches_main(lab_clone):
    work, clone = lab_clone
    _git(clone, "config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
    newest = _push_new_elong(work)
    out = _update(clone)
    assert out.returncode == 0, out.stdout + out.stderr
    assert _git(clone, "rev-parse", "HEAD") == newest


def test_update_refuses_other_local_changes_loudly(lab_clone):
    work, clone = lab_clone
    _push_new_elong(work)
    before = _git(clone, "rev-parse", "HEAD")
    (clone / "first.txt").write_text("a local edit, like Ben's sliferlab paths")
    out = _update(clone)
    assert out.returncode == 1
    assert "[FAIL] NOT UPDATED: other local changes" in out.stdout and "first.txt" in out.stdout
    assert "git -C" in out.stdout and "stash" in out.stdout
    assert "[OK]" not in out.stdout.replace("[OK]   this lab", "")
    assert _git(clone, "rev-parse", "HEAD") == before


def test_update_fails_when_the_copy_does_not_end_at_origins_newest(lab_clone):
    work, clone = lab_clone
    local = _commit(clone, "a commit made on the DAQ")      # not on GitHub: no fast-forward needed
    out = _update(clone)
    assert out.returncode == 1, out.stdout
    assert "[FAIL] NOT UP TO DATE" in out.stdout and "1 local commits not on origin" in out.stdout
    assert "up to date:" not in out.stdout
    assert _git(clone, "rev-parse", "HEAD") == local


def test_update_fails_when_branches_have_diverged(lab_clone):
    work, clone = lab_clone
    _push_new_elong(work)
    _commit(clone, "a commit made on the DAQ")
    out = _update(clone)
    assert out.returncode == 1
    assert "[FAIL] NOT UPDATED: could not fast-forward" in out.stdout


def test_update_puts_back_starts_two_settings_edits_and_updates(lab_clone):
    work, clone = lab_clone
    newest = _push_new_elong(work)
    (clone / "configs/magnet_physical/ips120/settings.yaml").write_text("x: 2\n")
    out = _update(clone)
    assert out.returncode == 0, out.stdout + out.stderr
    assert list(clone.parent.glob("genesis-local-edits-*.patch"))
    assert _git(clone, "rev-parse", "HEAD") == newest


def test_start_notes_a_copy_not_on_elong():
    start = (ROOT / "start_cooldown" / "start.sh").read_text(encoding="utf-8")
    assert 'if [[ "$branch" != "${GENESIS_BRANCH:-elong}" ]]; then' in start


@pytest.mark.parametrize("manager, scope, result, expect", [
    (True, False, 0, "[STARTED]"),
    (True, False, 1, "[WARN] the SIG scope did not start (exit 1)"),
    (True, False, 124, "[WARN] the SIG scope did not start (exit 124)"),   # timed out
    (False, False, 0, "[SKIP] the microwave IOC manager is not running"),
    (True, True, 0, "[UP] already running"),
])
def test_sig_scope_is_tried_and_never_stops_the_start(tmp_path, manager, scope, result, expect):
    """Ells (2026-12-16): start.sh tries the optional SIG scope IOC after the
    microwaves; whatever happens, the start carries on."""
    text = (ROOT / "start_cooldown/start.sh").read_text()
    block = 'step "10. SIG scope' + text.split('step "10. SIG scope', 1)[1].split('step "Running now"', 1)[0]
    assert block.rstrip().endswith("fi") and "if ((want_microwaves)); then" in text.split('step "10. SIG', 1)[0][-400:]
    (tmp_path / "scripts").mkdir()
    (tmp_path / "logs").mkdir()
    called = tmp_path / "called"
    ctl = tmp_path / "scripts/genesisctl.sh"
    ctl.write_text(f"#!/bin/bash\necho \"$@\" > {called}\necho scope line\nexit {result}\n")
    ctl.chmod(0o755)
    sessions = (["ioc-manager"] if manager else []) + (["mw_siglent_sds814x"] if scope else [])
    script = ("set -uo pipefail\nstep() { :; }\n"
              f"running() {{ [[ \" {' '.join(sessions)} \" == *\" $1 \"* ]]; }}\n"
              f"ROOT={tmp_path}\nwant_microwaves=1\nif ((want_microwaves)); then\n"
              + block + "\necho CONTINUED_AFTER_SIG\n")
    out = subprocess.run(["bash", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=10)
    assert out.returncode == 0, out.stdout + out.stderr
    assert expect in out.stdout and "CONTINUED_AFTER_SIG" in out.stdout
    assert called.exists() == (manager and not scope)
    if called.exists():
        assert called.read_text().strip() == "mw-scope-start"
    if result and manager and not scope:
        assert "scope line" in out.stdout and "genesisctl.sh mw-scope-start" in out.stdout


@pytest.mark.parametrize("want, manager, start_rc, comm, last_line", [
    (1, True, 0, "1", "[OK]   SIG scope: WORKING"),
    (1, True, 0, "0", "[WARN] SIG scope: started, but NOT talking to the scope"),
    (1, True, 1, "0", "[WARN] SIG scope: FAILED to start (exit 1)"),
    (1, False, 0, "0", "[NOTE] SIG scope: not tried (the microwave IOC manager is not running)"),
    (0, True, 0, "1", "[NOTE] SIG scope: not tried (--no-microwaves)"),
])
def test_start_ends_by_saying_whether_sig_worked(tmp_path, want, manager, start_rc, comm, last_line):
    """Ells (2026-12-16): after everything else, start.sh says whether the SIG
    scope worked, failed or was not tried; working = SIG_Comm_Status 1."""
    text = (ROOT / "start_cooldown/start.sh").read_text()
    step10 = 'sig_result="not tried' + text.split('sig_result="not tried', 1)[1].split('step "Running now"', 1)[0]
    summary = text.split("# Elena Long (2026-12-16): whether the SIG scope", 1)[1].split("if ((archive_failed))", 1)[0]
    (tmp_path / "scripts").mkdir()
    (tmp_path / "logs").mkdir()
    ctl = tmp_path / "scripts/genesisctl.sh"
    ctl.write_text('#!/bin/bash\nif [[ "$1" == mw-scope-status ]]; then\n'
                   f'  printf "Manager command: Run\\nComm_Status: {comm}\\nData_Valid: {comm}\\nVI: 4.1\\n"\n'
                   f'  exit 0\nfi\nexit {start_rc}\n')
    ctl.chmod(0o755)
    script = ("set -uo pipefail\nstep() { :; }\n"
              f"running() {{ [[ $1 == ioc-manager && {int(manager)} == 1 ]]; }}\n"
              f"ROOT={tmp_path}\nwant_microwaves={want}\n" + step10 + "echo REST_OF_START\n" + summary)
    out = subprocess.run(["bash", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
    lines = [l for l in out.stdout.splitlines() if l.strip()]
    report = [l for l in lines if "SIG scope:" in l]
    assert len(report) == 1 and report[0].startswith(last_line), out.stdout
    assert lines.index(report[0]) > lines.index("REST_OF_START")      # after everything else
    # and the whole script prints it after "Running now", before its final exit
    assert text.index("whether the SIG scope") > text.index('step "Running now"')
    assert text.index("whether the SIG scope") < text.index("if ((archive_failed)); then\n    echo\n    echo \"[FAIL] archive_2")


def test_archive_viewer_opens_beside_the_panopticon():
    """Issue #9 (Ben, 2026-12-16): archive_2's viewer (recording state, save
    rate, history, burns) opens with the Panopticon, as a tab in the same
    Phoebus; the recorders themselves still start headless."""
    start = (ROOT / "start_cooldown" / "start.sh").read_text(encoding="utf-8")
    launch = next(l for l in start.splitlines() if "screen -dmS genesis-phoebus" in l)
    resources = re.findall(r"-resource '([^']+)'", launch)
    assert resources == ["file://$ROOT/gui/genesis_panopticon.bob", "file://$ROOT/archive_2/gui/overview.bob"]
    assert (ROOT / "archive_2/gui/overview.bob").exists()
    assert '"$PY" "$ROOT/archive_2/run.py" all start --no-gui' in start
    # the Panopticon's Phoebus reaches every archive_2 recorder, with its array size
    import yaml
    ini = (ROOT / "configs/phoebus/panopticon_live.ini").read_text(encoding="utf-8")
    settings = dict(l.split("=", 1) for l in ini.splitlines() if "=" in l and not l.startswith("#"))
    addrs = settings["org.phoebus.pv.ca/addr_list"].split()
    for sub in ("cryo", "microwave", "magnet", "ssrf"):
        port = yaml.safe_load((ROOT / "archive_2" / sub / "settings.yaml").read_text(encoding="utf-8"))["server_port"]
        assert f"127.0.0.1:{port}" in addrs, sub
    archive = (ROOT / "archive_2/gui/phoebus.properties").read_text(encoding="utf-8")
    need = int(re.search(r"org.phoebus.pv.ca/max_array_bytes=(\d+)", archive).group(1))
    assert int(settings["org.phoebus.pv.ca/max_array_bytes"]) >= need


# --- the microwave Pi's shims (Elena Long, 2026-12-16, after Ben's PR #8) -------
# shims.sh only looks at the Pi (one read-only ssh) and prints the commands to
# update it; a stand-in ssh answers here, never a real Pi.

SHIMS = ROOT / "start_cooldown" / "shims.sh"


def _sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _robot_code():
    return [p for p in sorted((ROOT / "tools/pcl602_shim").glob("*.py"))
            if not p.name.startswith(("test_", "check_"))]


def _pi_answer(stale=()):
    """What the Pi would print, with the files in ``stale`` changed."""
    lines = ["vaunix vaunix_shim.py " + ("0" * 64 if "vaunix_shim.py" in stale
                                       else _sha(ROOT / "tools/vaunix_shim/vaunix_shim.py")),
             "vaunix UNIT " + _sha(ROOT / "tools/vaunix_shim/vaunix-shim.service"),
             "robot DIR /opt/pcl602_shim"]
    lines += [f"robot {p.name} " + ("0" * 64 if p.name in stale else _sha(p)) for p in _robot_code()]
    return "\n".join(lines) + "\n"


def _shims(tmp_path, answer, args=("check",), ssh_rc=0):
    fake = tmp_path / "bin"
    fake.mkdir(exist_ok=True)
    (tmp_path / "answer").write_text(answer)
    (fake / "ssh").write_text(f"#!/bin/bash\ncat > {tmp_path}/remote_script\n"
                              f"cat {tmp_path}/answer\nexit {ssh_rc}\n")
    (fake / "ssh").chmod(0o755)
    env = {"HOME": str(tmp_path), "PATH": f"{fake}:/usr/bin:/bin", "LANG": "C", "GENESIS_ROOT": str(ROOT)}
    return subprocess.run(["bash", str(SHIMS), *args], env=env, capture_output=True, text=True, timeout=30)


def test_shims_match():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        out = _shims(Path(d), _pi_answer())
        assert out.returncode == 0, out.stdout + out.stderr
        assert "[OK]   Vaunix shim" in out.stdout and "[OK]   robot shim" in out.stdout
        # the visit to the Pi only reads: hashes and systemctl show, nothing else
        remote = (Path(d) / "remote_script").read_text()
        assert "sha256sum" in remote and "systemctl" in remote
        for word in ("restart", "install ", "scp", "rm ", "cp ", "mv ", "sudo", "tee", "> "):
            assert word not in remote.replace("2>/dev/null", ""), word


def test_stale_robot_shim_says_how_to_update_the_pi(tmp_path):
    out = _shims(tmp_path, _pi_answer(stale=("transport.py",)))
    assert out.returncode == 1
    assert "[OK]   Vaunix shim" in out.stdout
    assert "[OUT OF DATE] robot shim on the Pi (/opt/pcl602_shim) differs from this copy: transport.py" in out.stdout
    assert "sudo install -m 644 /tmp/pcl602_update/*.py /opt/pcl602_shim/" in out.stdout
    assert "sudo systemctl restart pcl602-shim" in out.stdout
    assert "config.json" not in out.stdout.split("scp", 1)[1].split("\n", 1)[0]   # the Pi keeps its own
    assert f"{ROOT}/tools/pcl602_shim/transport.py" in out.stdout


def test_stale_vaunix_shim_says_how_to_update_the_pi(tmp_path):
    out = _shims(tmp_path, _pi_answer(stale=("vaunix_shim.py",)))
    assert out.returncode == 1
    assert "[OUT OF DATE] Vaunix shim on the Pi differs from this copy: vaunix_shim.py" in out.stdout
    assert "systemctl --user restart vaunix-shim.service" in out.stdout
    assert "[OK]   robot shim" in out.stdout


def test_unreachable_pi_checks_nothing(tmp_path):
    out = _shims(tmp_path, "", ssh_rc=255)
    assert out.returncode == 2 and "[SKIP] cannot reach the microwave Pi" in out.stdout


def test_shim_commands_only_print(tmp_path):
    out = _shims(tmp_path, "", args=("commands",))
    assert out.returncode == 0 and not (tmp_path / "remote_script").exists()
    assert "scp" in out.stdout and "pcl602-shim" in out.stdout and "vaunix-shim.service" in out.stdout


def test_microwave_start_and_vaunix_refusal_point_at_shims_sh():
    start = (ROOT / "start_cooldown/start.sh").read_text()
    step9 = start.split('step "9. Microwaves"', 1)[1]
    assert step9.index("bash ./start_cooldown/shims.sh check") < step9.index("./scripts/microwave_physical.sh start")
    mw = (ROOT / "scripts/microwave_physical.sh").read_text()
    assert 'Vaunix Pi shim differs from Genesis repository; the commands to update the Pi: start_cooldown/shims.sh check' in mw


@pytest.mark.parametrize("changed, noted", [("tools/pcl602_shim/transport.py", True),
                                            ("tools/vaunix_shim/vaunix_shim.py", True),
                                            ("tools/pcl602_shim/test_pcl602.py", False),
                                            ("gui/some_screen.bob", False)])
def test_update_says_when_the_pi_shims_changed(lab_clone, changed, noted):
    work, clone = lab_clone
    f = work / changed
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("new code\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "shim change")
    _git(work, "push", "-q", "origin", "elong")
    out = _update(clone)
    assert out.returncode == 0, out.stdout + out.stderr
    assert ("[NOTE] this update changed the microwave Pi's shim code" in out.stdout) == noted
    if noted:
        assert changed in out.stdout and "start_cooldown/shims.sh check" in out.stdout

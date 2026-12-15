"""The microwave supervisor can reach every PV it reads from other subsystems.

The supervisor reads the target material and dopant (cryo target status) and
the magnet field (magnet IOC) for Magic +/-.  It finds them only through the
microwave IOC manager's epics_addr_list.  On the DAQ (Ells, 2026-12-08) that
list had only the microwave ports, so Magic +/- read 0 GHz with "Set the
target material and dopant" while both were set and the magnet was at
4.858 T.  This pins each such PV to its IOC's port in that list.
"""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
MW = ROOT / "configs" / "commissioning" / "microwave_physical"
MANAGERS = (
    ROOT / "configs" / "target_physical" / "ioc_manager" / "settings.yaml",
    ROOT / "configs" / "magnet_physical" / "ioc_manager" / "settings.yaml",
)
READS = ("follow_dopant_pv", "material_pv", "field_pv")


def load(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def prefix_ports():
    """IOC prefix -> CA port, for the cryo and magnet IOCs."""
    out = {}
    for manager in MANAGERS:
        for name, entry in load(manager).items():
            if name == "general" or not isinstance(entry, dict) or "ca_server_port" not in entry:
                continue
            settings = load(ROOT / entry["settings_folder"] / "settings.yaml")
            out[settings["general"]["prefix"]] = int(entry["ca_server_port"])
    return out


def port_for(pv, ports):
    matches = [p for p in ports if pv.startswith(p + ":")]
    assert matches, f"no cryo or magnet IOC serves {pv}"
    return ports[max(matches, key=len)]


@pytest.mark.parametrize("key", READS)
def test_supervisor_reaches_what_it_reads(key):
    supervisor = load(MW / "supervisor" / "settings.yaml")["microwave_supervisor"]
    pv = supervisor[key]
    addr = load(MW / "ioc_manager" / "settings.yaml")["general"]["epics_addr_list"].split()
    port = port_for(pv, prefix_ports())
    assert f"127.0.0.1:{port}" in addr, f"{key} {pv} is on port {port}, not in the manager's list"


def test_the_ports_are_the_ones_expected():
    ports = prefix_ports()
    assert port_for("UNH:GEN:CRYO:STATE:material", ports) == 5120
    assert port_for("UNH:GEN:MAG:FIELD", ports) == 5131

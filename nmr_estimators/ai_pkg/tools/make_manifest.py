"""Regenerate unh_pol_estimator/data/MANIFEST.json (only when deliberately re-freezing)."""
import hashlib, json, os, glob
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unh_pol_estimator", "data")
files = sorted(os.path.relpath(f, d) for f in glob.glob(os.path.join(d, "**", "*"), recursive=True)
               if os.path.isfile(f) and not f.endswith("MANIFEST.json"))
man = dict(name="unh_pol_estimator", version="1.7.0",
           frozen="UNH: r4Q dnn_extra (Q free, equilibrium; Phase 0.5 r4Q + 0.5 r8 3-seed blend; Operating smooth bias curve from independent simulation; below |P|=12 % blended with a low-|P| 2-seed dnn_extra trained on |P|<15 % sims) + hole-burnt 3-seed dnn_extra ensemble (ssRF sweeps; widened holes) + r3 dnn_extra (Q tied, flag only); blind: 5 per-fit dnn_extra + fit classifier",
           training="simulation only (UNH circuit simulator on the UNH 451-bin grid, with simulated hole burning for the hole-burnt network; tutorial simulator on the 500-bin tutorial grid); no real-data labels",
           sha256={f: hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest() for f in files})
json.dump(man, open(os.path.join(d, "MANIFEST.json"), "w"), indent=1); print(len(files), "files")

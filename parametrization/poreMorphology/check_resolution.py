# check the influence of the pixel size on the pc(S) curve of a yarn, before its ensemble
# usage: python check_resolution.py <yarn> [px/R ...]     (default 10 20 40; inputs: the "rev" group of yarns/<yarn>.json)
# One packing (seed 0) drawn at each resolution; pc at S 0.1, 0.5, 0.9 compared with the finest one.
# Choose the coarsest px/R within ~2 % of the finest and write it into yarns/<yarn>.json (px_per_radius).
# Packing "relax": the same at the finest px/R with tol / 10 (overlaps left by relax_fibres can close narrow gaps).

import json
import sys
import numpy as np
import porespy as ps
import matplotlib.pyplot as plt
from pathlib import Path
from ensemble import make_packing
from pore_morphology import rev_curve

if len(sys.argv) < 2:
    sys.exit("usage: python check_resolution.py <yarn> [px/R ...]")
name = sys.argv[1]
pixel_screening = [int(x) for x in sys.argv[2:]] or [10, 20, 40]
with open(Path(__file__).parent / "yarns" / f"{name}.json") as f:
    rev = json.load(f)["rev"]
RES_DIR = Path(__file__).parent / "results" / name     # same folder as run_yarn.py (no inputs.json written here)
RES_DIR.mkdir(parents=True, exist_ok=True)
S_check = [0.1, 0.5, 0.9]
seed = 0

def curve(rev, px_per_radius):
    centers, L = make_packing(rev, seed)
    S, pc, im, _ = rev_curve(centers=centers, L=L, radius=rev["radius"], px_per_radius=px_per_radius, sigma=rev["sigma"], theta_w=rev["theta_w"])
    return S, pc, im

fig, ax = plt.subplots()
results = {}
for px_per_radius in sorted(pixel_screening):
    S, pc, im = curve(rev, px_per_radius)
    results[px_per_radius] = [np.interp(s, S, pc) for s in S_check]
    print(f"px/R = {px_per_radius}: N = {im.shape[0]}, porosity {ps.metrics.porosity(im):.5f}, {len(pc)} points, "
          f"pc at S {S_check}: " + ", ".join(f"{p:.0f}" for p in results[px_per_radius]) + " Pa")
    ax.plot(S, pc, marker='.', linestyle='none', label=f"{px_per_radius} px/R")

finest = max(pixel_screening)
print(f"difference to {finest} px/R at S {S_check}:")
for px_per_radius in sorted(pixel_screening)[:-1]:
    print(f"  {px_per_radius} px/R: " + ", ".join(f"{100*(p/q - 1):+.1f} %" for p, q in zip(results[px_per_radius], results[finest])))

if rev["packing"] == "relax":                         # overlap tolerance of relax_fibres, at the finest resolution
    rev_tight = dict(rev, tol=rev["tol"] / 10)
    S, pc, im = curve(rev_tight, finest)
    pcs = [np.interp(s, S, pc) for s in S_check]
    print(f"tol {rev['tol']} -> {rev_tight['tol']} at {finest} px/R: " + ", ".join(f"{100*(p/q - 1):+.1f} %" for p, q in zip(pcs, results[finest])))
    ax.plot(S, pc, marker='x', linestyle='none', markersize=3, label=f"{finest} px/R, tol {rev_tight['tol']}")

ax.set_yscale('log')
ax.set_xlabel("Water saturation [-]")
ax.set_ylabel("Capillary pressure pc [Pa]")
ax.set_title(f"{name}: resolution check (seed {seed})")
ax.legend()
fig.savefig(RES_DIR / "resolution_check.png", dpi=150)
print(f"figure: {RES_DIR / 'resolution_check.png'}")

# check that a uniform fibre radius only rescales pc (pc ∝ 1/R): the first REVs of a yarn redrawn at other radii,
# everything else unchanged (vf, n, px_per_radius, sigma, theta_w, packing, seeds), against the stored REVs of that yarn
# usage: python check_radius.py [yarn] [R ...]      (default: f256, radii 2.125 7.5 µm; seeds 0 .. N_SEEDS-1)
# Expected: for every REV the same S points and the same pc·R (to round-off), so pc0 ∝ 1/R and n unchanged.
# Writes, in results/<yarn>/:
#   radius_check.csv  one row per curve point: radius_um, seed, S, pc_Pa, pc_dimless (= pc·R/(σcosθ))
#   radius_check.png  pc against S (each radius at its own level) and pc·R/(σcosθ) against S (all radii on one curve)
# Needs the yarn's REVs (results/<yarn>/revs/, from run_yarn.py). 2026-12-03, ~5 s per REV at 20 px/R.

import json
import sys
import numpy as np
import pandas as pd
import porespy as ps
import matplotlib.pyplot as plt
from pathlib import Path
from ensemble import make_packing
from pore_morphology import rev_curve

ps.settings.tqdm['disable'] = True                 # no progress bars
name = sys.argv[1] if len(sys.argv) > 1 else "f256"
radii = [float(x) for x in sys.argv[2:]] or [2.125, 7.5]
N_SEEDS = 5                                        # REVs 0 .. N_SEEDS-1 of the yarn
with open(Path(__file__).parent / "yarns" / f"{name}.json") as f:
    rev = json.load(f)["rev"]
RES_DIR = Path(__file__).parent / "results" / name
sigma_cos = rev["sigma"] * np.cos(np.radians(rev["theta_w"]))    # σcosθ [N/m]

rows = []                                          # one small table per curve, joined at the end
def add_rows(R, seed, S, pc):
    rows.append(pd.DataFrame({"radius_um": R, "seed": seed, "S": S, "pc_Pa": pc,
                              "pc_dimless": pc * R * 1e-6 / sigma_cos}))

for seed in range(N_SEEDS):
    ref = np.load(RES_DIR / "revs" / f"rev_{seed:04d}.npz")       # stored REV, at the yarn's radius
    add_rows(rev["radius"], seed, ref["S"], ref["pc"])
    for R in radii:
        r = dict(rev, radius=R)                                     # only the radius changes
        centers, L = make_packing(r, seed)
        S, pc, im, _ = rev_curve(centers, L, R, r["px_per_radius"], r["sigma"], r["theta_w"])
        add_rows(R, seed, S, pc)
        same_S = len(S) == len(ref["S"]) and np.array_equal(S, ref["S"])
        dev = np.max(np.abs(pc * R / (ref["pc"] * rev["radius"]) - 1)) if same_S else np.nan
        print(f"seed {seed}, R {R} um: S identical {same_S}, max |pc·R / (pc·R)_stored - 1| = {dev:.1e}, "
              f"pc at S 0.5: {np.interp(0.5, S, pc):.0f} Pa (stored, R {rev['radius']} um: "
              f"{np.interp(0.5, ref['S'], ref['pc']):.0f} Pa)")

table = pd.concat(rows, ignore_index=True)
table.to_csv(RES_DIR / "radius_check.csv", index=False)

fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
colors = {R: f"C{i}" for i, R in enumerate(sorted(table["radius_um"].unique()))}
markers = {R: m for R, m in zip(radii, ['o', 'x', '+', 's', '^'])}   # one marker per new radius: exact overlaps stay visible
for (R, seed), curve in table.groupby(["radius_um", "seed"]):
    label = f"R {R} µm" if seed == 0 else None                  # one legend entry per radius
    ax[0].plot(curve["S"], curve["pc_Pa"], color=colors[R], linewidth=1, label=label)
    if R == rev["radius"]:                                       # stored REVs: thick line, the others drawn on top
        ax[1].plot(curve["S"], curve["pc_dimless"], color=colors[R], linewidth=4, alpha=0.4, label=label + " (stored)" if label else None)
    else:
        ax[1].plot(curve["S"], curve["pc_dimless"], color=colors[R], marker=markers[R], markerfacecolor='none',
                   markersize=4, linestyle='none', label=label)
ax[0].set_ylabel("Capillary pressure pc [Pa]")
ax[1].set_ylabel("pc·R/(σcosθ) [-]")
ax[0].set_title(f"{name}, REVs 0-{N_SEEDS - 1}: pc at each radius")
ax[1].set_title("scaled by R: one curve per REV")
for a in ax:
    a.set_yscale('log')
    a.set_xlabel("Water saturation [-]")
    a.legend()
fig.tight_layout()
fig.savefig(RES_DIR / "radius_check.png", dpi=150)
plt.close(fig)
print(f"table: {RES_DIR / 'radius_check.csv'}\nfigure: {RES_DIR / 'radius_check.png'}")

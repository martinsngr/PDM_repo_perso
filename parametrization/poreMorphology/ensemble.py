#generates the REV that will be used for the VG fitting

import time
import numpy as np
import porespy as ps
from pathlib import Path
from packing import place_fibres, relax_fibres
from pore_morphology import rev_curve


def make_packing(rev, seed):
    """Fibre centres and box size of one REV, with the packing named in the rev inputs."""
    if rev["packing"] == "rsa":
        centers, L, trials = place_fibres(n=rev["n"], radius=rev["radius"], vf=rev["vf"], seed=seed, max_trials=rev["max_trials"])
    elif rev["packing"] == "relax":
        centers, L, sweeps = relax_fibres(n=rev["n"], radius=rev["radius"], vf=rev["vf"], seed=seed, max_iter=rev["max_iter"], tol=rev["tol"])
    else:
        raise ValueError(f"packing must be 'rsa' or 'relax', not {rev['packing']!r}")
    return centers, L


def run_ensemble(rev, n_rev, res_dir):
    """REVs with seeds 0 .. n_rev-1, one rev_<seed>.npz each; existing files are skipped (resumable)."""
    for seed in range(n_rev):
        res_file = res_dir / f"rev_{seed:04d}.npz"
        if res_file.exists():
            continue
        t0 = time.time()
        centers, L = make_packing(rev, seed)
        S, pc, im, _ = rev_curve(centers=centers, L=L, radius=rev["radius"], px_per_radius=rev["px_per_radius"], sigma=rev["sigma"], theta_w=rev["theta_w"])
        porosity = ps.metrics.porosity(im)
        np.savez(res_file, S=S, pc=pc, porosity=porosity, L=L, radius=rev["radius"], vf=rev["vf"], n=rev["n"], sigma=rev["sigma"], theta_w=rev["theta_w"], px_per_radius=rev["px_per_radius"], seed=seed)
        print(f"seed={seed}, porosity={porosity:.5f}, number of points={len(pc)}, {time.time() - t0:.1f} s")


if __name__ == "__main__":
    # the f128 run of 2026-11-24, kept as a record (its REVs are now in results/f128/revs/, inputs in yarns/f128.json;
    # new runs: python run_yarn.py <yarn>)
    rev = {"radius": 5.85, "vf": 0.16, "n": 25, "sigma": 0.0412, "theta_w": 36,
           "px_per_radius": 20, "packing": "rsa", "max_trials": 10000}
    RES_DIR = Path(__file__).parent / "results" / "f128" / "revs"
    RES_DIR.mkdir(parents=True, exist_ok=True)
    run_ensemble(rev, n_rev=1000, res_dir=RES_DIR)

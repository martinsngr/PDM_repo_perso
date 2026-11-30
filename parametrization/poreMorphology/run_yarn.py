# pc(S) of a yarn by pore morphology, from its inputs to the Van Genuchten fit
# usage: python run_yarn.py              every yarns/*.json not computed yet
#        python run_yarn.py <yarn> ...   only these (inputs in yarns/<yarn>.json, results in results/<yarn>/)
# A yarn counts as computed when results/<yarn>/fit.json was made with exactly its current inputs file.
#
# yarns/<yarn>.json, three groups:
#   "rev": what decides the content of a REV file (must not change once REVs exist)
#          radius [µm] fibre radius, vf [-] fibre fraction, n [-] fibres per REV,
#          sigma [N/m] surface tension, theta_w [deg] contact angle through water,
#          px_per_radius [-] pixels per fibre radius, packing "rsa" (place_fibres, + max_trials)
#          or "relax" (relax_fibres, + max_iter, tol)
#   "run": n_rev, number of REVs (seeds 0 .. n_rev-1); can be raised later, the ensemble continues
#   "fit": n_bins, n_draws of the balanced sampling (can be changed and refitted on the same REVs)

import json
import sys
from pathlib import Path
from ensemble import run_ensemble, make_packing
from plot_packing import plot_packing
from fit_vg import inputs, load_files, make_table, balanced_sample, fit_many, plot_clouds

YARN_DIR = Path(__file__).parent / "yarns"


def draw_packing(name, rev, res_dir):
    """packing_<yarn>.png: the fibres of REV 0 (seed 0) and their periodic copies."""
    centers, L = make_packing(rev, seed=0)
    plot_packing(centers, L, rev["radius"], f"{name}: REV 0, {rev['n']} fibres, vf {rev['vf']}, {rev['packing']}",
                 res_dir / f"packing_{name}.png")


def run_yarn(name, params):
    # ---- block 1: create or check the results folder ----
    RES_DIR = Path(__file__).parent / "results" / name
    RES_DIR.mkdir(parents=True, exist_ok=True)
    saved_file = RES_DIR / "inputs.json"
    if saved_file.exists():                    # REVs already there: the "rev" inputs must be the same
        with open(saved_file) as f:
            saved = json.load(f)
        if saved["rev"] != params["rev"]:
            changed = [key for key in params["rev"] if saved["rev"].get(key) != params["rev"][key]]
            changed += [key for key in saved["rev"] if key not in params["rev"]]   # keys removed from the inputs
            raise ValueError(f"{RES_DIR} holds REVs made with other inputs: {changed} differ. "
                             f"Use another yarn name, or delete the folder.")
    with open(saved_file, "w") as f:           # keeps the latest run and fit settings
        json.dump(params, f, indent=2)
    print(f"yarn {name}: results in {RES_DIR}\n  {params}")

    # ---- block 2: the ensemble of REVs, in results/<yarn>/revs/ ----
    REV_DIR = RES_DIR / "revs"
    REV_DIR.mkdir(exist_ok=True)
    print(f"ensemble: {len(list(REV_DIR.glob('rev_*.npz')))} REVs in {REV_DIR}, {params['run']['n_rev']} asked")
    run_ensemble(params["rev"], params["run"]["n_rev"], REV_DIR)
    draw_packing(name, params["rev"], RES_DIR)

    # ---- block 3: Van Genuchten fit (Maier's method), fit.json and fit_<yarn>.png in results/<yarn>/ ----
    S_list, pc_list, _ = load_files([REV_DIR / f"rev_{seed:04d}.npz" for seed in range(params["run"]["n_rev"])], inputs)   # seeds 0 .. n_rev-1 only
    df = make_table(S_list, pc_list)
    n_bins, n_draws = params["fit"]["n_bins"], params["fit"]["n_draws"]
    pc0s, ns = fit_many(df, n_bins, n_draws)
    pc0, n = pc0s.mean(), ns.mean()
    sample, k = balanced_sample(df, n_bins, seed=0)        # one draw, for the points on the figure
    fit = {"pc0": pc0, "pc0_std": pc0s.std(), "n": n, "n_std": ns.std(), "m": 1 - 1/n,
           "n_rev": len(S_list), "points_per_bin": int(k), "inputs": params}
    with open(RES_DIR / "fit.json", "w") as f:
        json.dump(fit, f, indent=2)
    plot_clouds(S_list, pc_list, name, sample=sample, fig_dir=RES_DIR,
                fits=[(f"VG fit, {n_bins} bins, mean of {n_draws} draws", pc0, n, "tab:blue", "-")])
    print(f"fit ({len(S_list)} REVs, {k} points per bin): pc0 = {pc0:.0f} +- {pc0s.std():.0f} Pa, n = {n:.3f} +- {ns.std():.3f}")
    print(f"transportProperties (pcVanGenuchten): pc0 {pc0:.0f}; m {1 - 1/n:.4f}; alpha.wettingminpc 0; alpha.wettingmaxpc 1;")


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(p.stem for p in YARN_DIR.glob("*.json"))   # no name given: every yarn file
    done, skipped, failed = [], [], []
    for name in names:
        with open(YARN_DIR / f"{name}.json") as f:
            params = json.load(f)
        fit_file = Path(__file__).parent / "results" / name / "fit.json"
        if fit_file.exists():
            with open(fit_file) as f:
                if json.load(f).get("inputs") == params:       # computed with exactly these inputs
                    skipped.append(name)
                    print(f"yarn {name}: already computed, skipped")
                    if not (fit_file.parent / f"packing_{name}.png").exists():   # yarns computed before the packing figure
                        draw_packing(name, params["rev"], fit_file.parent)
                    continue
        try:
            run_yarn(name, params)
            done.append(name)
        except Exception as error:                              # one yarn failing does not stop the others
            failed.append(name)
            print(f"yarn {name}: FAILED: {error}")
    print(f"\ndone: {done}\nskipped (already computed): {skipped}\nfailed: {failed}")

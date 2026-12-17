# poreMorphology: capillary pressure pc(S) of a yarn

Computes the imbibition curve pc(S) of a yarn from its fibre radius, fibre volume fraction and liquid (σ, θ), and fits
the Van Genuchten law used by the solver (`pcVanGenuchten`). Method of Maier et al. 2025 (Textile Res. J.): pore
morphology on 2D cross-sections of randomly packed fibres, with PoreSpy. Background, checks and results:
`NOTES_parametrization.md` at the repo root.

Python: `~/venvs/porespy/bin/python` (Python 3.12, PoreSpy 3.3.0, pandas, scipy), not the repo `.venv`.

## Use

1. **Write the inputs** in `yarns/<yarn>.json`, three groups:

   ```json
   {
     "rev": {"radius": 4.25, "vf": 0.14, "n": 25, "sigma": 0.0412, "theta_w": 36,
             "px_per_radius": 20, "packing": "rsa", "max_trials": 10000},
     "run": {"n_rev": 500},
     "fit": {"n_bins": 10, "n_draws": 50}
   }
   ```

   | key | meaning |
   |---|---|
   | `radius` | fibre radius [µm] |
   | `vf` | fibre volume fraction in the yarn [-] |
   | `n` | fibres per REV [-] |
   | `sigma`, `theta_w` | surface tension [N/m], contact angle through the liquid [°] |
   | `px_per_radius` | image resolution, pixels per fibre radius (from step 2) |
   | `packing` | `"rsa"` (random sequential addition, + `max_trials`; up to vf ~0.5) or `"relax"` (overlaps pushed apart, + `max_iter`, `tol`; dense yarns, e.g. vf 0.7) |
   | `n_rev` | number of REVs (seeds 0 … n_rev − 1); can be raised later, the ensemble continues |
   | `n_bins`, `n_draws` | fit settings (equal S bins of the balanced sampling, number of random draws) |

   The `rev` group fixes the REVs: once they exist it cannot change (the script stops). `run` and `fit` can change.

2. **Resolution check**, once per yarn, before the ensemble:

   ```
   python check_resolution.py <yarn> 10 20 40
   ```

   One packing (seed 0) drawn at each resolution; prints pc at S 0.1 / 0.5 / 0.9 and the difference to the finest one
   (for `relax` also `tol`/10). Take the coarsest px/R within ~2 % of the finest and write it into the yarn file.
   Measured so far: 20 px/R at vf 0.14–0.16; **40 px/R at vf 0.7** (20 px/R misses the narrowest gaps, +11 % at S 0.1).

3. **Run the pipeline:**

   ```
   python run_yarn.py              # every yarn in yarns/ not computed yet
   python run_yarn.py <yarn> ...   # only these
   ```

   A yarn is skipped when its `fit.json` was made with exactly its current inputs file. Interrupted runs resume (one file
   per REV). An error in one yarn is reported and the others go on. Cost: ~4–5 s per REV at 20 px/R and vf 0.14 (500 REVs
   ~35–40 min).

## What you get: `results/<yarn>/`

| file | content |
|---|---|
| `inputs.json` | the inputs used |
| `revs/rev_<seed>.npz` | one REV each: S and pc of its imbibition curve, porosity, box size, inputs, seed |
| `resolution_check.png` | step 2 |
| `packing_<yarn>.png` | the fibres of REV 0 and their periodic copies |
| `fit_<yarn>.png` | all REV curves (grey), one balanced sample (black), the Van Genuchten fit |
| `fit.json` | pc0, n (mean and spread over the draws), m = 1 − 1/n, number of REVs, points per bin, inputs |

The run ends with the values for the solver's `constant/transportProperties`:

```
transportProperties (pcVanGenuchten): pc0 2466; m 0.7490; alpha.wettingminpc 0; alpha.wettingmaxpc 1;
```

(Se = S: the computed curves run from S = 0 to 1 with no residual and no trapped air.)

## How it works

1. **Packing** (`packing.py`): `n` fibres in a periodic square box of side L = √(nπR²/vf).
2. **Image** (`fibre_image`): pixels of size ≈ R/px_per_radius, pore = True.
3. **pc(S) of one REV** (`pore_morphology.py`, `rev_curve`): the image is tiled 3 × 3 (periodicity),
   `ps.filters.capillary_transform` gives each pore pixel pc = σcosθ/r (r: the largest disc covering it; the meniscus is
   curved in the cross-section only), `ps.simulations.imbibition` fills the pixels as pc decreases (no inlet, no trapping),
   and `ps.metrics.pc_map_to_pc_curve` on the central copy gives S(pc).
4. **Ensemble** (`ensemble.py`, `run_ensemble`): `n_rev` REVs with different seeds.
5. **Fit** (`fit_vg.py`), as Maier: all points pooled, S = 0 and S = 1 removed, equal S bins with the same number of points
   drawn from each, `curve_fit` of log10 pc against pc = pc0·(S^(−1/m) − 1)^(1/n), m = 1 − 1/n; repeated over `n_draws`
   draws.

## Validation and limits

- **Against Maier et al. 2025, Table 4 (f256 PEG):** pc0 2,466 Pa against 2,457 (+0.4 %); n 3.98 against 4.32 (−8 %): n
  depends on fit settings the paper does not give (3.75–4.67 for reasonable choices), pc0 does not. 
- **Van Genuchten does not follow the computed curve exactly:** about ±15 % in pc at mid-saturations, and it extrapolates the
  wet end (S > 0.9) where small REVs have no points. The mean S of the REVs at fixed pc (not yet in the scripts) shows it.
- **Model limits:** 2D cross-section of straight parallel fibres, circular fibres, random packing; no trapped air (S_max = 1
  by construction); the pore-size criterion of pore morphology. Measured inputs needed: fibre radius, vf in the fabric, θ;
  S_max by weighing.

## Other scripts

- `fit_vg.py <folder>`: the fit alone, with the comparison to Maier's Table 4 (validation folders `f256`, `f128`,
  `f128_phi0856`).
- `plot_packing.py`, `check_slit.py` (PoreSpy's pc on a straight slit against 2σcosθ/w): tests from the development.
- `check_radius.py [yarn] [R ...]` (default f256, 2.125 and 7.5 µm): a uniform fibre radius only rescales pc (pc ∝ 1/R, exact):
  the yarn's first 5 REVs redrawn at other radii against the stored ones; `results/<yarn>/radius_check.csv` (every curve point,
  with pc·R/(σcosθ)) and `radius_check.png`.
- `figures/`: test figures of the development. `results/` and `figures/` are not in git (regenerated by the scripts).

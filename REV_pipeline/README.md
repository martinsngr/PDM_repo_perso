# REV_pipeline: fabric REV, from the TexGen geometry to a run

Self-contained folder for the fabric REV runs from 2026-11-09 on: the geometry, every script and function object the
cases use, and the cases themselves. Target (user, 2026-11-09): **one main script** where the REV inputs are given,
which builds the STL, makes a case folder from a reference one, builds the mesh and the fields, writes the simulation
set-up and launches the run. That script is not written yet (plan at the end); the three cases below are the first
set, built by hand with the tools it will call.

Background, decisions and results: `../NOTES_cases.md` (REV case status, Next steps), `../NOTES_solver.md` (solver,
change T for the tensor K). Rules as everywhere in the repo: predictions before runs, logs never in the workspace
(`tools/runTools.sh`), `sbatch job.slurm` only on the cluster.

## Layout

| Path | What it is |
|---|---|
| `geometry/funge.py` | TexGen script that writes the STL (`Textiles/<weave>-<D1>-<D2>-<v>-<rf>.stl`); needs TexGen's Python (`TexGen.Core`), today only inside the TexGen GUI on Windows |
| `geometry/Textiles/PW-22-15-0.4-0.5.stl` | the plain weave of all REV runs so far (cm; scale 0.01) |
| `geometry/Textiles/TW-22-15-0.4-0.5.stl` | twill 1/3, same yarns and densities (`twillA`); regenerated 2026-11-10 with the fixed twill block of `funge.py` (the first version was not periodic: Weave test below) |
| `geometry/inspect_stl.py` | REV box of an STL → `rev_domain.json` (in metres) |
| `geometry/rev_domain.json` | REV box of `inspect_stl.py`: x 0–1.818, y 0–2.667, z −0.0705–0.2115 mm (exactly periodic in x and y) |
| `geometry/rev_domain_midbath.json` | the same box moved by half a crossing-yarn spacing along y (y 0.333–3.0 mm): bath plane mid-gap, job 3068 |
| `geometry/rev_domain_TW.json`, `rev_domain_TW_midbath.json` | the same two boxes for the twill STL (z −0.080–0.227 mm) |
| `geometry/check_periodicity.py` | checks that the x and y planes of a built REV are periodic (first = last cell layer: valid only for a weave mirror-symmetric about the box planes, as the plain weave) |
| `geometry/stl_periodicity.py` | checks that an STL is periodic over its REV box, any weave: STL vertices near the box planes moved by one period, distance to the surface, per yarn (2026-11-10) |
| `tools/build_fields.py` | mesh (`system/blockMeshDict`) + eps, K, fYarn, yarnID from the STL and a REV box |
| `tools/initFields.py` | initial `alpha.wetting` (bath water, dry yarns, ramps) and its boundary field |
| `tools/runTools.sh` | `runTmpLog`: solver log outside the workspace, `LOG_EVERY` filtering |
| `tools/coatsTimeStep`, `liquidBalance`, `stopGuard`, `waterBudget` | function objects included by every `system/controlDict` |
| `tools/check.py` | per-write checks of a REV run along y (fronts, gaps, |U|, budget) |
| `tools/compare3068.py` (+ `analyseCut.py`) | a run against job 3068 on the cells above the bath plane |
| `tools/conductance.py` | saturated Darcy conductance of the yarn network of a built case (periodic, harmonic face K), K variants from the yarn axes: effective K and w_sat in seconds |
| `tools/compareAniso.py` | `anisoA` / `anisoA_mu100` against `tensorA`, cell by cell (the aniso mesh keeps `tensorA`'s yarn cells in order): front, yarn water, crossing-yarn S, row profiles, log statistics |
| `tools/compareTensor.py` | `tensorA` and `tensorB` against job 3068 (same mesh): per-write table with each crossing yarn's S, fits, the B2 time scaling, log statistics (dt limit, implied |U|, cost) |
| `tools/zLayers.py` | water per z layer of the free cells (through-thickness runs) |
| `tools/closeBath.sh` | the N2c bath of study 2g for a vertical case: moves the bath faces under the outermost box layer on each side (read from `system/blockMeshDict`) to a closed patch `bathWall`, adds its entry to the 0/ fields; stops if a closed face lies under a yarn cell (2026-11-13) |
| `tools/alphaInletFixed.py` | the N2 bath: α `fixedValue` 1 on the inlet of `0/alpha.wetting` (after `initFields.py`), with J off (2026-11-13) |
| `tools/horizUptake.py` | through-thickness runs: per write the uptake above the bath (g/m², yarns / gaps), yarn mean S, gap fill, bath air, crest bath cells, water out through the top, max α, fastest free cell; `--layers`: water and yarn S per z layer; dt by ms from the log (2026-11-13; reproduces study 2f R3b) |
| `tools/toAnisoImpes.py` | after `subsetMesh`: a tensor-K hybrid case → an anisoImpesFoam case of its yarns (`cases/anisoA`) |
| `tools/makeCase.py` | **a case folder from the yarn inputs** (2026-12-15): reads `inputs/<case>.json`, copies the template and writes yarn porosity and K (Gebart or given), pc0 and m (a pore-morphology fit, rescaled, or given), kr, θ0, end time, writes, cores, job name; `caseInputs.json` in the case keeps the inputs and the derived values. Section "Case builder" below |
| `inputs/<case>.json` | the inputs of each case made by `makeCase.py` (`thetaA_t0/t30/t60`, `f256_vf050` so far) |
| `cases/<case>` | one OpenFOAM case per run: `0.orig`, `constant`, `system`, `caseSetup` (N cores), `Allpre`, `run`, `clean`, `job.slurm`, `job_restart.slurm` |

Where the tools come from (copied 2026-11-09; the originals stay where they were, for the older cases):
- `build_fields.py`: `meshing_strat_trial/REV/build_fields.py` (step 7 of change T: `--k-par`/`--k-perp`) with two
  additions: `--stl`/`--domain` (the STL and the REV box given as paths; default as before, next to the script) and
  `--wick-axis z` (x and y both cyclic: `sideA`/`sideB`, `frontA`/`frontB`; `inlet` = bottom face, `top` = top face; with
  `--zpad N` the N layers below the box are the bath side, no `inletPad`). Checked: with job 3068's options it writes
  job 3068's `blockMeshDict`, eps, K, fYarn and yarnID byte for byte.
  **2026-12-15: `--vf`, `--r-fibre`, `--packing`** (the yarn porosity 1 − vf and the Gebart inputs; defaults = the
  CONFIGURATION values): with `vertical`'s options (no new option) `blockMeshDict`, eps, K, fYarn, yarnID byte-identical to
  the script before; `--vf 0.5 --r-fibre 4.25e-6 --packing hex` gives Gebart 1.3632e-12 / 2.9549e-13 m², `--vf 0.14` eps 0.86
  (solid volume 0.0887 mm³ = 0.14 × the yarn volume), the same 78,489 porous cells. The Gebart log line prints the radius
  in full (`:g`; 7.5 µm unchanged).
- `initFields.py`, `runTools.sh` and the four function objects: `meshing_strat_trial/tools/`, unchanged (the
  `coatsTimeStep` with the tensor branch of change T, `7593c42`). Since 2026-11-20 `coatsTimeStep` follows
  `relativePermeabilityModel` (Brooks–Corey as before, or Van Genuchten / Mualem) and stops on another kr model, a pc model
  other than Van Genuchten or kr end points ≠ 1 (`verification/maier1D/README.md`: Brooks–Corey path bit-identical, 2000
  steps; Mualem branch against a Python recomputation, 1e-15). **Since 2026-11-20 (user) `tools/` is the repo's single copy:
  `meshing_strat_trial/tools`, the verification studies' `tools` and `verification/runTools.sh`, `trialWicking/runTools.sh`
  are symlinks to it** (`pOpenAir`, `revGeometry.py`, `dsLocator` moved in; 2D bench to 2 ms bit-identical with the old
  `meshing_strat_trial` tool; `NOTES_cases.md`, 2026-11-20).
- `check.py`: `meshing_strat_trial/REV_midbath/check.py`; `compare3068.py`: `verification/study2e_bathLayer/`;
  `analyseCut.py`: `verification/study2c_nearSaturation/`; `zLayers.py`: `verification/study2d_gapRise/` (the last two
  import `analyseCut.py` from this folder now). Geometry files: `meshing_strat_trial/REV/` and `REV_midbath/`.

Paths inside a case: tools `../../tools`, geometry `../../geometry`, the repo `.venv` `../../../.venv`, function objects
`../../../tools/<name>` (from `system/`). `Allpre`, `system/blockMeshDict`, `0/`, logs and csv files are rebuilt or
written per run (`.gitignore`).

## Cases (set up 2026-11-09, decided with the user the same day)

All on the solver of9-port `4bb5d2e` (change T), REV values unless stated: Brooks–Corey n 3, Van Genuchten pc0 5000 Pa,
m 0.5, ε 0.5, water/air, σ 0.072, G + H + F′ + I, J (`waterOnlyPatches`), L (`porousFreeAirKrPorous on`), 20 µm cells.

| Case | Set-up | One change against | Cores, end, writes |
|---|---|---|---|
| `tensorA` | vertical wicking along y, bath plane mid-gap (job 3068's mesh, BCs and initial state) | job 3068: K diagonal in the yarn axes, Kpar 1e-11, Kperp 2.2e-12 (Gebart ratio 4.55): **anisotropy alone**, study (a) | 8 (job 3068's decomposition), 30 ms, every 0.5 ms |
| `tensorB` | the same | job 3068: K from Gebart (hex, Vf 0.5, fibre radius 7.5 µm): Kpar 4.245e-12, Kperp 9.20e-13, study (b) | 8, 60 ms, every 1 ms |
| `twillA` | as `tensorA`, on the twill 1/3 STL (box `rev_domain_TW_midbath.json`, its own mesh and decomposition) | `tensorA`: **the weave alone** (set up 2026-11-10, Weave test below) | 8, 20 ms, every 0.5 ms |
| `horizontal` | the previous student's set-up with our model: the fabric lying flat on a bath at rest, water rising through the thickness (z); x and y cyclic; 5 water rows (0.1 mm) under the fabric box fed from the bottom face (totalPressure 0.988 Pa = ρg·5Δz: water at 0 Pa at the bath surface; J until 2026-11-13, then off with α `fixedValue` 1 on the inlet, user), 5 air rows above it, top open; gravity −z; θ 40° (her value); gaps air, yarns 0.002 except a **wet contact zone** (yarn cells of the bottom four fabric layers on a ramp S 0.84 / 0.64 / 0.35 / 0.15, +6.3 % of the yarn capacity, adopted 2026-11-09 after study 2f) | new (her case: interFoam, impermeable body-fitted yarns, θ 40°, symmetry sides, g 0, inflow fixed at 1e-4 m/s; ours: bath at rest) | 16, 5 ms, every 0.1 ms |
| `vertical` | **the template of the vertical runs from 2026-11-13 on**: `tensorA` with the N2c bath of study 2g (J off, α `fixedValue` 1 on the bath, the bath faces under the outermost box layer on each side closed: `tools/closeBath.sh`) | `tensorA`: the bath | 8, 30 ms, every 0.5 ms; not run |
| `horizB_t40` | `horizontal` with the Gebart tensor K (Kpar 4.245e-12, Kperp 9.20e-13, as `tensorB`); θ 40° | `horizontal`: K (set up 2026-11-12, user; section below) | 8, 10 ms, every 0.2 ms |
| `horizB_t85` | the same with θ 85° | `horizB_t40`: θ | 8, 10 ms, every 0.2 ms |
| `thetaA_t0`, `thetaA_t30`, `thetaA_t60` | `vertical` with θ0 0°, 30°, 60° on the yarn surfaces (H) | `thetaA_t60` (= `vertical`): **the gap contact angle** (set up 2026-12-15, section below) | 8 each, 20 ms, every 0.5 ms |
| `f256_vf050` | `vertical` with the f256 yarn at porosity 0.5: Van Genuchten pc0 6640 Pa, m 0.6557 (pore morphology), Gebart K of those fibres, Kpar 1.363e-12, Kperp 2.955e-13 | `thetaA_t60`: **the yarn set** (pc and K together; set up 2026-12-15, section below) | 8, 60 ms, every 1 ms |

The horizontal case is the REV box of `inspect_stl.py` (91 × 133 × 14 cells, its cells identical to job 3051's box)
with 5 + 5 free layers: 290,472 cells, 78,528 porous; `inlet` and `top` 12,103 faces each, all free (the bath touches
the yarn crests: 747 of the 12,103 faces of the first box layer are porous). The bath surface has no edge (x, y cyclic):
none of the outer-bath problems of study 2e.

**Runs:** `tensorA` job 3107 and `tensorB` job 3108 on mini03 (8 cores each, submitted 2026-11-09); `anisoA` job 3109 and
`anisoA_mu100` job 3110 (4 cores each, submitted the same day, ~30 min later); `horizontal` ready since 2026-11-09 (wet contact
zone, hold lifted), not submitted. `horizB_t40`, `horizB_t85` set up 2026-11-12 (8 cores each, 10 ms); ran on mini03 as job 3124 (`horizB_t40`) and job 3125 (`horizB_t85`), 2026-11-13 02:34–04:46 (1.8 / 1.7 h on 8 cores); results below. `twillA` job 3113 on mini03 (8 cores, 20 ms; commit `5efce71`, submitted 2026-11-10 ~12:00 next to the study 2g jobs 3111/3112
and another user's 20-core job: 36 of 46 CPUs).

**The two bath set-ups of the vertical runs, by name** (the bath = the `inlet` patch at the bath plane, mid-gap at y 0.333 mm, water at
rest at 0 Pa):
- **J bath** (job 3068, `tensorA`, `tensorB`, `twillA`, `anisoA*`): solver change J on the inlet (`waterOnlyPatches`): water only, and
  a free bath face is closed while its cell is air-rich (α < 0.5), so a gap that drains at the waterline stays cut off from the bath.
- **N2c bath** (study 2g's case `N2c_full`: "N2" = no J, α fixed at 1; "c" = outer faces closed; `cases/vertical` and every new
  vertical run): J off, α `fixedValue` 1 on all bath faces (every flux through them is booked as water, no face is ever closed),
  and the bath faces under the two outermost box layers (open space next to the padding) moved to a closed wall `bathWall`.

**Bath of the vertical runs from 2026-11-13 on (decided with the user): the bath of study 2g's `N2c_full`** (`../verification/study2g_noJ/`:
J off, α `fixedValue` 1 on the bath faces, the bath faces under the two outermost box layers closed as a wall `bathWall`), accepting its
leak (5.7 % of the bath inflow out through top/bottom by 30 ms). It keeps the gaps at the waterline wet (J closes them: job 3068 holds 98
cell volumes of gap water at 30 ms, `N2c_full` 6,096). Reason (user): the gaps carry most of the uptake in the through-thickness runs
(56–67 %, below), so the difference between fabrics of different densities (more or less gap space) is what the REV has to show. The
vertical runs above (`tensorA`, `tensorB`, `twillA`, `anisoA*`) keep J (job 3068's bath): comparisons among them stay valid, comparisons
with new runs need twins on the N2c bath. **Template: `cases/vertical`** (`tensorA` + the N2c bath, set up 2026-11-13): `Allpre` runs
`tools/closeBath.sh` after `blockMesh` (it finds the outermost box layers from `system/blockMeshDict`, where study 2g's `makeCases.sh`
gave z layers 3 and 16 by number, and stops if a closed face lies under a yarn cell), then `initFields.py --closed-patch bathWall` and
`tools/alphaInletFixed.py`. (Until 2026-11-30 `run` also stopped if the solver reported J active; removed with the other
solver-version checks, the user checks the build before a run.) Checked on the laptop (scratch copy, installed `4bb5d2e`): mesh
(points, faces, owner, neighbour, boundary) and 0/ eps, fYarn, yarnID, alpha.wetting, U, p, Uwetting, UnonWetting byte-identical to
`N2c_full`'s (K: `tensorA`'s tensor); 30 steps on 4 cores: J off, L and T active, all 39,115 porous/free faces Darcy faces, dt
2.75e-7 s at the Coats limit (`tensorA` 2.74e-7), α in [−5e-19, 1.0011], flux through `bathWall` 2e-42 m³, imbalance 2e-24 m³.
**The horizontal template without J** (`cases/horizontal`, user 2026-11-13: J off, α `fixedValue` 1 on the inlet 5 rows below the
fabric, `tools/alphaInletFixed.py`; `run` stops if J is active): initial fields identical to R3b's (eps, fYarn, yarnID, K, α); 30 steps
on 4 cores: J off, L active, α in [−4e-20, 1], dt 1.37e-7 s at the Coats limit, imbalance −3e-20 m³. Not known before a run: whether
the air of the J runs' bath bottom (inlet-row cells held at α ≈ 0.5) now leaves the bath, and whether an air-rich inlet cell with
outflow drives α below 0 (outflow is booked as water). `horizB_t40`/`horizB_t85` keep J (the record of jobs 3124/3125).

### Laptop checks (2026-11-09, scratch copies, installed `4bb5d2e`)
- `tensorA`, `tensorB`: `Allpre` from this folder; mesh (`blockMeshDict`, points, faces, owner, neighbour, boundary)
  and `0/` eps, fYarn, yarnID, alpha.wetting, U, p, Uwetting, UnonWetting byte-identical to job 3068's; dictionaries =
  job 3068's except the comments, `endTime`, `writeInterval`. K: volTensorField, no off-diagonal term, free cells 1·I,
  yarns 0–4 (43,410 cells) diag(Kperp, Kpar, Kperp), yarns 5–9 (35,079) diag(Kpar, Kperp, Kperp). Smoke tests (30
  steps, 4 cores): the solver reads the tensor (`Tensor K: normal component on the faces, harmonic where it differs`),
  guard passed (all 39,115 porous/free faces Darcy faces), J and L active; dt at the Coats limit 2.74e-7 s (a) and
  6.41e-7 s (b) (job 3068 1.25e-7: ×2.2, ×5.1); α in [−5e-19, 1.0013]; imbalance ≤ 1.1e-24 m³; 1.33–1.38 s per step
  on 4 cores (the scalar REV: 1.35).
- `horizontal`: checkMesh OK (cyclics matched); box cells (eps, yarnID, fYarn, K) identical to job 3051's box; bath rows
  water, fabric dry, top air. Smoke test: see the predictions below (start phase).
- All three rebuilt from this folder after the move: byte-identical to the checked builds.

### Predictions (written before the runs, 2026-11-09)
Reference job 3068 (scalar K 1e-11, same mesh as the tensor cases): y-yarn front 0.985 / 1.185 / 1.526 / 1.947 / 2.288
/ 2.549 mm at 1 / 2 / 5 / 10 / 15 / 20 ms, fit 2–20 ms 14.44 mm/√s (2–10 ms 14.35, c 0.52 mm), closed end (2.99 mm) at 28
ms; crossing yarn 6 mean S 0.92 at 5 ms, yarn 7 0.21 / 0.58 at 5 / 10 ms; gap water 179 cell volumes at 1 ms, 81–98
after 2 ms; α ≤ 1.0017; free |U| ≤ 1.1 m/s from 2 ms; dt 1.25e-7 s; 3,440 s per simulated ms on 8 cores.

`tensorA` (anisotropy alone; the bath faces are all on the y-yarns, K_yy = Kpar: the bath feed per face unchanged):
- A1 stability: no stopGuard to 30 ms; α ≤ 1.02; free |U| ≤ 3 m/s at the writes from 2 ms; |imbalance| ≤ 1e-16 m³.
- A2 front: fit 2–20 ms between 14.8 and 16.6 mm/√s (+3 to +15 % over job 3068): the crossing yarns draw less (the
  y-yarn/crossing-yarn contact faces carry ×0.22 (z faces, Kperp on both sides) to ×0.36 (x and y faces, harmonic of
  Kpar and Kperp)), so the REV/1D ratio (0.80) moves towards 1. **Fails if below 14.0 mm/√s**: then the slower spreading
  across the y-yarns (Kperp in x and z) costs more than the weaker sink gains, and the sink hypothesis for 0.80 is wrong.
- A3 crossing yarns wet later: yarn 6 mean S at 5 ms ≤ 0.85 (job 3068 0.92), yarn 7 at 10 ms ≤ 0.50 (0.58).
- A4 gaps drained by 2 ms as in job 3068 (the drain runs through yarn faces at Kperp: gap water at 1 ms between 179 and
  1,500 cell volumes).
- A5 dt 2.5–3e-7 s at the Coats limit; 30 ms in 12–16 h on 8 cores.

`tensorB` (Gebart; K ×0.4245 along the yarn, ×0.418 across: nearly a uniform scaling of `tensorA`'s K):
- B1 stability as A1, to 60 ms.
- B2 **time scaling**: at fixed pc0 the porous part of `tensorB` at time t is `tensorA` at 0.4245·t (Darcy and gravity
  fluxes both ∝ K; the gaps, which do not scale, have drained by then): y-yarn front of (b) at t within 0.04 mm (2 rows)
  of (a) at 0.4245·t, for t ≤ 60 ms (against (a) to 25 ms); fit k_b = 0.652·k_a ± 3 %. A larger difference = the free
  cells or the coupling, which do not scale with K, matter.
- B3 front fit 2–40 ms 9.1–10.8 mm/√s (0.652 × 13.9–16.6); the closed end not reached by 60 ms (front ~2.8 mm).
- B4 dt 5.5–7e-7 s (Coats, then dSmax 1.3e-6 and the capillary waves 1.5e-6 close); 60 ms in 10–14 h on 8 cores.

### Results: `tensorA` (job 3107) and `tensorB` (job 3108), analysed 2026-11-10
Copies `~/PDM_results/REV_pipeline_tensorA`, `REV_pipeline_tensorB` (fetched 2026-11-10, includes repointed);
`tools/compareTensor.py <A> <B>` (per-write table, per-crossing-yarn S, B2, log statistics) and `tools/compare3068.py`.
Both on mini03, 8 cores, started 2026-11-09 10:40 next to `anisoA`, `anisoA_mu100` and another user's 20-core job (44 of 46 CPUs).
- **`tensorA`, 30 ms, no stopGuard, 70,580 s (19.6 h).** dt median 2.4–2.8e-7 s, at the Coats limit on every sampled step
  after 0.5 ms; α ≤ 1.0014 (sampled log), free |U| ≤ 1.3 m/s at the writes from 2 ms (3.0 / 2.9 m/s at 0.5 / 1 ms; job
  3068: 15 / 7), imbalance −1.9e-18 m³ once in the first 0.5 ms, constant after. **y-yarn front behind job 3068 from 2 ms**
  (+0.02 mm at 0.5–1 ms, −0.04 / −0.10 / −0.14 / −0.22 mm at 2 / 10 / 20 / 30 ms; 2.769 mm at 30 ms, closed end not reached);
  fit 13.47 / 12.97 / 12.81 mm/√s over 2–10 / 2–20 / 2–25 ms (job 3068 14.36 / 14.44 / 14.15), REV/1D 0.72 (0.80). Porous
  water 0.90 × job 3068 from 2 ms; split: y-yarns 0.90–0.94 ×, crossing yarns 0.87–0.89 × (5–30 ms). Crossing yarn 6 mean
  S 0.890 at 5 ms (0.920), yarn 7 0.092 / 0.450 at 5 / 10 ms (0.215 / 0.584). Gap water 296 at 1 ms (179), then 115–214
  cell volumes, slowly rising (job 3068 81–98); first fabric row 19 of 944 free cells water (17): the J cut-off as before.
  Lost through top/bottom 7.4 cell volumes by 30 ms (11).
- **`tensorB`, 60 ms, no stopGuard, 62,796 s (17.4 h).** dt median 5.4–6.5e-7 s at the Coats limit (not dSmax nor the
  capillary waves); free |U| ≤ 1.25 m/s at the writes from 2 ms; imbalance −8.6e-19 m³ once. α above 1.001 in three
  episodes (sampled log: 12 of 91 steps at 0–5 ms, 70 of 184 at 30–40 ms, 79 of 153 at 50–60 ms; max 1.0067 / 1.013 /
  1.017), never in porous cells at the writes: free cells at the lower flank of crossing yarn 6 (x 0.33–0.61, y 0.52–0.58,
  z 0.02–0.06 mm; near the job 3067/3068 pump site, but |U| ≤ 1.3 m/s). Front 1.386 / 1.967 / 2.569 mm at 10 / 30 / 60 ms,
  fit 8.50 / 8.20 / 8.24 mm/√s over 2–20 / 2–40 / 2–60 ms. Gap water 158 cell volumes at 20–30 ms, **184 → 508 from 39 to
  60 ms**, all within 0.5 mm of the bath plane (y 0.34–0.83 mm, z 0–0.14 mm: the yarn band), 260 cells α > 0.5 at 60 ms;
  first row 18 of 944 throughout (no refill from the bath).
  **What that gap water is (2026-11-10, after the user saw water films on yarn surfaces near the bath; face fluxes
  `alphaPhi0.wetting` across the yarn/gap faces, 45 and 60 ms):** 1,640 free box cells α > 0.05 at 60 ms (`tensorA` at 30 ms
  698, job 3068 279), 1,317 touching a yarn, half at y 0.43–0.53 mm (below crossing yarn 6), none above 0.9 mm. Two kinds:
  (1) thin partial layers on the yarn surfaces, two thirds of the cells at α 0.05–0.2: the yarns absorb them (gap p −34 to +20
  Pa, yarn pc 810–935 Pa at S 0.982–0.986; on 672 / 915 faces at 45 / 60 ms); at 20 µm such a layer is smeared water in
  transit, not a resolved film (H also holds θ 60° on wet yarn surfaces); (2) water-filled pockets (164 cells α > 0.9 at 60 ms)
  at gap p −750 to −850 Pa that **draw water out of the yarns** where the yarn pc is lower (674–767 Pa at S 0.987–0.990, yarn
  air p ~95 Pa: not trapped air) on 83 / 203 faces: the S_eq condition (yarn pc below the meniscus suction; 800 Pa ≈ 2σcosθ/w
  for w ≈ 90 µm, a narrow corner). Net over all wet gap cells the yarns still take water (−23 / −22 cell volumes per ms); in
  the band below yarn 6 the yarns give (+14 / +31 per ms, gross out 67 / 159, back in 53 / 128). The 18 open free bath faces
  feed the gaps 30 cell volumes per ms (15 % of the bath inflow; porous faces 164–183). `tensorA` at the same porous state
  (25.5 and 30 ms) has no such outflow (0–1 face): the gap side has 2.4 × more physical time in (b) (bath feed through the
  free faces ~1,800 against ~1,300 cell volumes). Hypothesis, not tested: the narrow pockets near the bath fill first once
  the yarn rows beside them pass S_eq, as expected for gaps behind the front. The free-cell α overshoot episodes (1.013–1.017)
  sit in the same band (x 0.33–0.61, y 0.52–0.58 mm).
- **B2, the time scaling, holds:** front of (b) at t against (a) at 0.4245·t (interpolated) within 0.028 mm for every write
  1–60 ms; arrival times of the front, 0.4245·t_b / t_a = 0.996–1.005 from y 1.3 mm (0.91–1.10 below, rows at 20 µm against
  writes 0.5 ms apart); fits of (b) over (a)'s windows ÷ 0.4245: k_b / k_a = 0.6552 / 0.6478 / 0.6501 (√0.4245 = 0.6515,
  within 0.6 %), same offset c within 0.007 mm; porous water ratio 1.046 / 1.010 / 1.002 / 0.997 at 1 / 5 / 20 / 60 ms;
  crossing yarns 6 and 7 S within 0.003 from 10 ms. **The porous part is a pure time rescaling of (a)**: at fixed pc0 and
  anisotropy ratio the gaps and the porous/free coupling do not change the yarn wicking; the gaps do not scale (gap water
  of (b) 2.5 × (a)'s at the scaled time at 60 ms).
- **Scoring.** A1 pass. **A2 fails** (12.97 < 14.0 mm/√s, −10 % instead of +3 to +15 %). A3: yarn 6 at 5 ms 0.890 > 0.85
  fails, yarn 7 at 10 ms 0.450 ≤ 0.50 passes. A4 pass (296 at 1 ms; the gaps then keep ~2 × job 3068's water). A5: dt
  pass (2.37e-7 at 10–20 ms, 5 % below the range), cost fails (19.6 h; 0.61 s per step against 0.425 for job 3068; the
  laptop smoke tests showed no per-step difference, so likely the node load, not checked). B1 pass (α 1.017 ≤ 1.02, in
  free cells). **B2 passes.** B3 fails as written (8.20 below 9.1–10.8 mm/√s, a consequence of A2: 0.652 × 12.97 = 8.45);
  closed end not reached, passes. B4: dt pass, cost fails (17.4 h; 0.63 s per step, as `tensorA`).
- **Lucas–Washburn check (2026-11-10, `compareTensor.npz` of the three copies; scratch script):** the uptake (water above the
  bath plane, yarns + gaps, per fabric cross-section 1.82 × 0.28 mm²) grows as √t with a constant coefficient over 2–30 ms:
  per window (2–5 / 5–10 / 10–15 / 15–20 / 20–25 / 25–30 ms) job 3068 2.38 / 2.32 / 2.37 / 2.36 / 2.37 / 2.37 mm/√s, `tensorA`
  2.19 / 2.02 / 2.13 / 2.12 / 2.12 / 2.13, `tensorB` 1.30–1.49 over 2–60 ms (rising from 40 ms with the gap water). The front
  (highest y-yarn cell at S > 0.1, from the bath plane) follows h² = k²(t + t0) within one cell row (rms 23 / 36 / 30 µm):
  k 15.0 / 13.6 / 9.0 mm/√s, t0 1.5 / 2.4 / 4.3 ms (the initial wet rows); a power law without the time origin gives exponents
  0.40–0.43 only because of that offset. Per-window front coefficients scatter (job 3068 12.6–15.0, `tensorA` 8.4–14.2): the
  front is one cell on 20 µm rows and jumps at the crossing yarns (0.67 mm period), so the front coefficient needs windows of
  ≥ 10 ms; the uptake coefficient is the robust one. Gravity is negligible at these heights (ρgh ≈ 25 Pa against kPa).
- **Reading.** A2's failure line: the crossing-yarn sink does not explain REV/1D 0.80 on its own. The crossing yarns do
  take less water with Kperp across (A3 partly, 0.87–0.89 ×), but the y-yarns hold less too (0.90–0.94 ×) and their front
  is slower although K_yy along them is unchanged and every bath face is a y-yarn face at Kpar. Candidates, not tested:
  (1) in job 3068 the crossing yarns (45 % of the porous cells, isotropic 1e-11) also carry water along y between y-yarn
  segments; in `tensorA` their K_yy is Kperp; (2) the crimp staircase: a y-yarn steps in z through z-faces at Kperp. Cheap
  test without a solver run: the saturated single-phase Darcy conductance along y of the porous cells (scipy, 78,489
  cells) for scalar K, `tensorA`'s K, and two variants (crossing yarns K_yy = Kpar; y-yarns K_zz = Kpar). The weave factor
  (REV front ÷ 1D front along the yarn axis) depends on the anisotropy: 0.80 isotropic, 0.72 at Kpar/Kperp 4.55.

`horizontal` (written before the smoke test; **the case is on hold**, see "Horizontal: smoke test failed" below):
- H1 stability: no stopGuard to 5 ms; α ≤ 1.02; free |U| ≤ 3 m/s at the writes from 0.5 ms (study 2d S9, closed yarns,
  the same direction: early peaks 8 m/s); |imbalance| ≤ 1e-16 m³; water out through `top` ≤ 10 cell volumes.
- H2 yarns: mean porous S ≥ 0.9 by 2 ms and ≥ 0.97 by 5 ms (D ≈ K·pc0/(μ·ε) ≈ 1e-4 m²/s: 150 µm in ~0.2 ms; fed through
  the crests and the gap water).
- H3 gaps: at 5 ms the free box cells ≥ 50 % water in every z layer up to mid-thickness (z ≤ 0.07 mm), connected to the
  bath; the layers above the yarn crests (z ≥ 0.18 mm) < 20 % (S9 with closed yarns: ≥ 91 % up to z 0.14 mm by 0.7 ms,
  top at 0.18 mm). **Fails if the free box cells above the first box layer hold < 20 % water at 5 ms**: the yarn suction
  would then empty even gaps fed by the bath over their whole area.
- H4 uptake (water above the bath surface) at 5 ms 120–200 g/m² (yarns full: 65 g/m²; all free box cells full: +152).

### Cross-check: `anisoA`, `anisoA_mu100` (anisoImpesFoam, set up 2026-11-09; a cross-check only, decided with the user)

The yarns of `tensorA` alone (plan item 5, yarn-only REV against the hybrid), stock anisoImpesFoam of porousMultiphaseFoam
(laptop: `30adb89`). `Allpre` builds `tensorA`'s mesh and fields, keeps the yarn cells (`topoSet` eps ≤ 0.99, `subsetMesh`),
and `tools/toAnisoImpes.py` writes `0/Sb` (`tensorA`'s initial saturation), `constant/K` (its tensor), the BCs. 78,489 cells
(= `tensorA`'s yarn cells), patches: `inlet` 330 faces (the bath: Sb 0.99, air pressure p = pc(0.99) = 675.7 Pa so the water is
at 0 Pa as in `tensorA`, no air through it), `outlet` 329 faces (the yarn ends at y 3.0 mm: air at 0 Pa, no water out),
`sideA`/`sideB` cyclic, `yarnSurface` 39,115 faces (`tensorA`'s yarn/gap faces) as `symmetry` (zero flux without gravity).
Differences from `tensorA` by construction: no gaps (no gap water, no venting of the yarns' air into the gaps: the air
leaves through the yarn ends, the crossing yarns through their contacts), **no gravity** (anisoImpesFoam's gravity-aware wall
BC fails on OpenFOAM 9; ρgL ≈ 26 Pa against pc0 5000 Pa, ~1 %), the outlet open to air (closed in `tensorA`), Coats dt from
the full face tensor (Kpar on every face: dt 1.26e-7 s, half of `tensorA`'s). `anisoA_mu100`: `anisoA` with μ_air 1.76e-7
(÷100): how much the venting route matters. `decomposePar -constant` (K lives in `constant/`).
Laptop checks: checkMesh OK; smoke test 50 µs on 4 cores (403 steps, 0.25 s per step): Sb in [0.002, 0.99], water +124 cell
volumes, y-yarn front 0.271 → 0.311 mm above the bath. 30 ms ≈ 238,000 steps: ~16 h on the laptop, so mini03 (4 cores each).
`anisoA_mu100` smoke test (50 µs, 4 cores): 918 steps, dt 5.3–6.0e-8 s (the freer air raises the capillary part of the
Coats number: ÷2.2 against `anisoA`), 0.235 s per step, Sb in [0.002, 0.99]; water +133 cell volumes (`anisoA` +124), the
same front row. 30 ms ≈ 545,000 steps: ~36 h on the laptop, ~15 h on 4 mini03 cores (estimate; within the 72 h limit).
**Solver:** porousMultiphaseFoam fork, branch `of9-port`, **`c6e6578`** (2026-11-09, user). anisoImpesFoam had not compiled since
`65ea0f9` (2026-09-22): its `SEqn.H` is a symlink to impesFoam's, which gained the opt-in fixedSb clamp, declared only in
impesFoam's `createFields.H` (mini03 build failed on it). `c6e6578` declares the three clamp variables in anisoImpesFoam's
`createFields.H`, constant and inactive. Regression (laptop, 2026-11-09): the `anisoA` 50 µs smoke test with the rebuilt binary
= with the 2026-09-16 binary (the one of check 4, kept as `anisoImpesFoam_0916`): same 403 steps and deltaT sequence, `Sb`, `p`,
`Ua`, `Ub`, `phi` byte-identical at both writes. mini03 had no anisoImpesFoam: built there from `c6e6578`.

Predictions (before the runs; `tensorA` = job 3107):
- X1: both reach 30 ms, Sb in [0.002, 0.99] (impesFoam gives NaN above Sbmax: a NaN is a failure).
- X2 front: `anisoA`'s y-yarn front fit (2–20 ms, free offset) within −3 to +6 % of `tensorA`'s (impesFoam ahead by 1.8 % in
  the 1D twins and 2.5 % in check 4; no gravity, up to +1 %; the missing gap water costs 1–2 rows early, mostly in the offset).
- X3 water: `anisoA`'s yarn water below `tensorA`'s by 2,000–3,500 cell volumes at 1–2 ms (`tensorA`'s yarns also take part
  of the initial gap column, 4,715 cell volumes, which `anisoA` does not have), the ratio rising to 0.95–1.08 by 10–20 ms
  (impesFoam holds 4–9 % more water in the twins).
- X4 venting: `anisoA_mu100` within +0 to +3 % of `anisoA` in front, +0 to +5 % in yarn water (1D: the air back-pressure
  cost ~2.5 % of the uptake); more than 5 %: the yarns' trapped or slowly vented air matters once the gaps are gone.
- **Result `anisoA` (job 3109, analysed 2026-11-10; copy `~/PDM_results/REV_pipeline_anisoA`; `tools/compareAniso.py`):**
  30 ms, 45,648 s on 4 cores (12.7 h; `tensorA` 19.6 h on 8: ~3 × fewer core-hours, not 10 ×), dt 1.25e-7 s (half of
  `tensorA`'s, full-tensor Coats as expected), Sb in [0.002, 0.99], no NaN: **X1 passes.** Front behind `tensorA` at every write
  (−0.06 / −0.06 / −0.12 / −0.04 / −0.10 / −0.14 mm at 1 / 2 / 5 / 10 / 20 / 30 ms); fits 13.33 / 12.51 / 12.68 mm/√s over 2–10 /
  2–20 / 2–25 ms (−1.0 / −3.5 / −1.0 %): **X2 fails as written** (2–20 ms −3.5 % against −3 to +6 %; the other windows inside),
  and the sign is the opposite of the 1D twins (impesFoam ahead there). Yarn water below `tensorA` by 788 / 998 cell volumes at
  1 / 2 ms (predicted 2,000–3,500) and by 1,311 / 1,695 at 10 / 30 ms, ratio 0.84 → 0.91 / 0.92 / 0.93 at 1 → 10 / 20 / 30 ms
  (predicted 0.95–1.08 by 10–20 ms): **X3 fails.** Row-mean S lower than `tensorA` from the second 0.2 mm above the bath at every
  time (10 ms: 0.907 / 0.879 / 0.801 against 0.960 / 0.932 / 0.836 at y 0.54 / 0.74 / 0.94 mm; 30 ms: 0.942 against 0.981 at
  0.54 mm); crossing yarns 6 and 7 wet later (yarn 6 S 0.884 against 0.943 at 10 ms). Candidates, not tested: (1) the air of
  the yarns has no lateral exit in `anisoA` (only the yarn ends at y 3.0 mm and the crossing-yarn contacts; in `tensorA` it
  leaves into the gaps through 39,115 yarn/gap faces), so near-saturated rows near the bath keep air; `anisoA_mu100` (X4)
  tests it; (2) the hybrid's yarns also take water from the gaps (the initial column, and the bath water entering through
  the few open free bath faces: 47–52 cell volumes per ms against 349–378 through the yarn faces at 26–30 ms, ~12 %).
  X4 waits for `anisoA_mu100` (job 3110).
- **Result `anisoA_mu100` (job 3110, analysed 2026-11-10; copy `~/PDM_results/REV_pipeline_anisoA_mu100`):** 30 ms, Sb in
  [0.002, 0.99]; dt 5.4e-8 s (÷2.3 against `anisoA`, the freer air raises the Coats capillary term), 81,329 s on 4 cores (22.6 h,
  90 core-hours; `anisoA` 51, `tensorA` 157). Against `anisoA`: front fits −0.1 / +1.4 / +0.7 % (2–10 / 2–20 / 2–25 ms), yarn
  water +4.8 / +6.9 / +8.7 / +9.9 / +7.5 / +5.5 / +4.8 % at 0.5 / 1 / 2 / 5 / 10 / 20 / 30 ms: **X4 passes for the front, fails
  for the water** (above +5 % from 1 to 20 ms). Against `tensorA`: yarn water 0.88 / 0.93 / 0.97 / 0.976 / 0.975 / 0.974 at 0.5 /
  2 / 5 / 10 / 20 / 30 ms, front fits −1.1 / −2.3 / −0.3 % (X2 passes), row-mean S near the bath now as `tensorA` (10 ms, y 0.54 /
  0.74 / 0.94 mm: 0.968 / 0.939 / 0.834 against 0.960 / 0.932 / 0.836; `anisoA` 0.907 / 0.879 / 0.801). **Reading:** `anisoA`'s
  deficit near the bath is air that cannot leave the yarns sideways; with the air nearly free the yarn-only model gives
  `tensorA`'s yarn water within 2.5 % from 5 ms and its front within 2.3 %. The early deficit (0.88–0.93 to 2 ms) is the initial
  gap column that `tensorA`'s yarns absorb. So in the hybrid the gaps act for the yarns mainly as an air vent (they hold little
  water at the bath, J); a yarn-only model needs a vent, and freeing the air in anisoImpesFoam costs 2.3 × the steps (not
  cheaper than the hybrid per core-hour: 90 against 157 for the same 30 ms, the hybrid also carrying the gaps).
- Reading: X2 and X3 hold = the REV front is set by the yarn network, and anisoImpesFoam (yarn-only, ~10× cheaper) can
  carry the weave and density variants. X2 fails with X4 small = the hybrid's gaps or bath change the front: not a
  substitute. X4 large = a yarn-only model needs a vent (a Richards solver with a tensor K, or a venting boundary).

### Effective conductance of the yarn network (`tools/conductance.py`, 2026-11-10)
Question: is the weave factor w a geometric property of the yarn network, so that a linear solve on the REV mesh (seconds)
could give it for any weave, density or anisotropy instead of a REV run? Saturated single-phase Darcy flow through the
yarn cells only (gaps dry, as in the fabric-scale Richards model), two-point fluxes with the harmonic mean of the normal K
components (as the solver), periodic in x and y with a mean pressure drop per period along y; K_eff per cross-section of the
fabric box, w_sat = K_eff/(φ_y·Kpar). K variants from the yarn axes: `scalar` (Kpar everywhere, job 3068), `tensor` (Kpar
along the yarn, Kperp across, `tensorA`), `tensor_crossKyy` (crossing yarns K_yy = Kpar: their conduit along y restored),
`tensor_yarnKzz` (y-yarns K_zz = Kpar: the crimp staircase without its penalty), `*_yonly` (crossing yarns impermeable).
Runs to compare with (h² fit and uptake coefficient, both measures agree within 1 %): w_run 0.70 (job 3068), 0.56 (`tensorA`),
ratio 0.80.
**Predictions (written before computing):**
- C1: `scalar` w_sat between 0.6 and 0.95 (the saturated network has no sink and no lagging crossing yarns, so ≥ w_run).
- C2: `tensor`/`scalar` between 0.75 and 0.90; within ±0.05 of 0.80 = the geometry alone explains the slower front of
  `tensorA`, and the conductance can stand in for REV runs for the anisotropy dependence of w.
- C3: the crossing yarns carry 20–40 % of the flux in `scalar`, under 10 % in `tensor`.
- C4: restoring the crossing yarns' K_yy recovers more of the `scalar` value than restoring the y-yarns' K_zz.
**Result (2026-11-10, job 3068's mesh = `tensorA`'s, 28 s for the six variants; solver checked first on synthetic cases:
uniform, rows in series, columns in parallel, a detached blob: exact):** yarn cells 78,489 (43,410 along y, 35,079 crossing),
φ_y 0.4632, one connected group spanning the period, the same flux through every plane to 1e-12.

| Variant | K_eff [m²] | w_sat | / `scalar` | flux share: along y / crossing / mixed faces |
|---|---|---|---|---|
| `scalar` | 2.74e-12 | 0.591 | 1 | 0.841 / 0.154 / 0.005 |
| `tensor` | 2.14e-12 | 0.461 | 0.780 | 0.921 / 0.075 / 0.004 |
| `tensor_crossKyy` | 2.25e-12 | 0.486 | 0.821 | 0.882 / 0.110 / 0.007 |
| `tensor_yarnKzz` | 2.47e-12 | 0.533 | 0.901 | 0.925 / 0.071 / 0.003 |
| `scalar_yonly` | 2.29e-12 | 0.493 | 0.834 | 1 / 0 / 0 |
| `tensor_yonly` | 1.93e-12 | 0.417 | 0.705 | 1 / 0 / 0 |

- **C1 fails:** w_sat 0.59 is below the runs' 0.70 (job 3068; the saturated network is 15–20 % less conductive than the wicking
  rate implies). Cause not known; candidates, not tested: the bath also feeds the yarn flanks through the gap water near the
  bath (8–12 % of the inflow in the runs), the unsaturated network is not the saturated one scaled by kr.
- **C2 passes:** `tensor`/`scalar` 0.780 against 0.81–0.82 from the runs (h² fit 0.816, offset fit 2–20 ms 0.807, uptake 0.807):
  the geometry of the saturated network reproduces the anisotropy effect within 0.04.
- **C3 half:** the crossing yarns carry 15 % of the flux in `scalar` (predicted 20–40 %), 7.5 % in `tensor` (under 10 %).
- **C4 fails:** restoring the y-yarns' K_zz recovers 55 % of the gap between `tensor` and `scalar`, the crossing yarns' K_yy 19 %.
  Without the crossing yarns the anisotropy still costs 15.5 % (`tensor_yonly`/`scalar_yonly` 0.845): most of the drop is inside
  the y-yarns, where the crimp makes the flow step in z through faces at Kperp. That penalty may partly be a representation
  effect of the axis-aligned K on the staircase (the real fibres follow the crimp, crimp angle ~11°); not quantified.
- **Reading:** the conductance reproduces ratios (the anisotropy effect), not the absolute w. Use: w of a new geometry =
  w_run of a reference × the ratio of the conductances; the twill run tests that across geometries.

### Weave test: twill 1/3 (`twillA`, set up 2026-11-10, job 3113)
Question (user, 2026-11-10): does the weave alone change the REV result noticeably? If not, w is close to one number for
these yarns and densities, and the upscaling strategy changes. `twillA` = `tensorA` with one change, the STL: twill 1/3 from
`geometry/funge.py` (same yarns, densities 22 / 15 per cm, v 0.4, r_f 0.5); the same construction of the mid-gap bath (the
`inspect_stl.py` box moved by half a weft spacing along y), K diagonal in the yarn axes (Kpar 1e-11, Kperp 2.2e-12), 20 ms,
compared with `tensorA` over the same windows.
- **First STL (generated by the user 2026-11-10 with the original twill block of `funge.py`): not periodic.** Built in a
  scratch copy: box z −0.083–0.231 mm (0.314 mm, PW 0.282: the cubic spline through the 1/3 pattern dips below the floats),
  91 × 133 × 16 box cells (dz 19.6 µm) + 3 + 3 padding layers = 266,266 cells, 79,298 porous, checkMesh OK, yarn volume
  0.623 mm³ (PW 0.633). Periodicity (`geometry/stl_periodicity.py`: STL vertices within 150 µm of an x or y plane of the box,
  moved by one period, distance to the STL surface): max 15.1 µm (weft 7), 11.9 (wefts 5, 9), 10.6–11.6 (warps 0, 2, 4),
  1.6–4.4 µm for warps 1, 3 and wefts 6, 8; 4.6 / 2.0 % of those vertices above 10 µm at the x / y planes. Plain weave, same
  check: max 0.7 µm (facet error).
- **Cause:** the twill node lists ran over −1 to 5 spacings (1.5 periods of the 4-spacing pattern) with repeat vectors of 5
  spacings, so the yarn ends shape the cubic spline inside the box. Centreline check (scipy cubic splines of the node
  heights against the infinite pattern, inside the box): 4–17 µm off, depending on the end condition.
- **Fix (2026-11-10, `geometry/funge.py`):** the twill block builds its nodes from the 1/3 pattern over −4 to 8 spacings (3
  whole periods), repeat vectors 13 spacings; the same check gives ≤ 0.33 µm (natural and not-a-knot ends), 0 (periodic
  ends). The block now tests the function argument `weave` like the other blocks. The basket (BW) block has the same
  1.5-period node lists (not changed). The defect (up to 0.75 cell where the yarn cells on both sides of the cyclic planes
  should line up) has an effect not quantified against an expected difference of a few %, hence the regeneration.
- **Regenerated STL (user, 2026-11-10, replaces the first one in `geometry/Textiles/`):** 10 closed bodies, yarns twice as long
  (only the part in the box is used). Periodic: max 0.55 µm at the x planes, 0.06 µm at the y planes (plain weave 0.69 / 0.27
  µm). Box (`inspect_stl.py` → `rev_domain_TW.json`; `rev_domain_TW_midbath.json` with job 3068's y shift): z −0.0804–0.2272
  mm (0.3075 mm; first STL 0.314, PW 0.282), the same z range inside the box as over the whole STL (the yarn ends do not set
  it). Mesh (`Allpre`, 33 s): 91 × 133 × (3 + 15 + 3) = 254,163 cells of 20.0 × 20.05 × 20.5 µm, 75,936 porous (0.624 mm³; PW
  78,489 cells, 0.633 mm³), 178,227 free, inlet 1,365 faces (322 porous, 1,043 free; PW 330 + 944), checkMesh OK; crossing
  yarn 5 outside the box as in job 3068.
- **Conductance (`tools/conductance.py`, 19 s):** φ_y 0.418 (PW 0.463); w_sat `scalar` 0.581 (0.591), `tensor` 0.498 (0.461):
  twill/plain 1.080 with the tensor K, 0.983 with the scalar K; `tensor`/`scalar` 0.857 (PW 0.780: longer floats, fewer z-steps
  at Kperp in the y-yarns, see C4); the crossing yarns carry 4.1 % of the flux (PW 7.5 %). The first STL gave the same w_sat
  within 0.001 (its defect sat at the planes only).

**Predictions (written 2026-11-10, before the run).** Reference `tensorA` (job 3107: same K, bath construction and initial
state; values at 1 / 5 / 10 / 20 ms: front 1.005 / 1.486 / 1.847 / 2.409 mm, fit 2–20 ms 12.97 mm/√s, h² fit k 13.6 mm/√s;
uptake per fabric width (water above the bath plane, yarns + gaps, ÷ 1.818 mm) per window 0.619 / 0.574 / 0.601 / 0.599
mm²/√s over 2–5 / 5–10 / 10–15 / 15–20 ms; crossing yarn 6 S 0.890 at 5 ms, yarn 7 0.450 at 10 ms, yarn 8 0.255 at 20 ms;
gap water 296 cell volumes at 1 ms, 115–214 after). Ratio method of the conductance section: w_twill = w_tensorA × 1.080,
front ×√1.080 = 1.039, uptake per width × 0.985 (yarn volume per fabric area) × 1.039 = 1.024.
- T1 stability: no stopGuard to 20 ms; α ≤ 1.02; free |U| ≤ 3 m/s at the writes from 2 ms; |imbalance| ≤ 1e-16 m³; lost
  through top/bottom ≤ 20 cell volumes (`tensorA` 7.4 by 30 ms).
- T2 front: fit 2–20 ms 13.2–13.8 mm/√s (ratio 1.02–1.06), h² fit k 13.9–14.4 mm/√s; front at 20 ms 2.43–2.52 mm; closed
  end (2.99 mm) not reached.
- T3 uptake per width: ratio to `tensorA` 1.00–1.05 in each window 5–10, 10–15, 15–20 ms.
- T4 crossing yarns: yarn 6 S at 5 ms 0.80–0.95, yarn 7 at 10 ms 0.35–0.60, yarn 8 at 20 ms 0.15–0.40.
- T5 gaps: drained by 2 ms (gap water at 1 ms 150–1,500 cell volumes, 50–500 after); first fabric row ≤ 50 of the 1,043
  free cells water (the J cut-off; `tensorA` 19 of 944).
- T6 dt 2.3–2.8e-7 s at the Coats limit (cells within 2 % of the plain mesh, same K); 20 ms in 10–15 h on 8 cores (254k
  cells, +5 %; `tensorA` 0.61 s per step under load, job 3068 0.425).
**Reading.** T2 and T3 inside their ranges: the saturated conductance carries the weave effect across geometries (so far
tested on the anisotropy only, C2), so w of another weave of these yarns comes from a linear solve in seconds and REV runs
serve as checks; and the weave changes w by ~8 % here (front +4 %, uptake +2 %), small against the scatter of repeated
strip tests (Parada 2018), so for these yarns and densities the weave is a second-order input. Front or uptake ratio
outside the ranges by more than their width: the weave also acts through what the saturated network leaves out
(crossing-yarn sinks, gap water, air venting), and w needs a REV run per weave.
- **Smoke test (laptop, scratch copy, 4 cores, 60 steps, after the predictions):** J, L and T active (precompile log); dt at
  the Coats limit from step 30, 2.71e-7 s (CFL 0.499; dSmax limit 1.28e-6 s, capillary waves 1.51e-6 s; `tensorA` 2.74e-7);
  α in [−4.9e-19, 1.0006]; imbalance −2.9e-21 m³; 1.54 s per step on 4 cores.

### Gap contact angle and the f256 yarn (`thetaA_t0/t30/t60`, `f256_vf050`, set up 2026-12-15)
**Questions (user, 2026-12-15).** (1) The gaps meet wet yarn, where the apparent angle is lower than the dry fibre angle (Cassie
on wet yarn ~35–55°, 0° if a film covers the fibre tops; the dry angle stays in pc(S)): does the REV run at a low θ0, and how much
does θ0 move the gap water and the uptake? (2) How does the REV behave with a yarn set from the pore-morphology pipeline
(`../parametrization/poreMorphology`) and Gebart, instead of the setup values?

**Before (2026-12-15).** Slit (`../verification/slit_theta/`, 2D, 8-cell gap, 2 ms): H holds at 0° and 50° (porous K 1e-20 walls =
real walls within 1.3 %, no film running ahead), the K 1e-11 walls' gap rise h² follows cos θ. Cut REV, 1 ms (laptop scratch, not
kept: `vertical` cut at y 1.496 mm, 105,560 cells, 4 cores, θ0 60 / 50 / 0°): no stopGuard, α in [−1e-19, 1.0001], budget closed,
median dt 2.55–2.67e-7 s; free max |U| at the writes after 0.2 ms 1.5–3.5 / 3.0–4.9 / 3.0–10.1 m/s (0°: 8–10 m/s while the gaps fill
at 0.2–0.5 ms, falling to 3.0 m/s at 1 ms; same mirror sites around crossing yarn 6 in the three, partly filled free cells next to
yarn); bath inflow ×1 / 2.7 / 8.8, gap water 1,992 / 3,295 / 7,324 cell volumes, yarn water gained ×1 / 1.13 / 1.81, gap water top
0.544 / 0.544 / 0.724 mm (still rising at 0.2 mm per ms), y-yarn front 1.005 / 1.005 / 1.045 mm, padding cells with water 0 / 0 /
100 (from 0.7 ms). One fit of 1D Richards (scratch, g = 0, air at 0 Pa, Brooks–Corey n 3, the solver's VG with Se = S/0.999, 10 µm
cells): along a y-yarn (Kpar) the f256 set gives front ×0.336 and uptake ×0.385 of the template yarn (`tensorB`'s set: ×0.652 =
√0.4245, as measured in B2).

**Cases** (all = `vertical`: `tensorA`'s K, N2c bath, Brooks–Corey n 3; 8 cores each; no run of `vertical` exists, `tensorA` has the J
bath, so `thetaA_t60` is the reference of both questions):
- `thetaA_t0`, `thetaA_t30`, `thetaA_t60`: only `theta0` differs (0 / 30 / 60°); 20 ms, writes every 0.5 ms.
- `f256_vf050` (user's choices 2026-12-15: the f256 fibres at the REV's porosity 0.5 rather than Maier's vf 0.14, kr and θ0 as the
  template): Van Genuchten pc0 6640 Pa, m 0.6557 (`f256_vf050_relax`: R 4.25 µm, vf 0.5, relax packing, 200 REVs, fit n 2.904); K
  from Gebart (hex) for those fibres, Kpar 1.363e-12, Kperp 2.955e-13 m² (`Allpre`: `--k-par`/`--k-perp`; ε stays 0.5); 60 ms,
  writes every 1 ms. The pore-morphology fit was made with PEG (σ 0.0412, θ 36°, Maier's liquid), the REV fluid is water: with
  water pc0 would scale by σcosθ (exact for pore morphology): 7,170 Pa at a fibre angle of 60°, 4,900 Pa at 70°. Taken as fitted
  (a test of the behaviour, not a water prediction). Against the template: pc 0.44× at S 0.1, equal at S 0.5, 1.5× at S 0.9, 2.3× at
  S 0.99; dry-end pc at S 0.002 173 kPa instead of 2.5 MPa.

**Predictions (written 2026-12-15, before the runs).**
- G1 stability: the four reach their end without stopGuard; α ≤ 1.02; |imbalance| ≤ 1e-16 m³; median dt at the Coats limit,
  2.5–2.9e-7 s for `thetaA_*` (0°: ≥ 2.2e-7 s).
- G2 air pump, free max |U| at the writes from 2 ms: `thetaA_t60` ≤ 3 m/s, `thetaA_t30` ≤ 6 m/s, `thetaA_t0` ≤ 10 m/s with the sites
  moving up with the gap water (crossing yarns 6, then 7). Fail (θ0 not usable in the REV): stopGuard, or > 20 m/s at three writes or
  more.
- G3 gap water connected to the bath (free box cells α > 0.5): top at 20 ms 0.70–0.84 mm for `thetaA_t60` (`N2c_full` 0.825 mm at 20
  ms, below the opening above crossing yarn 6 at 0.84 mm); `thetaA_t0` past 0.84 mm by 5 ms and ≥ 1.0 mm at 20 ms; `thetaA_t30` past
  0.84 mm by 20 ms (the least sure of the three).
- G4 order t0 > t30 > t60 at every write from 1 ms in bath inflow, gap water and yarn water; at 20 ms yarn water t0/t60 1.10–1.40 and
  t30/t60 1.03–1.20, total water above the bath plane t0/t60 1.3–3.0.
- G5 y-yarn front at 20 ms: t0 ahead of t60 by 0.04–0.30 mm, t30 between; `thetaA_t60` front fit 2–20 ms 13.2–14.5 mm/√s (`tensorA`,
  J bath, 12.97; N2c over J in the scalar pair `N2c_full`/job 3068: +4.7 %).
- G6 lost through top/bottom by 20 ms: `thetaA_t60` ≤ 5 % of the bath inflow (`N2c_full` 5.7 % at 30 ms), `thetaA_t0` ≤ 15 %.
- F1 `f256_vf050` against `thetaA_t60`: uptake per fabric width over 5–60 ms (√t fit) 0.30–0.45 × `thetaA_t60`'s over 2–20 ms (1D:
  0.385), front fit 0.28–0.40 × (1D: 0.336); front 1.4–2.0 mm at 60 ms, closed end not reached.
- F2 `f256_vf050` stability as G1, free |U| ≤ 3 m/s at the writes from 2 ms; median dt 6e-7 to 1.5e-6 s (Coats sum of a y-yarn cell
  ×0.135, steeper pc near saturation; dSmax ~1.3e-6 s and the capillary waves 1.5e-6 s cap it); 60 ms in 10–20 h on 8 cores.

**Reading.** G2 failing for 0° only: a film angle is not usable in the REV (the pump of partly filled cells next to yarn grows with
the gap pull), 30° is if it passes. G3–G4: the size of the θ0 effect on the uptake; t0/t60 ≥ 1.3 in water above the bath makes the
angle at the yarn surface an input to measure, as pc(S) and K. F1 inside its range: the 1D Richards ratio carries a change of the
yarn set into the REV, so the fabric-scale 1D model can take measured yarn sets with one weave factor; outside: the weave factor
depends on the yarn set and every set needs a REV run.
- **Run:** `thetaA_t30` only (user, 2026-12-15: one run, the angle whose outcome is least predictable; `thetaA_t60` next if its gap
  water passes crossing yarn 6, for the uptake ratio): job 2022 on mini01 (8 cores, 16G; mini01 runs `4bb5d2e` since 2026-11-06),
  submitted 2026-12-15 next to another user's two 16-core jobs; result below. **2026-12-16 (user): `f256_vf050` job 3290 on mini03
  and `thetaA_t60` job 2023 on mini01, 8 cores each** (predictions P1–P9 below). `thetaA_t0` built, not submitted.
- **Smoke tests (laptop, scratch copies of `thetaA_t0` and `f256_vf050`, 4 cores, installed `4bb5d2e`, after the predictions):**
  `Allpre` as the template (242,060 cells, porous 78,489, free 163,571, `bathWall` 182 faces, Mesh OK; `f256_vf050`: K given
  1.363e-12 / 2.955e-13, ratio 4.61); L active, all 39,115 porous/free faces Darcy faces (both). `thetaA_t0` 10 µs, 50 steps: dt
  2.66e-7 s at the Coats limit (dSmax 1.15e-6, capillary waves 1.49e-6), α in [−3e-19, 1.002], free max |U| 3.2 m/s,
  imbalance 2e-24 m³, 1.57 s per step. `f256_vf050` 30 µs, 43 steps: dt 1.40e-6 s at the capillary-wave limit (Coats 2.35e-6,
  dSmax 3.0e-6), α in [−4e-19, 1.0000], free max |U| 2.2 m/s, imbalance 2e-24 m³, 1.73 s per step (60 ms ≈ 43,000 steps).

- **Result `thetaA_t30` (job 2022, mini01, 8 cores, 10.0 h; fetched to `~/PDM_results/REV_pipeline_thetaA_t30`, includes repointed,
  0/C and 0/V written; analysed 2026-12-16 with `tools/check.py`, `../verification/study2d_gapRise/connected.py`,
  `tools/comparison/revcompare.py`, against `N2c_full` (60°, scalar K, N2c bath, same mesh) and `tensorA` (60°, same K, J bath);
  no `thetaA_t60` run):**
  - Run: 20 ms, no stopGuard; α in [−8e-20, 1.0001]; imbalance ≤ 1.7e-17 m³; dt at the Coats limit (mean per 2 ms 2.34–2.77e-7 s).
  - Velocities: free max |U| at the writes 7.5 / 4.5 m/s at 0.5 / 1 ms, 1.6–3.7 m/s from 1.5 ms; implied by the log (all cells, every
    100th step) 10.6 m/s at 0–2 ms, 4.4–5.7 m/s after. From 2.5 ms the fastest free cell sits in the padding (z −0.121 / +0.262
    mm, y 0.34–0.94 mm): the water leaving through top/bottom, not a pump site at a yarn corner.
  - **Leak: the padding floods and pours out through the open top/bottom faces.** Lost 0.3 / 1.8 / 12.9 / 48 / 67 / 85 % of the
    bath inflow by 2 / 3 / 5 / 7.5 / 10 / 20 ms (`N2c_full` 0.6 / 0.4 / 0.5 / 0.7 / 0.8 / 3.0 %); from 10 ms ~97 % of the inflow
    leaves again (bath in ~10,000 cell volumes per 0.5 ms, ~9,700 out), half through each face. Padding cells with water 91 at
    1.5 ms, 4,970 at 5 ms, ~10,900 from 10 ms: all three padding layers on both sides, over the whole width, from the bath plane
    to y 0.78 mm. The water leaves as a body of water (88–94 % of the outgoing water through faces whose cell has α > 0.5; cell p
    −40 to −55 Pa against the faces' 0 Pa), y 0.33–0.9 mm; air crosses the same faces at ±1.4–1.7e-7 m³/s. Not known: what drives
    the water out against that pressure difference (an open face carries no meniscus: α `inletOutlet` is zeroGradient on outflow).
    `B_full` (study 2e) lost 86 % the same way (padding filled from the bath beneath it); here the padding is fed from the fabric
    box, with the bath faces under it closed.
  - Gaps: connected water top 0.664 / 0.825 / 0.885 / 0.945 / 0.965 / 0.965 mm at 1 / 2 / 5 / 10 / 15 / 20 ms (`N2c_full` 0.383 /
    0.383 / 0.444 / 0.544 / 0.805 / 0.825), rows ≥ 50 % connected water up to 0.845 mm from 15 ms: past the opening above crossing
    yarn 6 (0.84 mm) by 5 ms, then stopped below crossing yarn 7 (1.16 mm) from 10 ms; isolated pockets up to 1.51 mm. Gap water in
    the box per fabric width 0.073 mm² at 20 ms, flat from 10 ms (`N2c_full` 0.026, `tensorA` 0.0008).
  - Yarns: yarn water per width 0.111 at 20 ms (`N2c_full` 0.106 (scalar K), `tensorA` 0.088: ×1.26); h_eq fit 2–20 ms a 11.07
    mm/√s, b 0.13 mm, n 0.51 (`N2c_full` 11.30 / 0.02 / 0.56, `tensorA` 9.01 / 0.07 / 0.51); y-yarn front 2.649 mm at 20 ms.
    Not attributable to θ0: the flooded padding wets the fabric's outer faces near the bath, and no `thetaA_t60` twin exists.
  - Scoring: G1 passes (20 ms, α, imbalance, dt). G2 passes (≤ 3.7 m/s at the writes from 2 ms, ≤ 6). G3 passes (past 0.84 mm by 5
    ms). G4, G5 not scorable (no `thetaA_t60`). G6 fails (85 % lost against ≤ 15 % for 0°, ≤ 5 % for 60°).
  - Reading: at 30° the pump stays below the 60° level of job 3058 / `Bbox_full`; the limit is the boundary: the 60 µm padding with
    open faces cannot hold the water that a 30° angle draws along the fabric surface. The θ0 effect on the uptake is not measured by
    this run.
- **Predictions for `thetaA_t60` and `f256_vf050` (written 2026-12-16, before the runs; after the `thetaA_t30` result).** G1–G6
  and F1–F2 above stay as written; these add numbers. References: `tensorA` (same K, J bath), the scalar pair job 3068 (J) /
  `N2c_full` (N2c), whose yarn-water ratio N2c/J is 1.047 / 1.060 / 1.082 at 5 / 10 / 20 ms and h_eq rate ratio (2–20 ms) 1.114
  (`revcompare.py`: `up_yarn`, `up_gap`, `w_pad`, `h_eq`, per fabric width; `uptake` includes the padding water).
  - **`thetaA_t60`** (`tensorA` on the N2c bath):
    - P1 run: 20 ms, no stopGuard; α ≤ 1.02; dt 2.5–2.9e-7 s at the Coats limit; ~10–14 h on 8 cores (`thetaA_t30` 10.0 h on mini01).
    - P2 velocities: free max |U| at the writes ≤ 3 m/s from 2 ms (up to 15 m/s at 0.5–1 ms accepted: `N2c_full` 14.4 at 0.5 ms).
    - P3 leak: lost through top/bottom ≤ 5 % of the bath inflow at 20 ms (`N2c_full` 3.0 %); padding water ≤ 1 % of the water above
      the bath (`N2c_full` 0.3 %, `thetaA_t30` 21 %).
    - P4 yarns: `up_yarn` = `tensorA` × the scalar N2c/J ratio: 0.0485 / 0.0668 / 0.0950 mm² at 5 / 10 / 20 ms, within ±6 %; h_eq
      rate (fit 2–20 ms) 9.5–10.6 mm/√s (`tensorA` 9.01 × 1.114 = 10.0).
    - P5 gaps: connected gap water top at 20 ms 0.75–0.84 mm (below the opening above crossing yarn 6, as `N2c_full` 0.825); `up_gap`
      0.015–0.045 mm² at 20 ms (`N2c_full` 0.026; the yarn flanks facing the gaps have Kperp here, so they drain the gaps more
      slowly: more rather than less).
    - P6 against `thetaA_t30` (G4, G5 scorable now): at 20 ms `up_yarn` t30/t60 1.05–1.30 (expected ~1.16 from P4), `up_gap`
      t30/t60 1.5–5 (0.073 against P5); connected gap top t30 − t60 ≥ +0.1 mm (0.965 against P5). The t30 values carry its leak.
  - **`f256_vf050`** (60 ms; Kpar ×0.136, pc 1.5× at S 0.9 and 2.3× at S 0.99; against `thetaA_t60`):
    - P7 run: 60 ms, no stopGuard; dt 1.2–1.5e-6 s at the capillary-wave limit after the start; ~6–9 h on 8 cores (~43,000 steps;
      `thetaA_t30` 0.49 s per step on mini01); free max |U| ≤ 3 m/s at the writes from 2 ms; lost through top/bottom ≤ 5 % of the
      bath inflow at 60 ms.
    - P8 yarns (F1 in `up_yarn` terms): h_eq rate fit 5–60 ms 0.30–0.45 × `thetaA_t60`'s 2–20 ms rate (1D Richards 0.385); y-yarn
      front 1.4–2.0 mm (absolute y) at 60 ms, closed end not reached.
    - P9 gaps, the yarn's effect on the gap water (the least sure; two effects of opposite sign): the yarn water pressure near the
      bath is about −(qμ/K)·y, ×2.8 more negative than the template's at the same time (q ×0.385, K ×0.136), which drains gap
      menisci not fed by the bath lower (×0.35 the height); but the flank drain flux from a gap into the yarn scales with q (×0.385),
      so bath-fed gaps lose water more slowly. Prediction: the bath-fed connected water reaches the same geometric stop as
      `thetaA_t60` (top 0.75–0.84 mm by 60 ms, within 0.1 mm of P5), `up_gap` at 20 ms 0.8–2 × `thetaA_t60`'s (the slow drain
      dominates in the bath-fed gaps); isolated gap water above 0.84 mm (α > 0.5) fewer than in `thetaA_t60` at equal times (its
      S_eq for the gaps is Se 0.9997–0.99996 against 0.996–0.9989).
  - **Reading:** P4 inside: the N2c/J ratio carries over from scalar to tensor K, so the bath effect on w is one number. P9: if the
    f256 gaps hold more water than the template's, the yarn acts on the bath-fed gaps through its flow (drain rate), not through
    its pc curve; if less, through the suction near the bath. Either way the yarn inputs, not only θ0, set the waterline gap
    water.
- **`f256_vf050_mualem` (set up 2026-12-16, user; `inputs/f256_vf050_mualem.json`): `f256_vf050` with the Mualem kr** (the library's
  Van Genuchten kr with the pc's m, 0.6557: the consistent pore-morphology pair of Maier et al. 2025) instead of Brooks-Corey n 3;
  everything else identical (`transportProperties` differs only in `relativePermeabilityModel`). Why: Parada's PET/PA profiles are
  flat behind a sharp front, while the template inputs give a diffuse profile (`tensorA`'s y-yarns at 20 ms: row-mean S 0.95 /
  0.76 / 0.41 at 1/4, 1/2, 3/4 of the S-0.1 front, = 1D Richards with the same inputs 0.91 / 0.74 / 0.47); in 1D Richards the
  kr law sets most of the shape (horizontal, self-similar; S at half the S-0.1 front / mean S behind it / front at S 0.5 over
  front at S 0.1): template 0.74 / 0.68 / 0.73, f256 pc + Brooks-Corey n 3 0.85 / 0.77 / 0.84, f256 pc + Mualem 0.91 / 0.84 /
  0.93 (Maier's m 0.77 with Mualem the same). Script in the 2026-12-16 session scratchpad (`frontShape.py`, `krRate.py`, not kept).
  Smoke test (laptop, 4 cores, 30 us, 48 steps): no stopGuard, kr model VanGenuchten selected, dt 1.08e-6 s at the Coats limit
  (`f256_vf050` 1.40e-6 at the capillary-wave limit), alpha porous [0.002, 0.996], free max |U| 2.2 m/s, budget closed
  (1.7e-24 m3); 1.82 s per step on 4 laptop cores. Not submitted (no free cores, 2026-12-16).
  **Predictions (2026-12-16, before the run; against `f256_vf050`, same times):**
    - P10 run: 60 ms without stopGuard; dt 0.9-1.3e-6 s (Coats or capillary-wave limit); ~6-10 h on 8 cores; free max |U| <= 3 m/s
      at the writes from 2 ms; lost through top/bottom <= 5 % of the bath inflow.
    - P11 rate: 1D Richards with the same K and pc gives Mualem / Brooks-Corey 0.81 in uptake and 0.74 in the S-0.1 front
      (Mualem conducts less at low S); predicted `up_yarn` ratio 0.75-0.87 from 10 ms, y-yarn S-0.1 front ratio 0.65-0.82.
    - P12 shape (the point of the run): the y-yarn row-mean profile sharper, S at half the S-0.1 front 0.86-0.95 (`f256_vf050`
      predicted 0.80-0.90), front at S 0.5 over front at S 0.1 >= 0.88 (`f256_vf050` 0.78-0.88), at every write from 10 ms; mean
      S behind the S-0.1 front 0.78-0.88 (`f256_vf050` 0.72-0.82).
  **Reading:** P12 inside = the REV keeps the 1D shape, so a sharp measured front (Parada) points to a Mualem-type kr, and the
  shape is a test of the yarn kr that weighing plus a front camera can give (mean S behind the front); P11 sets how much the kr
  law changes the rate itself, at fixed pc and K.
### Meniscus case: a tall, narrow REV in a container (`meniscus`, `meniscusA_t30`, set up 2026-12-16)

**Why (user, 2026-12-16):** every bath imposed as a boundary condition on the fabric leaked, sloshed or cut the gaps off
(J, N2c, study 2e, `thetaA_t30`): the outer meniscus of a dipped strip (on a vertical plate h = l_c sqrt(2(1 - sin theta)),
l_c = 2.7 mm: 1.4 mm at 60 deg, 2.7 mm at 30 deg) does not fit in 60 um of padding beside the fabric. Instead of imitating
the waterline, simulate it: a narrow strip of fabric, tall enough to reach above the outer meniscus, standing in a bath
inside a container wide enough to hold the meniscus. Question: the outer meniscus at the waterline, and whether the gap
water rises between the yarns above it.

**Set-up (template `cases/meniscus`, its `Allpre` header has the details):**
- Geometry: `geometry/Textiles/PW-22-15-0.4-0.5-tall.stl`, the plain weave of the vertical runs lengthened by one copy
  shifted by two weave periods (2.667 mm) with `geometry/tile_stl.py`: the warps are cut at y 3.1 mm and closed by a flat
  cap (original below, copy above), so no yarn is counted twice; 19 closed bodies, y -0.667 to 6.0 mm. Box
  `geometry/rev_domain_PWtall_meniscus.json`: one x period (2 warps, 0.909 mm, cyclic), y -0.333 to 5.667 mm (mid-gap
  to mid-gap: the weft at y 0 under water, 8 crossing yarns above the waterline), z the fabric box of the vertical runs.
- Mesh: 20 um cells in the box (45 x 300 x 14), 17 free layers per side growing x1.3 away from the fabric
  (`build_fields.py --zpad 17 --zpad-grow 1.3`, new option: 5.74 mm per side, about 2 l_c; outermost cell 1.34 mm; cells
  20 um along y everywhere). 648,000 cells (87,690 porous).
- Bath under everything, 0.66 mm deep (33 rows): waterline at y 0.327 mm, in the middle of the gap above the submerged
  weft. `tools/bathContainer.sh` (new): `inletPad` joined to `inlet` (the whole bottom fed, water at rest, p0 = rho g h =
  6.4746 Pa so that p = 0 at the waterline; alpha `fixedValue 1`, J off), the outer z faces of the padding closed below
  y 0.827 mm (patch `containerWall`, 0.5 mm above the waterline) and open to air above it (`bottom`, `top`); far end
  (`outlet`, y 5.667 mm) closed.
- Initial state: every free cell below the waterline water (padding included), yarns 0.99 below it, the 0.2 mm ramp to
  0.002 above it (no dry yarn against bath water, study 2f), free cells above air.
- Yarns as `tensorA` (Kpar 1e-11, Kperp 2.2e-12; Van Genuchten pc0 5000 Pa, m 0.5; Brooks-Corey n 3), theta0 30 deg (user,
  2026-12-16), L on. 60 ms, writes every 1 ms, 16 cores.

**Checks on the laptop (2026-12-16):**
- `build_fields.py` without `--zpad-grow`: `0/` and `system/blockMeshDict` of the `vertical` template byte-identical to
  the previous script.
- Tall STL: the two sides of every cut add up to the warp volume (relative 2e-16); periodic in x within 0.72 um (as the
  original); yarn volume per y row across the 3.1 mm joint equal to the row one weave period lower within 0.3 % (the same
  scatter, 4.6 % at most, below, across and above the joint: rows of 20 um do not line up with the 1.333 mm period); no
  yarn in the padding; 2,049 cells where yarns overlap (the REV: 1,836, scaling with the box).
- `Allpre` (75 s): checkMesh OK (max aspect ratio 67 in the outer padding, non-orthogonality 0); inlet 2,160 faces (the
  whole bottom: 160 porous, 2,000 free), `containerWall` 5,220 (58 rows per side), `bottom`/`top` 10,890 each; 61,584
  free water cells below the waterline (exactly the free cells of the 33 rows); yarn alpha 0.99 below it, 0.94 / 0.74 /
  0.45 / 0.05 / 0.002 at 0.337 / 0.377 / 0.437 / 0.517 / 0.577 mm.

**Predictions for `meniscusA_t30` (written 2026-12-16, before any run; heights above the waterline y 0.327 mm):**
- M1 (stability): 60 ms without stopGuard; alpha within [-1e-4, 1.01]; water budget closed (|imbalance| < 1e-15 m3);
  dt at the Coats limit, 2.4-2.9e-7 s (`tensorA` 2.4-2.8e-7).
- M2 (outer meniscus): the free water beside the fabric (padding cells next to the box) climbs the fabric faces to >= 1.8 mm
  by 20 ms and sits at 2.0-3.5 mm at 40-60 ms (a smooth wetting plate at 30 deg: 2.7 mm; the fabric face is rough and
  porous, its pores filling ahead of the contact line could lift it; container at about 2 l_c lowers it slightly). It may
  oscillate: inertial time sqrt(rho l_c^3 / sigma) = 17 ms, viscous damping of an l_c wave ~0.1 s.
- M3 (bath and leak): the bath level at the container walls (z = +-5.8 mm) within +-40 um of the waterline at every write
  from 5 ms; water lost through the open faces (`bottom`, `top`) < 1 % of the bath inflow by 60 ms (fails at >= 5 %).
- M4 (gaps, the least sure): the gaps facing the outer water fill up to about the outer meniscus height; above it the gap
  water connected to the bath stops below a crossing yarn, its top <= outer meniscus top + 0.7 mm at 60 ms (as `thetaA_t30`
  and `N2c_full`: stopped below a crossing yarn). Fails if it reaches two crossing yarns above the meniscus top.
- M5 (yarns): the y-yarn front (alpha > 0.1) passes the outer meniscus top by 20 ms (the yarns there take water from the
  outer water through their faces, as in the horizontal runs within ~1-2 ms), then wicks on at about `tensorA`'s rate
  (h = k sqrt(t - t0), k 12-15 mm/sqrt(s)); front >= 4.0 mm at 60 ms, the closed end (5.34 mm) reached between 45 and 90 ms.
- M6 (velocities): free |U| at the writes <= 3 m/s from 5 ms (`thetaA_t30` <= 3.7 m/s); fails at >= 10 m/s at three writes.
**Smoke test (laptop, 2026-12-16, scratch copy of `meniscus`, 4 cores, 5 us, 31 steps, installed `4bb5d2e`):** no stopGuard; J off,
L on, tensor K read, all 44,014 porous/free faces Darcy faces; dt 2.74e-7 s at the Coats limit from step 4 (dSmax 8.3e-7, capillary
waves 1.5e-6); water budget closed (imbalance -1.4e-21 m3 on 7.0e-9 m3); alpha porous [0.002, 0.995], free [-4e-19, 1.0002];
fastest cell 2.66 m/s, a partly filled gap cell just above the waterline (y 0.357 mm, alpha 0.05), the 85 free cells above
1 m/s all in the waterline rows inside the fabric (start transient while the waterline menisci form; the 0 deg REV smoke
test: 3.2 m/s at 10 us). 3.95 s per step on 4 laptop cores (the REV 1.57: x2.5 for x2.7 the cells).
**Cost (estimate):** ~219,000 steps for 60 ms at 2.74e-7 s; ~0.6-0.9 s per step on 16 cluster cores (`thetaA_t30` 0.46 s on 8
cores for 242k cells) -> ~37-55 h, inside the 72 h walltime (on 8 cores ~75 h: it would need `job_restart.slurm`). Memory
~4-5 GB (16G requested). Disk: 60 writes of ~140 MB plus the `processor*` copies, ~17 GB on the cluster.
**`meniscusA_t30`** made by `tools/makeCase.py` from `inputs/meniscusA_t30.json` (template `meniscus`; same mesh counts, checked
by its `job.slurm`). Not submitted. **2026-12-17: set to 8 cores** (user: only 8 free; `inputs/meniscusA_t30.json` cores 8,
`makeCase.py meniscusA_t30 --force`: only `N` in `caseSetup` and `--ntasks` in both job files change; the case rebuilt in a scratch
copy, 71 s, checkMesh OK, counts as above): ~1.2–1.3 s per step (`thetaA_t30` 0.46–0.49 s on 8 cores × 2.7 the cells), ~75–80 h for
60 ms, past the 72 h walltime: `--time` raised to 120 h in both job files (user; margin for a loaded node, where the tensor
runs took ~45 % more per step; not written by `makeCase.py`, so a `--force` rebuild sets it back to the template's 72 h).
Writes every 2 ms instead of 1 ms (user, same day: 30 writes, ~8.5 GB on the cluster with the `processor*` copies instead of
~17 GB; `waterBudget.csv` still integrates every step, one row per write; set by hand in `inputs/meniscusA_t30.json`,
`caseInputs.json`, `system/controlDict` and the `job.slurm` header, not by `makeCase.py`, to keep the 120 h). Needs
committed and pulled: `geometry/tile_stl.py`, `geometry/Textiles/PW-22-15-0.4-0.5-tall.stl`,
`geometry/rev_domain_PWtall_meniscus.json`, `tools/build_fields.py` (`--zpad-grow`), `tools/bathContainer.sh`, `cases/meniscus`,
`cases/meniscusA_t30`, `inputs/meniscusA_t30.json`. Pulling them does not touch the running jobs (no function object changed,
their case folders unchanged).
Reading: M2 and M3 test the container (does the outer meniscus form, does the water stay in); M4 is the user's question
(do the gaps rise between the yarns above the meniscus?); M5 compares the yarns with a real waterline against the N2c bath.
One x period (2 warps, cyclic): the strip is infinitely wide in x, so the outer meniscus is that of a plate, as for a strip
wider than a few l_c; 20 um cells resolve the meniscus near the fabric, the padding cells grow to 1.34 mm far from it.

### Horizontal: resolved by a wet contact zone (2026-11-09, `../verification/study2f_horizontalAir/`)
The dry start below fails because a dry yarn cell touching bath water gets the Van Genuchten dry-end capillary pressure (2.5 MPa at
S 0.002) across one face; it tears the bath surface beside the crests in the first steps and the study 2c pump follows. With the yarn
cells of the bottom four fabric layers starting on a ramp (S 0.84 / 0.64 / 0.35 / 0.15; `Allpre`: `initFields.py --free-fill 1e-4
--sat-height 1e-4 --ramp 8e-5`, the same treatment as the bath of the vertical cases) the case runs to 0.5 ms **with the unchanged
solver** (study 2f R3b, laptop, 4 cores, 3,865 steps, 1.7 h; copy `~/PDM_results/study2f_R3b_ramp`): uptake 135.9 g/m² at 0.5 ms
(yarns ~55, gaps ~81), yarns S 0.92, gaps filling bottom-up (52 % of the fabric's free cells, the open surface layers dry), a
transient sag of the thin bath (refilled by 350 µs), the displaced air leaving through the top at the water's inflow rate (3–5 m/s
in the narrow mid-thickness passages). Adopted by the user the same day; `Allpre` reproduces R3b's initial fields byte for byte.
Predictions H1–H4 above were written for the dry start and are superseded by these for the cluster run (written 2026-11-09, before
it):
- J1: 5 ms without stopGuard on 16 cores; to 0.5 ms within 3 % of R3b (another decomposition).
- J2: yarn mean S ≥ 0.95 by 2 ms; gaps of layers 9–14 ≥ 90 % water by 2 ms; the open surface layers 15–18 below 20 % water at
  5 ms (no confinement above the yarn crests, as S9 with closed yarns); no water out through the top beyond 10 cell volumes.
- J3: uptake at 5 ms between 140 and 200 g/m² (everything full: 217).
- J4: fastest fabric free cell below 1 m/s from 1.5 ms (the venting falls with the uptake rate); bath air below 200 cell volumes
  from 0.4 ms on.
- Cost estimate: 1–2 h per simulated ms on 16 mini03 cores (laptop 4 cores: 3.4 h per ms), 5 ms in 5–10 h.

### Horizontal with the Gebart K: θ 40° and 85° (`horizB_t40`, `horizB_t85`, set up 2026-11-12)
Two copies of `horizontal` (user, 2026-11-12), changed alike: K from Gebart (`Allpre`: `--k-mode tensor`; hex, Vf 0.5, fibre
radius 7.5 µm: Kpar 4.245e-12, Kperp 9.20e-13 m², as `tensorB`), 10 ms, a write every 0.2 ms (50 writes, ~3 GB per case), 8 cores
each (`caseSetup`, `job.slurm`). They differ in θ only (`theta0` 40 and 85); mesh, contact ramp, BCs, pc0 5000 Pa and m 0.5 are
`horizontal`'s. `horizontal` itself (scalar K) has not run; its reference to 0.5 ms is study 2f R3b (scalar K, θ 40°).
- θ acts here on the free interface at the yarn surfaces only (H): the yarn pc is the same in both cases, although a fibre bundle's
  pc scales with cosθ (estimate ≈ 19 kPa·cosθ, `../NOTES_cases.md`: ×0.11 from 40° to 85°). The pair isolates the gap menisci,
  not a less wettable fibre: **intended (user, 2026-11-12)**, `horizB_t85` is weakly wetting gap walls next to strongly wicking
  yarns, pc0 kept at 5000 Pa in both, to see what such a configuration does. H was validated on the slit up to θ 80° (`../NOTES_solver.md`, Verification).
- K: both yarn families have Kperp along z (×0.092 of the scalar 1e-11) and Kpar along their axis (×0.42). 1D yarn fronts (similarity
  solution, ∝ √K): 5.5 mm/√s along z (0.28 mm in ~2.6 ms; scalar K ~0.25 ms), 11.7 mm/√s along the yarns.
- Laptop checks (2026-11-12, scratch copies, installed `4bb5d2e`, 4 cores): `Allpre` builds `horizontal`'s mesh (290,472 cells,
  porous 78,528, free 211,944, checkMesh OK), `0/K` and `0/alpha.wetting` identical in the two cases; the solver reads the tensor,
  guard passed (all 39,406 porous/free faces Darcy faces), J and L active. θ 40° 30 steps (9 µs), θ 85° 100 steps (63 µs): no
  stopGuard, dt 5.9–8.6e-7 s at the Coats limit (dSmax limit 0.9–2.4e-6 s, capillary waves 1.5e-6 s; scalar `horizontal` 1.2e-7),
  α in [−1.2e-18, 1.0001], imbalance ≤ 1.1e-22 m³, fastest cell ~2–3 m/s (log Courant number), 1.8–2.1 s per step.
- Capacities (from the build, g/m² of fabric; z layers counted from the bottom as `tools/zLayers.py`: 0–4 bath, 5–18 fabric box,
  19–23 air): yarns full 64.8 (initial contact ramp 4.1); free box cells full 150.0, of which layers 5–8 (94 → 48 % free, below the
  bottom crests) 55.9, 9–13 (36 → 21 → 30 % free, mid-thickness) 27.4, 14 7.7, 15–18 (52 → 97 % free, above the top crests) 59.0.
- Gap menisci 2σcosθ/w (w 300 / 160 µm): 368 / 690 Pa at 40°, 42 / 78 Pa at 85° (×8.8 weaker); yarn VG pc 676 Pa at S 0.99, 71 Pa
  at the Se clip (1 − 1e-4). Statics alone would fill a confined gap at either angle (Jurin height at 85°, w 300 µm: 4.3 mm ≫ 0.28
  mm) and a slit fills fast at either (Washburn 74 / 25 mm/√s, 0.28 mm in 14 / 130 µs). A difference has to come from the yarns
  drawing the gap water (a meniscus beside an unsaturated yarn holds up to y ≈ 2σcosθ/w ÷ (qμ/K + ρg), `../NOTES_cases.md`: 8.8×
  lower at 85°, and qμ/K is larger for the same flux with the lower K) and from contact lines pinning where a gap widens (an edge is
  passed where the wall turns away by less than 90° − θ: 50° at 40°, 5° at 85°).

Predictions (written before the runs, 2026-11-12, first for 20 ms and restated for 10 ms the same day when the end time was
shortened; uptake = water above the bath surface minus the initial contact ramp, as in study 2f):
- Z1 both: 10 ms without stopGuard; α ≤ 1.01; |imbalance| ≤ 1e-16 m³; ≤ 10 cell volumes out through `top`; dt 4e-7 to 9e-7 s at the
  Coats limit throughout (`tensorB` 5.4–6.5e-7); 10 ms (~15,000 steps) in 3–6 h on 8 mini03 cores (`tensorA`: 0.61–0.63 s per step
  on 8 cores for 242k cells).
- Z2 both: bath cells under the crests water (≥ 700 of 747) at every write; bath air (Σ(1 − α) over layers 0–4) ≤ 3,000 cell volumes
  at every write (R3b: peak 2,358 at 150 µs), ≤ 200 from 2 ms.
- Z3 `horizB_t40` yarns: mean yarn S reaches 0.90 (R3b's state at 0.5 ms) between 1 and 6 ms; ≥ 0.95 at 10 ms. Reading: before
  ~1.2 ms (R3b's time × K/Kpar) the gap water, which rises independently of K, feeds the yarns over their surface; 1.2–2.5 ms
  spreading along the yarns (Kpar); after ~4 ms through-thickness transport at Kperp (R3b × K/Kperp: 5.4 ms).
- Z4 `horizB_t40` gaps: fabric free cells ≥ 54 % water at 0.5 ms (R3b; the yarns draw less with the lower K, the gap rise does not
  depend on K). **Fails if below**: the gap filling is then tied to the yarns (their air venting, their uptake), not to the gap
  capillarity. At 10 ms (`zLayers.py`, free cells α > 0.5): layers 5–13 ≥ 90 % water, layers 17–18 < 20 % (open above the top
  crests, as in R3b and study 2d S9); layers 14–16 not predicted.
- Z5 `horizB_t85` gaps: fabric free-cell water ≤ 0.5 × `horizB_t40`'s at every write to 5 ms; at 10 ms layers 9–18 < 20 % water each
  (water only near the bath, below the bottom crests). **Fails if the gaps fill as at 40° by 10 ms** (layers 5–13 ≥ 90 %): θ then
  sets the time, not the end state (statics allows the fill at 85°), and pinning and drainage by the yarns are weak in this model.
- Z6 `horizB_t85` yarns: yarn uptake below `horizB_t40`'s at every write from 0.5 ms (fed through the 747 crest faces and the contact
  ramp, little through the gaps); mean yarn S ≥ 0.80 at 10 ms (water along the yarns from bottom crests 0.91 / 1.33 mm apart at
  Kpar: half the distance in 1.5 / 3.3 ms by the 1D similarity, slower through the crimp staircase at Kperp). Below 0.80: the yarns
  need the gap water to fill through the thickness, so in this model the gap wetting controls the fabric uptake. Within 10 % of
  `horizB_t40`: the yarns are fed through the crests in both and the gaps do not matter for the yarns.
- Z7 uptake at 10 ms: `horizB_t40` 130–175 g/m² (yarns 57–60 at S 0.95–0.99, gaps 75–113); `horizB_t85` 45–90 g/m² (yarns 48–60
  at S 0.80–0.99, gaps ≤ 30). Everything full: 211.
Analysis: `tools/horizUptake.py <copy> --layers` (written 2026-11-13; on R3b it reproduces study 2f's uptake, bath air and fastest
cell at every write), `tools/zLayers.py <copy>`.

### Results: `horizB_t40` (job 3124) and `horizB_t85` (job 3125), analysed 2026-11-13
Copies `~/PDM_results/REV_pipeline_horizB_t40`, `REV_pipeline_horizB_t85`; `tools/horizUptake.py --layers`; bath and top fluxes (fastest cell
per region, water in the air rows, `phi` and `alphaPhi0.wetting` on `top`, bath air per row) by a scratch script.
- **Run:** both to 10 ms, no stopGuard, no restart; 6,404 / 6,175 s on 8 mini03 cores. dt at the Coats limit only at the start
  (median 5.1e-7 / 5.6e-7 s in the first ms), then at the capillary-wave limit 1.49e-6 s (`coatsTimeStep` `dtCap`) from ~4 / ~2 ms:
  2–3× cheaper than predicted. α ≤ 1.00005; |imbalance| ≤ 7e-17 / 1.1e-17 m³. Fastest free fabric cell ≤ 2.0 / 2.3 m/s from 0.8 / 0.6 ms
  (air cells).
- **Uptake** (water above the bath surface minus its initial value, g/m²; gap fill = mean α of the free box cells):

| t [ms] | θ 40°: uptake (yarns / gaps) | yarn S | gap fill | θ 85°: uptake (yarns / gaps) | yarn S | gap fill |
|---|---|---|---|---|---|---|
| 0.2 | 38.9 (9.7 / 29.2) | 0.21 | 0.19 | 27.0 (6.4 / 20.6) | 0.16 | 0.14 |
| 0.4 | 100.6 (26.5 / 74.2) | 0.47 | 0.49 | 73.7 (17.4 / 56.2) | 0.33 | 0.37 |
| 1 | 153.7 (52.7 / 101.0) | 0.87 | 0.67 | 110.8 (44.9 / 65.9) | 0.75 | 0.44 |
| 2 | 164.1 (56.2 / 107.7) | 0.93 | 0.71 | 126.5 (55.3 / 71.2) | 0.91 | 0.47 |
| 5 | 178.6 (57.9 / 119.1) | 0.95 | 0.79 | 132.0 (57.5 / 74.4) | 0.95 | 0.49 |
| 10 | 187.8 (58.7 / 125.3) | 0.96 | 0.83 | 133.3 (58.3 / 74.9) | 0.96 | 0.50 |

  Everything full: 212 g/m² (yarns 65.3 + free box cells 151.3 − 4.3 initial; the capacities above, 64.8 / 150.0, used the box area of
  `rev_domain.json`, these the mesh's cells, 0.8 % larger).
- **Gaps per z layer** (free cells α > 0.5): θ 40° layers 5–14 ≥ 98 % from 1 ms, 15 at 90 → 100 % (1 → 2 ms), 16 at 10 / 46 / 90 / 99 %
  (1 / 2 / 3 / 5 ms), 17 at 0 / 22 / 53 / 87 % (1 / 5 / 7 / 10 ms, still rising), 18 ≤ 1 %. θ 85° layers 5–9 ≥ 96 %, 10–11 88–93 %, 12 at
  1 / 13 / 41 % (1 / 3 / 10 ms, still rising), 13–18 ≤ 1 %. At θ 85° the gap water peaks at 0.6 ms (73 g/m²), drops to 66 by 1 ms while
  the yarns take it, and refills to 75 by 10 ms.
- **Yarns:** at 1 ms S 0.95 (bottom layer) → 0.47 (top) at θ 40°, 0.93 → 0.08 at θ 85°; 0.92–0.96 / 0.87–0.94 in every layer from 2
  ms; 0.96 at 10 ms in both, still creeping up. Yarn water θ 85° / θ 40°: 0.66 / 0.78 / 0.85 / 0.98 / 0.99 at 0.2 / 0.6 / 1 / 2 / 10 ms.
- **Against R3b** (scalar K 1e-11, θ 40°): the gaps fill alike or faster with the Gebart K (fill 0.19 / 0.49 against 0.10 / 0.38 at 0.2 /
  0.4 ms; ~0.55 against 0.53 at 0.5 ms, between writes), the yarns hold ~0.6× (≈ 33 against 56 g/m² at 0.5 ms); yarn S 0.90 at ~1.25 ms
  against 0.45 ms: ×2.8, near K/Kpar (2.4), far from K/Kperp (10.9).
- **Bath (artefact of the J inlet):** bath air 1,918 / 1,246 cell volumes at 0.2 ms (the start sag), 155 / 163 at 0.4 ms, then 548 / 892 /
  1,923 / 2,561 at 1 / 2 / 5 / 10 ms at θ 40° (still growing, ~100 per ms at the end) and 324 / 390 / 716 / 796 at θ 85° (levelling off).
  At 10 ms 72 / 76 % of it sits in the two bottom bath rows, next to the J inlet, whose cells hover at α ≈ 0.5 (J's closure threshold);
  bath cells up to 3.1 m/s (θ 40°, air-rich). The 747 bath cells under the crests stay water (744–747) at every write. Where the air
  enters the bath (no air passes J): not measured.
- **Top (artefact of the open top):** water out through `top` 2.5 / 50 / 540 cell volumes at 2 / 5 / 10 ms at θ 40° (134 per ms at
  9–10 ms, accelerating while the gap water reaches layers 16–17; 540 ≈ 0.9 g/m²), 142 by 10 ms at θ 85° (from 2.2 ms, slowing). It
  leaves as a mist: water in the five air rows 141 / 959 / 2,251 cell volumes at 2 / 5 / 10 ms at θ 40° (≈ 3.7 g/m² at 10 ms; max α
  0.05 / 0.15 / 0.29 in the first air row), 97 % of the outflow through faces whose cell has α < 0.01; air in the air rows at up to 1.8 m/s
  (224 cells above 1 m/s at 10 ms) over a fabric taking a mean 1.5 mm/s. At θ 85° the top of the fabric stays dry; its mist (first air
  row 96 cell volumes at 3 ms, max α 0.49; 35 at 10 ms) comes while the top yarn crests wet (2–4 ms; from the timing, not checked).
- **Scoring:**
  - Z1: 10 ms without stopGuard, α, imbalance: pass. Water out through the top ≤ 10: fails (540 / 142, the mist above). dt 4–9e-7 s at the
    Coats limit throughout: fails (capillary-wave limit 1.49e-6 s from 2–4 ms), so 1.7–1.8 h instead of 3–6 h.
  - Z2: crest bath cells ≥ 700 of 747: pass (744–747). Bath air ≤ 3,000: pass (2,561 / 796 at most); ≤ 200 from 2 ms: fails (892 → 2,561 /
    390 → 796).
  - Z3: pass (S 0.90 at ~1.25 ms, 0.964 at 10 ms).
  - Z4: ≥ 54 % at 0.5 ms: pass only by interpolation (no write at 0.5 ms: 49 % at 0.4, 62 % at 0.6 ms); faster than R3b, as reasoned:
    pass. Layers 5–13 ≥ 90 %: pass. Layers 17–18 < 20 %: fails for 17 (87 %, still rising), passes for 18 (1 %).
  - Z5: fails both parts (θ 85° gap water 0.62–0.76 × θ 40°'s to 5 ms; layers 9–11 at 93–98 % at 10 ms), and the failure case (the gaps
    fill as at 40°) does not occur either: the gaps fill the lower half and stop.
  - Z6: pass (yarn water below θ 40°'s at every write; S 0.957 at 10 ms); within 10 % of θ 40° from 1.4 ms on (0.85 / 0.90 at 1 / 1.2
    ms).
  - Z7: fails, above both ranges (187.8 against 130–175, 133.3 against 45–90 g/m²): the gap water was underestimated in both cases.
- **Reading:**
  - θ acts (by construction of this pair) on the gaps only, and decides how far above the narrowest layer they fill: at 40° up to the
    valleys between the top crests, still rising at 10 ms; at 85° up to the narrowest layer (layer 11, 21 % free) and slowly into the one
    above. Hypothesis, not tested: the contact line pins where the pores widen above the narrowest layer (an edge is passed where the wall
    turns away by less than 90° − θ: 50° at 40°, 5° at 85°). Not the yarns: they are the same in both.
  - The gap water is most of the uptake (67 % at 40°, 56 % at 85° at 10 ms): for a through-thickness test θ and the shape of the space
    between the yarns (here TexGen's) count most; K and pc set the yarn part (~58 g/m²) and its time (~1–2 ms here). A less wettable fibre
    would also lower the yarn pc (∝ cosθ): not in this pair (user, 2026-11-12).
  - Gebart against scalar K: only the yarns slow down (×2.8 to S 0.90), close to the along-yarn K ratio. Interpretation, not tested:
    the yarns fill from the gap water around them and along their axis, not through the thickness at Kperp.
  - Both artefacts sit at the boundaries (J inlet, open top), ≤ 2 % of the uptake at 10 ms but still growing at 40°: to deal with before
    longer runs (not decided).

### Horizontal: smoke test failed (2026-11-09), case on hold (superseded, see above)

Laptop, 4 cores (scratch copy). **600-step test: stopGuard at step 350, t = 31 µs** (dt 8.8e-15 s), α ≤ 1.0001, budget closed.
dt rose from 3.6e-11 s (step 10, the dry crests taking bath water) to 1.4–2e-7 s at the Coats limit (steps 150–250), while a
velocity grew ~8 % per step (Co·Δx/dt ≈ 19 / 30 / 80 / 230 / 750 m/s at steps 240 / 250 / 262 / 270 / 278).
Rerun with `dsLocator` (from `verification/study2e_bathLayer/tools`) and a write every 20 steps: the runaway is one bath-surface
cell under a yarn crest, (1.389, 2.055, −0.081) mm, α 0.24 → 0.10, |U| 6 / 25 / 750 / 9e4 m/s at steps 160 / 240 / 276 / 300.
Fluxes across the bath surface (12,103 faces, 747 under crests): the dry yarns vent their air down into the bath through the
crest faces (18–41 cell volumes per µs from 1 µs), more air enters through the faces under the gaps (5–19 per µs), J at the bath
bottom passes no air: bath air 373 → 1,684 cell volumes by 31 µs, all 747 bath cells under the crests α < 0.5 by 5 µs, after which
the crests take ~no water (the bath feeds the gaps only, +18 → +83 per µs). A partly filled bath cell under a crest then runs away
(the study 2c pump). Model gap: nothing stops air from a porous cell entering a water-filled free cell (`../NOTES_solver.md`, open
issues).
Variant with the 747 crest cells at S 0.99 (`--sat-height 1.2e-4`, 369 cell volumes): 300 steps (18 µs) without stopGuard, dt back
to 1.2e-7 s, but a start transient (515 m/s in 5,060 fabric free cells at 0.01 µs) and 13–26 m/s for 100+ steps after; the crest
venting drops to 7–15 per µs, the air now enters through the faces under the gaps (19–125 per µs: water rising into the first
fabric layer swaps with its air across the flat bath surface); bath air 14 → 1,188 cell volumes by 18 µs, 565 of the 747 bath
cells under crests α < 0.5. **Not a fix.** Two air leaks into a bath that cannot vent: from dry yarns, and across the flat bath
surface where the fabric draws water through part of it. Options (each a study with predictions, decided with the user): a bath
that lets air out; a solver change (no air from a porous cell into a free cell with α > 0.5: the first leak only); the waterline
inside a submerged fabric layer (no open bath surface under the fabric). `job.slurm` stops at its first line until then.
**Would a solver rule "no air from a yarn into a mostly-water free cell" fix it? (analysis of the two runs above, 2026-11-09,
not run with the rule):** air flowing out of yarns into free cells, split by the free cell's α, against the air entering the
bath through its surface. Dry start: into wet cells (α > 0.5) 15–27 cell volumes per µs only in the first µs, which turns the
bath cells under the crests air-rich; after that the venting (50–110 per µs) goes into those now air-rich cells, and 38–47 per
µs enter the bath. The rule would act at the start, so the cells under the crests would stay water: it should stop this first
leak. Pre-wetted crests: into wet cells only 2–37 per µs after 1.6 µs, but 95–131 per µs into air-filled gap cells (the normal,
physical venting of the yarns), and 34–100 per µs of air still enter the bath through its flat surface under the gaps: the air
vented into the gaps goes down into the bath instead of up and out. The rule would not touch that second route. Hypothesis:
the rule is needed for a dry fabric on water but not sufficient; the flat bath surface under the open space under the fabric
also has to go (the submerged-fabric set-up, waterline inside the fabric), or the second route needs its own fix.

## Commands

Laptop, check a case before submitting (scratch copy of the whole folder, so the relative paths hold):
`cp -r REV_pipeline <scratch>/ && cd <scratch>/REV_pipeline/cases/<case> && PY=<repo>/.venv/bin/python ./Allpre`; smoke
test: `maxSteps` in `system/controlDict`, `N 4` in `caseSetup`, `LOG_DIR=<scratch>/logs ./run`.

Cluster (mini03), after commit, push and `git pull` (solver `4bb5d2e`, already there): check the load (`squeue`,
`sinfo -o "%n %C"`), then in each case folder `sbatch job.slurm` (`tensorA`, `tensorB`, `twillA`, `horizB_t40`, `horizB_t85`, `vertical`: 8 cores;
`horizontal`: 16). The
job builds the case (`./Allpre`, ~20 s), checks the cell counts against the laptop build, runs, reconstructs. Restart
after a crash: `sbatch job_restart.slurm` (never `job.slurm` on a run in progress: its `Allpre` deletes the results; it
continues by itself if `processor0/` exists).

Fetch: `rsync -avz --exclude 'processor*' --exclude 'dynamicCode' msinegre@mini03.polito.it:PDM_repo_perso/REV_pipeline/cases/<case>/ ~/PDM_results/REV_pipeline_<case>/`,
then point the includes at this folder's tools (paraFoam and postProcess need them):
`sed -i 's#"\.\./\.\./\.\./tools/#"/home/martin_sng/PDM_repo_perso/REV_pipeline/tools/#' ~/PDM_results/REV_pipeline_<case>/system/controlDict`.
Analysis: `tools/compare3068.py <copy>` (tensor cases), `tools/check.py <copy>`, `tools/horizUptake.py <copy> --layers` and
`tools/zLayers.py <copy>` (horizontal);
`twillA` against `tensorA`: a script that reads each run on its own mesh is still to write (`compareTensor.py` assumes one mesh).

## Pipeline: the main script (planned, not written)

One input file per REV, one command. Steps and what exists for each:
1. STL from the weave inputs (weave, picks/cm D1 D2, yarn sizes, v, rf): `geometry/funge.py`, today a TexGen script
   with the inputs in its first lines, run in the TexGen GUI. Needs a TexGen Python callable from the pipeline (open
   point, see below).
2. REV box: `geometry/inspect_stl.py` (+ the half-spacing shift for a mid-gap bath).
3. Case folder from a reference (`cases/vertical` for vertical wicking: `tensorA` with the N2c bath, since 2026-11-13;
   `cases/horizontal` for the through-thickness set-up, J off since 2026-11-13): copy, then the dictionaries filled from the inputs (yarn K or Gebart inputs, pc0, m, θ, end time, cores).
   **Written 2026-12-15: `tools/makeCase.py`** (section "Case builder"; tested on `vertical`; `horizontal` has another
   `Allpre` line, not tried).
4. Mesh and fields: `tools/build_fields.py`, `tools/initFields.py` (what `Allpre` does).
5. Checks: checkMesh, cell counts, periodicity, a short smoke test.
6. Launch: `./run` on the laptop, or `job.slurm` written for the cluster (the submission itself stays a manual `sbatch`).

Open point for step 1: TexGen is installed on Windows (`C:\Program Files\TexGen`, bundle 3.13.1 with an embedded Python
3.9, no `python.exe`); WSL and the clusters cannot import it. Options: run `funge.py` in the GUI (manual step, STL
committed, as now); a Windows Python 3.9 with TexGen's `Python/libxtra` on its path, called from WSL; or TexGen built on
Linux (also usable on the clusters).

## Case builder: `tools/makeCase.py` (2026-12-15; written by Claude at the user's request, reviewed by the user)

One input file per case, `inputs/<case>.json`; one command, from `REV_pipeline/`:

```
../.venv/bin/python tools/makeCase.py               # every inputs/*.json without a case folder
../.venv/bin/python tools/makeCase.py f256_vf050    # only this one (--force rebuilds a folder that holds no results)
```

```json
{
  "template": "vertical",
  "description": "what the case is for",
  "yarn": {
    "vf": 0.5, "r_fibre": 4.25e-6, "packing": "hex",
    "K": "gebart",
    "pc": {"fit": "f256_vf050_relax", "sigma": 0.0412, "theta_fibre": 36},
    "kr": {"model": "BrooksAndCorey", "n": 3}
  },
  "gap": {"theta0": 60},
  "run": {"end": 0.06, "write": 1e-3, "cores": 8}
}
```

| key | meaning |
|---|---|
| `yarn.vf` | fibre volume fraction in the yarns: yarn porosity 1 − vf (`build_fields.py --vf`) and Gebart |
| `yarn.r_fibre`, `yarn.packing` | fibre radius [m] and Gebart packing (hex, quad): Gebart, and the pc rescaling of a fit |
| `yarn.K` | `"gebart"` (computed by `build_fields.py` from vf, r_fibre, packing) or `{"par": …, "perp": …}` [m²] |
| `yarn.pc` | `{"fit": <results folder of ../parametrization/poreMorphology>, "sigma": …, "theta_fibre": …}`: m as fitted, pc0 × (σ cosθ / r_fibre) / (the fit's σ cosθ / R), exact for pore morphology (pc ∝ σcosθ/R, `check_radius.py`); the fit's vf must equal `yarn.vf`. Or `{"pc0": …, "m": …}` |
| `yarn.kr` | `{"model": "BrooksAndCorey", "n": …}` or `{"model": "VanGenuchten"}` (Mualem, with the pc's m; `tools/coatsTimeStep` knows both) |
| `gap.theta0` | contact angle of the gap water on the yarn surfaces (change H) [°] |
| `run.end`, `run.write`, `run.cores` | `endTime`, `writeInterval` [s], cores (`caseSetup` N, `--ntasks` of both job files) |
| `solver.darcyFaceMaxDa` (optional) | only when Kpar/Δx² ≥ the template's 0.1: the builder stops otherwise (the porous faces would not be Darcy faces; validated up to 0.1 on 20 µm cells) |
| `geometry` (optional) | `{"stl": "Textiles/<file>.stl", "domain": "rev_domain_<X>.json", "mid_gap": true}`, paths in `geometry/`; without it the template's STL and box. `domain`: the box of `inspect_stl.py` for that STL. `mid_gap` (wicking along y): the box moved along y by half the crossing-yarn spacing, so that the bath plane lies in the middle of a gap; `true` reads the crossing yarns per cm from the STL name `<weave>-<D1>-<D2>-…` (D2), a number gives them. The shift is L_y / (2 n), n the whole number of spacings in the box: it reproduces `rev_domain_midbath.json` and `rev_domain_TW_midbath.json` exactly. Written to `cases/<case>/rev_domain.json` (`Allpre`: `--domain rev_domain.json`) |

What it writes into the copy of the template: `theta0`, `pc0`, `m`, `relativePermeabilityModel`, `n` (and `darcyFaceMaxDa`)
in `constant/transportProperties`, each with a comment naming the input file; the `build_fields.py` options in `Allpre`
(`--vf` always; `--r-fibre --packing` for Gebart, `--k-par --k-perp` for given values); `endTime`, `writeInterval`;
`caseSetup` N; `--ntasks` and `--job-name` in `job.slurm` and `job_restart.slurm`, and the header of `job.slurm`;
`<case>.foam`; `caseInputs.json` (inputs and derived values: eps, Kpar, Kperp, Kpar/Δx², pc0, m, their sources, geometry, cell
counts); with `geometry`, `--stl`/`--domain` in `Allpre` (and `rev_domain.json` with `mid_gap`). It runs `build_fields.py` once on
the case's own `Allpre` line into a temporary folder (~15 s): the porous and free cell counts go into the check of `job.slurm`
(the job stops if its build differs), and the K written must equal the inputs'. With `geometry` it also checks that the box was
made from that STL, that the STL covers the box in x and y, and runs `geometry/stl_periodicity.py` (warning above 5 µm). Everything
else is the template's: bath, fluids (water/air, σ 0.072: the pc rescaling uses the σ and θ of the input, which should
be the water's for a water prediction), solver keywords, initial state. The template's own header comments in `Allpre` stay (they describe `vertical`); `caseInputs.json` has
the case's values. Not run by the builder: `./Allpre`, a short laptop test, `sbatch job.slurm`.

**Checked (2026-12-15):** the four cases of the section "Gap contact angle and the f256 yarn", first set up by hand, rebuilt from
`inputs/`: dictionaries equal to the hand-made ones apart from comments and number formatting (`0.0005` for `5e-04`); `Allpre`
of `thetaA_*` adds `--vf 0.5` (the default). Built by `Allpre` in scratch copies: `thetaA_t0` mesh and every 0/ field byte-identical
to the hand-made build; `f256_vf050` the same except K, now Gebart at full precision (1.3632075e-12 / 2.9549162e-13 against the
4-digit 1.363e-12 / 2.955e-13 passed by hand: 1.5e-4 relative; its smoke test above ran the 4-digit values).
**Geometry block (added the same day):** the four cases rebuilt: counts 78,489 / 163,571 (242,060 cells) as before, the
dictionaries unchanged apart from the geometry line and the count comment of `job.slurm` (the committed folders were put
back as they were: `thetaA_t30` runs from them). A throwaway twill case (`TW-22-15-0.4-0.5.stl`, `rev_domain_TW.json`,
`mid_gap: true`): `rev_domain.json` byte-identical in its box to `rev_domain_TW_midbath.json`, counts 75,936 / 178,227 (254,163
cells, as `twillA`), STL periodic within 0.55 µm; its `Allpre` built the mesh (checkMesh OK) and the job's count check passes.
Stops tested: an already shifted box with `mid_gap`, a box made from another STL, a box that is not a whole number of
spacings (14 per cm), a missing STL; none creates a folder.
**Found with the twill, and changed (user, 2026-12-15): the N2c bath on a weave with yarn at the outer layers.** `closeBath.sh`
closed every bath face under the outermost box layer on each side; in the twill 14 of the 91 first-row cells of the bottom box
layer are yarn (none in the top one; the plain weave has none in either), so it stopped ("a closed bath face lies under a yarn
cell"), and `Allpre` went on without it. Now: `closeBath.sh` closes only the faces under the free cells of those rows (topoSet:
`fieldToCell` eps ≤ 0.99, then `delete` of their faces); the yarn faces stay in `inlet` and feed their yarn as every other yarn
face of the bath plane (the closure was for the air-rich free bath-surface cells next to the padding). Its check: `bathWall` is
exactly the faces under the free first-row cells of the closed layers, and every yarn cell there keeps its bath face. `Allpre`
of `vertical`: `closeBath.sh || exit 1`. Checked: plain weave (`vertical`) built with the old and the new script, mesh and every
0/ field byte-identical (182 faces); twill test case: `bathWall` 168 faces, 14 yarn faces left in `inlet` (1,197 faces: 322
porous, 875 free), checkMesh OK, the 0/ fields get their `bathWall` entry, the job's count check passes. Not run: whether the
circulation of `N2c_full` moves one layer in on the twill too; its top has four box layers without yarn in the first row
(layers 11–14), the plain weave's outer layers were 94–97 % free: possibly a larger leak than `N2c_full`'s 5.7 %. The `Allpre`
of `thetaA_*`, `f256_vf050` (copied before the change) still call it without `|| exit 1` (their bath is unchanged).

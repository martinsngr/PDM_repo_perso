# Solver walkthrough: hand checks on a small case

Working folder of the solver walkthrough (started 2026-12-09): each step checks by hand, on real solver
output, what the code computes. Edit and rerun freely; results are not committed (`.gitignore`).

## The bench (`bench/`)
The 2D bench of `../meshing_strat_trial/2D_bench` (thick-wall slit, 100 x 1 x 24 cells of 20 µm: porous wall 8
cells | free gap 8 cells | porous wall 8 cells; scalar K 1e-11, eps 0.5; wicking along x, bath at x = 0, air
at x = 2 mm), with the keywords and the bath of the vertical REV template `../REV_pipeline/cases/vertical`:
- `constant/transportProperties` = the template's (G, H, F′, I, L on; J off);
- open patches at total pressure 0 (`0.orig/p`, `U`), phase velocities zeroGradient;
- alpha fixedValue 1 on the inlet (`alphaInletFixed.py`).

Scalar K (the template has a tensor K: change T is shown separately). Since step 5, `system/controlDict` also has a
function object `writeInterface` that writes `nHatf` and the curvature `interfaceProperties:K` at every write
(output only: results byte-identical).

```
cd bench
./Allpre        # mesh and initial fields (1 s)
./run 3         # 0 -> 0.2 ms, then 3 more steps with a write at every step, 17 digits (~30 s)
```

## Scripts (`../.venv/bin/python <script>`, from any folder: they find `bench/` next to them)
| Script | Step | What it shows |
|---|---|---|
| `foam.py` | — | readers: mesh (with face centres, area vectors, cell centres and volumes), written fields |
| `step0_cellFaces.py` | 0 | one cell, its faces, owner/neighbour signs, the face fluxes and their sum; interpolate and snGrad by hand |
| `step1_compression.py` | 1 | 1D toy: upwind transport of an interface with and without interface compression (`--C`, `--steps`, `--courant`) |
| `step1_column.py` | 1 | a column of cells across the slit: mixture and phase pressures, porous closures (kr, mobilities, rho*, 1/M, PcCoeff); the water and air fluxes through the yarn surface from the phase pressures (change G) against the solver's `phi` and `alphaPhi0`; `Ur` against its formula |
| `step1_richards.py` | 1 | 1D Richards' equation (section 5, link to Richards): front and uptake rates and the shape of the saturation profile for the template inputs, the f256 pore-morphology pc with Brooks–Corey and with Mualem kr; check against the 1D similarity solution (18.04, 6.105 mm/√s) |
| `step2_timeLoop.py` | 2 | one time step: the log lines and the code that prints them; Courant numbers, the dSmax limit and the new deltaT against the log; the explicit alpha update in every cell; which `phi` is inside `alphaPhi0`; continuity of the new `phi`; the first step after the restart (kr from the owner cell) |
| `step3_labels.py` | 3 | the labels from `eps` and `K`: `Solid` (cells and patch faces), `Solidf` before and after the clip (E), `porousFace` (G), the face permeability `k0f` (linear, harmonic), the Darcy number and the Darcy faces with and without the boundary factor 0.25, `DarcyCell`; counts against the log; one face (`--face`) in the original solver |
| `step4_mobilities.py` | 4 | the Brooks–Corey and Van Genuchten models with the clipped Se; cell kr, mobilities, L/M, pc; face kr upwinded per phase (C) and the air kr of the yarn surface (L); `phi` rebuilt on every internal Darcy face from these coefficients, and the same with linear kr or without L; one face (`--face`) in full |
| `step5_alphaEqn.py` | 5 | the alpha equation by hand: the phase fluxes at the start of the step, the alpha flux of each face type before limiting (upwind + compression, drift form, phiWetting), the drift form against phiWetting in the yarns, MULES (bounds, room, three limiter passes, lambda per face) against `alphaPhi0.wetting`, the update against the new alpha, alpha without the limiter; one face (`--face`) in full |
| `step6_interface.py` | 6 | the interface normal `nHatf` and the curvature rebuilt from alpha (rules of change H) against the solver's; the contact angle on the yarn-surface faces before and after; one gap row (`--row`): alpha, curvature, pressure jump across the meniscus against Laplace; the total pull of the meniscus against 2 sigma cos(theta), recomputed for other contact angles |
| `step7_momentum.py` | 7 | the cell velocity U against the face fluxes (U rebuilt from phi alone: exact in yarn cells, close in most gap cells); change I's viscous coupling on the yarn-surface faces against a real wall; the factor rAU/Mf that F' removes; drag against inertia in the yarn cells |

Equations of each step: `stepN.md`, to read in the VS Code preview (`Ctrl+Shift+V`), which renders the math.

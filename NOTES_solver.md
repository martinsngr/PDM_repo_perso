# hybridPorousInterFoam — changes, model and verification

What was changed in the solver, why (condensed evidence), what the modified model is, how it was verified and what
is still open. Last updated 2026-12-15. Companion file: `NOTES_cases.md` (the cases, setups, results).
Precise per-change specification (code, keywords, checks): `CHANGES_of9-port.md` in the solver repo; the code of each
change: `git show <commit>` there (patch files: `git format-patch be54696..of9-port`); face-flux debug tooling
`meshing_strat_trial/2D_bench_strip/debug_faceDump/`. (Before 2026-10-13 this content was spread over
`trialWicking/NOTES.md`, `meshing_strat_trial/NOTES.md` and `trialWicking/hybridSolverChanges/` (README, patches
0001–0011): see git history for the day-by-day record.)

## Versions, binaries, keywords

Repo `~/OpenFOAM/martin_sng-9/run/hybridPorousInterFoam`, branch `of9-port` (fork of Franjcf/hybridPorousInterFoam
`c0b8f74`, pushed to `martinsngr/hybridporousinterfoamperso`; remote `upstream` = the original). Tag
`of9-port-before-porous-fixes` = `be54696` = OpenFOAM 9 port only (API renames, physics of upstream).

| Change | Commit | Keyword (`constant/transportProperties`) | Default | What it does | Acts on |
|---|---|---|---|---|---|
| A | `b0c0f67` | — | on | phase relative flux from two-point face Darcy fluxes (`alphaEqn.H`) | porous faces |
| B | `cf95c59`, fix `c0c1b4e` | `darcyFaceMaxDa 0.1` | off | Darcy total flux in porous faces with K/Δx² below the value; Darcy cells take U = reconstruct(φ) (`pEqn.H`) | porous faces |
| C | `b93e429`, fix `b995db5` | — | on | kr upwinded by each phase's flux; drag keeps linear mobility | porous faces |
| E | `c3a2e6e` | — | on | bug fix: `Solidf` stays 0/1 every step and on coupled patches (`binarySolidf.H`) | porous/free faces |
| F | `febfcae` | — | on (only with B) | U of cells with Darcy and non-Darcy faces from each face's own mobility | mixed cells |
| G | `1b007d8` | `porousFreeDarcyFaces on` | off | porous/free faces = two-phase Darcy faces: pc = 0 in free cells, harmonic K, water Darcy flux as α flux (capillary jump at the yarn surface) | porous/free faces |
| H | `1588863` | `porousContactAngleWallLike 1` (+ `activatePorousContactAngle 1`, `theta0`) | off | contact angle applied on porous/free faces only, as a wall; interface normal ignores the porous saturation (library `porousInterfaceProperties.C`) | free interface at porous surfaces |
| F′ | `3aded21` | `porousFreeFluxForce 1` | off | U of free cells next to porous/free Darcy faces carries the face flux | free cells next to yarns |
| I | `b525086` | `porousFreeNoSlip 1` | off | no-slip at porous/free Darcy faces (2·μ_free, half-cell distance; never below the old coupling) | free cells next to yarns |
| H fix | `0f6c6d4` | (with H) | — | library: processor patch values of the α modified by H refreshed (H was undone on processor boundaries, 2026-10-26) | porous/free faces on processor boundaries |
| J | `be1a3ab` | `waterOnlyPatches (<patches>)` | none | reservoir patches exchange water only: no air mobility on their porous faces, α flux = total flux, free faces closed next to air-rich cells (α < 0.5); water pressure from the p BC (`tools/pOpenAir`: hydrostatic, `reservoirWaterPressure` at `reservoirReferencePoint`) | reservoir (inlet) patches |
| L | `8a97d02` | `porousFreeAirKrPorous on` | off | air kr of porous/free Darcy faces from the porous cell instead of the upstream cell of the air flux; the log reports it (`run` of `REV_lowpc` stops if a binary ignores the keyword) | porous/free faces |
| T | `4bb5d2e` | none: `0/K` written as a `volTensorField` | scalar K | diagonal tensor K in the mesh axes: k0f = n·K·n per face (harmonic where the two cells differ), cell phase velocities (kr/μ)·K·F; guards (diagonal, axis faces, all porous faces Darcy) | porous faces |

(No D: the inlet treatment was investigated, never a change; J is the inlet change of 2026-10-26.) Docs commits
`d1c688a`, `3234fbf`, `8b35cc4`, `1a79db9`, `f9d5e41`, `c3dbf48`, `97f3b35`, `11d060b`.

- **Which keywords:** cases without free cells (1D, single yarn): `darcyFaceMaxDa 0.1` (A, C, E, F act; G–I change
  nothing, bit-identical). Porous + free fluid (2D bench, REV): additionally `porousFreeDarcyFaces on`,
  `activatePorousContactAngle 1`, `theta0`, `porousContactAngleWallLike 1`, `porousFreeFluxForce 1`,
  `porousFreeNoSlip 1` (G + H + F′ + I validated together, not meant separately) and free cells initialised as pure air.
  Reservoir patches: `waterOnlyPatches (inlet)` (J; REV since 2026-10-26; the 1D, single-yarn, bench and slit cases
  still use the old inlet). Bath pressure from the p BC: in the REV since 2026-10-27 the standard `totalPressure` 0
  with α 1 on all inlet faces (then p = water pressure on the yarn faces; `verification/standardOpenBC`); the coded
  `tools/pOpenAir` (`reservoirWaterPressure`/`reservoirReferencePoint`) only where the bath surface is away from the
  patch (e.g. a vertical bath face) or the inlet keeps α 0.99.
- **Solver frozen (user, 2026-11-18): the installed `4bb5d2e` (A–L + H fix + T; docs `11d060b`) is the production version of
  the thesis.** No more solver fixing or investigation; the open issues below are limitations to state, not to fix. Checked the
  same day on the laptop: `hybridPorousInterFoam` md5 `ceb6faf0ed0ebb018009002050a815b4` = `hybridPorousInterFoam_T`; its object
  file compiled 2026-11-05 10:12 from the solver tree, no source newer than it and the tree clean at `11d060b` (code = `4bb5d2e`;
  only `Make/files` touched after, the `_T` name reverted); it links `libporousInterfaceProperties.so` (built 2026-10-26 09:29,
  last library commit `0f6c6d4`), `libporousModels.so` and `libporousImmiscibleIncompressibleTwoPhaseMixture.so` (2026-09-28,
  unchanged since `be54696`). Uncommitted in the solver repo, not part of the build: two `tutorials/` files, `OpenFoamV8/hpif.tar.gz`.
  mini03 and mini01 run `4bb5d2e` builds (below). Tag: to set by the user (thesis repo and solver repo, suggested `solver-freeze`).
- **Installed (laptop, 2026-11-05):** `hybridPorousInterFoam` = `4bb5d2e` (A–L + T, docs `11d060b`), byte-identical to the
  tested `hybridPorousInterFoam_T` (md5 `ceb6faf0…`: only relinked under the final name), so the checks of
  `verification/tensorK` apply to it as they are; previous binary kept as `hybridPorousInterFoam_8a97d02`. Pushed
  (2026-11-05, user). **mini03: `4bb5d2e` since 2026-11-05 15:28** (user: pull to `11d060b`, `wmake`; previous binary kept
  as `hybridPorousInterFoam_8a97d02`), before the study 2e jobs 3090/3091; `B_full` and `Bbox_full` ran on `8a97d02`.
  **mini01: `4bb5d2e` since 2026-11-06 10:40** (user: pull from `c3dbf48` to `11d060b`, the three libraries and the solver
  rebuilt; previous binary kept as `hybridPorousInterFoam_old`, the size of the `be1a3ab` build), before study 2e job 1600.
- **Before (laptop, 2026-10-30):** `hybridPorousInterFoam` = `8a97d02` (A–L with the H fix), previous binary kept as
  `hybridPorousInterFoam_be1a3ab`. Keyword on: bit-identical to the K2 scratch binary (cut REV, T12 configuration, 150
  steps, 4 cores). Keyword off: bit-identical to `be1a3ab` (cut REV 100 steps, 4 cores; 2D bench 90 steps, serial).
- **Before (laptop, 2026-10-26, afternoon):** `hybridPorousInterFoam` = `be1a3ab` (A–J with the H fix), built from
  the tested sources, bit-identical to the tested scratch build (bench); `hybridPorousInterFoam_b525086` = A–I (with the
  shared library: H fix included). Not pushed (mini01 needs push, pull, rebuild). Morning step: `hybridPorousInterFoam` =
  `b525086` build (A–I) with the library
  `libporousInterfaceProperties` = `0f6c6d4` (H fix, library only); installed build bit-identical to the tested scratch
  build (bench serial and split runs), serial bench bit-identical to `b525086`. Backups of that step:
  `hybridPorousInterFoam_b525086` and the pre-fix library in `$FOAM_USER_LIBBIN/backup_b525086/` (exact `b525086`:
  `LD_LIBRARY_PATH=$FOAM_USER_LIBBIN/backup_b525086:$LD_LIBRARY_PATH`). Not pushed yet. Before (2026-10-13):
  `b525086` checked bit-identical to the tested build (keywords on) and to `1b007d8` (keywords off). Backups: `_1b007d8` (A–G), `_c3a2e6e` (A–C + E), `_b995db5` (A–C), `_be54696` (port).
  The libraries are shared by all binaries (H keeps the class layout and is inactive without its keyword).
  `hybridPorousInterFoamH` + libraries `...H` = obsolete scratch build, can be deleted.
- **Scratch diagnostic binaries (2026-10-29, Study 2c, `$FOAM_USER_APPBIN`, built from `be1a3ab` sources, each
  bit-identical to the installed solver with its keyword off; patches in `verification/study2c_nearSaturation/solver/`):**
  `hybridPorousInterFoam_K1` (`porousFreeKrPorous`: both kr of porous/free faces from the porous cell; changes the
  gap–yarn water exchange, not a fix), `_K2` (`porousFreeKrAirPorous`: the air kr only; **committed as L, `8a97d02`, 2026-10-30**), `_G2` (`porousFreeVofPc`, sharp band α > 1e-3: fails), `_G2b` (`porousFreeVofPc` with an
  α ramp: works, stiff exchange episodes; alternative in reserve). K1 and G2 can be deleted.
- **`hybridPorousInterFoam_b0c0f67` (laptop, 2026-11-18):** A only, built from a `git archive` export of `b0c0f67` in a
  session scratchpad (`EXE` renamed; nothing written in the solver repo), linking today's libraries (only H's `.C` changed since);
  reproduces `verification/bench_ddtCorr/log.ii_A_c1` line for line. Used by `verification/bench_pcK`.
- **Build:** `wmake libso` in `OpenFoamV8/libraries/porousInterfaceProperties` (H), `wmake` in
  `OpenFoamV8/solvers/hybridPorousInterFoam`. Every machine rebuilds after a pull (**mini01: pull, then both**).
  Keep the old binary first: `cp $FOAM_USER_APPBIN/hybridPorousInterFoam $FOAM_USER_APPBIN/hybridPorousInterFoam_<hash>`.
  Older state: `git worktree add /tmp/hpif_<commit> <commit>`, new `EXE` in `Make/files`, `wmake`.
- **Compare with the original:** `git log --oneline of9-port-before-porous-fixes..of9-port`,
  `git diff of9-port-before-porous-fixes of9-port -- OpenFoamV8`, `git show <commit>`.

## The model as it is now

The paper's solver (Carrillo, Bourg & Soulaine 2020) is a micro-continuum (Darcy–Brinkman–Stokes) model: one momentum
equation everywhere, porous drag, a smeared `Solid` transition, no capillary term on porous/free faces. With B + G + H
+ F′ + I it becomes a **sharp-interface coupling of two-phase Darcy flow (yarns) and VOF Navier–Stokes (gaps)**, on one
mesh with one pressure equation and one α field:
- inside the yarns (B): two-phase Darcy flux (impesFoam-like), no Brinkman momentum; this is Richards' equation plus an air
  phase (Richards is the limit μ_air → 0: in 1D the air costs ~2.5 % of the uptake, Verification; code mapping in
  `NOTES_parametrization.md`, 2026-11-20);
- at the yarn surface: mass = Darcy flux with harmonic K; normal stress = continuity of the phase pressures (G, Mosthaf
  et al. 2011 type); tangential = no-slip relative to the porous velocity (I, Beavers–Joseph slip neglected); wetting =
  contact angle as a wall condition (H); velocity of the adjacent gap cells consistent with the face flux (F′);
- in the gaps: VOF with surface tension, as in the paper.
**It must be presented as our model, not the paper's**, and the paper's validation does not carry over.

Assumptions and their limits:
- √K ≪ Δx (no Brinkman layer to resolve; Darcy faces need Da = K/Δx² < `darcyFaceMaxDa`) and Δx ≳ fibre scale (the yarn
  continuum ε, K, pc(S), kr(S) needs several fibres per cell; polyester fibre ~10–15 µm). **Mesh window 10–20 µm**
  (10 µm needs `darcyFaceMaxDa 0.5`); below ~5 µm the Darcy faces revert to the momentum path and the coupling is
  inconsistent. A finer description means fibre-resolved pore-scale VOF (~1 µm), feasible only on small pieces.
- Inertial relaxation in the yarns fast (ρK/(με) 2e-5 s water, 1e-6 s air ≪ wicking time).
- Slip: length ≈ √K/α_BJ ≤ √K ≈ 3 µm vs 20 µm cells and 160–300 µm gaps → a few % at most on the gap flow.
- pc = 0 in free cells: the yarn's pc at its surface saturation acts as a jump across the surface (menisci in the
  surface pores); the gap meniscus curvature is the VOF part.
- One contact angle θ, independent of the yarn's saturation (wrong on wet yarn surfaces, see open issues).
- Uniform meshes: G (phase-pressure differences) and H, I use 0.5 interpolation weights. G's harmonic K (and T's, kept
  identical) puts the owner weight w on the owner resistance, 1/(w/K_P + (1 − w)/K_N); two half cells in series give
  1/((1 − w)/K_P + w/K_N) (w = d_N/(d_P + d_N), `surfaceInterpolation.C:187`; OpenFOAM's `harmonic` scheme swaps the
  weights, `reverseLinear`). Same for w = 0.5: swap both before any non-uniform mesh (checked 2026-11-03).

## Why each change (condensed evidence)

One figure per change from the original runs (copies, scripts, limits of each piece of evidence):
`verification/solver_failures/` (2026-10-14).

### A, B — instability of the yarn in 2D/3D (2026-10-01)
With yarn properties (K 1e-11, VG pc0 5000 Pa m 0.5, dry 0.002) the original solver diverged in 2D/3D within a few
hundred steps (a transverse α mode growing ×1.25–1.5 per step from round-off; the 1-cell-wide 1D column survived) and
gave a staircase 1D profile. Bench: the 1D column widened to NX cells (symmetry sides).
- **Part 1 → A:** `phirPore` interpolated cell velocities built with `fvc::grad`; an averaged gradient is blind to
  odd-even patterns (two alternating cells give zero gradient on their common face). Face fluxes with `snGrad` (same
  operators as `phiPc`) give a smooth 1D profile and the NX = 5 bench runs to 0.2 ms.
- **Part 2 → B:** with A, a transverse mode still grew: the momentum-equation cell velocity alternated between rows
  (0.08–0.30 m/s, face flux uniform) and fed back through `HbyA`. B (Darcy flux on Darcy faces) keeps the spread at
  round-off (1e-9 NX = 2, 8e-8 NX = 5), same mean α for NX = 1, 2, 5, ~5× fewer steps. 5 ms: spread ≤ 4e-7.
- **Is B needed? (2026-10-07, `verification/bench_ddtCorr/`):** ddtCorr coefficient 1 / 0.1 / 0, removing
  inertia (`ddt steadyState`, crashes earlier), tight pressure tolerance (seed 3e-5 → 2.4e-9 but same growth rate
  ~6e5–1e6 1/s, saturation 0.05–0.2): none removes the mode; only B does (spread ≤ 1.3e-7). **B is needed**; mechanism
  beyond "the momentum flux in porous faces feeds it" not established (decided not to dig further).
- **Not a resolution effect (2026-10-15, `verification/bench_refinement/`):** same bench refined ×2 in every
  direction (10 × 344 × 6), original `be54696`: diverges at 1.2e-5 s (dt 1e-7) and 9.6e-6 s (dt 2.5e-8) vs 3.5e-5 s on
  the base mesh (rerun identical to the 10-07 log). Finer mesh → earlier divergence. Mode pattern on the fine mesh not
  inspected; A/A+B+C not rerun there.
- **Why the original diverges (2026-10-15, same folder, `README.md`):** the 1D profile breaks first (front inverts
  within 2–6 steps: row 9 above row 8, front frozen 6 µs), the transverse growth follows when the frozen front releases.
  A Python Darcy-limit model with the original stencils (no momentum equation) fails at the front in 1–3 steps at dt 1e-7
  and 1e-8; with A it is stable; dividing by the face α instead of the cell α does not help. Mechanism: the face flux is
  the average of cell velocities built from cell gradients, so a dry cell (pc ~ 1/Se) pulls water across its wet
  neighbour, and the dry cell's zero mobility blocks the flux into it: non-monotone, inverted front. **A removes the root
  cause in the transport; why the transverse pattern is amplified is not isolated.**
- **B failure not reproduced by the model (2026-10-15, same README):** the model extended with the momentum path
  (inertia, ddtCorr, viscous, convection, dev2, linearUpwind, 2 correctors) damps a front perturbation that grows ×300 in
  80 steps in the solver with A only. It shows that the momentum-path flux lags the capillary forcing (non-monotone 1D
  profile within ~2 µs, collapse at ~3.6e-5 s without convection, any dt), which the Darcy-limit flux avoids. **The
  mechanism of the A-only transverse mode remains unknown; whether B is the only fix is not established** (not tested:
  MULES settings, no viscous/convective terms in porous cells, in the real solver without `darcyFaceMaxDa`).
- **Without B the installed solver diverges (2026-10-15, `verification/bench_noB/`):** strip bench, `b525086` with and
  without `darcyFaceMaxDa` (= A + C vs A + B + C, only B differs): without B, spread 0.24 from 10 µs (transverse U 0.5 →
  5 → 300 m/s), uptake −2.4 → −5.7 %, α leaves [0, 1] and the run diverges at 1.28e-4 s; with B spread ≤ 3e-7 to 8.5e-4 s.
  A alone (no C, 10-07) stayed bounded to 2e-4 s: C makes the case without B worse. **B is needed; not a transient.**
- **Is the high pc the cause of the A-only mode? (2026-11-18, `verification/bench_pcK/`, asked by the user):** same bench,
  A only (`hybridPorousInterFoam_b0c0f67`, base run = `log.ii_A_c1` line for line), pc0 ÷ 10 / ÷ 100 and K ÷ 10 / ÷ 100, each
  at fixed dt 1e-7 s and with dt × 10 / × 100 (same capillary step size Co ∝ dt·K·pc0), 2,000 steps each. **Only the base run
  grows** (×1.064 per step to spread 0.2); all eight variants stay at 3e-8 to 2.3e-5 (A + B + C: 1.3e-7), no crash. My
  predictions (inertia/drag per step Λ = ρK/(μεdt) as the control, worse at low Λ as the steady-state runs T1a/T1b) failed:
  lowering Λ at fixed Co removes the mode; lowering Co at fixed Λ too. Interpretation, not tested on its own: the control is
  dt-free, τ_I/τ_D = ρK²pc0/(μ²ε²Δy²) (inertial relaxation time of the momentum-path velocity ρK/(με) over the capillary time
  of one cell): 5 at the base, ≤ 0.5 in every variant; every A run at 5 grows (ddtCorr variants, dt ÷ 2, tight p), every run at
  ≤ 0.5 is calm over its 2,000 steps (threshold not located). **pc is part of the cause, not on its own: K ÷ 10 works as well as pc0 ÷ 10, K counts twice.** Not
  explained: T1a/T1b (time derivative removed) crashed while K ÷ 100 with dt × 100 (inertia 2 % of the drag) is calm. With the
  planned yarn values (Gebart Kpar, fibre-bundle pc) the number is ~1–3 at 20 µm, × 4 at 10 µm: A alone would not be safe on
  the REV meshes, B removes the question. Design correction (Brinkman term: three numbers, not two), scoring: the study README.
  **Follow-ups (same day, predictions passed):** pc0 × 100 with K ÷ 10 (Δt ÷ 10: Co and Λ as the base, Da ÷ 10) grows exactly as
  the base (×1.065 per step, same mean α to 5 digits); pc0 × 10 with K ÷ 10 (50 kPa, 1e-12) is calm over the base's wicking time:
  K²·pc0 controls the mode, not pc0 alone (Da does not matter at ≤ 0.025). **Slit (`2D_bench`) with the original solver**
  (`be54696`, and `b0c0f67`, modified-solver keywords off): stopGuard at step 5–6 at base and safe values alike; in step 1 the wall
  cells touching the gap jump (Solidf-bug pattern of 2026-10-12): the original cannot run the slit at either point. At any K²·pc0
  is an argument, not a sweep (the bad face K comes from K_VOID, not the yarn K); E is the cause by pattern, Solidf not checked.
  The installed solver at the safe values = the base `2D_bench` within one cell (the slit is set by K·pc0). Reviewer's controls
  answered in the README. **Claims (user, 2026-11-18, README end):** the original cannot run a porous/free case (E by pattern; G
  from the strip bench); B needed at the base parameters, kept for robustness; K²·pc0 controls the A-only mode (figure); **not
  claimed: B unnecessary below some K²·pc0** (the ÷ 100 runs at Δt 1e-7 s over the stretched time are not covered and not run).
- **B fix:** boundary Da used half a cell (4× too large): on 10 µm the inlet/outlet fell out of the Darcy set, GAMG
  stalled. Boundary Da now uses the cell size.
- **Open lateral wall of the single yarn is ill-posed** (independent of A/B): on a patch with `Uwetting` fixed and `U`
  not fixed, `correctUBc.H` replaces the face flux by (Uwetting_b + UnonWetting_b)·Sf, i.e. the cell's air velocity
  projected on the tilted wall normals (|U| ≈ 700 m/s after one step). The yarn cases close the lateral wall.
- **Fixed-velocity inlets with B:** a fixed U with zeroGradient p gives no inflow on a Darcy face (flow-driven
  Buckley–Leverett): use p `fixedFluxPressure`. The wicking cases fix p: not affected.

### C — upwinded kr
Linear kr halves the water mobility of the face between a wet and a dry cell: slower front and a spurious foot ahead
of it (bench 0.2 ms leading edge 0.134/0.076 → 0.184/0.130 mm, impesFoam 0.208/0.146; 1D tail ahead of the front
2.0 → 5.8 µm original vs ≤ 0.5 µm with C). Fix: the drag keeps the linear mobility, so C does not change the momentum
equation of porous cells next to free fluid.

### E — `Solidf` bug (2026-10-12)
First 2D-bench run with free cells (strip between free layers): the wet porous cells next to the free cells emptied in
one step, then p ±1e15, dt collapse. Face-flux dump of step 1: `updateDarcyVelocities.H` recomputes `Solidf =
interpolate(Solid)` every step **without** the start-up clipping, so porous/free faces had `Solidf` = 0.5: half-active
porous fluxes with K interpolated to 0.5 m² (K_VOID 1) and the free cell's VG pc (2.5 MPa when dry): relative flux 1.6e4
vs 1e-26 on porous/porous faces. σ, contact angle and BCs had no effect. Upstream history (`git log -S`): first commit
`0a12b0b` unclipped (0.5), `cd088db` (2019-10-28) clipped to 0/1 = **no porous capillary term on porous/free faces by
design**, `98e48b9` (2020-09-11, dynamic mesh) brought 0.5 back by accident. **E restores `cd088db` but changes current
upstream behaviour for cases with porous/free faces** (results obtained with upstream code since 2020-09, possibly
published ones, used the half term). Checks: bit-identical without free cells (1D 0.1 s, all-porous bench); first-step
failure gone; a processor boundary on the porous/free faces failed with internal-only clipping and matches serial with E.

### F, G — no capillary jump at the yarn surface (2026-10-12)
With E the strip bench failed later (1.8e-5 s): the yarn drained instead of wicking. Evidence: p is the mixture pressure
p_air − α·pc in porous cells and the fluid pressure in free cells; on porous/free faces (no capillary term by design) p
was continuous, so the yarn's air pressure exceeded the gap air by α·pc (4–5 kPa, ≈ pc0 even when dry for m = 0.5). A
causality build (all porous cells U = reconstruct(φ)) ran but drained (mean yarn saturation 0.101 → 0.048 instead of
0.197). Inlet BC variants failed earlier, PLIC changed nothing: the failure sits at interior yarn/gap faces. Physical
condition: air pressure continuous next to an air-filled gap, water pressure next to a water-filled one (Mosthaf et
al. 2011). Boubaker et al. 2026 don't see it (pressure-driven 50 kPa, α·pc ~10 Pa).
- **F:** B's mixed cells rebuilt U with `pEqn.flux()/rAUf`, Mf/rAUf too large on Darcy faces (U drifted m/s per step:
  39–72 m/s at step 10 on the bench, 2.3e4 m/s in single-yarn wall cells). F uses each face's own mobility. α, p, φ
  unchanged where tested (single yarn 225 steps bit-identical; only the written U changes, 2.3e4 → 18.9 m/s). **U written
  by older binaries near walls or porous/free faces is not meaningful.**
- **G:** see the table above. Referees (strip bench, all patches closed, 0.2 ms): R1 static wet yarn + air gaps: yarn
  water 99.9999 % kept; R2 dry yarn next to a water-filled gap: imbibes (37.8 cell volumes, E: 0.04); R3 closed ramp:
  yarn water lost −0.04 % (E −42 %), profile within 0.0005 of the no-gap reference from 0.1 ms. 5 ms: R1 −0.0004 %, R3
  profile ≤ 4e-5; yarn + air gaps wicks like the no-gap reference +2–5 % (lateral air escape). Parallel and cyclic
  porous/free faces: no systematic error (differences at solver-tolerance level). A first version with the drift-form
  α flux on porous/free faces leaked (R3 −8.3 %): those faces carry `phiWetting` itself.
- **Setup rule from G:** free cells must start as pure air (α 0; at 0.002 surface-tension currents grew and a run
  collapsed at 2.58 ms).

### H, F′, I — free flow next to porous walls (2026-10-13)
Thick-wall slit (porous walls 8 cells, gap 8, 20 µm, θ 60°, 2 ms; cases in `meshing_strat_trial/slit_test/`) with G but
the original porous contact-angle model: K 1e-20 (impermeable) walls 24–68 m/s and water droplets ahead of the
meniscus; K 1e-17 rose faster than K 1e-20 (unphysical); films of α 0.1–0.4 ahead along the walls; with 4-cell walls the
rise was −35 % to +60 % off the real-wall rise depending on width and angle.
- **H:** `correctContactAngleDB` (1) computed the interface normal from α including porous cells (a saturation: water
  next to a dry wall looks like an interface parallel to it, a wet wall next to a dry gap cell like a film), (2) imposed θ
  on a band 2–3 cells deep on both sides of the surface (most of a 4–8-cell gap). Alone, H fixed K 1e-11 walls (1.4 m/s)
  but not K 1e-20 (14–49 m/s). A ghost-α variant (as `constantAlphaContactAngle`) changed nothing, not kept.
- **F′:** F's force on Darcy faces is φ/Mf, ill-conditioned when Mf → 0: the near-wall gap cells had a wall-normal
  velocity larger than the tangential one (0.87 vs 0.52 m/s at K 1e-20). With H + F′: 0.8–1.1 m/s everywhere, no
  droplets, ordering in K physical. F′ also removed the unexplained gap air jet of the strip bench (8.6 → 0.10 m/s, yarn
  unchanged to 3–4 digits).
- **I:** the gap cell was coupled to the porous cell centre (Δx) with μ interpolated with the (air-filled) porous cell:
  about a quarter of a wall's shear; near-wall/mean velocity 0.78 (real wall 0.41), rise 12–28 % too fast. I gives
  2·μ_free; bounded below by the old coupling because the exact value (2·μ_air next to a wet wall) produced 10–60 m/s air
  currents along wet walls (not understood).
- Development sequence on the 8-cell slit (an informal ablation): G only 25–68 m/s + droplets → + H 14–49 m/s → + F′
  ~1 m/s but 12–28 % too fast → + I within 2 %.

### J — water-only reservoir (2026-10-26, `verification/waterOnlyReservoir/`)
The reservoir patch let air through: on porous faces the α flux is α_b·φ_b (`phirPore` is zero on non-coupled
patches), so the inflow at α_b 0.99 carries 1 % air and an outflow carries air in proportion to α of the cell; on free
faces an air-filled cell next to the reservoir vents air. Its two parts also disagreed on the water pressure (porous
faces air at 0 Pa with S 0.99, i.e. water at −pc(0.99) = −676 Pa; free faces water at total pressure 0): in the 2D
bench ~10 % of the gap inflow left again through the yarn inlet faces. REV smoke test (old inlet, 242k cells): the
dry yarns drained the gap water column within 0.1 ms, 112 of 290 free inlet cells turned to air, air entered through
the open top/bottom and left through the reservoir face (9e-8 m³/s at 0.1 ms), α went to −0.025 in air-filled free
inlet cells, dt collapsed to 1e-14 s and stopGuard ended the run at 0.21 ms. J (keyword `waterOnlyPatches`): no air
mobility on the porous faces of those patches, α flux = total flux on all their faces, free faces closed (zero
conductance and flux) while the cell is air-rich (α < 0.5); the p BC (`tools/pOpenAir`) sets the reservoir water
pressure, hydrostatic from a reference point, so the patch can face any direction (generic: no assumption on the
wicking direction; tested on a horizontal-wicking bench with a vertical bath face).
- 1D column (inlet water at −pc(0.99), the inflow p of the old BC): air in the inlet flux +1.00 % → 0; uptake vs the
  similarity solution −4.6 % → −3.4 %, front −1.6 % → −1.1 % (predicted −2.3 / −0.6 %: the air entry explains half of
  what the earlier `ABC_waterInlet` test suggested); same step count. Inlet water at 0 Pa (bath at the inlet level):
  +4.6 % / +3.1 % (another problem), air pressure in the first cell 1.3 kPa (air can no longer leave through the inlet).
- 2D bench (inlet water at 0 Pa): water enters through the yarn inlet faces at every write (short circuit gone), all
  `check.py` checks pass; wall front 1.15 → 1.17 mm, meniscus 0.79 mm, max |U| 1.20 m/s. Horizontal-wicking variant
  (gravity across the slit): all checks pass, meniscus +2.5 % (no gravity against the rise).
- REV smoke test (inlet water at 0 Pa): past 0.22 ms where the old inlet failed; at 0.2 ms α in [−6e-20, 1], max |U|
  0.98 m/s (old 2.85), water-filled cells 0.44 m/s (old 1.73), gap water 320 cell volumes (old 142), no air through the
  reservoir face (air leaves through top/bottom), water budget closed to 1e-13. To 0.5 ms: see `NOTES_cases.md`.

## Verification

### Against the paper and analytical solutions (`verification/`, 2026-10-05 to 10-09)
- **OF9 port physics-neutral** (API renames only; porous libraries unchanged; OF8 not rebuilt for a bitwise check).
- **Gravity-driven Buckley–Leverett (paper 4.1.2):** original port and A+B+C both: plateau −0.1 %, front −0.11 to −0.16 %,
  same water deficit 0.24 % from the inlet treatment (`alphaEqn.H` divides the boundary relative flux by εα_b + 0.001;
  with + 1e-8 the deficit disappears: not changed). With p `fixedFluxPressure` + U fixed at the inlet (paper's
  setup): interior flux exact, front −0.15 %.
- **Flow-driven Buckley–Leverett (4.1.1), p `fixedFluxPressure` (needed with B):** front −0.12 % original, −0.07 % A+B+C.
- **Gravity–capillarity equilibrium (4.1.3, Brooks–Corey, 30,000 s):** original approaches the static profile (not
  fully converged); **A+B+C fails with a cell-to-cell oscillation** (roughness 0.29 → 0.89) in this counter-current, zero
  total flux case. **Open, cause not isolated.** Not present in the co-current wicking runs (local-extremum scan of every
  1D and single-yarn field: same level as the impesFoam twins).
- **1D capillary wicking vs similarity solution** (front 18.04 mm/√s, uptake 6.105 mm/√s from the inputs; 20 µm):
  impesFoam front −0.5 %, hybrid original −0.8 %, modified −1.6 %; uptake −2.2 / −4.4 / −4.6 %. Split of the hybrid's
  −4.6 %: ~2 % from the 1 % air its inlet BC lets in, ~2.5 % physical air back-pressure (the similarity solution assumes
  uniform air pressure: with μ_air/100 both solvers are within 0.3 %), ≤ 0.3 % numerics (one mesh). The modified solver
  removes the original's spurious foot ahead of the front. `1D_vertical_hybrid` 0.1 s vs impesFoam: mean α −1.1 to −4.8 %.
- **Single yarn (3D):** original diverged within 10 steps; modified runs to 0.1 s (mini03, 11.9 h, mean α 0.899 vs
  impesFoam 0.904).
- **Coats time step (checked 2026-11-04):** the hybrid solver has no porous dt limit (OpenFOAM's VoF `setDeltaT.H`: `maxCo`,
  `maxAlphaCo`, `maxDeltaT` only); the coded `coatsTimeStep` (first in `trialWicking/1D_vertical_hybrid/system/controlDict`,
  then `tools/`) is impesFoam's `CoatsNo.H` term by term (flow df_w/dS·Σ|φ|, gravity d(λaλb/λt)/dS·KΔρΣ|Sf·g|, capillary
  2|dpc/dS|·Σ K·A/d·λaλb/λt, all ×dt/(εV)). Differences: impesFoam's gravity part carries a factor Σ|φ|/(Σ|φ| + n·1e-15),
  which drops it in cells without flux (`coatsTimeStep` keeps it; gravity is ~1e-5 of the capillary part here); limit
  `CoatsMaxCo` instead of `maxCo`; dSmax from the last step's |Δα|/dt instead of impesFoam's predicted |div φ_b|/ε; kr and pc
  re-implemented in the function object with the hybrid library's Se clipping [1e-4, 1 − 1e-4] (impesFoam's library: no
  clipping in kr, VSMALL in dpc/dS; same values in our range), Brooks–Corey + Van Genuchten assumed (the selected models are
  not checked). `tools/` adds: porous cells only, faces porousFace·k0f (all faces of a porous cell, boundary included, as
  impesFoam), capillary-wave limit. Measured, 1D twins (`1D_vertical_impes_inletRes` vs `1D_vertical_hybrid`, logs of
  2026-09-30 / 10-01): both at Coats CFL ≈ 0.50, dt within 0.2 % from 1 to 30 ms (5.92 / 5.93e-7 s at 1 ms, 6.19 / 6.19e-7
  at 30 ms), 10 % apart at 50 ms (front at the top), 139,642 / 145,652 steps to 0.1 s. anisoImpesFoam (tensor K) builds
  the Coats number as a tensor with the full face Kf summed over all faces and takes the largest component: for a yarn
  cell Kpar on all 6 faces instead of 2Kpar + 4Kperp (dt ~2× smaller at Kpar/Kperp 4.6); `coatsTimeStep` sums the
  solver's k0f, the coefficient its capillary flux uses on each face.

### Free-surface part and porous/free coupling (`verification/slit_freeSurface/`, runs in `meshing_strat_trial/slit_test/`, `2D_bench/`)
Tables and figure regenerated from the runs on 2026-10-15 (`slitVerification.py` → `summary.md`, `slit_verification.png`;
the earlier numbers here came from terminal output and were partly rounded).
- **Real-wall slit (S0) vs the analytical slit rise (Bosanquet):** +2.1 to +10.4 % at 1 and 2 ms (gaps 4/8/15 cells,
  θ 40/60/80°), always fast, largest for the 4-cell gap; total-pressure inlet. Stock interFoam on the same slit = our
  solver to 0.001 mm.
- **Impermeable porous walls (K 1e-20, G + H + F′ + I) vs real walls:** within 1.4 % at all widths and angles (2 ms, P / S0:
  gap 4: 1.322 / 1.316 mm; 8: 1.252 / 1.245; 15: 1.006 / 0.994; θ 40: 1.558 / 1.537; θ 80: 0.719 / 0.719), max |U| 0.50–2.17
  m/s (2.17 at θ 40°). P runs (scratch H build) = installed `b525086` bit-identical (V twins, α/U/p at 2 ms).
- **Permeable walls:** gap rise monotone in K (1.252 > 1.214 > 0.782 mm at 2 ms for K 1e-20 / 1e-14 / 1e-11); K 1e-11 walls
  fed sideways by the gap (wall front 1.15 vs 0.87 mm without gap). 10 µm vs 20 µm (K 1e-11): 20 µm faster, meniscus
  +7.5 → +3.7 %, wall front +9.3 → +5.0 % from 0.5 to 2 ms. Water budget ~1e-25.
- **`2D_bench/check.py`:** run/conservation checks plus ordering checks (meniscus below the impermeable rise, wall front
  ahead of the walls-alone estimate, front uniform across the wall). Plausibility, not quantitative validation.
- **Contact angle 0° and 50° (2026-12-15, `verification/slit_theta/`, installed `4bb5d2e`, 8-cell gap, 2 ms):** H holds below
  the 40–80° tested before: porous K 1e-20 walls = real walls within 1.3 % (50°) and 0.3 % (0°), both +7–8 % above Bosanquet as
  at 40–80°; no film running ahead along the walls at 0° (wall rows lead by 35 µm, a circular meniscus 41 µm); max |U| ≤ 2 m/s.
  K 1e-11 walls: gap h² follows cos θ (×1.29 at 50°, ×1.90 at 0°), wall front 1.14 / 1.20 / 1.34 mm (60 / 50 / 0°). Asked by
  the user: a wet-surface angle for `theta0` (the gap meets wet yarn), the dry fibre angle kept in pc(S); Cassie estimate on
  wet yarn 37–54° (θ_Y 53–80°), 0° = upper bound. Not tested in 3D (the study 2c corners); no set-up changed.
- **Meniscus:** depth resolved only 1–2 cells at 8–15 cells across; the rise is right because the contact angle sets
  the normal at the wall. One pressure-jump measurement during the rise (8 cells, θ 60°): 340–410 Pa vs 2σcosθ/w = 450.
- **Not validated quantitatively: the coupled physics** (how much water the yarn takes from the gap, the interface
  pressure jump). Needs a fibre-resolved reference or an experiment.

### Regressions (bit-identical)
- Without free cells, every change since C: 1D 0.1 s and single yarn (225 steps / 1e-5 s) for E, F, G, H–I builds
  (last check 2026-10-13 with `b525086` vs stored results and vs `1b007d8`).
- Keywords off: `b525086` = `1b007d8` on the slit; G off/on without porous/free faces: identical.
- H fix `0f6c6d4`: 2D bench serial bit-identical to `b525086`; installed build = tested scratch build (serial and split
  runs) (2026-10-26, `verification/parallel_H/`).
- J `be1a3ab` without the keyword: 1D column 0.03 s bit-identical to the stored `verification/wicking1D/ABC`; 2D bench
  2 ms numbers identical (2026-10-26, `verification/waterOnlyReservoir/`); `tools/pOpenAir` without the keyword: same
  numbers.

## Diagonal tensor K: change T (decided with the user 2026-10-27; committed `4bb5d2e`, 2026-11-05; checks in `verification/tensorK`)

Yarn-aligned permeability K = Kperp·I + (Kpar − Kperp)·t t, as `build_fields.py --k-mode tensor` already writes it
(volTensorField `0/K`, Kpar/Kperp from Gebart with `VF_YARN`, `R_FIBRE`, `PACKING`). The REV studies it is for and
their estimates: `NOTES_cases.md`, REV case status. **Decisions:** K diagonal in the mesh axes only (`ORIENTATION
"axis"`: t = x or y exactly); **harmonic** face value of the normal components on all porous faces; one commit in the
solver repo with `CHANGES_of9-port.md` updated (letter to assign: "K" would clash with the permeability).

**Review against `8a97d02` (2026-11-02): the list below holds, with these corrections. The user writes the code, guided step by step, proposed letter T.** K reaches the
solution only through `k0f`: `Ur`, `Uwetting`, `UnonWetting` are output only unless fixed on a patch (`alphaEqn.H:78`, `:89–118`; on a patch with a fixed `Uwetting`, `correctUBc.H` puts the computed `UnonWetting` of the boundary cell into the flux: 1D cases' outlet, tensor check 3); K cancels in M1/M (`PcCoeff`) and in L/M (`rho`, `alphaEqnSubCycle.H:43`, missed
below). k0 = K_xx, not tr K/3 (tr/3 rounds, K cancels anyway). Face normal = the exact mesh axis, not Sf/|Sf| (rounding: a tensor K0·I would not give K0). K stays AUTO_WRITE: it is read from the time
folder, NO_WRITE would break every restart. Coats gravity part: ĝ·K·ĝ of the cell × Σ|Sf·g| instead of surfaceSum(k0f·|Sf·g|): exact for g along an axis, same value as the scalar code for K0·I.
`trialWicking/*/system/controlDict` have their own Coats copies (needed for check 3). Private test copy of the design (session scratchpad, never installed), measured: bench 108 steps, serial: installed = scalar
K = tensor 1e-11·I bit-identical (α, p, U, φ, 17 digits); cut REV (K 1e-12) 62 steps, 4 cores: installed = scalar K bit-identical; scalar against tensor K0·I bit-identical once coupled faces with equal values use the formula of `fvc::interpolate` (w·K + (1 − w)·K, which rounds when w ≠ 0.5; with K itself: dt identical, fields within 9e-13 relative). `Uwetting`, `UnonWetting`, `Ur` differ in the last digits (order of the products), output only. Yarn-aligned tensor (Kpar 1e-11, Kperp 2.2e-12; S1: VG 5000 / 0.5, θ 40°, L) on the cut REV, 203 steps: stable, budget closed, dt 2.65e-7 s at the Coats limit (REV scalar 1.25e-7 s, estimate ×2), K 2.5 MB per write for 63,700 cells (REV ~10 MB). A full solver compile takes 5 min. Anisotropic physics not tested: checks 3–6 below.

**State 2026-11-05: committed as `4bb5d2e` (docs `11d060b`), installed; the record of the steps and checks below:**
- Done: step 0 `Make/files` builds `hybridPorousInterFoam_T` (revert to `hybridPorousInterFoam` before the commit); step 1 K read as scalar or tensor
  (`createPorousMediaFields.H` top, `KisTensor`, `KScalar`/`KTensor` autoPtr, k0 = K_xx); step 2 new `tensorKFaces.H` (axis normal, diagonal
  guard, internal and boundary k0f; coupled equal values w·KP + (1 − w)·KN) and its include after `k0f`; step 3 G's block writes k0f only for a
  scalar K (`if (!KisTensor)`), counting unchanged; step 4 fatal error if a porous face is not a Darcy face (after the Darcy face count);
  step 5 (2026-11-04) `updateDarcyVelocities.H`: block with `const volVectorField forceWetting`/`forceNonWetting` (−∇p_phase + ρg in the mixture
  form), `if (KisTensor)` Solid·(kr/μ)·(KTensor() & force), else the old Solid·M·force; step 6 (2026-11-05, this repo, not the solver's)
  `meshing_strat_trial/tools/coatsTimeStep`: K lookup replaced by a per-cell `Kg` (scalar K: its values; `volTensorField` K: ĝ·K·ĝ, ĝ =
  g/max(|g|, vSmall)), gravity term `Kg[i]`, the old-solver fallback looks K up as a scalar itself.
- Measured after steps 1, 2 and 3, and again after 4 + 5a and 4 + 5b (2026-11-04; each build against the installed `8a97d02`, scalar K): 2D bench
  108 steps serial and cut REV (study 2d S1) 62 steps on 4 cores bit-identical (α, p, U, φ, `alphaPhi0`, `Uwetting`, `UnonWetting`, `Ur`, K, 17
  digits). Step 4's guard runs only with a tensor K: compiled, not exercised yet. No tensor run yet. Step 6 (2026-11-05, `_T` with the old
  `coatsTimeStep` from git `HEAD` against the new one, same two cases): Coats line and `deltaT` identical at every step (109 / 63 lines), all
  fields bit-identical; the tensor branch compiles, not run yet. Scratch regression scripts (`regress.sh`, `regress6.sh`) are lost with `/tmp`
  at each laptop restart: rebuild from the procedure below (the bench also needs `tools/pOpenAir`, its `0/p` includes it).
- Step 7 (2026-11-05, `meshing_strat_trial/REV/build_fields.py`): `K_PAR`/`K_PERP` (None) in the CONFIGURATION block, `--k-par`/`--k-perp`
  in `parse_args` (in the `global` list), `ap.error` if only one is given or without `--k-mode tensor` (both tested); `main()` replaces
  Gebart's values when given, the summary line says "given (--k-par/--k-perp)". Measured (scratch builds of the REV, `--cut-cells binary
  --wick-axis y --zpad 3`, 11 s each): without the new options `0/` and `blockMeshDict` byte-identical to the `HEAD` script (scalar 1e-11 and
  Gebart tensor); `--k-par 1e-11 --k-perp 2.2e-12`: yarns 0–4 (49,433 cells) diag(2.2e-12, 1e-11, 2.2e-12), yarns 5–9 (29,095 cells)
  diag(1e-11, 2.2e-12, 2.2e-12), no off-diagonal term, free cells exactly 1·I, every porous cell owned (78,528 porous, 163,532 free, as the
  scalar REV); `--k-par 1e-11 --k-perp 1e-11`: every porous cell exactly 1e-11·I (input of check 2). Yarn axis = longer in-plane extent of the
  whole STL body (0–4: y, 4.00 vs 0.32 mm; 5–9: x, 2.73 vs 0.34 mm); a cell takes the axis of the yarn with the largest fraction in it.
- **Checks 1 and 2 pass (2026-11-05, `verification/tensorK/`, runs rebuilt by its `makeCases.sh`; `_T` rebuilt 10:12 from the
  recorded `solver/T_steps0-5.patch`):** check 1, scalar K: 1D column 0.03 s = stored `verification/wicking1D/ABC` (360 files, 30
  writes); 2D bench 2 ms `_T` = installed (48 files, Coats/deltaT at all 8,447 steps). Check 2, tensor K0·I against scalar K0
  (bench 2 ms serial; cut REV S1 0.5 ms, 4 cores, x cyclic): α, p, U, φ, `alphaPhi0` and the Coats/deltaT line of every step
  identical; `Uwetting`/`UnonWetting` differ by ≤ 4.4e-16 relative, `Ur` ≤ 2.5e-13 (rounding of the product order, output
  only); guards passed.
- **Check 3 (2026-11-05, same folder; 1D column of `wicking1D/ABC`, K 2.5e-12 along the column, 1e-11 across, 0.12 s, the
  column's own Coats copy replaced by `tools/coatsTimeStep`; x and z columns = the y mesh rotated by `transformPoints`,
  exact):** x and z columns = y column (α, p, φ, `alphaPhi0`, Coats/deltaT at all 48,929 steps identical; vectors identical
  after the rotation): each face takes its own axis component, the Coats gravity term ĝ·K·ĝ too. √K scaling: the K/4 column
  at 4t = ABC at t within 1e-6 (front within 0.002 µm, ratio of the fitted rates 0.5000). Tensor y column against scalar
  2.5e-12: round-off only (α 2.6e-13 relative at 120 ms), not bit-identical as predicted: the fixed `Uwetting` of the
  outlet makes `correctUBc.H` use the computed air velocity of the last cell, which step 5 rounds differently.
- **Check 5 passes (2026-11-05, same folder):** saturated 1D column, K_y 1e-11 | 2.5e-12 in series (one jump face), p 1000 / 0
  Pa, gravity on, p tolerance 1e-12: tensor run = exact series solution (flux −7.9e-12 relative, cell p within 4e-9 Pa); the
  scalar run follows the linear jump face instead (+0.21 % flux, p up to 1.6 Pa off): harmonic = series resistance, as decided.
  The scalar path keeps its linear porous/porous faces (bit identity with `8a97d02`); the scalar REV has no jump between porous cells.
- **Check 6 (2026-11-05, same folder): 2D bench, walls diag(Kpar 1e-11 along the slit, 2.2e-12, Kperp 2.2e-12), serial and 2
  processors.** Serial: the walls draw less from the gap, meniscus 0.930 mm at 2 ms (scalar walls 0.790, impermeable 1.159);
  wall front surface / back 1.190 / 1.150 mm (scalar 1.150 / 1.150): the surface rows lead (wetted higher by the gap, Kpar
  along the slit), so the predicted mean front < 1.15 mm failed (1.170); front no longer uniform across the wall (60 µm);
  budget 4.9e-15. Parallel, boundary on the lower wall surface: meniscus and fronts within 0.021 µm of serial, asymmetry as
  the scalar control; max |Δα| 6.1e-3 (5.5× the scalar control, predicted ≤ 3×) from a transient at the inlet columns at
  0.65 ms, which also appears in the scalar control (1e-3 at 0.60 ms) and in neither mid-gap split (≤ 3e-4; elsewhere 2.1e-3
  tensor, 2.5e-3 scalar). Origin: the processor boundary on a porous/free surface meeting the inlet (open issues), amplified by
  the anisotropic walls; tensor faces on processor patches are bit-identical to scalar (check 2).
- **Check 4 (2026-11-05, same folder): 2D spreading box, K diag(2.5e-12, 1e-11), no gravity, 10 ms.** (a) Tensor run = isotropic
  1e-11 on the mesh stretched ×2 along x: α within 1.5e-11, same 52,396 steps, identical dt: exact. (b) anisoImpesFoam (walls as
  `symmetry` patches: its `darcyGradPressureAniso` fails on OF9, `NOTES_cases.md` impesFoam findings): fronts within 2.5 % (y) and
  0.7 % (x), aspect within 1.8 % from 2 ms (predicted 3 % / 2 %), aspect 1.59 → 1.86 at 8 ms in both; anisoImpesFoam ahead and
  wetter as the 1D twins. The x front left my 0.8 mm box at ~9.2 ms, so the predicted aspect at 10 ms could not be evaluated.
- **All six checks done (2026-11-05); committed by the user:** solver `4bb5d2e` (code) and `11d060b` (`CHANGES_of9-port.md`, section 14),
  this repo `7593c42` (`tools/coatsTimeStep`, `build_fields.py`, `verification/tensorK`, notes). Installed binary = tested `_T`
  (byte-identical). Both repos pushed (user); open: pull + rebuild on mini03 after the `Bbox_full` check (user); the `coatsTimeStep` header writes g.K.g for
  ĝ·K·ĝ (content point, not fixed); the REV runs with a tensor K (studies (a), (b)) wait for `Bbox_full` (`NOTES_cases.md`).
- Regression procedure (scratch, disposable): copy `0`, `constant`, `system` and `caseSetup` of `2D_bench` and of
  `verification/study2d_gapRise/S1_K1e-12_t40` with `endTime` 2e-5 / 5e-5 s, one write, `writePrecision 17`, no `dsLocator`, `tools/` next to
  the copies; run installed and `_T` (cut REV: serial precompile, `decomposePar`, `mpirun -np 4`, `reconstructPar`), `cmp` the fields.

**Why diagonal is simple and exact here:** since A every porous flux is a two-point flux k0f·snGrad·|Sf|
(`phiWetting`/`phiNonWetting` in `alphaEqn.H`; `phiDarcyExplicit`, the p Laplacian with `rAUfD = Mf` and F's
reconstruct in `pEqn.H`), the gravity term is Lf·(g·Sf). On an axis-aligned Cartesian mesh with diagonal K the exact
face flux is (n·K·n)·snGrad·|Sf| and (K·g)·Sf = (n·K·n)(g·Sf): replacing k0f by the normal component of K is the whole
flux change; `alphaEqn.H` and `pEqn.H` stay as they are.

Where K enters (solver `c3dbf48`, installed `be1a3ab`; checked 2026-10-27) and what changes:
- `createPorousMediaFields.H:3` `volScalarField K` (read from the time folder, AUTO_WRITE), `:16` k0 = K, `:17` k0f =
  interpolate(k0) (linear: `default linear` in the cases). Read the field class: volScalarField → old code untouched
  (bit-identical); volTensorField → k0f = 1/(w/Knn_P + (1 − w)/Knn_N) with Knn = n·K·n of each cell, on internal and
  coupled faces. Free cells K_VOID·I; k0f on free/free faces acts only through the (negligible) drag.
- G's harmonic block (`createPorousMediaFields.H:163–205`, porous/free faces, internal and coupled): same formula
  with the normal components (the general rule above includes it).
- Darcy-face test `Daf = k0f·deltaCoeffs²` (`:221`, boundary factor 0.25): unchanged, now with the normal component
  (Kpar 4.2e-12 at 20 µm: Da 0.011 < `darcyFaceMaxDa` 0.1).
- `updateVariables.H`: face mobilities from k0f (`:41` on) unchanged; `MfLinear` (`:13`), `Dragf = 1/MfLinear`,
  `Drag = average(Dragf)·Solid` (`:49–50`) then average the inverse normal mobilities of the faces: no change needed.
  Cell mobilities M1, M2, M (k0·kr/μ) enter `PcCoeff` (`:64`) only as M1/M (K cancels): any scalar k0 (e.g. tr K/3).
- `updateDarcyVelocities.H` Uwetting/UnonWetting = Solid·M1·(…): (K & (…))·kr/μ. Used by Ur, `correctUBc.H` on
  patches with a fixed Uwetting, and the written fields.
- `UEqn.H:12` `fvm::Sp(Drag, U)` takes a scalar only: acceptable because with G every face of a porous cell is a
  Darcy face, U of Darcy cells is overwritten by reconstruct(φ), and the drag enters only through rAU/HbyA
  interpolated on porous/free faces (F′) and porous cells next to non-Darcy boundary faces. Estimate at the REV dt
  (1.25e-7 s): inertia ρ/(ε·dt) ≈ 1.6e10 vs μ/K ≈ 1e8 (water, 1e-11) and 1.1e9 (Kperp 9.2e-13).
- Guards (fatal errors with a tensor K): off-diagonal components above 1e-6 of the largest diagonal one; a face normal
  not along x, y or z; a porous face that is not a Darcy face (the momentum path would need a tensor drag).
- Libraries: no K (`porousModels`: kr and pc only; `porousInterfaceProperties`: none).
- Output: K is AUTO_WRITE, a tensor K is written at every write (9 components; REV ~10 MB per write, estimate):
  consider NO_WRITE for the tensor.

Outside the solver:
- `meshing_strat_trial/tools/coatsTimeStep` reads `lookupObject<volScalarField>("K")` (lines 46–47): fatal with a
  tensor K. Its capillary sum already uses the solver's `k0f` (then the normal component); the gravity part
  `K[i]·(ρa − ρb)·sumSfg[i]` (line 146) → `surfaceSum(k0f·|Sf·g|)` as in anisoImpesFoam's `CoatsNo.H`. Keep the old
  expression for a scalar K (bit-identical).
- `build_fields.py` sets Kpar/Kperp only through Gebart (`VF_YARN`, `R_FIBRE`): add `--k-par`/`--k-perp` for the REV
  study (a). `ORIENTATION "texgen"` gives off-diagonal terms (rejected by the guard). `Allpre` of `REV/` calls
  `--k-mode scalar --k-scalar 1e-11`.
- `pOpenAir`, `liquidBalance`, `waterBudget`, `stopGuard` and the Python scripts other than `build_fields.py` do not
  read K.

**Harmonic vs linear (decided: harmonic).** Same Knn on both sides (inside a yarn; the 3,221 warp/weft z-contacts of
the REV, Kperp on both sides): same value, except that the harmonic of two equal values can differ from K by an ulp
(apply it only where the two values differ to keep isotropic cases bit-identical). Different Knn: the 1,236 warp/weft
x/y contacts of the REV (Kpar | Kperp; Gebart: harmonic 1.5e-12, linear 2.6e-12); harmonic = resistances in series.
Now: linear on porous/porous faces (uniform K: the same), harmonic on porous/free faces (G). Face counts:
`NOTES_cases.md`, REV geometry.

**Full tensor (off-diagonal, `ORIENTATION "texgen"`, crimp-following): not planned.** OpenFOAM's tensor Laplacian
(`fvm::laplacian(-Mf, p)` in anisoImpesFoam) takes the normal part implicitly and the cross part with interpolated
cell gradients (`fvc::dotInterpolate(SfGammaCorr, fvc::grad(p))`, `gaussLaplacianScheme.C:117`), and anisoImpesFoam's
capillary flux is `interpolate(dpcdS·grad(Sb))` (`updateSbProperties.H:22`): the averaged-gradient stencil A removed.
The cross terms would also be needed consistently in phiWetting, phiNonWetting, phiDarcyExplicit and the p equation
(φ = φW + φNW for B), in the upwinded kr (C) and on G's porous/free faces (harmonic of a full tensor undefined); no
MPFA in OpenFOAM. With "axis" the crimp is a staircase in z whose steps pass z-faces at Kperp (penalty not
quantified, crimp angle not measured). Boubaker et al. 2026 used a diagonal Gebart tensor per tow; their data
availability statement offers data on request, nothing about the code.

Checks after the change (predictions written before the runs):
1. Scalar K file: bit-identical (1D column 0.03 s vs the stored `verification/wicking1D/ABC`; 2D bench 2 ms).
2. Tensor K = 1e-11·I: same as 1 (bit-identical with the harmonic applied only where the values differ).
3. 1D column with a diagonal K, column along x, y and z: front 18.04·√(K_axis/1e-11) mm/√s (the similarity solution
   scales with √K at fixed pc0); the transverse components have no effect.
4. 2D anisotropic spreading (inlet on part of an edge, K_xx ≠ K_yy) vs anisoImpesFoam: with a diagonal K its
   cross-term correction is exactly zero on axis faces (SfGammaCorr = 0), differences only from its interpolated
   capillary stencil; front aspect ratio → √(K_xx/K_yy) at late times.
5. K jump in series (two layers of different Knn along a water-filled column, steady pressure-driven flow,
   capillarity off; to design): flux = Δp/(μ·Σ L_i/K_i), exact with harmonic faces.
6. 2D bench with anisotropic walls (Kpar along the slit, Kperp across): `check.py` passes; split bench parallel =
   serial.

### Study 2c — coupling next to a nearly saturated yarn wall (`verification/study2c_nearSaturation/`, 2026-10-29)
From the REV_lowpc diagnosis (`NOTES_cases.md`). 2D bench `standardOpenBC/bench_B` (G + H + F′ + I, J, θ 60°), walls
pre-saturated at S_w, gap meniscus suction 450 Pa; solver `be1a3ab`. **Predictions (before the runs):** N0 (low pc,
S_w 0.91, wall pc 448 Pa ≈ suction) reproduces the fast currents (> 5 m/s on ≥ 10 % of the steps after 0.2 ms, dt
dips, smeared cells ≥ 3× N2); N1 (low pc, 0.97, 214 Pa) as N0 or stronger, walls feed the gap; N2 (low pc, 0.5,
2.5 kPa) and N3 (base pc, 0.91, 2.26 kPa) calm (≤ 1.5 m/s); **N4 (base pc, 0.995, 448 Pa) decides**: like N0 if
the near-equilibrium state is the trigger, calm if the low-pc curve itself is. Decision table and phases 2
(G/H/F′/I/θ ablations) and 3 (kr of yarn/gap faces, scratch variants) in the study README.
**Results phase 1 (2026-10-29): no run reproduces** (max free |U| 1.07–1.28 m/s after 0.2 ms in all five, no step
above 5 m/s, budgets ≤ 1.6e-14 of the water); N0, N1 predictions fail, N2/N3 calm in velocity (dt dips from the
Coats limit while the walls imbibe), N4 not informative. The near-equilibrium state alone (flat 2D wall, uniform
saturation, 8-cell gap) is not enough; candidates left: saturation gradient along the wall, θ 40°, gap width, 3D
edges/corners, gap water from below, dt.
**Phase 1b predictions (before the runs):** N5 (wall S profile of the REV flank, 0.98 → 0.1 over 0.97 mm)
reproduces; N6 (θ 40°, S_w 0.84), N7 (4-cell gap, S_w 0.78) and N8 (dt ≤ 2.5e-7 s) calm.
**Results phase 1b:** all four calm (per-step max free |U| 0.99–1.54 m/s); N5 fails its prediction. **None of
nine 2D configurations reproduces**: the trigger needs the 3D REV geometry. Phase 1c predictions (truncated REV,
y < 0.7 mm, 91 × 35 × 20 cells): T0 (low pc, θ 60°) reproduces the full-REV `lowpc_t60` (~8 m/s at 0.4–0.5 ms);
T1 (base pc, θ 60°) calm (≤ 1.5 m/s).
**Results phase 1c:** T0 reproduces the full REV to 2 digits (every step > 5 m/s from 0.40 ms). Onset at 0.395 ms in
one free cell with 3 yarn faces, (1.668, 0.231, 0.060) mm: at 0.5 ms (α 0.28, p 517 Pa) air enters from its 3 free
faces (+1.6 to +4.9 m/s, against the pressure difference) and leaves through its 3 yarn faces into 55–61 % water-filled
yarn at 3–5 m/s Darcy velocity; cell pressure and through-flow grow together. Hypothesis (not tested): feedback of
surface tension in the corner pocket, air mobility of the yarn/gap faces taken from the gap cell (C), and F′ (cell
velocity from the Darcy fluxes, carried onto the free faces). Phase 2 predictions: F′ off calm; θ 90° weaker; I off
unchanged; G off and H off inconclusive.
**Results phases 2–3 (cut REV):** base pc calm (0.72 m/s at 0.5 ms, corner cell dry); F′ off: generic spurious air
currents (1,500–2,150 cells > 1 m/s) but the corner cell still pumps air, steady (±1–2 m/s, p 227 Pa): F′ amplifies
×2–3, surface tension drives (air enters against Δp); K1 (both kr from the yarn): gaps drain faster, corner stays
dry, inconclusive for the leak; K2 (air kr only): running. Code: the surface-tension force is dropped on every Darcy
face (`pEqn.H:38/:65`), and with G the Darcy faces use the free cell's VOF pressure as both phase pressures.
**Variant G2 (planned, predictions in the study README):** pc = −σκ in free interface cells (same mixture form as the
yarns); prediction: corner pump removed on the cut REV, bench regression within 5 %.
**Results phases 3–4 (2026-10-29, scratch binaries, patches in `verification/study2c_nearSaturation/solver/`, all
bit-identical to `be1a3ab` with the keyword off):** K2 (air kr of yarn/gap faces from the yarn): pump no longer
grows (steady, decaying 1.5–2.6 m/s to 1 ms, corner pressure still 416 Pa), gap water within 3 %, bench identical,
no dt dips. G2 (pc = −σκ for α > 1e-3): fails (cells with a trace of water get a meaningless curvature that pulls
water out of wet yarn: dt 1–6e-8 s). G2b (pc = −w(α)σκ, w 0 below α 0.05, 1 for 0.15–0.85): pump removed (corner
p −13 Pa, max free |U| 1.1 m/s at 0.45–0.5 ms), bench all checks pass (meniscus +1 cell), gap water within 7 %, but
stiff water-exchange episodes at gap menisci touching yarns (dt dips on 17 % of the steps). Decision on a solver
change: with the user.
**2026-10-29: the user chose K2.** Phase 5 predictions (cut REV at θ 40°, the 3059 configuration): baseline T11
reproduces 3059 (> 5 m/s by 0.5 ms, more gap water); with K2 (T12, 2 ms) per-step max free |U| ≤ 3 m/s after 0.2 ms,
no stopGuard, gap water within 10 % of T11.
**Results phase 5 (final):** T11 = job 3059 (gap water 1,461 cells and y-yarn front 0.511 mm at 1 ms in both, fast
currents to 14 m/s, every step > 5 m/s from 0.5 ms). T12 (K2) to 2 ms: no step above 5 m/s, steady 1.3–1.6 m/s from
0.6 ms, gap water within 3 % of T11, dt median 3.9e-7 s (T11 2.7e-7), no dips; transients of 3.3–3.5 m/s at 0.4–0.55
ms. K2 regressions: 1D bit-identical, slit (K 1e-20) U/p/φ bit-identical, bench identical numbers. **K2 suppresses
the REV_lowpc failure mode; next: solver commit (with the user) and full-REV validation on mini03.**

### Study 2d — can the solver carry free water rising in the gaps? (`verification/study2d_gapRise/`, 2026-10-30)
Asked by the user: REV_lowpc with L is stable but the gap water stays low (T12: top 0.231 mm at 2 ms, yarn front 0.632 mm).
Cut REV of study 2c, solver `8a97d02` (A–L), 3 ms. S1 K 1e-12, VG 5000 / 0.5, θ 40°; S2 as S1 with θ 30°; S3 as S1 with VG
1000 / 0.4. **Predictions (before the runs):** all stable (no step above 5 m/s after 0.2 ms, ≤ 3 m/s from 0.6 ms); S1 dt
median 5e-7 to 1.25e-6 s, y-yarn front 0.45–0.55 mm at 3 ms, gap water at 1 ms ≥ T12 (1,505 cells), gap top ≥ 0.30 mm at
3 ms, more likely below 0.5 mm than above; S2 gap top ≥ S1 + 0.04 mm; S3 yarn front 0.35–0.45 mm, gap water ≥ 1.2 × S1, gap
top ≥ S1. **Success: gap top ≥ 0.5 mm by 3 ms, stable.** Decision table in the study README. Added after the first look at
1 ms (all stable, gap top 0.19–0.21 mm, θ acts most): S4 as S1 with θ 20°: prediction gap water ≥ 1.2 × S2, gap top ≥ S2 + 0.04 mm
at 3 ms, ≤ 5 m/s. Added at 16:41 (S3 stopped at 1.62 ms to free its cores): S5 as S1 with the initial gap column to y 0.33 mm, past the
opening at y 0.16 mm where the slots around yarn 5 end: gap top ≥ 0.5 mm by 1 ms if the solver carries a meniscus bridged between
the y-yarn flanks, ≤ 3 m/s from 0.6 ms; otherwise the column retracts below 0.3 mm. Added at 17:05: S6, set C (K 2e-11, VG 500 / 0.4, θ 40°) on
a longer cut (y < 1.2 mm), every yarn at S ≥ 0.9, so nothing drains the gap: gap top ≥ 0.5 mm by 1.5 ms, ≥ 0.84 mm by 3 ms, ≤ 5 m/s; stuck at an opening
means the barrier is the geometry.
Added at 18:20, after S6 at 1.4 ms (top of the water connected to the bath 0.271 mm, rows ≥ 20 % water to 0.19 mm): S7 = S6 with θ 20°: connected top ≥ S6 + 0.1 mm at 1.5 ms, rows ≥ 20 % water above 0.25 mm, ≤ 6 m/s.
Added at 18:50, closed yarns (K 1e-20, θ 40°, cut y < 0.7 mm): S8 bath at the edge y = 0: connected top ≤ 0.30 mm at 3 ms (flanks facing over 2–7 cells only); S9 the previous student's direction, water under the
fabric, through the thickness: ≥ 50 % of the free cells water up to mid-thickness by 1 ms. (The previous student's interFoam cases, `~/group_repository/textailes/water/mono-region/`: bath at z, g = 0, body-fitted.)
Added at 19:30: bath plane moved to the middle of a gap (mesh y 0.333–1.5 mm): S10 closed yarns: rows ≥ 50 % water up to 0.5 mm by 1 ms, connected top about 0.84 mm by 3 ms, second gap rows < 20 %; S11 set C, dry yarns: connected top ≥ 0.5 mm by 3 ms, rows ≥ 20 % up to 0.45 mm, ≤ 5 m/s.
**Results S1–S5 (2026-10-30, tables and scoring in the study README):** all stable (≤ 4 m/s, no step above 5 m/s, L holds at K 1e-12). No set reaches 0.5 mm: gap
top at 3 ms 0.231 / 0.271 / 0.291 mm for θ 40 / 30 / 20° (K 1e-12, base pc), still rising at 0.04 mm/ms at θ 30 and 20°; no row above y 0.19 mm is ≥ 20 % water, so that top is
corner water, no gap is filled. Lower K gives less gap water (S1 1,178 cells at 1 ms, T12 1,505). S5 (column to 0.33 mm) retracts to y 0.19 mm in the 20 % sense, ~3,000 cell
volumes out through the open top and bottom. **In job 3059 the gap top stays between the heights where the y-yarns reach S_eq (yarn pc = gap suction 2σcosθ/w) for w 300
and 160 µm;** not a hard limit (S1, S2, S4 climb with S_eq reached only at y ≤ 0.05 mm). No run has reached the second gap yet. **Evening: the bath plane decides.** Closed yarns (K 1e-20, θ 40°): S9, water under the fabric, ≥ 91 % water up to z 0.14 mm by 0.7 ms (the previous student's behaviour, on our mesh and plain weave: pass); S8, bath on
the half crossing yarn at y = 0, connected top 0.25 mm at 2.5 ms; S10, bath at y 0.34 mm mid-gap, connected top 0.81 mm by 0.6 ms, the gap filled up to the crossing yarn. **The solver carries water around the yarns; the half-yarn bath of the REV blocked it.** S6 (S ≥ 0.9, bath on the half yarn): connected top 0.31 mm at 3 ms. S10 to 3 ms: first gap rows ~75 % water near the bath, top 0.892 mm just past the opening at 0.84 mm, second gap not filled (films only), ≤ 3.9 m/s. **S11 (set C, dry yarns, mid-gap, 0.93 ms): max free |U| 17–32 m/s from 0.4 ms in the slots around yarn 6 (T12 ≤ 3.5 m/s): stronger than the currents L kept down at pc0 1000; dt, α and budget fine. Cause not known.** 2026-11-02: the same current on the full REV (`REV_gapflow`, job 3065, 41 m/s at the 1 ms write) diverged at 1.386 ms; not pursued, decision of the user (setup not physical; `NOTES_cases.md`, REV case status).

## Open issues

Solver behaviour:
- **Air pump in free cells with several porous/free Darcy faces (found 2026-10-29, Study 2c):** surface tension raises
  the pressure of a partly filled free cell (concave staircase corner of a yarn surface), its Darcy faces drop the
  surface-tension force (`pEqn.H:38/:65`) and, with G, take its VOF pressure as both phase pressures; the air leaves
  into the yarn with the gap cell's air mobility (C), F′ amplifies. Cause of the REV_lowpc failure (job 3059). Fix L
  (`8a97d02`, air kr from the porous cell, study variant K2) weakens the leak. Full REV (`NOTES_cases.md`, REV case
  status): pc0 1000 Pa (job 3063) reaches 10 ms with the 3059 currents gone to 8 ms, then a local current of 7–11 m/s under
  crossing yarn 6 in the last 2 ms; continued to 30 ms (job 3067): the yarn 6 site fades by 14 ms, new sites around
  crossing yarn 7 from 23 ms, 10–17 m/s at the writes (22 m/s peak), stable to 30 ms. Their face fluxes are the pump
  (air in from free faces against the pressure difference, out through the cell's yarn face), with **1 yarn face** next to
  yarn at S 0.2–0.4 (study 2c: 3–5 yarn faces, nearly saturated yarn); hypothesis, not tested: L's porous-side air kr is
  large there, so L does not limit this leak. pc0 500 Pa, K 2e-11, mid-gap bath (job 3065) reaches 41 m/s by 1 ms and
  diverges at 1.386 ms: **L is not enough for that setup** (cause not known, not pursued). Base REV values with L and a
  mid-gap bath (job 3068): calm to 30 ms after a 1 ms transient of the same kind below yarn 6 (15 m/s at 0.5 ms), while
  the gaps drained. With the bath inside the mesh (study 2e, `B_full`) the same transient comes earlier and shorter (12–15
  m/s at 0.20–0.35 ms, partly filled cell α 0.25–0.42) and stops once the gap fills: water-filled cells do not pump. The phase-pressure inconsistency itself (G2b) remains.
  At the base pc it also appears away from the bath: `Bbox_full` (job 3078) 6–9 m/s at the writes 15–20 ms (11.9 m/s in the
  log), partly filled free cells with 2 faces on y-yarns at S 0.22–0.45 around crossing yarn 8 while the front passes (job 3068,
  same values and bath plane, calm then); cause not known.
- **Air from a dry yarn into a water-filled free cell (found 2026-11-09, `REV_pipeline/cases/horizontal` smoke test,
  `NOTES_cases.md`):** a porous/free Darcy face (G) lets the air of a dry porous cell into a free cell full of water with the
  porous cell's air mobility (L; C would upwind the same cell); physically a bubble would need the capillary entry pressure
  2σ/r_pore (tens of kPa) to form at the pore exit. With the bath inside the mesh under a dry fabric, the yarns vent into the
  bath (J at its bottom passes no air), air collects under every crest and a partly filled bath cell runs away (study 2c
  pattern). Possible fixes: a set-up that never puts water against a dry yarn (pre-wetted contact cells, as the vertical cases
  do at the bath), or a solver change: no air flux from a porous cell into a free cell with α > 0.5 (the internal-face
  counterpart of J). Not decided. **Study 2f (2026-11-09, `verification/study2f_horizontalAir/`, scratch builds only):** the rule
  as M1 (`porousFreeAirFraction`, air kr × (1 − α) of the free cell, no threshold) is byte-identical off, leaves the 2D bench and
  the vertical cut REV unchanged on, but does not fix the dry horizontal start: the seed there is the Van Genuchten dry end (pc 2.5
  MPa at S 0.002) at a direct dry-yarn/water face, which tears the bath surface beside the crests. A wet contact zone (set-up) fixes
  it; R3b (same ramp, unchanged solver) = R3 within 3 %: **M1 not needed**, an optional refinement (not proposed now).
- ~~H wrong on processor boundaries~~ (found and fixed 2026-10-26, `verification/parallel_H/`): `calculateK` sets α of the porous
  cells to the mean α of their free neighbours cell by cell but does not refresh the processor patch values, so a free
  cell next to a porous cell across a processor boundary sees the yarn saturation (H undone on those faces; cyclic
  patches read the internal field and are not affected). 2D bench split on the lower yarn surface, 2 ms: gap meniscus
  0.900 vs 0.790 mm serial (+14 %), max |U| 2.1 vs 1.0 m/s. Fix: `alpha1Smoothed.correctBoundaryConditions()` after the
  loop: parallel = serial within 9e-4 (ordinary parallel difference, split mid-gap: 1.3e-3), serial bit-identical.
  **Fixed by `0f6c6d4` (2026-10-26). Parallel runs with H on `b525086` or older are not valid where yarn surfaces
  lie on processor boundaries.** Same split, with and without the fix: one-time water loss of ~3e-3 cell volumes at the start
  (budget closed afterwards), not followed up. **Measured again 2026-11-05 (`verification/tensorK`, check 6, `_T`):** the loss
  appears only when the processor boundary lies on the wall surface (scalar −2.6e-17 m³, tensor walls −5.7e-18 m³, from the
  first write), not with a mid-gap split (3e-27 m³); the same wall-surface splits show a transient α difference to serial in
  the wall cells at the inlet (scalar 1e-3 at 0.60 ms, tensor walls 6e-3 at 0.65 ms, decaying within 0.3 ms), absent with the
  mid-gap split. Hypothesis, not tested: something at the corner where the processor patch meets the inlet patch (inlet p BC
  `pOpenAir`, H, F′ there). Integrated results unaffected (meniscus, fronts within 0.05 µm). Possibly the one-time budget
  loss of the REV runs in their first 0.5 ms (job 3068: −8.6e-18 m³; scotch puts processor boundaries on yarn surfaces).
- Gravity–capillarity equilibrium oscillation with A+B+C (counter-current, zero total flux): cause not isolated (suspect C;
  Study 1 of `verification/PLAN.md` not run, not to be run: solver frozen). **Checked in the wicking runs by post-processing
  (2026-11-18, `verification/oddEven_REV/`, 9 REV runs, every write):** the yarn saturation does not oscillate as in the
  equilibrium case (there: 4-cell zig-zags on 51 % of the cells, steps up to 0.89 in S). REV: 0.09–0.37 % of the yarn cells
  (vertical), 1.5–2.4 % (horizontal), steps ≤ 0.04, at a plateau. That is at or below the original solver in the equilibrium
  case (≤ 4.8 %, ≤ 0.054) and anisoImpesFoam on the same yarns (3.3 %). **Limitation:** where nearly saturated yarn (S ≥ 0.95)
  faces water-filled gap cells (waterline gaps of the N2 baths, the gaps of the horizontal case), the water exchange changes
  sign from face to face on 4–17 % of the active surface triplets. It is bounded and carries 4–16 % of the gross exchange; its
  net is opposite to the uptake, −2 to −8 % of the net yarn uptake, −46 % in horizB_t40 at 10 ms near saturation. Cause (C or
  not) not known. My predictions R1 (≤ 0.1 %) and R2 (≤ 1 %) failed, scoring in the study README.
- I: why the exact coupling (2·μ_air next to wet walls) gives fast air currents (I bounded meanwhile).
- `Free_Flow_Cases/Capillary_Rise/porous_Boundary` tutorial: A and C change the free water by +0.40 / +0.11 % (mechanism
  not identified); not rerun with E, F, G, H–I. **Original vs E on this tutorial = the evidence of what E changes in
  published-type cases** (not done).
- Inlet: `+ 0.001` in the boundary relative flux (0.23 % deficit at a fixed-velocity inlet). The old reservoir inlet
  lets air through (1 % air on inflow, air vent at air-filled free inlet cells, water short circuit through the yarn
  inlet faces): **J** (opt-in) makes it water-only. With J: a drained free reservoir face does not refill (no meniscus
  on a boundary face). In the REV the dry yarns drain the initial gap column through the free inlet cells within 0.5–1
  ms, after which the faces of the drained cells stay closed: 927 of 944 (mid-gap bath, job 3068), 281 of 290 (edge
  bath, job 3051); the gaps then get no water from the bath (measured 2026-11-03, `NOTES_cases.md` REV case status).
  With the bath inside the mesh (study 2e, `B_full`, job 3072, 2026-11-04: 5 water rows below the plane, inlet at their
  bottom) the first gap row stays water at every write and the gaps hold ~12,000 cell volumes: the closure is the cause.
  That run leaks through the open padding beside the bath (its README), so the fix of the bath setup is still open.
  The bath under the fabric box only (`Bbox_full`, job 3078, 2026-11-05) delays the leak to 8 ms (the outermost box layers,
  open space next to the padding, flood and feed it) and feeds the gaps through a loop at its surface (up through the outer
  layers' bath-surface cells, down through the inner plane faces; air collects at the bath bottom, where J closes 17–21 faces).
  The bath under the yarn band only (`Bband_cut`, job 3090): no leak, but the menisci of the band gaps sit on the bath plane.
  The bath under everything with a wide graded padding (`BfullP_cut`, job 1600, 2026-11-09): gaps wet, but J now acts on the far
  bath: 0.1 mm deep there, it flows out through the water-only `inletPad` and its drained faces stay closed (as the drained free
  inlet faces above), after which air recirculates through the open faces next to it (`NOTES_cases.md`, REV case status).
  Without J (study 2g, `verification/study2g_noJ/`, cut REV, 3 ms, 2026-11-10): with α `inletOutlet` 1 the drained free bath
  cells vent air into the bath (smoke test); with α `fixedValue` 1 (outflow booked as water, faces never closed) no venting, the
  first-row gaps stay wet (762 of 944, with J 17) and α stays bounded, but the air-rich bath-surface cells of the two outermost
  box layers (next to the padding) carry a parasitic circulation (air in from the padding against the pressure difference, two
  thirds of the bath inflow at 3 ms, a top/bottom leak doubling every ms). Full REV, 30 ms (jobs 3119/3120, 2026-11-13): stable, the
  waterline gaps wet throughout; the circulation floods the outermost box layers and loses 22 % of the bath inflow by 30 ms
  (`N2_full`); with those layers' bath faces closed it moves one layer in and loses 5.7 % (`N2c_full`), **adopted for the vertical
  REV runs (user, 2026-11-13)**. With J at the bottom of a 5-row bath under a horizontal fabric (`REV_pipeline/cases/horizB_*`), air
  collects in the bottom bath rows (up to 2,561 cell volumes at 10 ms, still growing at θ 40°), the inlet-row cells at α ≈ 0.5 (J's
  threshold); where it enters the bath is not measured. J switched off in the horizontal template (`REV_pipeline/cases/horizontal`,
  user, 2026-11-13: α `fixedValue` 1 on the inlet), and the vertical template (`REV_pipeline/cases/vertical`) has the N2c bath: J is
  no longer used in new REV cases.
  The 1D hybrid stays ~1.2 % below impesFoam in uptake (cause not isolated).
- **First step of a run or restart (found 2026-12-09, `solver_walkthrough/step2.md`, section 6):** C is off for one step
  (`phiWettingUp`/`phiNonWettingUp` start at zero, `createPorousMediaFields.H:45–46`, and upwinding a zero flux takes the owner
  cell, so every porous face takes kr from its owner) and the dSmax limit of `coatsTimeStep` too (`alpha.oldTime()` = `alpha`,
  dtdS 4.5e13). Conservative, one step. Fresh start: negligible (first step ≤ 1.2e-8 s). Restart at the full Coats step: bench, one
  face flux ×2,771 (kr ratio owner/upstream 2,714), a cell α 0.836 → 0.880; job 3067 (only 3058 and 3067 were ever restarted),
  max porous Δα ~0.03 in step 1 against ~0.0015 in a normal step, back at the Coats limit after 8 steps, integrals continuous.
  Possible mitigation, not tested: a small `deltaT` (e.g. 1e-10 s) in the restart time's `uniform/time` (every `processor*/`).
- Porous boundary faces (measured 2026-10-27, `verification/standardOpenBC`): the mixture-pressure two-point flux of
  `alphaEqn.H`/`pEqn.H` equals the water-pressure flux plus (α_b − α_c)(pc_b − pc_c) (discrete chain rule with face
  values = boundary values). At the bath the yarn faces sit almost in equilibrium (net drive 7–16 Pa REV, 25–30 Pa
  bench), so this term (0–80 Pa, depending on α_b and the first cell) moves the yarn-face inflow by 10–20 %; local,
  no measurable effect on fronts, saturation or uptake. Not changed.
- Not tested: non-uniform meshes (G, H, I), cyclic porous/free faces with H/F′/I (none in the REV), 3D processor faces
  (planar 2D test only, 2026-10-26), 3D edges/corners and staircased surfaces, `momentumPredictor` on, harmonic K set at
  start-up only (no dynamic meshes). Runs > 5 ms: the 2D bench to 20 ms is stable (2026-10-15, `NOTES_cases.md`).
- Porous faces on an open (fixed-p) boundary are unstable: close such boundaries or pad them with free cells.
- `createPorousMediaFields.H` interpolates kr2 with the `"kr1"` scheme name (harmless with linear).
- **kr/pc models outside the solver (noted with the user 2026-11-04, to settle before the measured yarn models go in):**
  `tools/coatsTimeStep` (and its copies in the 1D and verification controlDicts) re-implements Brooks–Corey kr and Van
  Genuchten pc. It reads their coefficients from `transportProperties` (n, `alpha.wettingmin/max`, pc0 as one number, m,
  `alpha.wettingminpc/maxpc`), so a coefficient change is followed; it does not check the selected models and takes the kr
  end points as 1. Another kr or pc law (e.g. a fitted or tabulated pc), a pc0 per cell or end points ≠ 1 would give a wrong
  dt without any message. Options then: a fatal guard on `relativePermeabilityModel`/`capillarityModel`/end points, or kr,
  dkr/dS and dpc/dS taken from the solver's models. Same formulas in the analysis scripts (`verification/analyseWicking1D.py`,
  `wicking1DPressures.py`, `study2d_gapRise/satGap.py`). Upstream, both libraries (porousMultiphaseFoam and the hybrid
  copy, `krBrooksAndCorey.C`) read kramax and krbmax from the same keyword `kr<S>max`: water and air end points cannot
  differ. Maier et al. 2025 (`NOTES_parametrization.md`, 2026-11-20): their Mualem kr is `krVanGenuchten`
  (`krVanGenuchten.H:132`) and their Van Genuchten pc is `pcVanGenuchten` with pc0 = 1/α, m = 1 − 1/n: their laws go in by
  keywords. **Since 2026-11-20 `REV_pipeline/tools/coatsTimeStep` follows `relativePermeabilityModel` (Brooks–Corey or Van
  Genuchten / Mualem) and stops on another kr model, a pc model other than Van Genuchten or kr end points ≠ 1**
  (`verification/maier1D/README.md`, checks there; every `tools` folder is that copy since 2026-11-20); still Brooks–Corey
  only: the 36 inline copies in old 1D and bench controlDicts and the analysis scripts. The library's `dkrbdS` of `krVanGenuchten.H:140` has an
  integer division (`1/m_-1/2`: exponent 1/m instead of 1/m − 1/2; porousMultiphaseFoam's copy has `-0.5`): unused by the
  solver (no dkr/dS anywhere outside the library), wrong only if copied (found 2026-11-20).

Model questions (raised by an independent review, 2026-10-13; answers so far in brackets):
- Counter-current flow across yarn/gap faces (air out, water in): check for sign-flipping face fluxes or alternating
  saturation along the yarn surface [not checked; R2 is counter-current and stable].
- kr on yarn/gap faces when water flows gap → yarn is taken from the gap cell's VOF α through Brooks–Corey [code
  behaviour, no physical argument; alternative: kr = 1 for the phase filling the gap cell, or yarn-side kr; to test].
  **Limitation, kept (user, 2026-12-10; `solver_walkthrough/step4.md`, section 4):** not a decision. C upwinded kr on
  porous/porous faces only (mask `Solidf`); G swapped the mask for `porousFace` and so extended it to the yarn surface; L
  then changed the air kr only. Effect: a partly filled gap cell gives water to the yarn with kr = α³ (0.125 at α 0.5,
  6e-5 at α 0.04; a full one ≈ 1), so interface cells and films next to the yarns keep their water longer than with a
  less steep rule; water leaving a yarn takes the yarn's own kr (no penalty that way). Bound: study 2c T7 (K1, both kr of
  yarn/gap faces from the yarn, cut REV, low pc) 139 against 395 cells of gap water at 0.5 ms: the gap water next to the
  yarns is on the high side, up to ~3× early on. The one property of the upwinding worth keeping is that a dry gap cell
  gives no water; yarn-side water kr drops it (from the code, not tested: the water flux MULES refuses would stay in the
  total flux and enter the yarn as air at the water's mobility). Fix if ever reopened: kr = f(α_gap) with f(0) = 0,
  f(1) = 1 (e.g. f = α, the wetted fraction of the face), chosen by a mesh-convergence test of a gap draining into a dry
  wall (bench at 20 and 10 µm). Not fixed: solver frozen; stated as a limitation.
- H: which θ (apparent angle on an absorbing surface ≠ Young angle; 60° is the validated test value, polyester ~70–80°
  is a guess); H imposes θ on wet yarn surfaces where physically there is no contact line (biases the gap rise low);
  possible double counting of G (imbibition) and H (wetting) [not ruled out].
- I: state the slip assumption with its bound (above).
- Verification still missing: static meniscus at 4/8/15 cells (Δp vs 2σcosθ/w, no flow); ablation of G, H, F′, I one at
  a time on the 15-cell slit (K 1e-11 and 1e-20, plus H with θ 90°); kr variant on yarn/gap faces; porous_Boundary
  original vs E. **Planned in detail in `verification/PLAN.md`** (Studies 1, 2a, 2b, 3).
- Thesis: say the interface model changed (supervisor to be informed); cite Mosthaf et al. 2011.

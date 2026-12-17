# Step 2: one time step, in order

Open with the VS Code preview (`Ctrl+Shift+V`).

This step covers the order in which the solver does things in one time step. It also covers which fields belong to
which time level, how the time step is chosen, and what a written time folder holds. It does not cover what each
equation contains (steps 3–9).

- Main file: `hybridPorousInterFoam.C` (solver folder `OpenFoamV8/solvers/hybridPorousInterFoam`).
- Tags as in step 1: **[interFoam]**, **[Carrillo]**, **[ours: X]**.
- Check script: `step2_timeLoop.py` (section 8). It uses the three single-step writes of the bench after 0.2 ms.
- $n$ is the end of the previous step, $n+1$ the end of this one. $F_f$ is the face flux `phi`, as in step 0.

## 1. Start-up (once)

`hybridPorousInterFoam.C:58–79`, line by line. The last column is what the bench restart log (`bench/log.steps`) prints.

| line | code | what it does | log |
|---|---|---|---|
| 58 | `postProcess.H` | only with `-postProcess` (the serial precompile of the coded function objects); otherwise nothing | |
| 60 | `setRootCaseLists.H` | reads the command-line arguments | |
| 61 | `createTime.H` | reads `controlDict`, sets the start time. On a restart with `adjustTimeStep yes` it also reads `deltaT` from `<t>/uniform/time` (`Time.C:257`) | `Create time` |
| 62 | `createDynamicFvMesh.H` | reads the mesh. A static mesh here | `Selecting dynamicFvMesh staticFvMesh` |
| 63 | `initContinuityErrs.H` | sets the cumulative continuity error to zero | |
| 64 | `createDyMControls.H` | reads the PIMPLE controls, `adjustTimeStep`, `maxCo`, `maxDeltaT`; `correctPhi` (false: the mesh does not move) | |
| 65 | `createFields.H` | reads `p`, `Uwetting`, `UnonWetting`, `U`, `eps`, `Solid`, `phi`, `transportProperties`; the mixture, the laminar model, `g`, `hRef` | `Reading field p` … `Reading hRef` |
| | ↳ `createFields.H:201` includes `createPorousMediaFields.H` | `K`; the $k_r$ and $p_c$ models (l. 48, 76); `phiWettingUp`, `phiNonWettingUp` = 0 (l. 45–46); `Solidf` (`binarySolidf.H`, l. 125) [E]; `porousFace` (l. 194); the harmonic $K_f$ of the yarn surface [G]; the Darcy faces [B]; `updateVariables.H` once (l. 438) | `Reading … K`, `Selecting …` (twice), `porousFreeDarcyFaces: 210 …`, `Darcy faces: 3104 of 4676 …` |
| 66 | `createAlphaFluxes.H` | `alphaPhi0.wetting`: read if the time folder has it, otherwise $F\,\alpha_f$ | `Restarting alpha` |
| 67 | `initCorrectPhi.H` (the solver's own copy) | one `pcorr` solve that makes the read `phi` divergence-free. Both branches of its `if (correctPhi)` call `CorrectPhi`; here the `else` branch | `Solving for pcorr` |
| 68 | `createUfIfPresent.H` | nothing (static mesh) | |
| 70 | `turbulence->validate()` | nothing (laminar) | |
| 74 | `CourantNo.H` | the Courant number of the read `phi`, at every start | `Courant Number …` |
| 75 | `setInitialDeltaT.H` | changes $\Delta t$ only at time index 0 (a fresh start). On a restart it does nothing: $\Delta t$ is the one read at l. 61 | |
| 79 | | | `Starting time loop` |

`createPorousMediaFields.H` is not in the main file: it sits at the end of `createFields.H`. That is the only place where
Carrillo's porous start-up enters. The main file's start-up is interFoam's (OF9 `interFoam.C:58–74`, which also has
`createFieldRefs.H`). Differences in `initCorrectPhi.H`: interFoam corrects `p_rgh`, ours `p`; interFoam skips the `pcorr`
solve on a restart with phase change (never here).

One detail matters later (section 6). `createPorousMediaFields.H:45–46` starts the phase fluxes `phiWettingUp` and
`phiNonWettingUp` at zero. They choose the upstream cell for $k_r$ [C].

## 2. One time step

`hybridPorousInterFoam.C:81–166`. One pass from $t^n$ to $t^{n+1}$:

| order | code | what it does | uses | gives |
|---|---|---|---|---|
| 0 | `pimple.run(runTime)` (l. 81) | runs the function objects: `coatsTimeStep`, `stopGuard`, `waterBudget` | $\alpha^n$, $\alpha^{n-1}$, $F^n$ | `maxDeltaT`; stop or not; a budget row |
| 1 | `readDyMControls.H` (l. 83) | reads `maxCo`, `maxDeltaT` (the value just set by `coatsTimeStep`) | | |
| 2 | `CourantNo.H`, `alphaCourantNo.H`, `setDeltaT.H` (l. 91–93) | chooses the time step (section 4) | $F^n$, $\alpha^n$, $\Delta t^n$ | $\Delta t^{n+1}$ |
| 3 | `runTime++` (l. 96) | $t^{n+1} = t^n + \Delta t^{n+1}$; the current fields become the old-time fields | | |
| 4 | `alphaEqnSubCycle.H` → `alphaEqn.H` (l. 142) | the $\alpha$ equation, explicit (step 5) | $F^n$, $p^n$, $\alpha^n$ | $\alpha^{n+1}$, `alphaPhi0`, $\rho$ |
| 5 | `mixture.correct()` (l. 144) | viscosity; interface normal and curvature, with H (step 6) | $\alpha^{n+1}$ | $\kappa$ |
| 6 | `updateVariables.H` (l. 146) | $k_r$, mobilities, $p_c$, `PcCoeff`, drag (step 4) | $\alpha^{n+1}$ | coefficients at $n+1$ |
| 7 | `UEqn.H` (l. 147) | builds the momentum matrix; does not solve it (`momentumPredictor no`) (step 7) | $\rho^{n+1}$, $\mathbf{v}^n$ | $A$, $H$ |
| 8 | `pEqn.H`, twice (l. 150–153) | the pressure equation; then the new fluxes and velocities (step 8) | coefficients at $n+1$ | $p^{n+1}$, $F^{n+1}$, $\mathbf{v}^{n+1}$ |
| 9 | `turbulence->correct()` (l. 157) | nothing (laminar) | | |
| 10 | `runTime.write()` (l. 161) | writes the fields at write times | | |

- The mesh does not move. So the block in l. 103–139 does nothing.
- The PIMPLE loop runs once (`nOuterCorrectors 1`; the log says `PISO mode`).
- `alphaEqn.H` starts with `updateDarcyVelocities.H` (l. 75). It computes `Uwetting` and `UnonWetting` from $p^n$
  and $\alpha^n$. These are output only. The same file recomputes `Solidf` and `porousFace` every step [E], see step 3.
- `updateVariables.H` builds new $k_r$ and $p_c$ model objects at every call. That is why the log prints
  `Selecting relativePermeability model` and `Selecting capillarity model` at every step.

## 3. Time levels: $\alpha$ explicit, $p$ implicit

**The $\alpha$ equation** (C-21b) is advanced with forward (explicit) Euler (`MULES::explicitSolve`, with `eps` in the time
derivative):

$$
\phi_C\,\frac{\alpha_C^{\,n+1} - \alpha_C^{\,n}}{\Delta t}\,V_C + \sum_{f \sim nb(C)} s_f\,F^{\alpha}_f = 0
\qquad\Longrightarrow\qquad
\alpha_C^{\,n+1} = \alpha_C^{\,n} - \frac{\Delta t}{\phi_C V_C}\sum_{f \sim nb(C)} s_f\,F^{\alpha}_f
$$

- $F^{\alpha}_f$ is the water flux of face $f$ (code `alphaPhi10`, written as `alphaPhi0.wetting`).
- It is built from known values only: $F^n$, $p^n$ and $\alpha^n$. MULES then limits it so that $\alpha$ stays
  between 0 and 1 (step 5).
- $\phi_C$ is constant in time, so $\partial(\phi\alpha)/\partial t = \phi\,\partial\alpha/\partial t$.
- This is step 0's explicit update with the porosity added. Bench: the formula gives the written $\alpha^{n+1}$ in all
  2,400 cells to $10^{-16}$.

**The pressure equation** is implicit. It is solved for $p^{n+1}$, with every coefficient built from $\alpha^{n+1}$:

$$
\sum_{f \sim nb(C)} s_f\,F^{\,n+1}_f = 0,
\qquad
F^{\,n+1}_f = F^{*}_f - \mathcal{D}_f\,\frac{p^{\,n+1}_F - p^{\,n+1}_C}{d_{CF}}\,|\mathbf{S}_f|
$$

- $\mathcal{D}_f$ is `rAUfD`: $1/A$ interpolated on momentum faces, the Darcy mobility $M_f$ on Darcy faces [B].
- $F^*_f$ is `phiHbyA`: everything in the flux except the pressure term (step 8).
- After the solve, `phi` $= F^{n+1}$ and every cell conserves volume. Bench: $\sum_f s_f F_f$ is at most
  $4.6\times10^{-13}$ m³/s in a cell, against $8.8\times10^{-10}$ for $\sum_f |F_f|$. The log line
  `time step continuity errors : sum local` is $\Delta t$ times the volume mean of $|\frac{1}{V}\sum_f s_f F_f|$.

**The chain** is $p^n \rightarrow \alpha^{n+1} \rightarrow p^{n+1} \rightarrow \alpha^{n+2} \rightarrow \dots$

- impesFoam does it the other way round within one step: first $p$ from $S^n$, then $S^{n+1}$ from the new fluxes.
- The chain is the same: the pressure always comes from the latest saturation, and the saturation from the latest
  fluxes. Only the place where the step counter advances differs.
- This is IMPES (IMplicit Pressure, Explicit Saturation). The explicit saturation needs a time-step limit (section 4).

**Two pressure correctors** (`nCorrectors 2`):

- The first solve stops at a relative tolerance of 0.1 (`p` in `fvSolution`). The second goes to $10^{-6}$
  absolute (`pFinal`). The log shows two `GAMG: Solving for p` lines.
- Between the two solves only $H$ changes: the momentum equation's neighbour terms use the velocity of the first
  corrector.
- On Darcy faces $F^*_f$ and $\mathcal{D}_f$ do not depend on $\mathbf{v}$. So in the yarns the two solves are one
  Darcy pressure solve done in two passes. In the gaps they are the PISO correction.
- With one corrector the bench crashes (`fvSolution` comment).

## 4. The time step

Computed at the start of the step (`CourantNo.H`, `alphaCourantNo.H`, `setDeltaT.H`), from the fluxes of the previous step
and with the previous $\Delta t^n$:

$$
\text{Co} = \frac{1}{2}\,\max_C\Big(\frac{1}{V_C}\sum_{f \sim nb(C)} |F^{\,n}_f|\Big)\,\Delta t^n,
\qquad
\text{Co}_\alpha = \text{the same, over the cells with } 0.01 \le \alpha^n_C \le 0.99
$$

$$
f = \min\Big(\frac{\texttt{maxCo}}{\text{Co}},\ \frac{\texttt{maxAlphaCo}}{\text{Co}_\alpha}\Big),
\qquad
\Delta t^{n+1} = \min\Big(\min(f,\ 1 + 0.1f,\ 1.2)\,\Delta t^n,\ \texttt{maxDeltaT}\Big)
$$

- **Co covers all cells, free and porous** [interFoam]. The log's `Courant Number` is the Courant number of the
  *previous* step, because it uses $\Delta t^n$.
- **Co$_\alpha$ also covers porous cells.** `mixture.nearInterface()` only tests $\alpha$. A yarn cell at saturation 0.5
  counts as "interface". Bench: 371 cells, of which 336 are porous.
- **$\Delta t$ falls at once and grows by at most ×1.2 per step.**
- **`maxDeltaT` comes from `coatsTimeStep`** [ours, function object `REV_pipeline/tools/coatsTimeStep`]. It runs in
  step 0 of the table and writes `maxDeltaT` into the controlDict in memory. It is the smallest of:
  - $\Delta t_\text{Coats}$: the Coats CFL of the porous cells $\le 0.5$ (impesFoam's limit for capillary diffusion, step 9);
  - $\Delta t_{dS} = \texttt{dSmax} \,/\, \max_\text{porous}|\alpha^n - \alpha^{n-1}|/\Delta t^n$: at most 0.01 change of $S$ per
    step, measured on the last step;
  - $\Delta t_\text{cap}$: the capillary-wave limit of the free surface (Brackbill), $1.49\times10^{-6}$ s on the bench;
  - `maxDeltaTCoats` (1 ms).
- **Bench, normal steps** (end of `log.hybridPorousInterFoam`):
  - Co is 0.013 against `maxCo` 0.75, and Co$_\alpha$ is 0.011 against `maxAlphaCo` 1. The solver's own limits never act.
  - The Coats CFL is 0.50 and $\Delta t = 2.35\times10^{-7}$ s. The yarns set the time step through capillary
    diffusion, not the flow speed.
- **Bench, single step 2:** `maxDeltaT` comes from $\Delta t_{dS} = 5.41\times10^{-8}$ s, after the jump of step 1 (section 6).
- **Bench, single step 3:** the ×1.2 growth limits $\Delta t$: $1.2 \times 5.41\times10^{-8} = 6.50\times10^{-8}$ s.

## 5. What a written time folder holds

Not everything in a folder belongs to the same moment:

| fields | moment | why |
|---|---|---|
| `alpha.wetting`, `p`, `phi`, `U` | end of the step, $t^{n+1}$ | the results of the step |
| `alphaPhi0.wetting` | the step from $t^n$ to $t^{n+1}$ | built from $F^n$, $p^n$, $\alpha^n$ at the start of the step |
| `Uwetting`, `UnonWetting`, `Ur` | start of the step | `updateDarcyVelocities.H` and `alphaEqn.H:78`, from $p^n$, $\alpha^n$ |
| `eps`, `K`, `Solid` | constant | |
| `uniform/time` | | `deltaT` = $\Delta t^{n+1}$ (the step that produced the folder), `deltaT0` = $\Delta t^n$ |

Bench check: on free faces between two cells full of water ($\alpha^n = 1$ exactly, 11 faces), the alpha flux of a
folder equals the `phi` of the *previous* folder exactly. It differs from the `phi` of its own folder by
$1.4\times10^{-13}$ m³/s, on fluxes of $2.2\times10^{-10}$.

For post-processing:

- To check a change of $\alpha$, use `alphaPhi0.wetting` of the new folder and `alpha.wetting` of both folders.
- To check a pressure–flux relation, use `p` and `phi` of the same folder.
- Step 1's `Ur` check needed the previous $\alpha$ for this reason.

## 6. The first step of a run or a restart

Two things are missing in the first step:

1. **$k_r$ is not upwinded.** `phiWettingUp` and `phiNonWettingUp` are zero (section 1). OpenFOAM's `upwind`
   takes the owner cell when the flux is zero. So in the first step every porous face takes $k_r$ from its owner cell,
   not from the upstream cell. C is off for one step.
2. **The `dSmax` limit is off.** At start-up `alpha.oldTime()` equals `alpha`. `coatsTimeStep` sees
   $d\alpha/dt = 0$ (log: `dtdS = 4.5e13`).

**Bench, restart at 0.2 ms** (`step2_timeLoop.py`, section 5):

| single step | $\Delta t$ [s] | largest change of $\alpha$ in a porous cell |
|---|---|---|
| 1 | $2.35\times10^{-7}$ (Coats) | 0.043 (cell 707) |
| 2 | $5.41\times10^{-8}$ (dSmax) | 0.0008 |
| 3 | $6.50\times10^{-8}$ (×1.2) | 0.0011 |

- Cell 707 is the top row of the lower wall, under the gap meniscus. It takes water from the gap cell 807 above it
  ($\alpha$ 0.06).
- The face between them is owned by 707. In the first step its water flux is $-7.35\times10^{-10}$ m³/s. In the last
  step before the restart (fields one normal step earlier) it was $-2.65\times10^{-13}$: 2,771 times smaller.
- The water $k_r$ of 707 ($\alpha$ 0.84) is 2,714 times the $k_r$ of the upstream cell 807. The factor is the $k_r$
  taken from the wrong cell.
- Then `dSmax` cuts the second step to $5.4\times10^{-8}$ s, and $\Delta t$ grows back by ×1.2 per step.
- A fresh start at $t = 0$ has the same first step, but it is short ($\le 1.2\times10^{-8}$ s, `deltaT 1e-8`).
- A restart also reads 6-digit fields, and `pcorr` changes `phi`. Those are small next to the factor 2,700.
- The REV restarts (jobs 3058, 3067) showed a transient in the first steps, which was put down to the 6-digit fields.
  This is another cause. It was not checked there.

## 7. Same and different

| piece | interFoam (OF9) | Carrillo | ours |
|---|---|---|---|
| order of the loop | $\alpha$, mixture, `UEqn`, `pEqn` | + `updateVariables.H` after `mixture.correct()` (l. 146) | no change in this file |
| pressure solved | $p_{rgh} = p - \rho\,\mathbf{g}\cdot\mathbf{h}$ | $p$ itself, gravity as a face force (`phiG`, `pEqn.H:29`) | — |
| $\alpha$ time derivative | $\partial\alpha/\partial t$ | $\partial(\phi\alpha)/\partial t$ (`eps` in MULES) | — |
| $\alpha$ flux | compression on all faces | split by face kind | the yarn-surface term [G] (step 5) |
| time step | `maxCo`, `maxAlphaCo`, `maxDeltaT` | same | `coatsTimeStep` sets `maxDeltaT`; `stopGuard`, `waterBudget` (case files, not solver code) |
| PIMPLE settings | case | case | case: 1 outer, 2 correctors, no momentum predictor |

- The main file and `alphaEqnSubCycle.H` are unchanged since the OF9 port
  (`git diff of9-port-before-porous-fixes of9-port` shows nothing for them).
- The main file is OF8's interFoam loop with Carrillo's two includes. OF9's own interFoam adds phase change and
  fvModels calls, which the bench does not use.
- All our changes sit in the included files (steps 3–9).

## 8. Hands-on: `step2_timeLoop.py`

```
cd solver_walkthrough
../.venv/bin/python step2_timeLoop.py              # single step 3
../.venv/bin/python step2_timeLoop.py --step 2     # the step cut by dSmax
../.venv/bin/python step2_timeLoop.py --step 1     # the first step after the restart
```

The script prints:

0. **The log of the step**, with the line of code that prints each line.
1. **The time step**: Co and Co$_\alpha$ from `phi` and `alpha.wetting` of the previous folder, the `dSmax` limit
   from the last two folders, and $\Delta t$ by the formula of section 4. Each is compared with the log and
   `uniform/time`.
2. **The $\alpha$ update** of section 3 in every cell, with cell 805 (free) and cell 707 (porous) written out.
3. **Which `phi` is inside the $\alpha$ flux** (section 5).
4. **Continuity** of the new `phi`, against the log's `sum local` and `global`.
5. **The steps around the restart** (section 6).

Things to try:

- `--step 1`: the $\alpha$ update still holds exactly, with the 6-digit $\alpha$ of 0.2 ms as the old value. Check 3 does
  not hold, because `phi` of 0.2 ms has 6 digits and the start-up `pcorr` solve changed it.
- `cd bench; ./run 12` (30 s), then `--step 12`: $\Delta t$ grows back by ×1.2 per step until the Coats limit takes
  over again (about 8 steps).

## Check questions

1. In single step 3 the log's Courant number is 0.0030. In single step 2 it is 0.0130, with almost the same `phi`.
   Why?
2. You check the water balance of a free cell full of water with `phi` and `alphaPhi0.wetting` from the same folder.
   What goes wrong, and by how much?
3. Why does the $\alpha$ update need a time-step limit, while the pressure equation does not?
4. On the bench, the Coats limit sets $\Delta t$ while Co is only 0.013. What would happen to $\Delta t$ in a case
   without porous cells, for example the slit with real walls?

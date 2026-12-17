# Step 5: the $\alpha$ equation (`alphaEqn.H`, with MULES)

Open with the VS Code preview (`Ctrl+Shift+V`).

This step covers how the solver moves water from cell to cell in one step:

- the water flux of each face, built differently on each face type;
- how MULES limits it so that $\alpha$ stays between 0 and 1;
- the explicit update.

Step 2 (section 3) gave the update formula. Step 4 gave the face mobilities that go into the fluxes. Step 6 covers
the interface normal used by the compression term.

- Files: `alphaEqn.H` (solver folder; line numbers without a file name are in it), `alphaEqnSubCycle.H`, and two
  OpenFOAM 9 sources: `MULESTemplates.C` (`src/finiteVolume/fvMatrices/solvers/MULES`) and `interfaceCompression.C`
  (`src/twoPhaseModels/twoPhaseMixture`).
- Tags as in step 1: **[interFoam]**, **[Carrillo]**, **[ours: X]**.
- Check script: `step5_alphaEqn.py` (section 7). It rebuilds the whole $\alpha$ equation by hand, MULES included, on
  every face and in every cell.
- Notation as before: $F_f$ = `phi`, the volume flux of face $f$; $F^\alpha_f$ = its water flux (`alphaPhi10`, written
  as `alphaPhi0.wetting`); $F_{l,f}$, $F_{g,f}$ = the water and air Darcy fluxes (`phiWetting`, `phiNonWetting`);
  $\phi$ = porosity; $\alpha_g = 1 - \alpha$.
- $\psi^\text{up}_f(G)$ = the value of $\psi$ in the cell upstream of the flux $G$ (step 0, section 4);
  $\psi^\text{dn}_f(G)$ = the value in the downstream cell.

**The bench now writes one more field.** The compression term needs the interface normal flux `nHatf` of the start
of the step. `bench/system/controlDict` has a function object `writeInterface`, which writes `nHatf` and the
curvature at every write. It is output only: the results are byte-identical. Rerun `./run 3` (or `./run 12`) once,
so that the step folders contain it.

## 1. The path through the file

| lines | what | bench |
|---|---|---|
| 2–3 | scheme names: `compressionScheme` (`alphaScheme.H`), `alpharScheme` = `div(phirb,alpha)` | `Gauss interfaceCompression upwind 1`; `Gauss upwind` |
| 6–72 | time scheme: Euler or Crank–Nicolson | Euler: `cnCoeff` 1, so `phiCN` = `phi` |
| 75, 78 | `updateDarcyVelocities.H`, `Ur` | output only (step 4, section 5) |
| 85–110 | the phase fluxes $F_{l,f}$, $F_{g,f}$ from $p^n$, $\alpha^n$ **[ours: A]** | section 3 |
| 111–118 | the relative flux `phirPore` **[A]** | section 3 |
| 119–120 | `phiWettingUp` = $F_{l,f}$, `phiNonWettingUp` = $F_{g,f}$ | the $k_r$ direction for the end of the step (step 4) |
| 140–161 | `phirPore` = 0 on patches; set from fixed `Uwetting`/`UnonWetting` where a patch has them | bench: 0 |
| 164 | `correctUBc.H`: the flux of patches with a fixed `Uwetting` | bench: nothing |
| 167–223 | `MULESCorr` branch (implicit predictor) | off |
| 225–345 | `nAlphaCorr` loop | 1 pass |
| 233–283 | **the $\alpha$ flux before limiting**, one formula per face type | section 3 |
| 290–295 | water-only patches: $F^\alpha$ = $F$ **[J]** | none |
| 329–339 | `MULES::explicitSolve`: limit, then update | sections 4–5 |
| 342–344 | `alpha2` = 1 − α; `mixture.correct()` (normal, curvature: step 6) | |
| 357–380 | `rhoPhi` = $F^\alpha(\rho_l - \rho_g) + F\rho_g$: the mass flux of the momentum equation | step 7 |
| `alphaEqnSubCycle.H:43–44` | `rho` (mixture in free cells, $L/M$ in porous cells), `rhoPhiByEps` | step 7 |

`nAlphaSubCycles` is 1, so `alphaEqnSubCycle.H` calls `alphaEqn.H` once per step.

## 2. The equation

Equation (b) of step 1 (C-21b):

$$
\frac{\partial(\phi\,\alpha)}{\partial t} + \nabla\cdot(\alpha\,\mathbf{v}) + \nabla\cdot(\phi\,\alpha\,\alpha_g\,\mathbf{v}_r) = 0
$$

Its discrete form (step 2, section 3) is

$$
\alpha_C^{\,n+1} = \alpha_C^{\,n} - \frac{\Delta t}{\phi_C V_C}\sum_{f \sim nb(C)} s_f\,F^{\alpha}_f,
\qquad
F^\alpha_f \approx \left[\alpha\,\mathbf{v} + \phi\,\alpha\,\alpha_g\,\mathbf{v}_r\right]_f\cdot\mathbf{S}_f
$$

- In a porous cell, $\mathbf{v}_r = \frac{1}{\phi}\left(\frac{\mathbf{v}_l}{\alpha} - \frac{\mathbf{v}_g}{\alpha_g}\right)$ (C-14). Then
  $\alpha\,\mathbf{v} + \phi\,\alpha\,\alpha_g\,\mathbf{v}_r = \alpha(\mathbf{v}_l + \mathbf{v}_g) + \alpha_g\mathbf{v}_l - \alpha\,\mathbf{v}_g = \mathbf{v}_l$.
  So $F^\alpha_f$ is the water Darcy flux, written as "$\alpha$ times the total flux + a relative part".
- In a free cell, $\mathbf{v}_r$ is the compression velocity (step 1, section 4).
- Everything on the right is known at the start of the step: $F^n$, $p^n$, $\alpha^n$. That is why the update is explicit.

## 3. Three face types, three $\alpha$ fluxes (l. 233–266)

$$
F^{\alpha}_f = (1 - \text{porousFace})\,F^{\text{free}}_f + \text{Solidf}\,F^{\text{drift}}_f + (\text{porousFace} - \text{Solidf})\,F_{l,f}
$$

| face type | labels (step 3) | $\alpha$ flux | bench (internal faces) |
|---|---|---|---|
| free/free | porousFace 0 | upwind + compression [interFoam] | 1,572 |
| porous/porous | Solidf 1 | drift form [Carrillo, A] | 2,894 |
| porous/free | porousFace 1, Solidf 0 | the water Darcy flux $F_{l,f}$ [G] | 210 |
| boundary | | $\alpha_b\,F_b$ | |

**Free/free faces: upwind + compression** [interFoam] (`interfaceCompression.C`, step 1, section 4):

$$
F^{\text{free}}_f = F_f\,\text{clip}\!\left(\alpha^\text{up}_f(F) + C_\alpha\,\text{sign}(F_f)\,\tilde\alpha_f(1 - \tilde\alpha_f)\,
\frac{n_f}{|\mathbf{S}_f|},\;0,\;1\right)
$$

- $\tilde\alpha_f$ is the linear face value. $n_f$ = `nHatf` = $\hat{\mathbf{n}}_f\cdot\mathbf{S}_f$, the interface normal through the
  face, from the interface library (step 6).
- With **[H]**, that normal ignores the saturation of porous cells. The contact angle is set on porous/free faces.

**Porous/porous faces: the drift form** [Carrillo; ours: A for $F_r$]. First the phase fluxes (l. 87–110, as in step 4):

$$
F_{l,f} = M_{l,f}\left[\left(-\frac{\partial p}{\partial n} + \alpha_{g,f}\frac{\partial p_c}{\partial n} - p_{c,f}\frac{\partial\alpha}{\partial n}\right)|\mathbf{S}_f| + \rho_l\,\mathbf{g}\cdot\mathbf{S}_f\right],
\qquad F_{g,f}\text{ the same with } -\alpha_f\frac{\partial p_c}{\partial n},\ M_{g,f},\ \rho_g
$$

Then the relative flux, `phirPore` (l. 111–118), and the $\alpha$ flux (l. 245–258):

$$
F_{r,f} = \frac{1}{\phi_f}\left(\frac{F_{l,f}}{\max(\tilde\alpha_f, 0.001)} - \frac{F_{g,f}}{\max(1 - \tilde\alpha_f, 0.001)}\right),
\qquad
F^{\text{drift}}_f = F_f\,\alpha^\text{up}_f(F) + F_{r,f}\,(\phi\,\alpha_g)^\text{dn}_f(F_r)\,\alpha^\text{up}_f(F_r)
$$

- The code writes the second term as `fvc::flux(-fvc::flux(-phirPore, alpha2*eps), alpha1)`. The inner `flux` with
  $-F_r$ takes $\phi\alpha_g$ from the cell *downstream* of $F_r$. The outer one takes $\alpha$ from the cell *upstream*
  of $F_r$.
- Upstream $\alpha$ times downstream $\alpha_g$ is interFoam's form for the relative term. It keeps the term at 0 when water
  would leave a dry cell, or air a full one.
- **If $\alpha$ is the same in both cells**, the upwind and downwind values all equal $\tilde\alpha_f$. Then
  $F^{\text{drift}}_f = F_f\tilde\alpha_f + F_{l,f}\tilde\alpha_{g,f} - F_{g,f}\tilde\alpha_f = F_{l,f}$, because $F_f = F_{l,f} + F_{g,f}$.
- Where $\alpha$ changes from cell to cell, it is a different, first-order version of $F_{l,f}$. The script measures the
  difference (step 3 of the bench):
  - on all 593 yarn faces that carry a water flux (above 0.1 % of the largest) between cells of different $\alpha$, the
    drift form carries *more* water down the saturation gradient than $F_{l,f}$: in total +6 % of $\sum|F_{l,f}|$;
  - the largest difference is +12 %, on face 1407 of the wetted surface row ($\alpha$ 0.879 / 0.797).

  This is numerical diffusion added to the capillary flux. Two upwinded $\alpha$ values sit on top of the upwinded $k_r$
  already inside $F_{l,f}$.
- It scales with the saturation jump between two cells, so with the cell size. It is large on the steep profiles of the
  bench at 0.2 ms, and smaller on the smoother profiles of later times. The 1D check against the similarity solution
  left at most 0.3 % of the uptake to the numerics (`NOTES_solver.md`, Verification).
- Both forms conserve water. The pressure equation uses $F_{l,f} + F_{g,f} = F_f$. The $\alpha$ equation uses the drift form
  for the water. The air flux this implies is $F_f - F^{\alpha}_f$.
- **[A]** changed only $F_{r,f}$. The original interpolated the cell `Ur`, built with `fvc::grad`, which cannot see an
  odd-even pattern (step 0, section 4).

**Porous/free faces: the water Darcy flux** [ours: G], l. 266: $F^\alpha_f = F_{l,f}$.

- G's reason (comment in the code): across the jumps of $\alpha$ and $\phi$ at the yarn surface, the drift form gives the
  wrong phase split. For example, water leaves the porous cell while only air enters it.
- The $k_r$ of $F_{l,f}$ there is the upwind one (C), and the air $k_r$ is the porous cell's (L): step 4, section 4.
- In the original, porous/free faces had `porousFace` = `Solidf` = 0 (after E). They got the free-face flux, with
  compression.

**Boundary faces:** $F^\alpha_b = \alpha_b\,F_b$, with $\alpha_b$ the patch value. There is no compression and no relative
part (`phirPore` = 0 on patches). On the bench inlet, $\alpha_b = 1$: the bath. On water-only patches **[J]**,
$F^\alpha_b = F_b$ (l. 290–295).

## 4. MULES [OpenFOAM]

MULES is OpenFOAM's version of flux-corrected transport (Zalesak). Every $\alpha$ flux is split in two parts:

$$
F^{\alpha}_f = \underbrace{F_f\,\alpha^\text{up}_f(F)}_{F^{\text{BD}}_f\ \text{(bounded)}} + \lambda_f\,A_f,
\qquad A_f = F^{\alpha,\text{unlimited}}_f - F^{\text{BD}}_f,\qquad 0 \le \lambda_f \le 1
$$

- $F^{\text{BD}}_f$ is plain upwind. With $\sum_f s_f F_f = 0$ and a Courant number below 1, the upwind update gives each
  cell a weighted mean of its own $\alpha$ and its upstream neighbours'. So it stays between 0 and 1.
- $A_f$, the *correction*, is everything else:
  - the compression on free/free faces;
  - the relative (capillary + gravity) term on porous/porous faces;
  - $F_{l,f} - F_f\,\alpha^\text{up}_f$ on porous/free faces.
- MULES chooses $\lambda_f$ so that no cell leaves its allowed range. It touches only $A_f$, never $F^{\text{BD}}_f$.

How $\lambda_f$ is computed (`MULESTemplates.C`, `limiter`, l. 191–575):

1. **Bounds per cell**: $\alpha^{\max}_C$ = the largest $\alpha^n$ of its neighbours, and of the patch values of patches that fix
   $\alpha$ (`fixedValue`, `inletOutlet`). It is capped at 1. $\alpha^{\min}_C$ is the same with the smallest values, at
   least 0. The cell's own value is not included.
2. **Room per cell**, after the upwind update $\alpha^*_C = \alpha^n_C - \frac{\Delta t}{\phi_C V_C}\sum s_f F^{\text{BD}}_f$:
   $$
   Q^+_C = \frac{\phi_C V_C}{\Delta t}\left(\alpha^{\max}_C - \alpha^*_C\right),\qquad
   Q^-_C = \frac{\phi_C V_C}{\Delta t}\left(\alpha^*_C - \alpha^{\min}_C\right)
   $$
   These are the largest net inflow and outflow of correction that keep the cell inside its bounds.
3. **Cell factors**: $P^{\text{in}}_C$, $P^{\text{out}}_C$ = the sums of the corrections entering and leaving the cell. Then
   $$
   \lambda^{\text{in}}_C = \text{clip}\!\left(\frac{Q^+_C + \sum_\text{leaving}\lambda_f A_f}{P^{\text{in}}_C}, 0, 1\right),\qquad
   \lambda^{\text{out}}_C = \text{clip}\!\left(\frac{Q^-_C + \sum_\text{entering}\lambda_f A_f}{P^{\text{out}}_C}, 0, 1\right)
   $$
4. **Face factor**: a correction going from cell $C$ to cell $N$ gets $\lambda_f = \min(\lambda_f, \lambda^{\text{out}}_C, \lambda^{\text{in}}_N)$.
5. Steps 3–4 are repeated `nLimiterIter` = 3 times, starting from $\lambda_f = 1$. Each pass can only lower $\lambda_f$.

MULES cannot repair the upwind part. If $\alpha^*_C$ is already outside $[\alpha^{\min}_C, \alpha^{\max}_C]$, then $Q^+_C$ or
$Q^-_C$ is negative. The best MULES can do is $\lambda = 0$ on the corrections that make it worse.

**Bench, single step 3** (script, section 4):

| face type | faces with a correction | limited ($\lambda < 1$) | smallest $\lambda$ | share of the correction removed |
|---|---|---|---|---|
| free/free | 167 | 22 | $1.7\times10^{-5}$ | 16 % |
| porous/porous | 2,312 | 358 | 0.62 | $9\times10^{-6}$ |
| porous/free | 118 | 53 | 0.98 | $1\times10^{-6}$ |

- **In the gap, MULES is needed.** The limited faces are at the water column near the inlet. Face 2792 (cells 1403 /
  1404, $\alpha$ 1 / 0.80): water flows from the full cell into the meniscus cell. Compression would lower the face
  $\alpha$ from 1 to 0.91, so the full cell would keep water it has no room for. MULES sets $\lambda = 1.7\times10^{-5}$.
  - Without the limiter: 14 gap cells would reach $\alpha$ = 1.00017, and 114 would go below $-10^{-12}$, down to
    $-1.7\times10^{-11}$.
- **In the yarns, MULES barely acts.** The 358 limited porous/porous faces are all between dry cells ($\alpha$ = 0.002, far
  ahead of the front). There all neighbours have the same $\alpha$, so the bounds leave no room. The correction there
  only cancels the upwind part (no water moves in the air flow), and a part of it is cut. These corrections are at most
  $4\times10^{-14}$ m³/s.
  - Without the limiter, no porous cell would leave $[0, 1]$. The capillary update is a diffusion. With the Coats time
    step it stays within its neighbours' range by itself.
- **At a restart (`--step 1`) it is different.** The yarn-surface faces take $k_r$ from the owner cell (step 2,
  section 6). On the lower wall the owner is the wall cell, so the wall draws water at its own $k_r$ out of nearly dry
  gap cells. MULES limits 131 of the 157
  porous/free faces and removes 56 % of their correction. Without it, gap cell 809 ($\alpha$ 0.003) would go to −0.018.
  In this case MULES is what keeps $\alpha$ bounded.

## 5. The update and what follows

`MULES::explicitSolve` then applies step 2's formula with the limited fluxes. Here $\rho$ = `eps` and there are no
source terms:

$$
\alpha_C^{\,n+1} = \alpha_C^{\,n} - \frac{\Delta t}{\phi_C V_C}\sum_{f \sim nb(C)} s_f\,F^{\alpha}_f
$$

Bench, step 3: equal to the written $\alpha$ to $5\times10^{-16}$ in every cell, with $\alpha$ in $[-2\times10^{-22}, 1]$.

After it:

- `alpha2` = $1 - \alpha$;
- `mixture.correct()` recomputes the interface normal `nHatf` and the curvature from $\alpha^{n+1}$ (step 6). It is called
  again at `hybridPorousInterFoam.C:144`, with the same result. The `nHatf` written with a step is the one the next
  step's compression uses;
- `rhoPhi` $= F^\alpha_f(\rho_l - \rho_g) + F_f\rho_g$: the mass flux of the momentum convection (step 7);
- `rho` and `rhoPhiByEps` (`alphaEqnSubCycle.H:43–44`, step 1, section 4).

## 6. Same and different

| piece | interFoam | Carrillo | ours |
|---|---|---|---|
| equation | $\partial_t\alpha + \nabla\cdot(\alpha\mathbf{v}) + \nabla\cdot(\alpha\alpha_g\mathbf{v}_r) = 0$ | with $\phi$, $\mathbf{v}_r$ per cell kind (C-21b) | the same |
| free/free faces | upwind + compression, MULES | the same | the same; normal with H (step 6) |
| porous/porous faces | — | drift form, $F_r$ from the cell `Ur` | drift form, $F_r$ from two-point face fluxes [A] |
| porous/free faces | — | as free/free faces (Solidf 0) | the water Darcy flux $F_{l,f}$ [G] |
| limiter | MULES | MULES, on all faces | the same |
| reservoir patches | $\alpha_b F_b$ | the same | $F_b$ on water-only patches [J] |

## 7. Hands-on: `step5_alphaEqn.py`

```
cd solver_walkthrough/bench && ./run 3 && cd ..      # once: the step folders now include nHatf
../.venv/bin/python step5_alphaEqn.py                # single step 3, face 1404
../.venv/bin/python step5_alphaEqn.py --face 2792    # the gap face MULES limits most
../.venv/bin/python step5_alphaEqn.py --face 1407    # the yarn face where the drift form differs most from F_l
../.venv/bin/python step5_alphaEqn.py --step 1       # the step after the restart
```

The script prints:

1. **The settings** that select the code path, and the face counts.
2. **The phase fluxes** at the start of the step: $F_{l,f} + F_{g,f} = F_f$ on the porous faces, to $2\times10^{-11}$ (from step 2
   on; at step 1 they do not add up).
3. **The $\alpha$ flux before MULES**, split into the upwind part and the correction, per face type. Then the drift form
   against $F_{l,f}$.
4. **MULES by hand**: the bounds, the room, the three limiter passes, $\lambda$ per face. The limited flux against the
   solver's `alphaPhi0.wetting`: $10^{-13}$ of the largest flux, from step 2 on.
5. **The update** against the solver's $\alpha$ ($5\times10^{-16}$), and what $\alpha$ would be without the limiter.
6. **One face** in full.

At step 1 the check is not exact ($3\times10^{-4}$ in the fluxes). The run before the restart wrote 6-digit fields. The
solver also corrects `phi` once at start-up and recomputes `nHatf` from the read $\alpha$.

Things to try:

- `--face 2792`: compare the face $\alpha$ with and without compression. Why does the full cell 1403 limit it?
- In the script, set `nLimIter = 1` and rerun. Does the check of section 4 still pass? Then set `lam = np.ones(nIn)`
  after the limiter loop: where does $\alpha$ leave $[0, 1]$?
- `--step 12`: are the limited faces in the same places as at step 3?

## Check questions

1. MULES limits only the correction $A_f$, never the upwind part. Why is the upwind part bounded on its own? Which two
   conditions does that need?
2. Show that the drift form equals $F_{l,f}$ when $\alpha$ is the same in both cells. Why does G not use it on the yarn
   surface?
3. On the bench, MULES cuts 16 % of the compression in the gap but almost nothing in the yarns. Why does the yarn
   transport rarely need limiting?
4. At the restart step, MULES removes 56 % of the yarn-surface correction. Which change (step 4) normally prevents the
   wall from drawing water out of a nearly dry gap cell, and why is it off in that step?

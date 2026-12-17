# Step 4: $k_r$, $p_c$ and the mobilities (`updateVariables.H`)

Open with the VS Code preview (`Ctrl+Shift+V`).

This step covers the coefficients of the porous equations: the relative permeabilities, the capillary pressure, and the
cell and face mobilities built from them. It also covers which of them actually reach the solution. Step 1, section 5,
gave their physical meaning (the closures). Here we see how the code computes them, and on which face with which cell.
How the fluxes use them comes in steps 5 ($\alpha$) and 8 ($p$).

- File: `updateVariables.H` (solver folder). Line numbers without a file name are in it. Models: library
  `OpenFoamV8/libraries/porousModels` (`krBrooksAndCorey.H`, `pcVanGenuchten.H`).
- Tags as in step 1: **[interFoam]**, **[Carrillo]**, **[ours: X]**.
- Check script: `step4_mobilities.py` (section 8). It rebuilds the solver's `phi` on every internal Darcy face from
  these coefficients.
- $S$ = the water saturation of the pore space. In a porous cell $S = \alpha$. Index $l$ = water (code 1, `wetting`, the
  library's `b`), $g$ = air (code 2, the library's `a`).

## 1. When it runs

| where | with which $\alpha$ | what for |
|---|---|---|
| `createPorousMediaFields.H:48–95` | $\alpha$ read at start-up | the same formulas, written out once, before the labels are set (no `pc *= Solid` there: $p_c$ is not yet 0 in free cells) |
| `createPorousMediaFields.H:438` | the same | once more, now with the labels [G] |
| `hybridPorousInterFoam.C:146` | $\alpha^{n+1}$, after the $\alpha$ equation | every step: for `UEqn` and `pEqn` of this step, and the $\alpha$ equation of the next step (step 2, section 2) |

The two models are created anew at each call (l. 2 and l. 89). That is why the log prints `Selecting
relativePermeability model => BrooksAndCorey` and `Selecting capillarity model => VanGenuchten` at every step [Carrillo].

## 2. The two models [Carrillo]

Both models first map $S$ to an effective saturation, clipped:

$$
S_e = \text{clip}\!\left(\frac{S - S_\text{min}}{S_\text{max} - S_\text{min}},\; 10^{-4},\; 1 - 10^{-4}\right)
$$

$S_\text{min}$ and $S_\text{max}$ have separate keywords for $k_r$ (`alpha.wettingmin`, `alpha.wettingmax`) and for $p_c$
(`alpha.wettingminpc`, `alpha.wettingmaxpc`). Bench and REV: 0 and 0.999 for both.

**Relative permeability, Brooks–Corey** (`krBrooksAndCorey.H:70–80`, `BrooksAndCoreyCoeffs { n 3; }`):

$$
k_{rl} = k_{rl,\max}\,S_e^{\,n},\qquad k_{rg} = k_{rg,\max}\,(1 - S_e)^{n}
$$

The end points $k_{r,\max}$ are both read from the same keyword `kralpha.wettingmax`, default 1. So water and air cannot
have different end points (`NOTES_solver.md`, open issues).

**Capillary pressure, Van Genuchten** (`pcVanGenuchten.H`, `VanGenuchtenCoeffs { pc0 5000; m 0.5; }`):

$$
p_c = p_{c0}\left(S_e^{-1/m} - 1\right)^{1-m},\qquad
\frac{dp_c}{dS} = -\frac{1-m}{m}\,\frac{p_{c0}}{S_\text{max} - S_\text{min}}\left(S_e^{-1/m} - 1\right)^{-m} S_e^{-(1+m)/m}
$$

Bench values (section 1 of the script):

| $S$ | $k_{rl}$ | $k_{rg}$ | $p_c$ [Pa] | $dp_c/dS$ [Pa] |
|---|---|---|---|---|
| 0 (clipped) | $10^{-12}$ | 0.9997 | $5.0\times10^{7}$ | $-5.0\times10^{11}$ |
| 0.002 (dry start) | $8.0\times10^{-9}$ | 0.994 | $2.50\times10^{6}$ | $-1.2\times10^{9}$ |
| 0.5 | 0.125 | 0.125 | 8,649 | $-2.3\times10^{4}$ |
| 0.9 | 0.731 | $9.7\times10^{-4}$ | 2,409 | $-1.4\times10^{4}$ |
| 0.99 | 0.973 | $7.3\times10^{-7}$ | 676 | $-3.8\times10^{4}$ |
| $\ge$ 0.999 (clipped) | 0.9997 | $10^{-12}$ | 70.7 | $-3.5\times10^{5}$ |

What the clip does:

- No $k_r$ is ever exactly 0. A mobility of 0 would make $M = 0$ in a cell, and the solver divides by $M$ (`PcCoeff`, $L/M$).
- $p_c$ stays finite at $S = 0$ (50 MPa) and positive at $S = 1$ (70.7 Pa: the "71 Pa floor" of `NOTES_cases.md`).
  Without the clip, $p_c \to \infty$ as $S \to 0$, and $p_c$ is NaN above $S_\text{max}$.
- With $S_\text{max} = 0.999$, a cell at $\alpha = 1$ (fully water) is treated like $S = 0.9999\,S_\text{max}$.

## 3. Cell quantities [Carrillo]

```cpp
kr1 = krModel->krb();   kr2 = krModel->kra();                 // l. 4-5: water, air
M1 = k0*kr1/mu1;  M2 = k0*kr2/mu2;  M = M1 + M2;              // l. 70-74
L1 = rho1*k0*kr1/mu1; L2 = ...;     L = L1 + L2;              // l. 71-75
pc = myCapModel().pc()*activateCapillarity;                   // l. 91
if (porousFreeDarcyFaces) { pc *= Solid; dPcdS *= Solid; }    // l. 95-99 [G]
PcCoeff = -pc + (1./M)*(M1*(1.-alpha1) - M2*alpha1)*dPcdS;    // l. 100-103 (C-38)
```

- They are computed in every cell, free cells included. In free cells they mean nothing: there $k_r$ is a function of
  the VOF $\alpha$. They are switched off where they are used, by the labels of step 3.
- $L/M$ is the porous-cell density $\rho$ (`alphaEqnSubCycle.H:43`): the two densities weighted by the mobilities.
- Bench, porous cells at the end of single step 3: $\alpha$ 0.002–0.969, $k_{rl}$ $8\times10^{-9}$–0.91, $k_{rg}$
  $2.8\times10^{-5}$–0.994, $p_c$ 1.26 kPa–2.50 MPa, $L/M$ 1–998 kg/m³.

## 4. Face mobilities: where C, L and J act

This is the part that matters for the fluxes. In order:

**Linear face $k_r$** (l. 7–8) [Carrillo]: $k_{r,f} = \tfrac12(k_{r,P} + k_{r,N})$ on every face.

**Drag** (l. 13, 85–86) [Carrillo]: $D = \text{average}_\text{faces}\!\left(1/M_f^\text{lin}\right)\cdot\text{Solid}$, with
$M_f^\text{lin} = k_{0,f}\,(k_{rl,f}/\mu_l + k_{rg,f}/\mu_g)$ from the *linear* $k_r$. C keeps it linear on purpose, so that
the momentum equation of porous cells is the original one.

**Upwinded $k_r$ on porous faces** (l. 19–22) [ours: C]:

$$
k_{rl,f} =
\begin{cases}
k_{rl}(\text{cell upstream of } F_{l,f}) & \text{porousFace} = 1\\
\tfrac12(k_{rl,P} + k_{rl,N}) & \text{otherwise}
\end{cases}
\qquad\text{and the same for } k_{rg} \text{ with } F_{g,f}
$$

- $F_{l,f}$, $F_{g,f}$ are `phiWettingUp`, `phiNonWettingUp`: the phase fluxes of the $\alpha$ equation of the same step,
  built from $p^n$ and $\alpha^n$ (`alphaEqn.H:119–120`). So the *direction* is lagged by one step, while the $k_r$
  values are the new ones, from $\alpha^{n+1}$.
- The upwind cell of a zero flux is the owner (`upwind` takes $F \ge 0$ as "from the owner"). That is the first-step
  issue of step 2, section 6. It affects only the coefficients that the $\alpha$ equation of step 1 uses. By the time
  this file runs in step 1, the $\alpha$ equation has already set the directions.
- Why: impesFoam does the same. The linear mean halves the water mobility of a face between a wet and a dry cell: the
  front was slower and left a foot of water ahead of it (`NOTES_solver.md`, C).

**Air $k_r$ from the porous cell on the yarn surface** (l. 24–58) [ours: L]: on faces with `porousFace` = 1 and `Solidf`
= 0, internal and coupled, $k_{rg,f} = k_{rg}(\text{the porous cell})$, whatever the direction. The water $k_r$ stays
upwinded. Why: the air pump of study 2c (a gap cell's large air mobility let air out into a nearly saturated yarn).

**No air on reservoir porous faces** (l. 60–67) [ours: J]: $k_{rg,f} \times (1 - \text{porousFace})$ on the
`waterOnlyPatches`. The bench and the vertical template have no such patch.

**The face mobilities** (l. 77–82), with these $k_r$:

$$
M_{l,f} = \frac{k_{0,f}\,k_{rl,f}}{\mu_l},\quad M_{g,f} = \frac{k_{0,f}\,k_{rg,f}}{\mu_g},\quad
M_f = M_{l,f} + M_{g,f},\quad L_f = \rho_l M_{l,f} + \rho_g M_{g,f}
$$

**Face 1408 at single step 3** (cells 707 / 807, from the script). Water *and* air flow from the gap into the wall:

| | cell 707 (wall) | cell 807 (gap) |
|---|---|---|
| $\alpha$ | 0.878 | 0.039 |
| $p_l$ [Pa] | −2,880 | −53.6 |
| $p_g$ [Pa] | −163.9 | −53.6 |
| $k_{rl}$ | 0.678 | $5.9\times10^{-5}$ |
| $k_{rg}$ | 0.0018 | 0.888 |

- Water: upstream is the gap cell. C gives $k_{rl,f} = 5.9\times10^{-5}$; linear would give 0.34, 5,700× more.
- Air: L gives the wall's $0.0018$. Upwind (no L) would give the gap cell's 0.888, linear 0.44.
- Fluxes: water $-6.7\times10^{-14}$, air $-4.48\times10^{-12}$ m³/s; their sum is the solver's `phi`.
- Note the water $k_r$ here: water entering the yarn from a gap cell gets the $k_r$ of the gap cell's VOF $\alpha$,
  through Brooks–Corey. That is what the code does, not a physical choice. It is one of the open model questions of
  `NOTES_solver.md` ("kr on yarn/gap faces").

## 5. Which coefficients reach the solution

On the bench and the REV every porous face is a Darcy face (step 3). That decides which of Carrillo's coefficients
still act:

| coefficient | used in | acts on the bench solution? |
|---|---|---|
| $M_{l,f}$, $M_{g,f}$ | phase fluxes of the $\alpha$ equation (`alphaEqn.H:87–110`, step 5); total flux on Darcy faces (`pEqn.H:55`) | **yes**: every porous flux |
| $M_f$ | pressure Laplacian on Darcy faces (`pEqn.H:63`); F (`pEqn.H:132`) | **yes** |
| $L_f$ | gravity on Darcy faces (`pEqn.H:58`) | **yes** |
| $p_c$ (cells) | phase pressures in those fluxes | **yes** |
| $L/M$ | density of porous cells → momentum matrix (`UEqn.H:6`) | only through the momentum matrix (steps 7–8) |
| $D$ (drag) | momentum matrix of porous cells (`UEqn.H:12`) | the same |
| `PcCoeff`, $dp_c/dS$ | porous capillary force, `Solidf` faces only (`pEqn.H:39`, `UEqn.H:59`) | **no**: replaced on Darcy faces (`pEqn.H:65`); `UEqn.H:59` only with `momentumPredictor` |
| $M_1$, $M_2$ (cells) | `Uwetting`, `UnonWetting` (`updateDarcyVelocities.H:30–31`) | no: output |
| `meshingIndicator` | dynamic mesh refinement | no |

So with B the porous physics of the solver reduces to $k_{0,f}$ (step 3), $k_{rl,f}$, $k_{rg,f}$ and the cell $p_c$. These
are the impesFoam ingredients, with the face rules C and L. `coatsTimeStep` recomputes $k_r$ and $p_c$ itself, for the time
step (step 2, section 4).

## 6. Same and different

| piece | Carrillo | ours |
|---|---|---|
| $k_r$, $p_c$ models | porousMultiphaseFoam's library, rebuilt at each call, $S_e$ clipped | unchanged |
| face $k_r$ | linear on every face | upwind per phase on porous faces [C]; air from the porous cell on the yarn surface [L]; no air on reservoir porous faces [J] |
| drag | $1/M_f$ of linear $k_r$, averaged | unchanged (C keeps the linear $k_r$ for it) |
| $p_c$ in free cells | Van Genuchten of the VOF $\alpha$ | 0 [G] |
| `PcCoeff` | the porous capillary force on every porous face | unchanged, but unused on Darcy faces [B] |
| $k_{0,f}$ | linear | harmonic on the yarn surface, tensor (step 3) [G, T] |

## 7. Hands-on: `step4_mobilities.py`

```
cd solver_walkthrough
../.venv/bin/python step4_mobilities.py                  # single step 3, face 1408
../.venv/bin/python step4_mobilities.py --face 1404      # the face of steps 0-1
../.venv/bin/python step4_mobilities.py --step 1         # the step after the restart
```

The script prints:

1. **The two models** at a few saturations, with the clipped end values.
2. **The cell quantities** at the end of the step.
3. **The upwind choices**: how many porous faces take each phase's $k_r$ from the owner and from the neighbour.
4. **The check**: on all 3,104 internal Darcy faces, `phi` of the step $= M_{l,f}\times$(water drive) $+ M_{g,f}\times$(air
   drive), with the new $p$ and $\alpha$. Bench: equal to $5.5\times10^{-11}$ of the largest `phi` (round-off; the worst face is
   a dry wall cell, where $p_g = p + \alpha p_c$ is a small difference of large numbers). Then the same flux with linear $k_r$
   (541 faces change by more than 1 %) and without L (8 faces), each with the face that changes most.
5. **One face** in full.

Things to try:

- `--face 1404`. Which cell gives each phase its $k_r$? Compare with step 1, section 6.
- In the script, change `n_bc` to 2 and rerun. The check of section 4 now fails: on which faces most, and why there?

## Check questions

1. On the bench, `PcCoeff` has no effect on the solution. Why? In which set-up would it act?
2. The $k_r$ values come from $\alpha^{n+1}$, but the upwind direction from the fluxes at the start of the step. Can a
   face get its $k_r$ from the downstream cell? How much does that matter?
3. Why does the library clip $S_e$ to $[10^{-4}, 1 - 10^{-4}]$? What would happen in a dry cell without the clip, and in a
   cell at $\alpha = 1$?

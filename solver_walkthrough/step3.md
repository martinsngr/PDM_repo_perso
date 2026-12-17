# Step 3: labels and face permeability

Open with the VS Code preview (`Ctrl+Shift+V`).

This step covers how the solver decides which cells are porous, which faces are which, and which permeability each face
gets. All of it is built once at start-up in `createPorousMediaFields.H`, from `eps` and `K`. It does not cover what the
fluxes do with the labels (steps 4–8). Step 1, section 1, gave the face kinds and their counts. Here we see how the code
builds them.

- Solver folder `OpenFoamV8/solvers/hybridPorousInterFoam`. Line numbers without a file name are in
  `createPorousMediaFields.H`.
- Tags as in step 1: **[interFoam]**, **[Carrillo]**, **[ours: X]**.
- Check script: `step3_labels.py` (section 9). It recomputes every label and face value of the bench from `eps` and `K`.
- P = owner cell, N = neighbour cell, $w$ = interpolation weight of the face (0.5 on the bench), as in step 0.

## 1. The order in `createPorousMediaFields.H`

| lines | what | tag |
|---|---|---|
| 1–24 | read `K`: a `volScalarField` or a `volTensorField`, told apart by the file header (`KisTensor`) | [ours: T] |
| 28–34 | `k0` = K (scalar) or $K_{xx}$ (tensor) | [Carrillo], [ours: T] |
| 35 | `k0f` = `interpolate(k0)`: linear on every face | [Carrillo] |
| 37–40 | tensor K: `tensorKFaces.H` rewrites `k0f` (section 4) | [ours: T] |
| 45–46 | `phiWettingUp`, `phiNonWettingUp` = 0 (step 2, section 6) | [ours: C] |
| 48–95 | $k_r$ and $p_c$ models, mobilities. Built before `Solid` is known; rebuilt at l. 438 | [Carrillo] |
| 99–120 | `Solid` of the cells and of the boundary faces, from `eps` | [Carrillo] |
| 122–125 | `Solidf` = `interpolate(Solid)`, then made 0/1 (`binarySolidf.H`) | [Carrillo], [ours: E] |
| 127–191 | keywords of F′, I, J, G, L | [ours] |
| 193–194 | `porousFace` (`porousFace.H`) | [ours: G] |
| 198–243 | harmonic `k0f` on the porous/free faces; log `porousFreeDarcyFaces: 210 …` | [ours: G] |
| 253–302 | `DarcyFace`; log `Darcy faces …: 3104 of 4676 internal faces, 210 of 248 boundary faces` | [ours: B] |
| 306–335 | tensor K: every porous face must be a Darcy face, otherwise fatal | [ours: T] |
| 345–373 | `DarcyCell` | [ours: F] |
| 378–425 | G: warning if a porous/free face is not a Darcy face; otherwise log `all 210 porous/free faces are Darcy faces` | [ours: G] |
| 429–430 | `gradSolid`, `meshingIndicator`: for mesh refinement only | [Carrillo] |
| 436–439 | `updateVariables.H` once more, now with $p_c = 0$ in the free cells | [ours: G] |

Only `Solidf` and `porousFace` are rebuilt during the run, at every step (section 3). `Solid`, `k0f`, `DarcyFace` and
`DarcyCell` stay as they are at start-up. That holds because `eps`, `K` and the mesh never change.

## 2. `Solid`: the cell label [Carrillo]

```cpp
forAll(eps, celli) { if (eps[celli] > 0.99) Solid[celli] = 0; else Solid[celli] = 1; }   // l. 99-109
```

$$
\text{Solid}_C =
\begin{cases}
0 & \phi_C > 0.99 \quad \text{free}\\
1 & \phi_C \le 0.99 \quad \text{porous}
\end{cases}
$$

- The file `0/Solid` is read if present (`createFields.H:81`), but its values are overwritten here. The written `Solid`
  is this label.
- **Boundary faces** get a label too (l. 111–120). It comes from the *boundary value* of `eps` on each patch face.
  - With `eps` zeroGradient (all our cases) the boundary value is the value of the cell next to the face. So a patch face
    in front of a yarn cell is porous.
  - With `eps` fixedValue 1 on a patch, the same face would be labelled free, whatever the cell behind it.
- Bench: 1,552 porous cells, 848 free. Porous patch faces: inlet 16 of 24, bottom 97 of 100, top 97 of 100, outlet 0
  (the walls stop 3 cells before it).

## 3. `Solidf` and `porousFace`: the face labels

Both start from the same linear interpolation of `Solid`. On a uniform mesh ($w = 0.5$):

| face | $\text{interpolate(Solid)}$ | `Solidf` [E] | `porousFace` [G] | bench |
|---|---|---|---|---|
| free / free | 0 | 0 | 0 | 1,572 |
| porous / porous | 1 | 1 | 1 | 2,894 |
| porous / free | 0.5 | **0** | **1** | 210 |

**`Solidf`** (`binarySolidf.H`): every value below 1 is set to 0. So `Solidf` = 1 only between two porous cells.

**`porousFace`** (`porousFace.H`): a threshold on the same interpolation.

$$
\text{porousFace}_f =
\begin{cases}
1 & \text{interpolate(Solid)}_f > \text{small} \quad (\text{G on: at least one porous side})\\
1 & \text{interpolate(Solid)}_f > 1 - \text{small} \quad (\text{G off: both sides porous, = Solidf})\\
0 & \text{otherwise}
\end{cases}
$$

The porous/free faces are the faces with `porousFace` = 1 and `Solidf` = 0. That test appears all over the code
(`porousFace > 0.5 && Solidf < 0.5`).

**Rebuilt at every step** (`updateDarcyVelocities.H:38–42`):

```cpp
Solidf = fvc::interpolate(Solid);
#include "binarySolidf.H"     // [ours: E]
#include "porousFace.H"       // [ours: G]
```

The first line is Carrillo's (commit `98e48b9`, 2020, for dynamic meshes). On a static mesh it gives the same values at
every step.

**What E changed** [ours: E]:

- The original clipped `Solidf` once, at start-up, and only on internal faces.
- Its per-step line above had no clip. From the first step on, every porous/free face had `Solidf` = 0.5 (the upstream
  accident of step 1).
- Coupled patch faces (processor, cyclic) are averaged the same way, so they also got 0.5. Even the start-up clip missed
  them.
- E clips internal and all boundary faces, at start-up and at every step.

## 4. `k0f`: the face permeability

The face permeability enters every porous flux through the face mobilities $M_{1,f} = k_{0,f}\,k_{r1,f}/\mu_1$ etc.
(`updateVariables.H:77–82`), and the Darcy-face test below. Three formulas:

**Linear** (l. 35) [Carrillo], on every face first:

$$
k_{0,f} = w\,K_P + (1-w)\,K_N
$$

The scheme is looked up under the name `"k0"`. No case defines it, so it is `interpolationSchemes { default linear; }`.

**Harmonic on porous/free faces** (l. 212) [ours: G], scalar K only:

$$
k_{0,f} = \frac{1}{w/K_P + (1-w)/K_N}
$$

- This is the "two half cells in series" of step 1, section 6. On the bench $1/(0.5/10^{-11} + 0.5/1) = 2\times10^{-11}$
  m², against 0.5 m² for the linear value.
- Coupled patch faces count 1/2 on each side in the log's count (l. 235): each processor sees the face once.
- The weights are placed the other way round from an exact series resistance. Exact would be $(1-w)/K_P + w/K_N$, since
  $w = d_N/(d_P + d_N)$ is the share of the *other* half. Same result for $w = 0.5$, so not an issue on our uniform
  meshes (`NOTES_solver.md`, "The model as it is now").
- Porous/porous faces keep the linear value. With one K per yarn both sides are equal, so linear = harmonic.

**Tensor K** (`tensorKFaces.H`) [ours: T], on every face:

$$
K_P^{nn} = \mathbf{n}\cdot\mathbf{K}_P\cdot\mathbf{n},\qquad
k_{0,f} =
\begin{cases}
K_P^{nn} & K_P^{nn} = K_N^{nn}\\
\dfrac{1}{w/K_P^{nn} + (1-w)/K_N^{nn}} & \text{otherwise}
\end{cases}
$$

- $\mathbf{n}$ is the exact mesh axis of the face (`axisNormal`): $(1,0,0)$, $(0,1,0)$ or $(0,0,1)$. A face that is not
  along an axis, or a K that is not diagonal, is a fatal error.
- Equal values are copied, not averaged. So a tensor $K_0\mathbf{I}$ gives exactly $K_0$ on each face (check 2 of
  `verification/tensorK`).
- Harmonic wherever the two values differ, so also between two porous cells. Example: a warp/weft x-face of the REV,
  $K_\parallel = 10^{-11}$ on one side, $K_\perp = 2.2\times10^{-12}$ on the other. Harmonic: $3.6\times10^{-12}$ m²;
  linear would give $6.1\times10^{-12}$.
- The porous/free faces are covered too (free cells have $K = 1\,\mathbf{I}$). That is why G's block skips the tensor case.

Bench values (scalar K):

| face | linear | harmonic | used |
|---|---|---|---|
| free / free | 1 | 1 | 1 |
| porous / porous | $10^{-11}$ | $10^{-11}$ | $10^{-11}$ |
| porous / free | 0.5 | $2\times10^{-11}$ | $2\times10^{-11}$ |

On free/free faces $k_{0,f}$ = 1 m² is only a stand-in for "no Darcy resistance". It enters only the drag, and
`Drag` is multiplied by `Solid` (`updateVariables.H:86`), so it is zero in free cells.

## 5. `DarcyFace`: which porous faces take the Darcy flux [ours: B]

$$
\text{Da}_f = k_{0,f}\,\Delta_f^{2},\qquad \Delta_f = \frac{1}{|\mathbf{d}_{PN}|}\ (\texttt{deltaCoeffs}),
\qquad
\text{DarcyFace}_f =
\begin{cases}
1 & \text{porousFace}_f = 1 \ \text{and}\ \text{Da}_f < \texttt{darcyFaceMaxDa}\\
0 & \text{otherwise}
\end{cases}
$$

- $\text{Da} = K/\Delta x^2$ compares $\sqrt{K}$, the thickness of a Brinkman layer, with the cell size. Small Da means
  inertia and viscous terms do not matter inside the yarn. The face can then take the Darcy flux directly instead of the
  momentum-equation flux. What that means in `pEqn.H` (`pEqn.H:63–65, 131`) comes in the pressure step.
- Bench, `darcyFaceMaxDa 0.1`, $\Delta x$ = 20 µm, $\Delta_f^2 = 2.5\times10^{9}$ m⁻²: porous/porous Da 0.025, porous/free
  0.05. All 3,104 porous faces are Darcy faces.
- Free/free faces are never Darcy faces: `porousFace` = 0. (Their Da, $2.5\times10^9$, would fail anyway.)

**Boundary faces** (l. 267–287). On a non-coupled patch `deltaCoeffs` is $1/(\text{cell centre to face}) = 2/\Delta x$, so
Da is 4× the internal value of the same cell. The code multiplies by $f = 0.25$ there (the B fix):

| bench patch | porous faces | Da as computed | $f\cdot$Da | Darcy faces |
|---|---|---|---|---|
| inlet | 16 | 0.0999999999999999**5** | 0.025 | 16 |
| bottom, top | 97 each | 0.09999999999999995, 0.09999999999999948 | 0.025 | 97 each |
| outlet | 0 | | | |

Without $f$ the bench's boundary faces would sit *exactly* at the threshold 0.1. They would pass or fail by round-off in
the 17th digit. With $f$ they pass with a clear margin. Before the fix, the 10 µm cases lost their inlet and outlet faces
from the Darcy set, and GAMG stalled (`NOTES_solver.md`, B fix). Coupled patches (processor, cyclic) keep $f = 1$: their
`deltaCoeffs` is centre to centre, as on an internal face.

**Tensor K** (l. 306–335): every porous face must be a Darcy face. The momentum path has only a scalar drag
(`UEqn.H`), so a non-Darcy porous face would ignore the anisotropy.

## 6. `DarcyCell`: cells whose velocity comes from the Darcy fluxes [ours: F]

- Start from `Solid`. Set 0 in both cells of every internal face that is not a Darcy face. Then do the same for
  the boundary faces, except on patches where `U` fixes its value (`fixesValue()`): there the flux uses the boundary
  value of U, never the cell's.
- Used in `pEqn.H:138`: $\mathbf{U} = \text{reconstruct}(F)$ in Darcy cells, the momentum-equation $\mathbf{U}$ elsewhere.
- Bench: 1,552 Darcy cells, all the porous cells. All four patches are skipped: `noSlip` on bottom and top, and
  `pressureInletOutletVelocity` on inlet and outlet. That type is a `directionMixed` condition, whose `fixesValue()` is
  true (`directionMixedFvPatchField.H:126`).

## 7. Where the labels are used

The reading rule of step 1: `(1 - porousFace)` or `(1 - Solidf)` = a VOF term, `Solidf` = a porous term,
`(porousFace - Solidf)` = the yarn surface only.

| file:line | label | what it switches |
|---|---|---|
| `alphaEqn.H:89, 101` | `porousFace` | the phase Darcy fluxes `phiWetting`, `phiNonWetting`: on porous faces only [A, G] |
| `alphaEqn.H:237` | `1 - porousFace` | the VOF $\alpha$ flux (with compression) |
| `alphaEqn.H:245` | `Solidf` | the porous $\alpha$ flux between porous cells |
| `alphaEqn.H:266` | `porousFace - Solidf` | the water Darcy flux as $\alpha$ flux on the yarn surface [G] |
| `updateVariables.H:19–22` | `porousFace` | upwinded $k_r$ [C] |
| `updateVariables.H:32–46` | `porousFace`, `Solidf`, `Solid` | air $k_r$ from the porous cell on the yarn surface [L] |
| `updateVariables.H:66` | `porousFace` | no air on the porous faces of reservoir patches [J] |
| `updateVariables.H:86` | `Solid` | drag only in porous cells |
| `updateVariables.H:97–98` | `Solid` | $p_c = 0$ in free cells [G] |
| `alphaEqnSubCycle.H:43` | `Solid` | density: mixture in free cells, $L/M$ in porous cells |
| `UEqn.H:29–32` | `DarcyFace`, `Solidf`, `Solid` | no-slip viscosity at the yarn surface [I] |
| `UEqn.H:57`, `pEqn.H:38` | `1 - Solidf` | surface-tension force |
| `UEqn.H:59`, `pEqn.H:39` | `Solidf` | porous capillary force |
| `pEqn.H:63–65` | `DarcyFace` | Darcy mobility and Darcy flux instead of `rAUf` and `phiHbyA` [B] |
| `pEqn.H:78` | `porousFace` | reservoir faces [J] |
| `pEqn.H:124–131` | `DarcyFace`, `Solidf` | gap-cell velocity from the yarn-surface fluxes [F′] |
| `pEqn.H:138` | `DarcyCell` | $\mathbf{U}$ = reconstruct($F$) [F] |
| `porousInterfaceProperties.C:121` | `Solid` | contact angle at the yarn surface [H] (library) |

## 8. Face 1404 in the original solver [E]

Face 1404 lies between wall cell 705 and gap cell 805 (steps 0–1). From the script:

| | original, after its first step | ours |
|---|---|---|
| `Solidf` | 0.5: porous terms at half weight | 0 |
| `porousFace` | does not exist | 1 |
| $k_{0,f}$ | 0.5 m² (linear) | $2\times10^{-11}$ m² (harmonic) |
| $p_c$ of cell 805 | Van Genuchten of its $\alpha$: 8.0 kPa at $\alpha$ 0.53, 2.5 MPa at 0.002, 50 MPa at 0 | 0 |

So the original's porous terms on that face combined a permeability $2.5\times10^{10}$ times too large with the dry-end
capillary pressure of an air-filled gap cell. That is the face flux that emptied wet wall cells in one step
(`NOTES_solver.md`, E). Carrillo's design (commit `cd088db`) meant `Solidf` = 0 there: no porous term on the yarn
surface at all. E restores that. G then puts the right porous term on it.

## 9. Hands-on: `step3_labels.py`

```
cd solver_walkthrough
../.venv/bin/python step3_labels.py               # face 1404
../.venv/bin/python step3_labels.py --face 1434   # the dry wall cell 720 / gap cell 820 of step 1
```

The script prints:

1. **`Solid`** from `eps`, against the written `Solid`; the porous faces of each patch.
2. **`Solidf` and `porousFace`** per face kind, before and after the clip; the count of porous/free faces against the log.
3. **`k0f`**: linear, harmonic and used, per face kind.
4. **Da and the Darcy faces**, internal and per patch, with and without the factor 0.25, against the log.
5. **`DarcyCell`**, with the patches skipped.
6. **One face** in full, and what the original used there.

Things to try:

- Copy `bench/constant` and the last time folder of `bench` to a scratch folder, set `darcyFaceMaxDa 0.04` there, and
  run the script on it (`--case`). Which faces drop out of the Darcy set? Which cells lose `DarcyCell`, and why 208 of
  them? What does the boundary line say without the factor 0.25?
- In the same copy, set `porousFreeDarcyFaces off`. What happens to `porousFace` and to the count of section 2?

## Check questions

1. A REV mesh at 10 µm with scalar K $10^{-11}$ and `darcyFaceMaxDa 0.1`, as in our cases. Compute Da on porous/porous,
   porous/free and porous boundary faces. Which are Darcy faces? What does the solver do at start-up, with a scalar K
   and with a tensor K? Why do the notes say that 10 µm needs `darcyFaceMaxDa 0.5`?
2. Why is the factor 0.25 applied only on non-coupled patches? What would go wrong if it were also applied on processor
   patches?
3. On the bench, `DarcyCell` is 1,552 whether or not the boundary faces are Darcy faces. Why? In which set-up would the
   boundary test change `DarcyCell`?
4. `Solidf` and `porousFace` are rebuilt at every step. On our meshes, can they change from one step to the next?

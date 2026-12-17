# Step 7: the momentum equation (UEqn.H) and the cell velocity

Open with the VS Code preview (`Ctrl+Shift+V`).

## What really matters

1. **The momentum equation only matters in the gaps.** In the yarns every face is a Darcy face (B, step 3), so no yarn
   flux comes from it, and the velocity of a yarn cell is overwritten by the mean of its face fluxes. Carrillo's drag
   is still in the equation, but it reaches nothing that changes the solution.
2. **In the gaps it is interFoam's Navier–Stokes:** inertia, viscosity, pressure, gravity, surface tension
   [interFoam]. It is not solved on its own (`momentumPredictor no`): the solver only takes two things from it,
   $A$ (what resists a change of velocity in one step: `rAU` $= 1/A$) and $H$ (the momentum the cell carries over from
   the last step and from its neighbours). Both go into the pressure equation (step 8).
3. **The face flux $\phi$ moves the water, not the cell velocity $U$.** $U$ is rebuilt from the faces at the end of
   the pressure step. In yarn cells it is exactly the mean of the face fluxes; in most gap cells it matches them to
   $10^{-4}$, but in some air cells it is off by up to 0.15 m/s on the bench. Read gap velocities with that in mind.
4. **[ours: F, F′]** make the velocity of a gap cell next to a yarn consistent with the flux through its yarn faces.
   Without F′, nearly impermeable walls gave arbitrary velocities across the gap (slit tests with H: 14–49 m/s; with
   F′ about 1 m/s).
5. **[ours: I]** makes the yarn surface a no-slip wall for the gap flow. Without it, water next to a yarn felt only a
   quarter (dry yarn) to a half (wet yarn) of a wall's friction, and the slit rise was 12–28 % too fast.

- Files: `UEqn.H` (line numbers without a file name are in it), the end of `pEqn.H` (l. 104–141: the cell velocity),
  `updateVariables.H:84–86` (the drag).
- Check script: `step7_momentum.py` (section 7).

## 1. The equation (`UEqn.H`)

$$
\frac{1}{\varepsilon}\left[\frac{\partial(\rho\mathbf{U})}{\partial t} + \nabla\cdot\left(\frac{\rho\,\phi\,\mathbf{U}}{\varepsilon}\right)
- \nabla\cdot\left(\mu\nabla\mathbf{U}+\ldots\right)\right] + D\,\mathbf{U}
= -\nabla p + \rho\mathbf{g} + \underbrace{\sigma\kappa\nabla\alpha}_{\text{gap faces}} + \underbrace{P_c\nabla\alpha}_{\text{yarn faces}}
$$

| lines | term | what it is | tag |
|---|---|---|---|
| 6 | $\frac{1}{\varepsilon}\left[\partial_t(\rho\mathbf{U}) + \nabla\cdot(\rho\phi\mathbf{U}/\varepsilon)\right]$ | inertia: time change and convection; in gap cells $\varepsilon = 1$ | [interFoam] [Carrillo: $1/\varepsilon$] |
| 9 | $\frac{1}{\varepsilon}\nabla\cdot\tau$ | viscosity, laminar | [interFoam] |
| 12 | $D\,\mathbf{U}$ | drag, yarn cells only: $D$ = mean over the cell's faces of $\mu/(K k_r)$ | [Carrillo] |
| 27–37 | extra viscous term on yarn-surface faces | no-slip at the yarn surface (section 5) | [I] |
| 47–66 | the right-hand side (pressure, gravity, surface tension) | only if `momentumPredictor yes`: **not used here** | [interFoam] |

With `momentumPredictor no` the matrix is built but never solved. `pEqn.H` takes $A$ and $H$ from it:

- $A$ = the diagonal: $\rho/(\varepsilon\Delta t)$ (inertia) + the viscous coupling to the neighbours + $D$.
  `rAU` $= 1/A$ is a mobility (the "rAUf" question): velocity gained per unit force in one step.
- $H$ = the rest: the old velocity carried into the new step and what the neighbours give through viscosity and
  convection. `HbyA` $= H/A$ is the velocity the cell would have without pressure and forces.

Step 8 builds the face fluxes from them: $\phi = \text{HbyA}_f\cdot\mathbf{S} + \text{rAUf}\,(\text{forces} - \nabla p)_f|\mathbf{S}|$.

## 2. Why the yarn cells don't use it

In a yarn cell, $A$ holds both the inertia and the drag. On the bench, at the Coats time step:

| yarn cell | drag $\mu/(K k_r)$ | inertia $\rho/(\varepsilon\Delta t)$ | drag / inertia |
|---|---|---|---|
| wet | $1.3\times10^{8}$ | $8.3\times10^{9}$ | 0.0016 |
| dry (α 0.002) | $1.3\times10^{6}$ | $2.6\times10^{7}$ | 0.069 |

- **In one step the drag barely acts.** A yarn flux built this way would follow inertia. The velocity relaxes to
  Darcy only over $\rho K/(\mu\varepsilon) \approx 2\times10^{-5}$ s for water, about 100 steps, while the capillary
  forcing changes every step. The solver without B went unstable where this lag was large against the capillary time
  of one cell (`NOTES_solver.md`, A, B: bench_pcK; mechanism not isolated).
- **So B replaces it:** on every yarn face the flux is the two-phase Darcy flux (step 2, step 4), with the Darcy
  mobility $M_f$ in place of rAUf. All yarn faces of our cases are Darcy faces (step 3).
- **And the yarn-cell velocity is overwritten** by the mean of its face fluxes (`pEqn.H:138`, `DarcyCell`, F).
- What is left of the drag: it changes rAU of the yarn cells, which enters rAUf on the yarn-surface faces, used
  only in F′'s velocity correction below. It does not change any flux.

## 3. The cell velocity: rebuilt from the faces (`pEqn.H:104–141`)

After the pressure solve, the fluxes $\phi$ are final. The cell velocity is then rebuilt:

$$
\mathbf{U} = \text{HbyA} + \text{rAU}\cdot\mathcal{R}\big(\text{force on each face}\big)
$$

$\mathcal{R}$ (`fvc::reconstruct`) turns face values into a cell vector; on a box cell it is the mean of the two
opposite faces in each direction. Which force each face gives:

| face | force used | tag |
|---|---|---|
| gap/gap | gravity + surface tension − pressure gradient | [interFoam] |
| yarn/yarn (Darcy) | the Darcy driving force, $\phi/M_f$ (its own mobility) | [F] |
| yarn surface | the force that makes $\mathbf{U}$ carry the face flux: $(\phi - \text{HbyA}_f\cdot\mathbf{S})/\text{rAUf}$ | [F′] |
| cells with only Darcy faces | $\mathbf{U} = \mathcal{R}(\phi)$, the mean of the face fluxes | [F] |

- **F (2026-10-12).** The original used the pressure flux divided by rAUf on every face. On a Darcy face that is
  $M_f/\text{rAUf}$ times too large: the cell velocity drifted by m/s every step (39–72 m/s at step 10 on the bench,
  $2.3\times10^4$ m/s in single-yarn wall cells). The fluxes were right; only $U$ was wrong.
- **F′ (2026-10-13).** F alone used $\phi/M_f$ on the yarn-surface faces too. In the gap cell's velocity, the
  yarn-face flux then counts $\text{rAU}/M_f$ times its real value. On the bench that factor is 0.012–0.026 for water
  cells and 0.07–3.6 for air cells; for nearly impermeable walls ($K = 10^{-20}$) it is about $10^{7}$. The gap cells
  next to such walls got a velocity across the gap larger than along it. F′ uses the face flux itself.

**Why $U$ matters at all**, if the fluxes are what move the water: $U$ is the momentum the gap carries into the next
step (through $H$), and it sets the viscous friction. A wrong $U$ next to the yarns feeds back into the next flux.

**Bench check (single step 12, a normal step):** $\mathbf{U}$ rebuilt from the written $\phi$ alone, against the
written $\mathbf{U}$:

| cells | number | largest difference | median | off by > 1 % of the largest \|U\| (1.1 m/s) |
|---|---|---|---|---|
| yarn | 1,552 | $6\times10^{-17}$ m/s | $4\times10^{-19}$ | 0 |
| gap, next to a yarn | 210 | 0.08 m/s | $4\times10^{-4}$ | 37 |
| gap, away from the yarns | 638 | 0.15 m/s | $8\times10^{-5}$ | 131 |

- Yarn cells: exact, as the code says.
- Gap cells: the cell velocity keeps its own momentum (HbyA), which the face fluxes need not follow exactly. Most of
  the larger differences are in air cells (128 of the 168). Cause not separated (the old velocity in HbyA, the
  1000× density jump between air and water cells in rAU, `ddtCorr`).
- At the restart steps the differences are larger (up to 0.75 m/s at step 3).
- **Practical point:** a fast *air* cell in a written $U$ field is not proof of a fast flux. The pump analyses of the
  REV were checked on face fluxes (`cellFaces.py`, study 2c, job 3067), so those stand.

## 4. The drag in numbers

Already in section 2. Formula: `Dragf` $= 1/M_f^{\text{lin}}$ with linear $k_r$ (C is not applied to the drag, on
purpose: step 4), `Drag` = the area-weighted mean over the cell's faces, times `Solid` (`updateVariables.H:84–86`).

## 5. No-slip at the yarn surface [I] (`UEqn.H:27–37`)

The viscous term couples a gap cell to its neighbour over the centre-to-centre distance $\Delta x$, with the viscosity
interpolated between the two cells. Next to a yarn that is wrong twice:

- The yarn cell's "viscosity" is the mixture value of its saturation: air ($1.8\times10^{-5}$) in a dry yarn, water
  ($10^{-3}$) in a wet one. That is not the friction a wall gives.
- A wall's friction acts over half a cell: shear $= \mu_\text{free}\,(U_\text{gap} - U_\text{yarn})/(\Delta x/2)$.

I adds a term on the yarn-surface faces so the total coefficient is $\max(2\mu_\text{free},\ \text{the old one})$.
Bench (210 yarn-surface faces), coefficient over a real wall's:

| gap cell / yarn cell | faces | without I | with I |
|---|---|---|---|
| water / wet yarn | 12 | 0.49–0.69 | 1.00 |
| air / dry yarn | 186 | 0.53–7.4 | 1.00–7.4 |
| air / wet yarn | 12 | 1.2–10 | 1.2–10 (kept) |

- **Water next to a yarn: from a quarter (dry yarn; the slit tests) or a half (wet yarn; the bench) of a wall's
  friction to exactly a wall's.** In the slit tests this was the last 12–28 % of excess rise speed (`NOTES_solver.md`,
  H, F′, I).
- **Never below the old value.** Air next to wet yarn keeps up to 10× a wall's friction. Lowering it to exactly
  $2\mu_\text{air}$ gave fast air currents along wet walls (10–60 m/s), not understood: a known limitation.

## 6. Limitations

- **Slip at the yarn surface neglected.** A porous wall lets the flow slip a little (Beavers–Joseph), over a length of
  about $\sqrt{K} \approx 3\ \mu$m. Against gaps of 160–300 µm that is a few % of the gap flow at most.
- **Air next to wet yarn feels too much friction** (section 5), by up to 10×.
- **$U$ is not the transport velocity** in some air cells (section 3).
- **`momentumPredictor no`.** Standard for interFoam at small time steps; the pressure equation still uses the full
  $A$ and $H$. Not tested with it on.

## 7. Hands-on: `step7_momentum.py`

```
cd solver_walkthrough
../.venv/bin/python step7_momentum.py              # single step 12 (a normal step)
../.venv/bin/python step7_momentum.py --step 3     # a restart step: larger U differences
```

Sections: 1 the settings; 2 $U$ against the face fluxes; 3 I on the yarn-surface faces; 4 the factor F′ removes; 5
drag against inertia in the yarn cells.

## Check questions

1. With `momentumPredictor no`, what does the solver take from the momentum equation, and where does it use it?
2. Why can't the momentum equation, drag included, give the Darcy flux in a yarn at our time step?
3. Water in a gap cell flows along a yarn surface. Without I, which two things make its friction too small?

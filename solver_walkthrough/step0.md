# Step 0: finite volumes in OpenFOAM (quick refresh)

Open with the VS Code preview (`Ctrl+Shift+V`, or `Ctrl+K V` side by side) to see the equations.
Nothing here comes from Carrillo or from our changes: it is OpenFOAM's own machinery (same as in interFoam).

**Notation** (Moukalled et al. 2016, to check against the book): $C$ the cell, $F$ the cell across face $f$,
$V_C$ its volume, $\mathbf{x}_C$ its centre, $\mathbf{S}_f$ the face area vector, $d_{CF} = |\mathbf{x}_F - \mathbf{x}_C|$.
OpenFOAM calls the two cells of a face *owner* $P$ and *neighbour* $N$.

## 1. A conservation law on one cell

Integral form over cell $C$ (boundary $\partial V_C$, outward unit normal $\mathbf{n}$):

$$
\frac{d}{dt}\int_{V_C} \psi \, dV \;+\; \oint_{\partial V_C} \mathbf{J}\cdot\mathbf{n} \, dS \;=\; \int_{V_C} Q \, dV
$$

- $\psi$: amount per unit volume (in step 5: $\varepsilon\alpha$, the water volume per cell volume);
- $\mathbf{J}$: its flux density (in step 5: $\alpha\mathbf{U}$ in free cells);
- $Q$: a source per unit volume.

The cell value is the cell average, $\psi_C = \frac{1}{V_C}\int_{V_C}\psi\,dV$ (second order: equal to the value at the centre).

## 2. Gauss: the surface integral becomes a sum over the faces

$$
\oint_{\partial V_C} \mathbf{J}\cdot\mathbf{n}\, dS
\;=\; \sum_{f \sim nb(C)} \int_f \mathbf{J}\cdot\mathbf{n}\, dS
\;\approx\; \sum_{f \sim nb(C)} \mathbf{J}_f \cdot \mathbf{S}_f
$$

($\mathbf{J}_f$ at the face centre: midpoint rule.) In the book $\mathbf{S}_f$ always points out of $C$. OpenFOAM stores each
face once, with $\mathbf{S}_f$ from owner to neighbour, and stores the face flux $F_f = \mathbf{J}_f\cdot\mathbf{S}_f$
(`phi`, m³/s). Seen from $C$:

$$
\sum_{f \sim nb(C)} \mathbf{J}_f \cdot (s_f\,\mathbf{S}_f) \;=\; \sum_{f \sim nb(C)} s_f\, F_f,
\qquad s_f = \begin{cases} +1 & C \text{ owner of } f \\ -1 & C \text{ neighbour of } f \end{cases}
$$

A boundary face has only an owner; its $\mathbf{S}_f$ points out of the domain.

## 3. The discrete balance

$$
V_C\,\frac{d\psi_C}{dt} \;+\; \sum_{f \sim nb(C)} s_f\, F_f \;=\; Q_C\, V_C
$$

Each $F_f$ is computed once and used by two cells with opposite signs: what leaves one cell enters the other,
so the method conserves exactly.

**Bench, cell 805** (`step0_cellFaces.py`; the free cell where the meniscus touches the lower wall, $\alpha_C = 0.518$):

The bench lies in the x–z plane: x along the slit (bath at x = 0, outlet at x = 2 mm; gravity −x, so the
real "up" is +x), z across the slit (lower wall z < 0.16 mm, gap, upper wall z > 0.32 mm), one cell in y.
Cell number = i + 100·k (i along x, k along z): 805 = (i 5, k 8).

```
                    i = 4             i = 5             i = 6
                  x 0.09 mm         x 0.11 mm         x 0.13 mm
              ┌────────────────┬────────────────┬────────────────┐
  k = 9       │                │    cell 905    │                │
  z 0.19 mm   │     α 0.80     │     α 0.28     │     α 0.06     │   gap (free)
              ├────────────────┼───────↓────────┼────────────────┤   face 1603
  k = 8       │    cell 804    │    cell 805    │    cell 806    │
  z 0.17 mm   │     α 0.92     →     α 0.52     →     α 0.20     │   first gap row (free)
              ├────────────────┼───────↓────────┼────────────────┤   face 1404
  k = 7       │                │    cell 705    │                │
  z 0.15 mm   │     α 0.95     │     α 0.94     │     α 0.92     │   lower wall (porous)
              └────────────────┴────────────────┴────────────────┘
                           face 1600         face 1602                (arrows: direction of the flow)
```

| face | cell across | $s_f$ | $F_f$ [m³/s] | outflow $s_f F_f$ |
|---|---|---|---|---|
| 1404 | 705, lower wall (−z) | −1 | −7.02e−11 | +7.02e−11 |
| 1600 | 804, gap (−x, bath side) | −1 | +2.46e−10 | −2.46e−10 |
| 1602 | 806, gap (+x, outlet side) | +1 | +2.21e−10 | +2.21e−10 |
| 1603 | 905, gap (+z, toward the gap centre) | +1 | −4.50e−11 | −4.50e−11 |
| 5052, 7452 | `frontAndBack` (empty, the y direction of the 2D mesh) | — | 0 | 0 |

$\sum_f s_f F_f = 5\times10^{-16}$ m³/s, $9\times10^{-7}$ of $\sum_f |F_f|$: continuity holds to the tolerance of the pressure
solve, not to round-off.

## 4. Face values from cell values

**Linear interpolation** (`fvc::interpolate`), in the book's form (Moukalled eqs 6.27, 6.30, 6.31):

$$
\psi_f = g_f\,\psi_F + (1 - g_f)\,\psi_C,
\qquad
g_f = \frac{\mathbf{d}_{Cf}\cdot\mathbf{e}_f}{\mathbf{d}_{Cf}\cdot\mathbf{e}_f + \mathbf{d}_{fF}\cdot\mathbf{e}_f},
\qquad
\mathbf{e}_f = \frac{\mathbf{S}_f}{|\mathbf{S}_f|}
$$

($\mathbf{d}_{Cf} = \mathbf{x}_f - \mathbf{x}_C$, $\mathbf{d}_{fF} = \mathbf{x}_F - \mathbf{x}_f$.) The book's $g_f$ is the weight of the far cell $F$.
OpenFOAM's `mesh.weights()` is the weight of the owner: $w = 1 - g_f$ with $C$ = owner (`surfaceInterpolation.C:181–187`),
so $\psi_f = w\,\psi_P + (1 - w)\,\psi_N$. Uniform mesh: $g_f = w = \tfrac12$.
Face 1404: $\alpha_f = \tfrac12(0.9448 + 0.5185) = 0.7316$.

(The book writes $\phi$ for the generic variable. Here it is $\psi$, because $\phi$ is the porosity in Carrillo and
`phi` is the face flux in OpenFOAM.)

**Face-normal gradient** (`fvc::snGrad`):

$$
(\nabla\psi\cdot\mathbf{n})_f \approx \frac{\psi_F - \psi_C}{d_{CF}}
$$

OpenFOAM: `deltaCoeffs` $= 1/d_{CF}$ (`surfaceInterpolation.C:253`), direction owner → neighbour. Our mesh is
orthogonal: `corrected` adds nothing. Face 1404: $(0.5185 - 0.9448)/20\,\mu\text{m} = -2.13\times10^{4}$ m⁻¹.

**Upwind:**

$$
\psi_f = \begin{cases} \psi_C & F_f \ge 0 \\ \psi_F & F_f < 0 \end{cases} \qquad (C = \text{owner})
$$

- The *upstream* cell of a face is the cell the flow through that face comes from. The sign of $F_f$ decides
  it: $F_f > 0$ means owner → neighbour, so the owner is upstream. The other cell is *downstream*.
- *Upwind* is the scheme that takes the face value from the upstream cell (`Gauss upwind` in `fvSchemes`,
  `upwind<scalar>(mesh, phi).interpolate(...)` in the code).
- Upwind is bounded: the face value is always one of the two cell values, so $\alpha$ cannot leave $[0, 1]$ at a small
  Courant number. Its cost is that it is first order, so it smears (step 1, compression). Linear interpolation is
  second order, but at a sharp front it gives values outside $[0, 1]$.
- Face 1404: $F_f < 0$, so the flow goes from 805 (neighbour) to 705 (owner): 805 is upstream.

**Cell gradient, Gauss linear** (`fvc::grad`):

$$
(\nabla\psi)_C \approx \frac{1}{V_C}\sum_{f \sim nb(C)} s_f\,\psi_f\,\mathbf{S}_f
$$

An average over the cell: two cells alternating in value give a zero gradient on their common face
(step 5: why change A replaced it on porous faces).

On every face the solver uses only the two cells beside it (or the boundary value on a patch).

## 5. Implicit terms: one matrix row per cell

A diffusion term, $-\nabla\cdot(\Gamma\nabla p) = Q$, integrated over $C$:

$$
-\int_{V_C} \nabla\cdot(\Gamma\nabla p)\, dV
\;\approx\; \sum_{f \sim nb(C)} \Gamma_f\,|\mathbf{S}_f|\,\frac{p_C - p_F}{d_{CF}}
\;=\; Q_C\, V_C
$$

Collected per cell:

$$
a_C\, p_C + \sum_{F \sim NB(C)} a_F\, p_F = b_C,
\qquad
a_F = -\Gamma_f\,\text{gDiff}_f,
\qquad
a_C = -\sum_{F} a_F,
\qquad
b_C = Q_C V_C
$$

with the geometric diffusion factor $\text{gDiff}_f = |\mathbf{S}_f|/d_{CF}$ (Moukalled eqs 8.11, 8.20–8.26).

- `fvc::` (explicit): evaluates with known values, returns a field (e.g. `fvc::div(phiHbyA)` $= \frac{1}{V_C}\sum_f s_f F_f$).
- `fvm::` (implicit): builds $a_C$, $a_F$, $b_C$; the unknown is solved for (e.g. `fvm::laplacian(rAUfD, p)`).
- In our solver: $\alpha$ explicit (MULES); $p$ implicit (one Laplacian matrix, GAMG); the $\mathbf{U}$ matrix is built but not
  solved (`momentumPredictor no`), only its diagonal and off-diagonal parts enter the pressure equation (steps 7–8).

## 6. Time (Euler)

$$
\frac{d\psi_C}{dt} \approx \frac{\psi_C^{\,n+1} - \psi_C^{\,n}}{\Delta t}
$$

Explicit (fluxes at the old time $n$): the new value comes directly,

$$
\psi_C^{\,n+1} = \psi_C^{\,n} - \frac{\Delta t}{V_C}\sum_{f \sim nb(C)} s_f\, F_f^{\,n} + \Delta t\, Q_C^{\,n},
$$

but $\Delta t$ has a stability limit (Courant, Coats): $\Delta t \sim 10^{-7}$ s here. Implicit (fluxes at $n+1$): a matrix to solve,
no such limit.

## 7. Boundaries

- A boundary face value comes from the BC: given (`fixedValue`), equal to the cell value (`zeroGradient`), or computed
  (`totalPressure`).
- Coupled patches (processor, cyclic) behave like internal faces whose cell $F$ is elsewhere.
- Empty patches (2D) take no part in the equations.

**Check question:** on face 1404, $F_f = -7.0\times10^{-11}$ m³/s, yet water *leaves* cell 805 through it. Why?

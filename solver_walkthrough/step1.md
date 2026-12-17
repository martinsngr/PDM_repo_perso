# Step 1: the model, or what each cell solves

Open with the VS Code preview (`Ctrl+Shift+V`).

This step covers the equations the solver means to solve, and where each term sits in the code.
It does not cover how they are discretised (steps 2–8).

- (C-n) is equation n of Carrillo, Bourg & Soulaine (2020).
- **[interFoam]** marks something that is the same in stock interFoam.
- **[Carrillo]** marks the original hybridPorousInterFoam (tag `of9-port-before-porous-fixes`).
- **[ours: X]** marks our change X (table in `NOTES_solver.md`).
- Check scripts: `step1_column.py` (section 8); `step1_richards.py` (section 5, the link to Richards).

**Notation.** All quantities are cell averages. I drop the bars of the paper.

- $\phi$ is the porosity (code `eps`). It is *not* OpenFOAM's `phi`, which is the face flux $F_f$ of step 0.
- $l$ is the liquid (water, `wetting`, index 1 in the code). $g$ is the gas (air, `nonWetting`, index 2).
- $\alpha = \alpha_l$ (code `alpha1`, field `alpha.wetting`), and $\alpha_g = 1 - \alpha$ (`alpha2`).

## 1. Two kinds of cells, three kinds of faces

**Cells** [Carrillo] (`createPorousMediaFields.H:99`):

$$
\text{Solid}_C =
\begin{cases}
0 & \phi_C > 0.99 \quad \text{free cell}\\
1 & \phi_C \le 0.99 \quad \text{porous cell}
\end{cases}
$$

Bench: 848 free cells (the gap, $\phi = 1$) and 1,552 porous cells (the walls, $\phi = 0.5$).

**Faces.** Two binary face fields tell them apart:

| face | `Solidf` | `porousFace` | bench (internal faces) |
|---|---|---|---|
| free / free | 0 | 0 | 1,572 |
| porous / porous | 1 | 1 | 2,894 |
| porous / free (the yarn surface) | 0 | 1 | 210 |

- `Solidf` (`binarySolidf.H`). The original set it to 0/1 at the start. After the first step it was 0.5 on
  porous/free faces (an upstream accident from 2020). **[ours: E]** keeps it at 0/1.
- `porousFace` (`porousFace.H`) is **[ours: G]**. Without G, `porousFace = Solidf`.

Rule for reading the code: a term multiplied by `(1 - porousFace)` or `(1 - Solidf)` is a VOF term. A term
multiplied by `Solidf` is a porous term. A term multiplied by `(porousFace - Solidf)` acts on the yarn surface only.

## 2. The unknowns

The paper uses two kinds of averages. A *superficial* average is per cell volume (C-5). An *intrinsic*
average is per phase volume (C-6), marked with a superscript: $\mathbf{v}_l^{\,l}$.
They are related by $\mathbf{v}_i = \phi\,\alpha_i\,\mathbf{v}_i^{\,i}$ (C-8).

| quantity | symbol | code | free cell | porous cell |
|---|---|---|---|---|
| porosity (C-7) | $\phi$ | `eps` | 1 | between 0 and 1 (bench 0.5) |
| water fraction (C-8) | $\alpha$ | `alpha1` | water volume / cell volume | saturation: water volume / pore volume |
| velocity (C-10) | $\mathbf{v} = \mathbf{v}_l + \mathbf{v}_g$ | `U` | fluid velocity | Darcy (superficial) velocity |
| pressure (C-9) | $p = \alpha_l\,p_l + \alpha_g\,p_g$ | `p` | fluid pressure | mixture of the two phase pressures |
| relative velocity (C-14) | $\mathbf{v}_r = \mathbf{v}_l^{\,l} - \mathbf{v}_g^{\,g}$ | `Ur` (cell), `phirPore` (face) | compression (numerical) | physical: phase velocity difference |

- The water volume in a cell is $\phi\,\alpha\,V_C$.
- From (C-8): $\mathbf{v}_r = \dfrac{1}{\phi}\left(\dfrac{\mathbf{v}_l}{\alpha_l} - \dfrac{\mathbf{v}_g}{\alpha_g}\right)$.
  This is the code's `Ur` line (`alphaEqn.H:78`).

## 3. One set of equations everywhere (C-21)

$$
\nabla\cdot\mathbf{v} = 0 \tag{a}
$$

$$
\frac{\partial(\phi\,\alpha)}{\partial t} + \nabla\cdot(\alpha\,\mathbf{v}) + \nabla\cdot(\phi\,\alpha\,\alpha_g\,\mathbf{v}_r) = 0 \tag{b}
$$

$$
\frac{1}{\phi}\left[\frac{\partial(\rho\mathbf{v})}{\partial t} + \nabla\cdot\left(\frac{\rho}{\phi}\,\mathbf{v}\,\mathbf{v}\right)\right]
= -\nabla p + \rho\,\mathbf{g} + \nabla\cdot\mathbf{S} - \mu k^{-1}\,\mathbf{v} + \mathbf{F}_c \tag{c}
$$

- The unknowns are $p$, $\mathbf{v}$ and $\alpha$.
- Every cell solves the same equations.
- Four closures change with the cell kind: $\mathbf{v}_r$, $\mu k^{-1}$, $\mathbf{F}_c$ and $\rho$ (C-41 to C-45).
- A *closure* is a formula for a term that the averaging leaves open. The averaged equations contain
  $\mathbf{v}_r$, $\mu k^{-1}$, $\mathbf{F}_c$ and $\rho$, but they do not say what these are. That depends on what happens
  inside the cell: an interface between two fluids, or fibres. A closure gives each term from the cell
  unknowns ($\alpha$, $\mathbf{v}$, $p$) and the material data ($K$, $p_c(S)$, $k_r(S)$, $\sigma$).
- $\mu k^{-1}$ is one symbol: the Darcy drag coefficient, in Pa·s/m². With one fluid it is viscosity / permeability,
  so $-\nabla p = \mu k^{-1}\,\mathbf{v}$ is Darcy's law. With two fluids it is $1/M$ (C-37, C-42): the two phase mobilities
  add like conductances in parallel. Bench: $1/M \approx 1.2\times10^8$ Pa·s/m² (water alone: $\mu_l/k_0 = 10^{-3}/10^{-11} = 10^8$).
  Here $k_0$ is the intrinsic permeability, `K` in the case files. The $\mu$ in the viscous term of (c) is something
  else: the mixture viscosity $\alpha\,\mu_l + \alpha_g\,\mu_g$.

| equation | code | step |
|---|---|---|
| (a) mass | `pEqn.H:95`: `fvm::laplacian(rAUfD, p) == fvc::div(phiHbyA)` | 7–8 |
| (b) water | `alphaEqn.H:329`: `MULES::explicitSolve(eps, alpha1, ...)` | 5–6 |
| (c) momentum | `UEqn.H:6–12` (left side, a matrix); `pEqn.H` (right side, as face forces) | 7–8 |

**(c) as the code writes it** (`UEqn.H`):

$$
\frac{1}{\phi}\left[\frac{\partial(\rho\mathbf{v})}{\partial t} + \nabla\cdot\left(\frac{\rho}{\phi}\,\mathbf{v}\,\mathbf{v}\right)
- \nabla\cdot\big(\mu(\nabla\mathbf{v} + \nabla\mathbf{v}^{T})\big)\right] + D\,\mathbf{v}
= -\nabla p + \rho\,\mathbf{g} + \mathbf{F}_c
$$

- The terms are `fvm::ddt(rho, U)`, `fvm::div(rhoPhiByEps, U)` (mass flux divided by $\phi_f$,
  `alphaEqnSubCycle.H:44`), `divDevTau(rho, U)` (mixture viscosity $\mu$) and `fvm::Sp(Drag, U)`, with $D = \mu k^{-1}$.
- The code takes $\nabla\cdot\mathbf{S} = \frac{1}{\phi}\nabla\cdot\big(\mu(\nabla\mathbf{v} + \nabla\mathbf{v}^T)\big)$. This is a Brinkman
  term with the effective viscosity $\mu/\phi$. [Carrillo]
- The right side is not in `UEqn`. Pressure, gravity and $\mathbf{F}_c$ are applied as face values in `pEqn.H`
  (`phiG` at :29, `phiPc` at :35). Step 7 shows why.
- **[ours: I]** adds a viscous face term at the yarn surface (`UEqn.H:14–37`; section 6).

## 4. Free cells: VOF, as interFoam

With $\phi = 1$, (a)–(c) are interFoam's equations. The free-cell closures say:

- $\rho$: the mass per volume of the two fluids in the cell, exact.
- $\mu k^{-1} = 0$: there is no solid in the cell, so no drag.
- $\mathbf{F}_c$: surface tension. The interface is somewhere inside the cell, but its exact position is unknown. The
  force is spread over the cells the interface crosses ($\nabla\alpha \ne 0$ only there). Its curvature $\kappa$ comes
  from the shape of the $\alpha$ field. This is the Continuum Surface Force (CSF).
- $\mathbf{v}_r$: numerical, with no physical meaning here (below).

In formulas:

$$
\mathbf{v}_r = C_\alpha\,|\mathbf{v}|\,\mathbf{n} \;\;\text{(C-22)},\qquad
\mu k^{-1} = 0 \;\;\text{(C-25)},\qquad
\mathbf{F}_c = \sigma\,\kappa\,\nabla\alpha \;\;\text{(C-27)},\qquad
\rho = \rho_l\,\alpha + \rho_g\,\alpha_g \;\;\text{(C-45)}
$$

**Relative velocity: interface compression** [interFoam]. It is not a field. It is the scheme that gives $\alpha$
on free/free faces: `interfaceCompression`. In OpenFOAM 9, `Gauss upwind` with `cAlpha 1` becomes this scheme
(`alphaScheme.H`). The face value is

$$
\alpha_f = \alpha_{f,\text{upwind}} + C_\alpha\,\text{sign}(F_f)\;\tilde\alpha_f\,(1 - \tilde\alpha_f)\;\hat{\mathbf{n}}_f\cdot\frac{\mathbf{S}_f}{|\mathbf{S}_f|}
$$

with $\tilde\alpha_f$ the linear face value, and $\alpha_f$ clipped to $[0, 1]$.
Multiplied by $F_f$, the second part is $C_\alpha\,|F_f|\,\tilde\alpha_f(1 - \tilde\alpha_f)\,\hat{\mathbf{n}}_f\cdot\mathbf{S}_f/|\mathbf{S}_f|$:
the $\mathbf{v}_r$ term of (b), with $|\mathbf{v}| = |F_f|/|\mathbf{S}_f|$.
It is used on free/free faces only: `(1 - porousFace)*fvc::flux(...)` (`alphaEqn.H:237`). Bench: $C_\alpha = 1$.

**What compression is for.** Physically, the water and the air at an interface move together, so a real
$\mathbf{v}_r$ would be about 0 in a free cell. The term is there for a numerical reason.

The water flux through a face is $\alpha_f F_f$: the water fraction given to the face times the volume that crosses
it. Upwind takes $\alpha_f$ from the cell the flow comes from. It treats that cell as well mixed: if the cell holds
50 % water, then 50 % of what leaves it is water. In reality the water of a half-full cell sits on its upstream
half, and only air leaves through its downstream face until the interface reaches that face.

```
flow →        cell A        cell B         cell C
reality:     [██████]      [███   ]       [      ]     B sends only air to C
upwind:       α = 1         α = 0.5        α = 0       B sends 50 % water to C
```

So C gets water before B is full. At every step the interface spreads over more cells (numerical diffusion). The
compression flux works against this:

- it moves water across the face toward the side with more water (along $\nabla\alpha$);
- it acts only where both fluids are present: $\tilde\alpha(1 - \tilde\alpha) = 0$ in a full or an empty cell;
- it is a face flux, so what one cell loses its neighbour gains: water is conserved;
- its speed is $C_\alpha|\mathbf{v}|$, so it sharpens about as fast as the flow smears.

Toy in 1D (`step1_compression.py`): 250 steps at Courant 0.2, so the interface travels 50 cells. With upwind only,
29 cells end up with $0.01 < \alpha < 0.99$. With $C_\alpha = 1$, 3 cells do (0.73, 0.22, 0.04). The water is the same in
both. Compression alone can push a cell above 1; in the solver MULES prevents that (step 5).

- OpenFOAM 9 takes $|\mathbf{v}|$ at the face, not its maximum over the domain as (C-22) says.
- The compression velocity points along $\nabla\alpha$, toward the water. It pushes water back into the water.
  The $\mathbf{n}$ of (C-24) points toward the gas, so (C-22) must be read with $\nabla\alpha/|\nabla\alpha|$.

**Drag.** `Drag = fvc::average(1/MfLinear)*Solid` (`updateVariables.H:86`) is 0 in free cells.

**Surface tension** [interFoam], in the library `porousInterfaceProperties.C`:

$$
\hat{\mathbf{n}} = \frac{\nabla\alpha}{|\nabla\alpha| + \delta},\qquad
\kappa = -\nabla\cdot\hat{\mathbf{n}},\qquad
\mathbf{F}_c = \sigma\,\kappa\,\nabla\alpha
$$

- $\hat{\mathbf{n}}$ is built at :245 and $\kappa$ at :275. `surfaceTensionForce()` (:369) returns the face value
  `interpolate(sigma*K)*snGrad(alpha1)`.
- In `pEqn.H` and `UEqn.H` it is multiplied by `(1 - Solidf)`. On Darcy faces (B) the Darcy flux replaces it, and
  with G the porous/free faces are Darcy faces. So in effect it acts on free/free faces only.
- $\kappa > 0$ for a water drop, so the pressure is higher inside (Laplace).
- (C-27) as printed has the opposite sign. The code has the standard CSF sign.

**Density.** `rho = (alpha1*rho1 + alpha2*rho2)*(1 - Solid) + Solid*L/M` (`alphaEqnSubCycle.H:43`). The first part
is the free cells. The second is the porous cells (section 5).

**Contact angle on walls.** Boundary patches have the BC `constantAlphaContactAngle` [interFoam]. The yarn surface is
covered in section 6.

**Capillary pressure in free cells.** It is 0 **[ours: G]** (`updateVariables.H:97`: `pc *= Solid`). The original
computed the Van Genuchten $p_c$ in free cells too (2.5 MPa in a dry cell). That value was used only on porous/free
faces, through the 0.5 of `Solidf` (the E bug).

## 5. Porous cells: two-phase Darcy

In the pores, inertia and viscous stresses are small. Each phase follows Darcy's law (C-30):

$$
\mathbf{v}_i = -M_i\,(\nabla p_i - \rho_i\,\mathbf{g}),\qquad M_i = \frac{k_0\,k_{r,i}}{\mu_i},\qquad i = l, g
$$

The capillary pressure is $p_c = p_g - p_l$ (C-32). With the mixture pressure (C-9), the phase pressures are

$$
p_l = p - \alpha_g\,p_c,\qquad p_g = p + \alpha_l\,p_c \qquad \text{(their gradients: C-33)}
$$

The two phases summed give the single-field equation (C-36):

$$
0 = -\nabla p + \rho^{*}\,\mathbf{g} - M^{-1}\,\mathbf{v} + \mathbf{F}_c
$$

$$
M = M_l + M_g,\qquad
\mu k^{-1} = M^{-1}\;\;\text{(C-37)},\qquad
\rho^{*} = \frac{\rho_l M_l + \rho_g M_g}{M}\;\;\text{(C-45)},\qquad
\mathbf{F}_c = \left[\frac{M_l\,\alpha_g - M_g\,\alpha_l}{M}\,\frac{dp_c}{d\alpha} - p_c\right]\nabla\alpha\;\;\text{(C-38)}
$$

- (C-36) is (c) without its whole left side and without the viscous term. The left side is the inertia: the time
  derivative and the convection term. So (C-36) has no time derivative. The velocity follows the forces at each
  instant (quasi-static). Time stays in (b): $\alpha$ evolves, and $\mathbf{v}$ and $p$ follow the current $\alpha$.
- Why inertia and viscosity can be dropped: the next paragraph.
- The paper keeps (c) whole in the porous cells, inertia included (its section 3). There the drag dominates, so (c)
  behaves like (C-36). **[ours: B]** uses (C-36) directly on Darcy faces: their flux has no time derivative. `UEqn`
  still has `fvm::ddt` in every cell, but on Darcy faces its result does not set the flux (step 8).
- $\mathbf{v}_r$ in a porous cell (C-34) is the physical difference of the phase velocities. It comes from (C-30)
  and the formula of section 2.

**Why Darcy: the three dropped terms, each against the drag.** (c) in a porous cell, for one fluid:

$$
\underbrace{\frac{\rho}{\phi}\frac{\partial\mathbf{v}}{\partial t}}_{\text{time}}
+ \underbrace{\frac{1}{\phi}\nabla\cdot\left(\frac{\rho}{\phi}\mathbf{v}\mathbf{v}\right)}_{\text{convection}}
= -\nabla p + \rho\,\mathbf{g}
+ \underbrace{\frac{\mu}{\phi}\nabla^2\mathbf{v}}_{\text{viscous}}
- \underbrace{\frac{\mu}{K}\,\mathbf{v}}_{\text{drag}}
$$

Each term is compared with the drag. Numbers are for water in the yarn ($K = 10^{-11}$ m², $\phi$ = 0.5). The Darcy
velocity at the bath is $v = a/(2\sqrt{t})$ with $a$ = 6.1 mm/√s (1D yarn, `NOTES_solver.md`): 0.1 m/s at 1 ms.

| term | ratio to the drag | what sets it | value |
|---|---|---|---|
| time | $\dfrac{\tau}{T}$, with $\tau = \dfrac{\rho K}{\mu\phi}$ | $\tau$: time for the velocity to settle after the forces change; $T$: time over which the flow changes ($v \propto t^{-1/2}$ gives $T = 2t$) | $\tau = 2\times10^{-5}$ s (air: $1\times10^{-6}$ s); ratio 10 % at 0.1 ms, 1 % at 1 ms, 0.1 % at 10 ms |
| convection | $Re_K = \dfrac{\rho\,v\sqrt{K}}{\mu}$ (about) | Reynolds number at the pore scale $\sqrt{K}$ = 3 µm | 1.0 at 0.1 ms, 0.3 at 1 ms, 0.1 at 10 ms; Darcy holds below about 1 (Forchheimer above) |
| viscous | $\dfrac{K}{\phi L^2}$ | $L$: distance over which $\mathbf{v}$ changes | yarn thickness 100 µm: 0.002; one cell 20 µm: 0.05 |

- **Physical reason.** Darcy's law is the average of slow viscous (Stokes) flow in the pores. The pores are a few
  µm wide, so viscosity dominates there: the Reynolds number is small and the flow settles in microseconds.
- **Time and convection** become negligible after the first ~0.1 ms of wicking. At the start, with the fastest flow,
  they are borderline.
- **Viscous term** (Brinkman). It matters only where $\mathbf{v}$ changes over a few $\sqrt{K/\phi}$ ≈ 4.5 µm: in a thin
  layer at the yarn surface, a quarter of a cell. Inside the yarn it is negligible. The Darcy-face test of B is the
  same ratio on one cell: $K/\Delta x^2 = 0.025$ < `darcyFaceMaxDa` 0.1.
- **On one cell** the picture differs. Capillary diffusion crosses a 20 µm cell in $\mu\phi\Delta x^2/(K p_{c0})$ = 4 µs, which is
  shorter than $\tau$ = 20 µs. So at the cell scale the inertia is not small. But a 20 µm cell holds only one or two
  fibres, which is the limit of what the yarn continuum describes. Kept in the numerics, this inertia made the
  porous flux lag the capillary forcing and grow a transverse mode (`verification/bench_pcK`: the ratio
  $\rho K^2 p_{c0}/(\mu^2\phi^2\Delta x^2)$ = 5 at the bench values). B removes it (step 8).
- **Verdict: dropping inertia in the yarns is reasonable.**
  - After 1 ms it is below 1 % of the drag. The runs last 10–30 ms, and the cm tests last minutes.
  - It is not small only in the first ~0.1 ms. The front is then at about 0.18 mm, still inside the artificial
    initial ramp (0.2 mm), so nothing from that period is interpreted.
  - It is also not small on a single cell, but that is below the scale the yarn continuum describes.
  - The averaged inertia term is not a validated physical model at those scales either: real pore-scale inertia
    (meniscus jumps, Forchheimer drag) is not what it describes.
  - With the planned yarn values (Gebart $K$ 2.4 times smaller along the yarn, 11 across; a fibre-bundle $p_{c0}$ near 19 kPa), $\tau$ and $Re_K$
    are smaller still.
  - Assumption to state in the thesis: quasi-static Darcy flow in the yarns, $\tau = \rho K/(\mu\phi) \ll t$ and
    $Re_K < 1$ for $t > 0.1$ ms.

**Models** (library `porousModels`; bench: $p_{c0}$ = 5000 Pa, $m$ = 0.5, $n$ = 3):

$$
p_c = p_{c0}\left(S_e^{-1/m} - 1\right)^{1-m},\qquad
k_{r,l} = S_e^{\,n},\qquad
k_{r,g} = (1 - S_e)^{n},\qquad
S_e = \frac{\alpha}{0.999}\;\text{clipped to}\;[10^{-4},\,1 - 10^{-4}]
$$

The library also has the Van Genuchten–Mualem $k_r$ (`relativePermeabilityModel VanGenuchten`, `krVanGenuchten.H`),
for use with a pore-morphology $p_c$ fit:

$$
k_{r,l} = S_e^{1/2}\left[1 - \left(1 - S_e^{1/m}\right)^{m}\right]^{2},\qquad
k_{r,g} = (1 - S_e)^{1/2}\left(1 - S_e^{1/m}\right)^{2m}
$$

- The kr and pc models both read the dictionary `VanGenuchtenCoeffs` (both have the type name `VanGenuchten`). So
  they share one $m$.
- Their saturation end points stay separate. $k_r$ reads `alpha.wettingmin/max` at the top level of
  `transportProperties`. $p_c$ reads `alpha.wettingminpc/maxpc` inside `VanGenuchtenCoeffs`.
- Mualem builds $k_r$ from the same pore-size distribution that shapes $p_c$. It is still a model: its exponent 1/2
  comes from soils.

**In the code** [Carrillo], cell values:

| paper | code | where |
|---|---|---|
| $M_l$, $M_g$, $M$ | `M1`, `M2`, `M` | `updateVariables.H:70–74` |
| $\rho_l M_l + \rho_g M_g$ | `L` | `updateVariables.H:75` |
| $M^{-1}$ | `Drag`: the area-weighted mean of $1/M_f$ over the cell's faces (linear $k_r$) | `updateVariables.H:86` |
| bracket of (C-38) | `PcCoeff` (then $\mathbf{F}_c$ = `PcCoeff`·∇α, as face values) | `updateVariables.H:100` |
| $\rho^{*}$ | `rho = L/M` | `alphaEqnSubCycle.H:43` |
| $\mathbf{v}_l$, $\mathbf{v}_g$ | `Uwetting`, `UnonWetting` | `updateDarcyVelocities.H:30–31` |
| $\mathbf{v}_r$ | `Ur` | `alphaEqn.H:78` |

The code writes the water driving force as `-grad(p) + (1 - alpha1)*grad(pc) - pc*grad(alpha1) + rho1*g`.
This is $-\nabla p_l + \rho_l\,\mathbf{g}$, with $\nabla p_l$ expanded as in (C-33).

**Our changes in porous cells.** None of them changes (C-30) to (C-36). They change how these equations are
discretised.

- **[ours: B]** On *Darcy faces*, the total face flux is the sum of the two phase Darcy fluxes (`pEqn.H:52`). It is
  not taken from the momentum matrix. A Darcy face is a porous face with $K/\Delta x^2$ < `darcyFaceMaxDa`. On the bench
  this is all 2,894 porous/porous and all 210 porous/free faces. A cell whose faces are all Darcy faces gets
  $\mathbf{U}$ = `reconstruct(phi)`. (c) then acts through its Darcy form (C-36).
- **[ours: A]** The phase fluxes are computed on the faces, from face-normal gradients (`phiWetting`,
  `phiNonWetting` in `alphaEqn.H`). `phirPore` (:111) is built from them. The original interpolated the cell `Ur`.
  Since A and B, `Uwetting`, `UnonWetting` and `Ur` are output only. They can be large and meaningless at a dry front:
  on the bench the largest $|\mathbf{v}_r|$ is 248 m/s, in cell 1622 ($\alpha$ = 0.0023). Step 5 explains why.
- **[ours: C]** $k_r$ on porous faces comes from the upstream cell of each phase's flux. The original used linear
  interpolation.
- **[ours: T]** $K$ can be a diagonal tensor (REV runs). The bench uses a scalar $K$.

### The link to Richards' equation

Most of the yarn and fabric literature uses Richards' equation: Maier et al. 2025, Parada 2018, and the fabric-scale 1D
model of the plan (`NOTES_cases.md`). The solver never writes it. It solves the two Darcy laws above and a water mass
balance (step 2). Richards is the same physics, rewritten for the water alone, when the air plays no role. Here is the
derivation in 1D.

**1. The equations in 1D.** $z$ is along the column and $g_z$ is gravity along $z$. $v_l$ and $v_g$ are Darcy
velocities: volume of each phase per unit of total area per second.

$$
\phi\,\frac{\partial \alpha}{\partial t} + \frac{\partial v_l}{\partial z} = 0,\qquad
-\phi\,\frac{\partial \alpha}{\partial t} + \frac{\partial v_g}{\partial z} = 0
$$

$$
v_l = -M_l\left(\frac{\partial p_l}{\partial z} - \rho_l\,g_z\right),\qquad
v_g = -M_g\left(\frac{\partial p_g}{\partial z} - \rho_g\,g_z\right),\qquad
p_g - p_l = p_c(\alpha)
$$

- The two balances add up to $\partial(v_l + v_g)/\partial z = 0$. The total velocity $v = v_l + v_g$ is the same
  everywhere in the column. In 3D this becomes the pressure equation (step 8).
- The speed of the water in the pores (interstitial) is $v_l/(\phi\,\alpha)$.

**2. Eliminate the air pressure.** Three steps:
- take $\partial p_g/\partial z$ from the air law;
- subtract $\partial p_c/\partial z$ to get $\partial p_l/\partial z$, and put it into the water law;
- replace $v_g$ by $v - v_l$.

$$
v_l = \underbrace{\frac{M_l}{M}\,v}_{\text{carried by the total flow}}
\;-\; \underbrace{\frac{M_l M_g}{M}\left|\frac{dp_c}{d\alpha}\right|}_{D_2(\alpha)}\,\frac{\partial \alpha}{\partial z}
\;+\; \underbrace{\frac{M_l M_g}{M}\,(\rho_l - \rho_g)\,g_z}_{\text{gravity}}
$$

$dp_c/d\alpha < 0$, so the second term carries water from wet to dry. Put into the water balance:

$$
\phi\,\frac{\partial \alpha}{\partial t} + \frac{\partial}{\partial z}\!\left(\frac{M_l}{M}\,v\right)
= \frac{\partial}{\partial z}\!\left(D_2(\alpha)\,\frac{\partial \alpha}{\partial z}\right)
- \frac{\partial}{\partial z}\!\left(\frac{M_l M_g}{M}\,(\rho_l - \rho_g)\,g_z\right)
$$

This is an advection–diffusion equation for $\alpha$. The diffusion is not a separate physical process. It is the
capillary pressure: $p_c$ depends on $\alpha$, so a gradient of $\alpha$ is a gradient of water pressure.

**3. Richards: the air plays no role.** Let $\mu_g \to 0$. Then $M_g \to \infty$: the air moves freely and its pressure
is uniform. $M_l/M \to 0$, $M_l M_g/M \to M_l$, and $\rho_g \ll \rho_l$:

$$
\phi\,\frac{\partial \alpha}{\partial t} = \frac{\partial}{\partial z}\!\left(D(\alpha)\,\frac{\partial \alpha}{\partial z}\right)
- \frac{\partial}{\partial z}\big(M_l\,\rho_l\,g_z\big),\qquad
D(\alpha) = \frac{k_0\,k_{r,l}(\alpha)}{\mu_l}\left|\frac{dp_c}{d\alpha}\right|
$$

This is Richards' equation in its diffusivity form. Hydrology and the papers write it with $z$ upward
($g_z = -g$):

$$
\frac{\partial \theta}{\partial t} = \frac{\partial}{\partial z}\!\left[K_h(\theta)\left(\frac{\partial h}{\partial z} + 1\right)\right]
$$

| here | hydrology, Maier, Parada |
|---|---|
| $\phi\,\alpha$ | volumetric water content $\theta$ (Parada: $w$) |
| $-p_c/(\rho_l g)$ | pressure head $h$ (negative: suction) |
| $k_0\,k_{r,l}\,\rho_l g/\mu_l$ | hydraulic conductivity $K_h(\theta)$ |
| $D/\phi$ | diffusivity $D(\theta) = K_h\,dh/d\theta$ |

The "+1" is gravity. Without it, the equation is the pure diffusion above.

**4. What the resolved air changes in our solver.**
- $D_2 = (M_g/M)\,D$ is smaller than $D$: the air has to get out, which slows the water.
- In the 1D column the air costs about 2.5 % of the uptake against the Richards similarity solution. With
  $\mu_g$ ÷ 100 both solvers are within 0.3 % of it (`NOTES_solver.md`, Verification).
- In the REV the yarns' air leaves through the gaps. Without gaps (anisoImpesFoam, `anisoA`), the yarns kept their air
  near the bath and took 7–16 % less water. With $\mu_g$ ÷ 100 the difference drops to 2.5 % (`../REV_pipeline/README.md`,
  cross-check).
- The Coats time step (step 2, section 4) is the stability limit of this explicit $D_2$ term. Its capillary part is
  $2\,|dp_c/d\alpha|\sum_f k_{0,f}\,(A_f/d_f)\,M_lM_g/M$, times $\Delta t/(\phi V)$.

**5. What the code discretises.** Never $D(\alpha)\,\partial\alpha/\partial z$ with an averaged $D$:
- the phase fluxes of each face are two-point differences of the phase pressures (A);
- $k_r$ comes from the upstream cell (C);
- the total flux comes from the pressure equation (B, step 8).

It is the same equation with a different discretisation. `../verification/maier1D/richards1D.py` solves Richards both ways:
"maier" with an averaged $D$, "ours" with the solver's face fluxes. Both give the same profiles.

**6. Why it matters: the shape of the profile.** Without gravity, the solution depends on $z/\sqrt{t}$ only. The front
moves as $\sqrt{t}$, and the shape of $\alpha(z/\sqrt{t})$ is set by $D(\alpha)$ alone, so by $k_r(\alpha)$ and
$dp_c/d\alpha$:
- **sharp front, flat behind it:** $D$ huge near saturation and collapsing at the dry end. That is a narrow pore-size
  distribution, like a bundle of identical filaments. Washburn's tube is the limit: full behind the meniscus, with a
  pressure gradient but no saturation gradient.
- **diffuse profile:** $D$ varying moderately with $\alpha$, as for broad pore sizes (soils, cotton).

1D Richards, horizontal, bath at $\alpha$ 0.99 (`step1_richards.py`; $z_f$ = the front at $\alpha$ 0.1):

| inputs | front, uptake per $\sqrt{t}$ (× $\sqrt{k_0 p_{c0}/(\mu\phi)}$) | $\alpha$ at $z_f/4$, $z_f/2$, $3z_f/4$ | mean $\alpha$ behind $z_f$ | $z(0.5)/z_f$, $z(0.8)/z_f$ |
|---|---|---|---|---|
| template (REV runs): Van Genuchten $m$ 0.5, Brooks–Corey $n$ 3 | 1.81, 1.22 | 0.91 / 0.74 / 0.47 | 0.68 | 0.73, 0.43 |
| f256 pore morphology ($m$ 0.656), Brooks–Corey $n$ 3 | 1.35, 1.03 | 0.95 / 0.85 / 0.64 | 0.76 | 0.85, 0.58 |
| f256 pore morphology ($m$ 0.656), Mualem | 1.00, 0.83 | 0.97 / 0.91 / 0.77 | 0.83 | 0.93, 0.72 |

- **Check:** with $k_0 = 10^{-11}$ m², $p_{c0}$ = 5000 Pa, $\mu$ = 1 mPa·s, $\phi$ = 0.5, the first line is the 1D
  similarity solution of `NOTES_solver.md`: front 18.06 against 18.04 mm/√s, uptake 6.109 against 6.105 mm/√s.
- **The kr law matters most.** Mualem is built from the same pore sizes as $p_c$, so it collapses at the dry end. With
  Mualem, Maier's $m$ 0.77 gives the same shape as $m$ 0.656. It also wicks more slowly: 0.81× the uptake of
  Brooks–Corey at the same $p_c$ and $K$.
- **The REV keeps the 1D shape.** In `tensorA`, the row-mean $\alpha$ of the y-yarns at 20 ms is 0.95 / 0.76 / 0.41
  at $z_f/4$, $z_f/2$, $3z_f/4$. The weave changes how fast the profile moves, not its shape.
- **The threshold matters as much as the profile is diffuse.** With the template, the front at $\alpha$ 0.5 is at
  0.73 of the front at $\alpha$ 0.1. That is why runs are compared by their uptake (`h_eq`), which needs no threshold.
- Parada's PET and PA profiles are flat behind a sharp front. That points to Mualem-type inputs, not to the template:
  `f256_vf050_mualem` tests it in the REV.

## 6. The yarn surface (porous/free faces): our model

**The original** [Carrillo] uses the same equations across the yarn surface. On a porous/free face the total flux
comes from the momentum equation (Darcy–Brinkman–Stokes coupling). There `Solidf` = 0, so there is no capillary
term on that face (upstream design, commit `cd088db`). The contact angle (C-40, C-44) is applied on a band of faces
on both sides of the surface.

**Why it failed for wicking** (`NOTES_solver.md`, F and G). $p$ is a mixture pressure in the yarn and a fluid
pressure in the gap. With no capillary term, $p$ is continuous across the face. The yarn's air pressure
$p + \alpha\,p_c$ was then higher than the gap air by $\alpha\,p_c$ (4–5 kPa), so the yarn drained instead of wicking.

E alone does not cure this: E makes the solver do what the original design meant, and that design has no jump.
Measured with E and without G (`NOTES_solver.md`, F and G): the strip bench failed at $1.8\times10^{-5}$ s, and a build
that ran drained the yarn (mean S 0.101 → 0.048 instead of 0.197). In the referee tests at 0.2 ms, a dry yarn next to
a water-filled gap took up 0.04 cell volumes (G: 37.8), and a closed wet yarn lost 42 % of its water (G: 0.04 %).

On the bench (`step1_column.py --i 20`), face 1434 lies between a dry wall cell (720, $\alpha$ 0.0215) and an air-filled
gap cell (820):

| | cell 720 (wall) | cell 820 (gap) | difference |
|---|---|---|---|
| $p_g$ [Pa] | 20.3 | 16.1 | 4 Pa: air leaves the wall slowly |
| $p$ (mixture) [Pa] | −4,973.5 | 16.1 | 4,990 Pa $= \alpha\,p_c$ of the wall ($\approx p_{c0}$) |

A face driven by the mixture pressure would see a 5 kPa pull of the gap air into the dry yarn. Our face sees the
4 Pa that really acts. With Van Genuchten $m = 0.5$, $\alpha\,p_c$ stays close to $p_{c0}$ even in a dry yarn. So the
fake force is about as large as the capillary suction that drives the wicking.

**Ours** [G + H + F′ + I + L, with E]:

- **Mass [G].** The face is a two-phase Darcy face, and $p_c = 0$ in the free cell. Each phase flows according to the
  difference of *its own* pressure across the face (P = owner, N = neighbour, $\mathbf{S}_f$ from P to N):

$$
F_{l,f} = K_f\,\frac{k_{r,l}}{\mu_l}\left[\frac{p_{l,P} - p_{l,N}}{d_{PN}}\,|\mathbf{S}_f| + \rho_l\,\mathbf{g}\cdot\mathbf{S}_f\right],
\qquad
F_{g,f} = K_f\,\frac{k_{r,g}}{\mu_g}\left[\frac{p_{g,P} - p_{g,N}}{d_{PN}}\,|\mathbf{S}_f| + \rho_g\,\mathbf{g}\cdot\mathbf{S}_f\right]
$$

  - In the free cell $p_l = p_g = p$.
  - $K_f$ comes from the yarn half cell only. The flux crosses half a yarn cell (permeability
    $K_\text{yarn}$, length $d_{PN}/2$), then half a gap cell, which has no Darcy resistance. Its $K$ = 1 m² is only a
    stand-in for "infinitely permeable". The two halves in series, written with the full distance $d_{PN}$:
    $$
    \frac{d_{PN}}{K_f} = \frac{d_{PN}/2}{K_\text{yarn}} + \underbrace{\frac{d_{PN}/2}{1\,\text{m}^2}}_{\approx\,0}
    \quad\Longrightarrow\quad
    \frac{K_f}{d_{PN}} = \frac{K_\text{yarn}}{d_{PN}/2}
    $$
    The factor 2 in $K_f = 2K_\text{yarn}$ only compensates for dividing by the full distance. The face is exactly as
    conductive as half a yarn cell: harmonic mean, `createPorousMediaFields.H:212`. A linear mean would give
    $(K_\text{yarn} + 1\,\text{m}^2)/2 \approx 0.5$ m², the free-cell value.
  - The total flux is $F_f = F_{l,f} + F_{g,f}$ (`phiDarcyExplicit` in `pEqn.H`).
  - The water flux $F_{l,f}$ is used directly as the $\alpha$ flux of the face (`alphaEqn.H:266`).
  - The code writes `-snGrad(p) + (1 - alpha_f)*snGrad(pc) - pc_f*snGrad(alpha1)`. On a uniform mesh this is exactly
    the difference of the cell water pressures.
  - Physics: the water pressure is continuous next to a wet gap cell, the air pressure next to a dry one. The capillary
    pressure jump sits at the yarn surface. Dry gap cell: the normal-stress condition of Mosthaf et al. 2011 (free gas
    flow against a two-phase porous medium). Wet gap cell: our extension, the single-phase Stokes–Darcy condition
    (Layton et al. 2002) applied to the water.
- **Air mobility [L].** On these faces the air $k_r$ comes from the porous cell, not from the upstream cell.
- **Gap-cell velocity [F, F′].** The velocity of a gap cell next to the yarn is built from the face flux.
- **Tangential [I].** No slip relative to the yarn. The wall shear is $2\mu_\text{free}/\Delta x$, as at a wall.
- **Wetting [H].** The contact angle (C-40) is applied on the porous/free faces only, as at a wall. The interface
  normal ignores the porous $\alpha$.
- **[E]** `Solidf` stays 0/1 at every step.

**Bench, face 1404** (between cells 705 and 805, the ones of step 0; from `step1_column.py`):

| | cell 705 (lower wall, $\alpha$ 0.945) | cell 805 (gap, $\alpha$ 0.518) | P − N | what flows |
|---|---|---|---|---|
| $p_l$ [Pa] | −1,446.5 | −163.1 | −1,283 | water, from the gap into the wall |
| $p_g$ [Pa] | +271.7 | −163.1 | +435 | air, out of the wall into the gap |
| $p$ (mixture) [Pa] | −1,351.6 | −163.1 | | (jumps across the face; not a driving pressure here) |

The formula gives $F_{l,f} = -7.1755\times10^{-11}$ and $F_{g,f} = +1.58\times10^{-12}$ m³/s. Their sum equals the solver's
`phi` on that face to 14 digits. The water flux with the pressures of the previous step equals the solver's
`alphaPhi0.wetting`. So this is exactly what the solver does on that face.

**Our model, in one sentence** (`NOTES_solver.md`): two-phase Darcy in the yarns, VOF Navier–Stokes in the gaps,
coupled at the yarn surface by Darcy face fluxes (mass), phase-pressure continuity (normal stress), no slip
(tangential) and a wall contact angle (wetting). It must be presented as *our* model, not the paper's: the
paper's validation does not carry over.

## 7. Same and different, in one table

| part | original (Carrillo) | ours | change |
|---|---|---|---|
| cell kinds | `Solid` from $\phi$ | same | — |
| free cells | VOF, CSF, compression | same; $p_c = 0$ there | G |
| porous cells, equations | two-phase Darcy inside (c) | same equations | — |
| total flux on porous faces | momentum matrix with drag $M^{-1}$ | sum of the phase Darcy fluxes | B |
| phase fluxes on porous faces | interpolated cell `Ur` (cell gradients) | face-normal gradients | A |
| $k_r$ on porous faces | linear | upstream cell of each phase | C |
| `Solidf` on porous/free faces | 0.5 after the first step (accident) | 0 | E |
| yarn surface, mass and normal stress | momentum path, $p$ continuous, no capillary term | two-phase Darcy face, phase pressures continuous, harmonic $K$ | G |
| velocity of cells next to Darcy faces | `pEqn.flux()/rAUf` | each face's own mobility; gap cells carry the face flux | F, F′ |
| yarn surface, contact angle | band of 2–3 cells; normal sees the porous $\alpha$ | on the surface faces only, as a wall | H |
| yarn surface, shear | interpolated $\mu$ over a cell distance | $2\mu_\text{free}$ over a half cell | I |
| yarn surface, air $k_r$ | upstream cell (with C) | porous cell | L |
| permeability | scalar | scalar or diagonal tensor | T |
| reservoir patch | — | water only (not used by the bench or the current templates) | J |
| $\alpha$ scheme | paper: Van Leer limiter, forward Euler | upwind + `interfaceCompression`, MULES, Euler: a case setting (`fvSchemes`), not a change | — |

## 8. Hands-on: `step1_column.py`

```
cd solver_walkthrough
../.venv/bin/python step1_column.py            # column through cell 805 (x 0.11 mm)
../.venv/bin/python step1_column.py --i 20     # x 0.41 mm, ahead of the gap meniscus
```

The script prints:

- **Table 1**: $p$, $p_c$, $p_l$ and $p_g$ in every cell of a column across the slit. These are (C-9) and (C-32/33)
  with $p_c = 0$ in the free cells.
- **Table 2**: the closures of the porous cells: $k_r$, $M_l$, $M_g$, $\rho^*$, $M^{-1}$, `PcCoeff`. These are
  (C-30), (C-37), (C-38) and (C-45), computed by hand from $\alpha$, $K$ and `transportProperties`.
- **The yarn-surface face** of the lower wall: $F_{l,f}$ and $F_{g,f}$ by the formula of section 6, against the
  solver's `phi` and `alphaPhi0.wetting`.
- **A check of `Ur`** against section 2's formula: exact, with the $\alpha$ of the previous step.

Things to look at:

- With `--i 20` the wall is dry: $\alpha$ is 0.014–0.021 and $p_c$ is 0.24–0.35 MPa (the dry end of Van Genuchten). The
  yarn surface carries air out of the wall ($+9.0\times10^{-11}$ m³/s) and almost no water. There the solver's water
  flux differs from the formula, because MULES limited it (step 5).
- In table 2, $\rho^*$ rises from 728 to 989 kg/m³ as $\alpha$ goes from 0.84 to 0.94. The air $k_r$ is only about
  $10^{-3}$, but $\mu_g$ is 57 times smaller than $\mu_l$, so the air still carries a part of the mobility.
- Change `--time` to the first single-step write. Is the picture of face 1404 the same?

## Check questions

1. In table 1 at x = 0.11 mm, the air pressure in the lower wall (+270 to +710 Pa) is higher than the gap pressure
   (−160 to −290 Pa). Why must it be? Where does that air go?
2. Across face 1404 the mixture pressure $p$ jumps by about 1.2 kPa. Why is that not a problem for our model? Why was
   it a problem for the original solver?

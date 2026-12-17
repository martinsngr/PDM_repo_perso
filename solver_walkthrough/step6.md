# Step 6: surface tension and the contact angle (the interface library)

Open with the VS Code preview (`Ctrl+Shift+V`).

## What really matters

1. **In the gaps, water rises because the meniscus is curved.** A wetting liquid curves at the walls, so the water
   just behind the meniscus is at a *lower* pressure than the air (Laplace). That pressure difference pulls water out
   of the bath. For a slit of width $w$:
   $$
   \Delta p = \frac{2\,\sigma\cos\theta}{w}\qquad\text{(bench: } w = 160\ \mu\text{m},\ \theta = 60°:\ 450\ \text{Pa)}
   $$
2. **The solver gets the curvature from the $\alpha$ field.** The *normal* is the direction in which $\alpha$ grows. The
   *curvature* $\kappa$ says how fast that direction turns. Surface tension is then a force $\sigma\kappa\nabla\alpha$ in
   the cells where $\alpha$ changes: the interface cells of the gap [interFoam].
3. **The contact angle $\theta$ at the yarn surface sets the pull.** It fixes how the meniscus meets the wall, and so
   its curvature. On the bench, the total pull on the gap water is $2\sigma\cos\theta$ per unit depth. Recomputing the
   curvature for other angles on the same $\alpha$ field gives $2\sigma\cos\theta$ every time (section 4). So $\theta$
   directly sets how strongly the gaps pull water, and its real value for our yarns is not known.
4. **[ours: H]** makes the yarn surface act as the wall of the gap. The normal ignores the water inside the yarn, and
   $\theta$ is applied on the yarn-surface faces only.
5. **Surface tension acts only in the gap.** The yarn-surface faces are Darcy faces (step 3), and there the force is
   dropped. Across the yarn surface, capillarity enters through G instead: the capillary-pressure jump (step 1,
   section 6). So surface tension is the gap's physics, G the yarn's, and H links them through the angle at the
   yarn surface.

- Files: `libraries/porousInterfaceProperties/porousInterfaceProperties.C` (line numbers without a file name are in
  it), `pEqn.H:35–43` and `:65` (where the force goes).
- Check script: `step6_interface.py` (section 7). It needs `nHatf` and the curvature in the step folders: the bench
  writes them since step 5 (`writeInterface` in `bench/system/controlDict`).

## 1. From $\alpha$ to the curvature (`calculateK`, l. 173–289)

`calculateK` runs in `mixture.correct()`, after each $\alpha$ equation (step 5, section 5).

| lines | what | tag |
|---|---|---|
| 179–182 | the $\alpha$ used for the normal: $\alpha$ itself (`alphaSmoothingCoeff` 1: no smoothing) | [Carrillo] |
| 194–222 | each porous cell takes the mean $\alpha$ of the gap cells it touches (0 if none): the water *inside* the yarn is not seen as an interface | [H] |
| 226–229 | cell gradient of $\alpha$ (Gauss linear, step 0), interpolated to the faces | [interFoam] |
| 235–242 | on yarn-surface faces: the gradient of the gap cell alone | [H] |
| 245 | unit normal $\hat{\mathbf{n}}_f = \nabla\alpha_f / (\lvert\nabla\alpha_f\rvert + \delta_N)$, with $\delta_N$ tiny ($5\times10^{-4}$ 1/m against $\sim5\times10^{4}$) | [interFoam] |
| 252–266 | contact angle on the yarn-surface faces (section 2) | [H] |
| 267–268 | without H: Carrillo's version, on a smoothed band of faces around the yarn surface | [Carrillo] |
| 269 | contact angle on wall patches with an `alphaContactAngle` condition (none in our cases) | [interFoam] |
| 272 | `nHatf` $= \hat{\mathbf{n}}_f\cdot\mathbf{S}_f$; also used by the compression term (step 5) | [interFoam] |
| 275 | curvature $\kappa = -\nabla\cdot\hat{\mathbf{n}} = -\frac{1}{V_C}\sum_f s_f\,\text{nHatf}_f$ | [interFoam] |

Bench, single step 3: `nHatf` and $\kappa$ rebuilt by hand equal the written ones ($10^{-11}$ of $|\mathbf{S}|$; $10^{-6}$ 1/m).

$\kappa$ means something only where $\alpha$ changes. In a cell full of water or of air the gradient is almost zero, its
direction is noise, and $\kappa$ can be huge (up to $1.4\times10^5$ 1/m on the bench). That does no harm: the force is
$\sigma\kappa\nabla\alpha$, and $\nabla\alpha \approx 0$ there.

## 2. The contact angle

```
 yarn ████████████████████████████
      water water water water  ╱
      water water water       │   air      the water reaches further along the walls than in the
      water water water water  ╲           middle: the meniscus is curved, the water pressure is
 yarn ████████████████████████████          below the air pressure (theta < 90 deg)
```

- $\theta$ is the angle between the interface and the wall, measured through the water. At $\theta < 90°$ the liquid
  wets the wall and the meniscus curves as drawn. At $90°$ it is flat: no pull. Above $90°$ it curves the other way
  and pushes the water back.
- In the code, on each yarn-surface face, the normal is turned toward the wall (in the plane of the normal and the wall
  normal) until its angle with the wall normal is $\theta$: $\hat{\mathbf{n}}_\text{new}\cdot\hat{\mathbf{n}}_\text{wall} = \cos\theta$.
  This is the same rotation interFoam applies on a wall patch.
- Bench, at the meniscus (x columns 4–7): the normal on the yarn-surface faces made 70–82° with the wall before the
  correction. The correction sets it to 60°. (In the nearly full cells behind it, $\alpha$ 0.99, the normal before is
  130–140°: there it is mostly noise.)
- The angle changes only the normal on those faces. Through $\kappa = -\nabla\cdot\hat{\mathbf{n}}$ it changes the curvature of
  the gap cells touching the yarn, and so the force on the gap faces next to them.

## 3. The force and where it acts (`pEqn.H:35–43`, `:65`)

$$
\text{surface-tension flux of face } f = \sigma\,\kappa_f\,\frac{\partial\alpha}{\partial n}\Big|_f\;r_{AU,f}\,|\mathbf{S}_f|\,(1 - \text{Solidf}_f)
$$

- `surfaceTensionForce()` (l. 369–372) is $\sigma\kappa_f\,\partial\alpha/\partial n$, with $\kappa_f$ the linear face value. In
  `pEqn.H` it is added to the flux like gravity (step 8).
- It is switched off on porous/porous faces (`Solidf` = 1). On yarn-surface faces it is replaced, because those are
  Darcy faces (`pEqn.H:65`, B and G). **So it acts on free/free faces only.**

## 4. Bench numbers (single step 3)

**Along a row in the middle of the gap** (row 11; the meniscus is at x columns 4–6, 80–120 µm from the bath):

| x column | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|
| $\alpha$ | 1.00 | 0.69 | 0.18 | 0.03 | 0.008 |
| $\kappa$ [1/m] | (−72) | −5,581 | −6,955 | −8,346 | −8,495 |
| $p$ [Pa] | −291 | −302 | −94 | −16 | −1.5 |

- In the interface cells $\kappa$ is −5,600 to −8,500 1/m. Laplace gives $-2\cos\theta/w = -6{,}250$ 1/m. The minus sign
  means the water side is below the air.
- From the last water cell to the first air cell, $p$ drops by only 220–295 Pa on rows 9–12, against −450 Pa from
  Laplace. **That reading is misleading.** The jump is spread over the 3–4 interface cells, and at this time the
  column is only 4 cells long and accelerating. The right measure is the jump the water column feels: fit $p$ along
  the water column and along the air, and extrapolate both to the meniscus. That needs a longer column, so it was done
  on the 2 ms slit runs (8-cell gap, θ 60°):

  | run, time | jump felt by the column, mid-gap rows | rows touching the walls | cell to cell (as above) |
  |---|---|---|---|
  | real walls (`S0_w8_t60`), 1 / 2 ms | −447 to −453 Pa | −455 / −452 Pa | −382 to −440 Pa |
  | porous walls K 1e-11 (`2D_bench`), 1 ms | −379 to −398 Pa | −554 Pa | −298 to −353 Pa |
  | porous walls K 1e-11 (`2D_bench`), 2 ms | −481 to −494 Pa | −673 Pa | −325 to −354 Pa |

  - **Real walls: the column feels Laplace exactly** (−452 against −450 Pa). The smearing only spreads the jump
    over the interface cells; it does not change it.
  - **Porous walls: not uniform.** The walls draw water sideways out of the gap, so the pressure near the meniscus
    is two-dimensional and a straight-line fit is only approximate. Next to the walls the gap water is 100–200 Pa
    below Laplace. These runs cannot tell how much of that is the physics of the sideways flow and how much is the
    meniscus resolution.

**The total pull** on the gap water: the x-force of surface tension summed over all gap faces, per unit depth.

| contact angle at the yarn surface | 0° | 30° | 60° (the run) | 90° | 120° |
|---|---|---|---|---|---|
| pull [N/m], same $\alpha$ field | 0.144 | 0.125 | 0.072 | 0.000 | −0.072 |
| $2\sigma\cos\theta$ [N/m] | 0.144 | 0.125 | 0.072 | 0 | −0.072 |

- The total pull equals $2\sigma\cos\theta$ within 0.001 N/m, however well the meniscus is resolved. Each yarn wall pulls with
  $\sigma\cos\theta$ through the contact angle.
- This is the main point of the step: **the gap's capillary drive is set by $\theta$** (and by $\sigma$ and the gap width).
  Going from 60° to 30° gives +73 %; going to 80° gives −65 %.

## 5. Why H

Carrillo's version (from `NOTES_solver.md`, H, 2026-10-13):

- **The normal included the yarn's saturation.** A wet yarn cell next to an air-filled gap cell looks like a water film
  on the wall: a false interface all along the wet yarn surface.
- **$\theta$ was imposed on a band 2–3 cells deep on both sides of the yarn surface.** That is most of a narrow gap.
- Slit tests with impermeable porous walls (G on): currents of 25–68 m/s and water droplets ahead of the meniscus;
  with 4-cell walls the rise was 35 % too slow to 60 % too fast against real walls.

H alone brought the currents down to 14–49 m/s. With H, F′ and I together (F′ and I: step 7), porous walls give the
rise of real walls within 2 %.

## 6. Limitations that matter

- **$\theta$ is one fixed number, the same on dry and wet yarn surfaces.** On a wet yarn surface there is no real contact
  line, and water would spread ($\theta \approx 0$). So the gap rise is biased low.
  - 60° is the angle validated in the slit tests. The real value for polyester is not measured (dry ~70–80° is a guess).
  - It enters as $\cos\theta$, so it is the most important input of the gap physics.
- **$\theta$ is static: no dynamic contact angle.** A real meniscus that advances fast shows a larger angle. Rough
  estimate (Cox–Voinov, $\theta_d^3 = \theta^3 + 9\,\text{Ca}\ln(L/\lambda)$, Ca $= \mu U/\sigma$) at the bench's rise
  speed (~0.4 m/s, Ca ≈ 0.005): 65–70° instead of 60°, so 15–25 % less pull early in the rise. It fades as the rise
  slows; the gap menisci of the REV move slowly. The analytical slit rise of the slit tests ignores it too, so that
  check does not cover it.
- **The meniscus is resolved by a few cells.** With real walls this costs nothing: the column feels the Laplace jump
  within 1 %, and the rise matches the analytical slit rise within 2–10 % (`NOTES_solver.md`). With porous walls the
  gap pressure next to the walls near the meniscus is 100–200 Pa below Laplace (section 4); G passes that pressure to
  the yarn exchange there. Cause not separated (sideways flow or resolution); effect on results not measured.
- **Spurious currents.** Surface tension on a smeared VOF interface drives small parasitic velocities. The
  capillary-wave time-step limit (step 2) keeps them from growing.
- **The force is dropped on Darcy faces.** In a gap cell in a staircase corner of a yarn (several yarn faces), surface
  tension raises the cell pressure, but its yarn faces carry no surface-tension force. That is how the air pump of
  study 2c starts (`NOTES_solver.md`, open issues).

## 7. Hands-on: `step6_interface.py`

```
cd solver_walkthrough
../.venv/bin/python step6_interface.py              # single step 3, gap row 11
../.venv/bin/python step6_interface.py --row 9      # a gap row next to the lower wall
../.venv/bin/python step6_interface.py --step 12    # later step
```

It prints:

1. The settings, and Laplace's values for the gap.
2. The normal and the curvature rebuilt from $\alpha$, against the solver's.
3. The contact angle on the yarn-surface faces at the meniscus: before and after the correction.
4. One row along the gap: $\alpha$, $\kappa$, $p$, and the pressure jump across the meniscus.
5. The total pull, for the run's $\theta$ and for 0–120° on the same $\alpha$ field.

Things to try:

- In section 5 of the script, add 80° (the dry polyester guess) to the list of angles. How much pull is left?
- Run `--row 8` (the gap row touching the lower wall). Why is $\kappa$ there so different from row 11?

## Check questions

1. The bench gap is 160 µm and $\theta$ = 60°. What pressure does the meniscus make? What would it be at 80°?
2. Why must the normal ignore the water inside the yarn cells?
3. Where does surface tension act? What carries capillarity across the yarn surface itself?

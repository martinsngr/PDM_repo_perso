# Contact angle 0° and 50° on the slit (2026-12-15)

**Question (user, 2026-12-15):** the gap water mostly meets wet yarn (the yarns lead in every run), so the contact angle
at the yarn/gap surface (`theta0`, used by change H only) could be a wet-surface angle, while the pc(S) curve keeps the
dry fibre angle through the pore-morphology input. Does H still hold below the 40–80° tested in `slit_freeSurface/`?

**Physics of the choice (not tested here):** on a wet yarn surface with water in the pores and the fibre tops exposed,
the apparent angle is a mix (Cassie): cos θ* = φ_s cos θ_Y + (1 − φ_s). With φ_s ≈ 0.5 (assumed): θ_Y 53° (Parada,
PET yarn) → 37°, 70° → 48°, 80° → 54°. 0° (water on water) needs a film over the fibre tops too, which needs well-wetting
fibres (hemiwicking, Bico, Thiele & Quéré 2002): an upper bound on the gap pull (×2 against 60°). The dynamic contact
angle pushes the other way (+5–10° at the slit's rise speed, Cox–Voinov estimate).

## Runs

Copies of the stored slit cases of `meshing_strat_trial/slit_test/` (`S0_w8_t60`, `P_w8_t60_K1e-20`,
`P_w8_t60_K1e-11`: 8-cell gap, 160 µm, 20 µm cells, 2 ms, serial), only θ changed (`theta0` in
`constant/transportProperties` for the porous walls, the `constantAlphaContactAngle` of `0/alpha.wetting` for the real
walls). Porous walls: 8 cells, G + H + F′ + I. Installed solver `4bb5d2e`; run on the laptop, ~2–10 min each.

| folder | walls | θ |
|---|---|---|
| `S0_t50`, `S0_t0` | real walls, contact-angle BC | 50°, 0° |
| `P_K20_t50`, `P_K20_t0` | porous, K 1e-20 (impermeable) | 50°, 0° |
| `P_K11_t50`, `P_K11_t0` | porous, K 1e-11 (the yarn value) | 50°, 0° |
| `P_K20_t60ctrl` | porous, K 1e-20 | 60°: control, = stored `P_w8_t60_K1e-20` |

`report.py` (from the repo root: `.venv/bin/python verification/slit_theta/report.py [case ...]`): meniscus height as
`slitReport.py` (gap-averaged α = 0.5), analytical slit rise (Bosanquet, same as `slitReport.py`), lead of the wall rows
over the mid-gap row, wall front (porous walls, wall-averaged α < 0.1), max |U|. Rerun a case: `hybridPorousInterFoam`
in its folder after deleting the time folders (log outside the workspace).

## Predictions (written before the runs)

- P1 control `P_K20_t60ctrl` = stored `P_w8_t60_K1e-20` (meniscus 1.252 mm at 2 ms) to 0.001 mm.
- P2 `S0_t50` against Bosanquet: +2 to +10 % at 1 and 2 ms (as θ 40/60/80: +4 to +8 % at 2 ms).
- P3 `S0_t0` against Bosanquet: +2 to +15 % at 1 and 2 ms, max |U| ≤ 3 m/s, meniscus still inside the slit at 2 ms.
- P4 `P_K20_t50` = `S0_t50` within 2 % at 1 and 2 ms.
- P5 `P_K20_t0` = `S0_t0` within 2 % at 1 and 2 ms; max |U| ≤ 3 m/s. Fail = H not validated at 0°.
- P6 `P_K11_t50`, `P_K11_t0`: no stopGuard, max |U| ≤ 3 m/s after 0.2 ms, meniscus at 2 ms above θ 60's (0.782 mm),
  ordered 0° > 50°; wall front at 2 ms ≥ θ 60's 1.15 mm.

## Results

All seven runs reach 2 ms without stopGuard. Meniscus height in the gap at 2 ms:

| θ | Bosanquet | real walls | porous K 1e-20 | porous K 1e-11: meniscus / wall front | max \|U\| after 0.2 ms |
|---|---|---|---|---|---|
| 60° (stored runs) | 1.159 mm | 1.245 | 1.252 | 0.782 / 1.14 mm | 0.94 / 0.93 / 1.16 m/s |
| 50° | 1.314 mm | 1.411 | 1.426 | 0.887 / 1.20 mm | 1.08 / 1.11 / 1.29 m/s |
| 0° | 1.639 mm | 1.763 | 1.764 | 1.077 / 1.34 mm | 1.45 / 1.99 / 1.71 m/s |

At 1 ms: real walls 0.749 / 0.941 mm (50° / 0°), porous K 1e-20 0.759 / 0.938 mm, Bosanquet 0.711 / 0.884 mm.

- **P1 passes:** the control equals the stored run bit for bit in α, U and φ at 2 ms (the `p` files differ only in
  the code text of `tools/pOpenAir` written into them; the values are the same).
- **P2, P3 pass:** real walls +5.4 / +7.3 % (50°, 1 / 2 ms) and +6.4 / +7.6 % (0°) against Bosanquet; max |U| 1.45 m/s
  at 0°; meniscus 1.76 mm at 2 ms (slit 2 mm).
- **P4, P5 pass: H holds at 50° and 0°.** Porous K 1e-20 against real walls: +1.3 / +1.1 % (50°), −0.3 / +0.06 % (0°);
  max |U| 1.99 m/s at 0°.
- **P6 passes:** no stopGuard, max |U| 1.29 / 1.71 m/s, meniscus 0.887 / 1.077 mm (> 0.782, ordered), wall front
  1.20 / 1.34 mm (θ 60° in this measure: 1.14 mm, the prediction's 1.15 mm was the rounded `NOTES_solver.md` value).

**Further measured:**
- **No film running ahead along the walls at 0°.** The wall rows lead the mid-gap row by 32–37 µm at 0° (13–18 µm at
  60°, 17–23 µm at 50°). A circular meniscus gives 41 µm at 0° and 16 µm at 60° between the cell centres of those rows:
  the meniscus keeps its shape.
- **Permeable walls (K 1e-11):** the gap rises at 0.66–0.67 of the impermeable rise at every angle (the walls absorb
  water from it). h² at 2 ms follows cos θ: ×1.287 at 50° (cos ratio 1.286), ×1.90 at 0° (2.0). The walls take more
  water through the gap at lower angles (front 1.14 → 1.20 → 1.34 mm).

## Limits

- 2D slit, flat walls, dry walls with the bench's 0.2 mm wetted ramp. The air pump of study 2c sits in the REV's 3D
  staircase corners (partly filled cells next to nearly saturated yarn), and θ 40° made the fast currents stronger there
  at low pc (`NOTES_cases.md`, REV_lowpc diagnosis): a θ below 40° in a REV run needs a short cut-REV test first.
- Which wet angle is right (Cassie ~35–55° or a film at 0°) is a physical question, not settled here. Nothing changed in
  any case set-up.

"""Step 1: the model's quantities in each cell, on one column of cells across the slit of the bench.

    ../.venv/bin/python step1_column.py [--case bench] [--time T] [--i 5]

The column is the row of cells at the x index i (default 5: the column of cell 805), from the lower wall
through the gap to the upper wall. Printed:
  table 1, the pressures (Carrillo eqs 9, 32, 33): p is the mixture pressure the solver solves for;
           in a porous cell p_water = p - (1 - alpha)*pc and p_air = p + alpha*pc;
           in a free cell pc = 0 (change G) and both phase pressures equal p.
  table 2, the closures of the porous cells (eqs 30, 37, 38, 45): kr, mobilities, rho*, M^-1, PcCoeff.
  a check: the Ur written by the solver = (Uwetting/alpha - UnonWetting/(1 - alpha))/eps (eqs 10, 14).
Models and coefficients from constant/transportProperties (Van Genuchten pc, Brooks-Corey kr), with the
library's clipping of the effective saturation, Se in [1e-4, 1 - 1e-4].
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field, step_writes

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--time", default=None, help="time folder (default: the second single-step write)")
ap.add_argument("--i", type=int, default=5, help="x index of the column (0 = next to the bath)")
a = ap.parse_args()

# --- coefficients from transportProperties --------------------------------------------------------
tp = open(f"{a.case}/constant/transportProperties").read()
tp = re.sub(r"//[^\n]*", "", tp)
num = lambda key: float(re.search(rf"\b{key}\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))
pc0, m_vg, n_bc = num("pc0"), num("m"), num("n")
Smax_kr, Smax_pc = num("alpha.wettingmax"), num("alpha.wettingmaxpc")     # minima are 0 here
blocks = dict(re.findall(r"\b(wetting|nonWetting)\s*\{([^}]*)\}", tp))
nu_rho = lambda ph: [float(re.search(rf"\b{k}\b.*?([-0-9.e+]+)\s*;", blocks[ph]).group(1)) for k in ("nu", "rho")]
nu_w, rho_w = nu_rho("wetting")
nu_a, rho_a = nu_rho("nonWetting")
mu_w, mu_a = nu_w * rho_w, nu_a * rho_a

def pc_vg(S):
    """Van Genuchten capillary pressure (pcVanGenuchten.H): pc0 (Se^(-1/m) - 1)^(1 - m)"""
    Se = np.clip(S / Smax_pc, 1e-4, 1 - 1e-4)
    return pc0 * (Se ** (-1 / m_vg) - 1) ** (1 - m_vg)

def dpcdS_vg(S):
    """its derivative dpc/dS (the library's formula, with n = 1/(1 - m))"""
    Se = np.clip(S / Smax_pc, 1e-4, 1 - 1e-4)
    n = 1 / (1 - m_vg)
    return -(1 / (n * m_vg)) * (pc0 / Smax_pc) * (Se ** (-1 / m_vg) - 1) ** (1 / n - 1) * Se ** (-(1 + m_vg) / m_vg)

def kr_bc(S):
    """Brooks-Corey relative permeabilities (krBrooksAndCorey.H): water Se^n, air (1 - Se)^n"""
    Se = np.clip(S / Smax_kr, 1e-4, 1 - 1e-4)
    return Se ** n_bc, (1 - Se) ** n_bc

# --- fields ---------------------------------------------------------------------------------------------
mesh = read_mesh(a.case)
t = a.time or step_writes(a.case)[1]
f = lambda name: read_field(f"{a.case}/{t}/{name}")[0]
alpha, eps, p, K = f("alpha.wetting"), f("eps"), f("p"), f("K")
Uw, Ua, Ur = f("Uwetting"), f("UnonWetting"), f("Ur")
C = mesh["C"]

xs = np.unique(np.round(C[:, 0], 12))
col = np.where(abs(C[:, 0] - xs[a.i]) < 1e-12)[0]
col = col[np.argsort(C[col, 2])]
porous = eps <= 0.99                       # Solid = 1 (createPorousMediaFields.H)

print(f"time {t}, column x = {xs[a.i]*1e3:.3f} mm (index {a.i}), {len(col)} cells, lower wall at the top of the table")
print(f"pc: Van Genuchten pc0 {pc0:g} Pa, m {m_vg:g}; kr: Brooks-Corey n {n_bc:g}; mu water {mu_w:g}, air {mu_a:g} Pa s")
print()
print("table 1: pressures [Pa]")
print(f"{'cell':>5} {'z [mm]':>7} {'kind':<7} {'eps':>4} {'alpha':>8} {'pc':>8} {'p (mixture)':>12} {'p_water':>10} {'p_air':>10}")
for c in col:
    pc = pc_vg(alpha[c]) if porous[c] else 0.0
    pw, pa = p[c] - (1 - alpha[c]) * pc, p[c] + alpha[c] * pc
    print(f"{c:5d} {C[c, 2]*1e3:7.3f} {'porous' if porous[c] else 'free':<7} {eps[c]:4.2g} {alpha[c]:8.4f} "
          f"{pc:8.1f} {p[c]:12.2f} {pw:10.2f} {pa:10.2f}")

print()
print("table 2: closures of the porous cells (water = 1 = wetting, air = 2 = nonWetting)")
print(f"{'cell':>5} {'alpha':>8} {'kr1':>9} {'kr2':>9} {'M1 [m2/Pa s]':>13} {'M2':>10} "
      f"{'rho* [kg/m3]':>12} {'1/M [Pa s/m2]':>14} {'PcCoeff [Pa]':>13}")
for c in col[porous[col]]:
    k1, k2 = kr_bc(alpha[c])
    M1, M2 = K[c] * k1 / mu_w, K[c] * k2 / mu_a
    M = M1 + M2
    rho_star = (rho_w * M1 + rho_a * M2) / M                          # eq 45, porous: L/M in the code
    PcCoeff = (M1 * (1 - alpha[c]) - M2 * alpha[c]) / M * dpcdS_vg(alpha[c]) - pc_vg(alpha[c])   # eq 38
    print(f"{c:5d} {alpha[c]:8.4f} {k1:9.3e} {k2:9.3e} {M1:13.3e} {M2:10.3e} {rho_star:12.1f} {1/M:14.3e} {PcCoeff:13.1f}")

print()
# --- the yarn surface: the face between the last porous cell of the lower wall and the first gap cell ----
# Change G: a two-phase Darcy face. Water flux = M1f*(p_water,P - p_water,N)/d*|Sf| + rho1*M1f*(g.Sf),
# air the same with the air pressures; in the free cell pc = 0, so both its phase pressures are p.
# K on the face: harmonic mean of the two cells (free cell K = 1 m2); kr of the water from the upstream
# cell of the water flux (change C), kr of the air from the porous cell (change L).
# The solver writes phi = water + air flux computed with the new p and alpha (pEqn.H, end of the step),
# and alphaPhi0.wetting = the water flux computed at the start of the step (alphaEqn.H, old p and alpha).
ts = step_writes(a.case)
prev = ts[ts.index(t) - 1] if t in ts[1:] else None
k = next(j for j in range(len(col) - 1) if porous[col[j]] and not porous[col[j + 1]])
P, N = col[k], col[k + 1]
own, nei = mesh["owner"], mesh["neighbour"]
face = next(i for i in range(len(nei)) if {own[i], nei[i]} == {P, N})
P, N = own[face], nei[face]                    # flux sign: positive from owner to neighbour
d = np.linalg.norm(C[N] - C[P])
Sf = mesh["Sf"][face]
g = np.array(re.search(r"value\s*\(([^)]*)\)", open(f"{a.case}/constant/g").read()).group(1).split(), float)
k0f = 1 / (0.5 / K[P] + 0.5 / K[N])

def face_fluxes(al, pp):
    pc = lambda c: pc_vg(al[c]) if porous[c] else 0.0
    p_w = lambda c: pp[c] - (1 - al[c]) * pc(c)
    p_a = lambda c: pp[c] + al[c] * pc(c)
    drive_w = (p_w(P) - p_w(N)) / d * np.linalg.norm(Sf) + rho_w * (g @ Sf)
    drive_a = (p_a(P) - p_a(N)) / d * np.linalg.norm(Sf) + rho_a * (g @ Sf)
    up_w = P if drive_w >= 0 else N
    up_a = P if porous[P] else N
    return k0f * kr_bc(al[up_w])[0] / mu_w * drive_w, k0f * kr_bc(al[up_a])[1] / mu_a * drive_a, up_w

phi = read_field(f"{a.case}/{t}/phi")[0]
aphi = read_field(f"{a.case}/{t}/alphaPhi0.wetting")[0]
Fw, Fa, up = face_fluxes(alpha, p)
print(f"yarn surface: face {face}, owner {P} ({'porous' if porous[P] else 'free'}), neighbour {N} "
      f"({'porous' if porous[N] else 'free'}), K_f {k0f:.4e} m2 (harmonic), water kr from cell {up}")
print(f"  new p, alpha:  water {Fw:+.8e}  air {Fa:+.8e}  sum {Fw + Fa:+.8e} m3/s   solver phi {phi[face]:+.8e}")
if prev:
    alpha0, p0 = (read_field(f"{a.case}/{prev}/{n}")[0] for n in ("alpha.wetting", "p"))
    Fw0, Fa0, _ = face_fluxes(alpha0, p0)
    print(f"  old p, alpha:  water {Fw0:+.8e}{'':>48}solver alphaPhi0 {aphi[face]:+.8e}")
    if abs(Fw0 - aphi[face]) > 1e-8 * abs(Fw0):
        print(f"  (alphaPhi0 differs: MULES limited this water flux, alpha {alpha0[P]:.3g} / {alpha0[N]:.3g} "
              f"in the two cells; step 6)")

print()
# Ur as alphaEqn.H computes it, from the written phase velocities. alphaEqn.H computes Ur at the start of
# the step, with the alpha of the previous step (the written alpha is the new one): take the previous
# single-step write when there is one.
alpha_Ur = read_field(f"{a.case}/{prev}/alpha.wetting")[0] if prev else alpha
a1 = alpha_Ur[:, None]
Ur_hand = (Uw / np.maximum(a1, 0.001) - Ua / np.maximum(1 - a1, 0.001)) / eps[:, None]
big = np.argmax(np.linalg.norm(Ur, axis=1))
print(f"check, all cells: max |Ur(solver) - Ur(by hand)| = {np.abs(Ur - Ur_hand).max():.2e} m/s"
      + ("" if t in ts[1:] else " (alpha of the previous step not available: not exact)"))
print(f"free cells: max |Ur| = {np.abs(Ur[~porous]).max():.1e} m/s; largest |Ur| {np.linalg.norm(Ur[big]):.3g} m/s "
      f"in cell {big} (alpha {alpha[big]:.4f}, z {C[big, 2]*1e3:.3f} mm, x {C[big, 0]*1e3:.3f} mm)")

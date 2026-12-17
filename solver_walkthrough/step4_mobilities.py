"""Step 4: kr, pc and the mobilities of updateVariables.H, recomputed by hand, and checked through the flux they make.

    ../.venv/bin/python step4_mobilities.py [--case bench] [--step 3]

--step k is the k-th single step after the restart at 0.2 ms (1, 2 or 3; default 3). updateVariables.H runs after the
alpha equation of that step, with the new alpha; the pressure equation of the same step then uses its coefficients.
Printed:
  1. the two models of the library (Brooks-Corey kr, Van Genuchten pc) at a few saturations, with the clipping of Se;
  2. the cell quantities at the end of the step: kr, mobilities, the porous density L/M, pc (0 in free cells [G]);
  3. the face mobilities: kr of the upstream cell of each phase's Darcy flux of the alpha equation [C], air kr from
     the porous cell on the yarn surface [L]; how many faces take kr from the owner, from the neighbour;
  4. the check: on every internal Darcy face the solver's phi of the step = M1f * (water drive) + M2f * (air drive),
     with the new p and alpha; then the same with linear kr (no C) and without L, to see what C and L change;
  5. one face (--face) in full: phase pressures, kr of both cells, which kr each phase takes, the two fluxes.
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field, step_writes

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--step", type=int, default=3, help="which single step after the restart (1, 2, 3)")
ap.add_argument("--face", type=int, default=1408, help="an internal porous face to show in full (default 1408)")
a = ap.parse_args()

# --- coefficients from transportProperties ------------------------------------------------------------------
tp = re.sub(r"//[^\n]*", "", open(f"{a.case}/constant/transportProperties").read())
num = lambda key: float(re.search(rf"\b{key}\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))
pc0, m_vg, n_bc = num("pc0"), num("m"), num("n")
Smax_kr, Smax_pc = num("alpha.wettingmax"), num("alpha.wettingmaxpc")       # the minima are 0 here
blocks = dict(re.findall(r"\b(wetting|nonWetting)\s*\{([^}]*)\}", tp))
nu_rho = lambda ph: [float(re.search(rf"\b{k}\b.*?([-0-9.e+]+)\s*;", blocks[ph]).group(1)) for k in ("nu", "rho")]
nu_w, rho_w = nu_rho("wetting")
nu_a, rho_a = nu_rho("nonWetting")
mu_w, mu_a = nu_w * rho_w, nu_a * rho_a
L_on = re.search(r"\bporousFreeAirKrPorous\s+(\w+)\s*;", tp)
L_on = bool(L_on) and L_on.group(1) in ("on", "yes", "true", "1")
g = np.array(re.search(r"value\s*\(([^)]*)\)", open(f"{a.case}/constant/g").read()).group(1).split(), float)

def Se_of(S, Smax):
    """effective saturation, clipped as in the library: [1e-4, 1 - 1e-4]"""
    return np.clip(S / Smax, 1e-4, 1 - 1e-4)

def kr_bc(S):
    """Brooks-Corey (krBrooksAndCorey.H): krb (water) = Se^n, kra (air) = (1 - Se)^n"""
    Se = Se_of(S, Smax_kr)
    return Se**n_bc, (1 - Se)**n_bc

def pc_vg(S):
    """Van Genuchten (pcVanGenuchten.H): pc0 (Se^(-1/m) - 1)^(1/n), n = 1/(1 - m)"""
    Se = Se_of(S, Smax_pc)
    return pc0 * (Se**(-1 / m_vg) - 1)**(1 - m_vg)

def dpcdS_vg(S):
    Se = Se_of(S, Smax_pc)
    n = 1 / (1 - m_vg)
    return -(1 / (n * m_vg)) * (pc0 / Smax_pc) * (Se**(-1 / m_vg) - 1)**(1 / n - 1) * Se**(-(1 + m_vg) / m_vg)

# --- 1. the models -------------------------------------------------------------------------------------------
print(f"1. Models (transportProperties): Brooks-Corey n {n_bc:g}, alpha.wettingmax {Smax_kr:g}; "
      f"Van Genuchten pc0 {pc0:g} Pa, m {m_vg:g}, alpha.wettingmaxpc {Smax_pc:g}")
print("   S         Se(kr)    kr water    kr air      pc [Pa]     dpc/dS [Pa]")
for S in (0.0, 0.002, 0.1, 0.5, 0.9, 0.99, 0.999, 1.0):
    krw, kra = kr_bc(S)
    print(f"   {S:<9g} {Se_of(S, Smax_kr):<9.4g} {krw:<11.4g} {kra:<11.4g} {pc_vg(S):<11.5g} {dpcdS_vg(S):.4g}")
print("   (S <= 1e-4 and S >= 0.9999*Smax give the clipped end values: no zero kr, no infinite pc)")

# --- fields of the step --------------------------------------------------------------------------------------
mesh = read_mesh(a.case)
own_all, nei, C, Sf = mesh["owner"], mesh["neighbour"], mesh["C"], mesh["Sf"]
nIn = mesh["nInternalFaces"]
own = own_all[:nIn]
ts = ["0.0002"] + step_writes(a.case)
t_old, t_new = ts[a.step - 1], ts[a.step]
rd = lambda t, n: read_field(f"{a.case}/{t}/{n}")[0]
eps, K = rd(t_new, "eps"), rd(t_new, "K")
porous = eps <= 0.99
Solid = porous.astype(float)

# --- 2. cell quantities at the end of the step ---------------------------------------------------------------
al, p = rd(t_new, "alpha.wetting"), rd(t_new, "p")
kr1, kr2 = kr_bc(al)                                    # updateVariables.H:2-5, every cell
pc = pc_vg(al) * Solid                                  # l. 91 and l. 97 [G]: 0 in free cells
M1, M2 = K * kr1 / mu_w, K * kr2 / mu_a                 # l. 70-75
M, Lc = M1 + M2, rho_w * M1 + rho_a * M2
PcCoeff = -pc + (M1 * (1 - al) - M2 * al) / M * dpcdS_vg(al) * Solid
print(f"\n2. Cells at the end of step {a.step} (write {t_new}), porous cells only:")
rng = lambda x: f"{x[porous].min():.4g} to {x[porous].max():.4g}"
print(f"   alpha {rng(al)};  kr water {rng(kr1)};  kr air {rng(kr2)}")
print(f"   M1 = K kr1/mu1 {rng(M1)};  M2 {rng(M2)} m^2/(Pa s)")
print(f"   density L/M {rng(Lc / M)} kg/m^3 (water {rho_w:g}, air {rho_a:g})")
print(f"   pc {rng(pc)} Pa;  PcCoeff {rng(PcCoeff)} Pa;  free cells: pc = {np.abs(pc[~porous]).max():g}")

# --- 3. face mobilities ---------------------------------------------------------------------------------------
w = 0.5                                                  # uniform mesh
d = np.linalg.norm(C[nei] - C[own], axis=1)
magS = np.linalg.norm(Sf[:nIn], axis=1)
gS = Sf[:nIn] @ g
k0f = np.where(porous[own] & porous[nei], w * K[own] + (1 - w) * K[nei], 1 / (w / K[own] + (1 - w) / K[nei]))
porousFace = porous[own] | porous[nei]
pf = porousFace & ~(porous[own] & porous[nei])          # the yarn surface
k0f = np.where(porousFace, k0f, w * K[own] + (1 - w) * K[nei])

def drives(al, p):
    """water and air driving terms of alphaEqn.H:87-110 per unit mobility [m^3/s per m^2/(Pa s)]:
    (-snGrad p + (1 - alpha_f) snGrad pc - pc_f snGrad alpha)|S| + rho g.S, and the air one"""
    pc = pc_vg(al) * Solid
    sn = lambda x: (x[nei] - x[own]) / d
    alf, pcf = 0.5 * (al[own] + al[nei]), 0.5 * (pc[own] + pc[nei])
    dw = (-sn(p) + (1 - alf) * sn(pc) - pcf * sn(al)) * magS + rho_w * gS
    da = (-sn(p) - alf * sn(pc) - pcf * sn(al)) * magS + rho_a * gS
    return dw, da

# The upwind direction: phiWettingUp, phiNonWettingUp = the phase fluxes of the alpha equation of this step (set
# at alphaEqn.H:119-120, before this updateVariables.H), built from p and alpha at the start of the step. Their sign
# is the sign of the drive (the mobility is > 0). Even at step 1 they are set by then: the start-up zero (owner kr,
# step 2, section 6) acts only on the coefficients the alpha equation of step 1 itself used.
dw0, da0 = drives(rd(t_old, "alpha.wetting"), rd(t_old, "p"))
upw, upa = dw0 >= 0, da0 >= 0
print(f"\n3. Face mobilities: upwind direction from the drives at the start of the step (write {t_old})")
kr1f_lin, kr2f_lin = 0.5 * (kr1[own] + kr1[nei]), 0.5 * (kr2[own] + kr2[nei])
kr1f_up = np.where(upw, kr1[own], kr1[nei])                                  # [C] l. 19-20
kr2f_up = np.where(upa, kr2[own], kr2[nei])                                  # [C] l. 21-22
kr2f_L = np.where(pf, np.where(porous[own], kr2[own], kr2[nei]), kr2f_up) if L_on else kr2f_up   # [L] l. 26-37
for name, m in (("porous/porous", porous[own] & porous[nei]), ("porous/free", pf)):
    print(f"   {name:14s} water kr from owner {np.sum(upw & m):5d}, from neighbour {np.sum(~upw & m):5d};"
          f"  air kr from owner {np.sum(upa & m):5d}, from neighbour {np.sum(~upa & m):5d}"
          + ("   (air: L overrides)" if name == "porous/free" and L_on else ""))
M1f, M2f = k0f * kr1f_up / mu_w, k0f * kr2f_L / mu_a                         # l. 77-81

# --- 4. check against phi -------------------------------------------------------------------------------------
# pEqn.H on Darcy faces: phi = phiDarcyExplicit - Mf snGrad(p)|S| = M1f * water drive + M2f * air drive
phi = rd(t_new, "phi")
dw, da = drives(al, p)
F = M1f * dw + M2f * da
Dm = porousFace                                          # every porous face is a Darcy face here (step 3)
err = np.abs(F[Dm] - phi[Dm]) / np.abs(phi[Dm]).max()
i = np.argmax(np.abs(phi[Dm]))
print(f"\n4. phi of the step on the {Dm.sum()} internal Darcy faces = M1f * water drive + M2f * air drive "
      f"(new p and alpha):")
print(f"   largest |difference| / largest |phi| = {err.max():.2e}  (largest |phi| {np.abs(phi[Dm]).max():.4e} m^3/s)")

def compare(label, F2):
    rel = np.abs(F2[Dm] - phi[Dm]) / np.maximum(np.abs(phi[Dm]), 1e-30)
    j = np.argmax(np.abs(F2[Dm] - phi[Dm]))
    fj = np.flatnonzero(Dm)[j]
    print(f"   {label:34s} faces changed by > 1 %: {np.sum(rel > 0.01):5d};  largest change on face {fj} "
          f"(cells {own[fj]}/{nei[fj]}, alpha {al[own[fj]]:.3g}/{al[nei[fj]]:.3g}): "
          f"{F2[fj]:+.3e} instead of {phi[fj]:+.3e}")

compare("with linear kr (no C):", k0f * kr1f_lin / mu_w * dw + k0f * np.where(pf & L_on, kr2f_L, kr2f_lin) / mu_a * da)
if L_on:
    compare("without L (air kr upwinded):", M1f * dw + k0f * kr2f_up / mu_a * da)

# --- 5. one face in full --------------------------------------------------------------------------------------
f = a.face
P, N = own[f], nei[f]
kind = "porous/free" if pf[f] else ("porous/porous" if porous[P] and porous[N] else "free/free")
print(f"\n5. Face {f} ({kind}): owner {P}, neighbour {N}; k0f {k0f[f]:.6g} m^2")
pl, pg = p - (1 - al) * pc, p + al * pc
print("                 owner {:<14d} neighbour {:d}".format(P, N))
for name, x in (("alpha", al), ("p [Pa]", p), ("pc [Pa]", pc), ("p_water [Pa]", pl), ("p_air [Pa]", pg),
                ("kr water", kr1), ("kr air", kr2)):
    print(f"   {name:13s} {x[P]:<+20.6g} {x[N]:+.6g}")
src = lambda up: "owner" if up else "neighbour"
print(f"   water: drive {dw[f]:+.4g} -> flows {'P to N' if dw[f] > 0 else 'N to P'}; kr from the {src(upw[f])} [C]: "
      f"{kr1f_up[f]:.4g} (linear: {kr1f_lin[f]:.4g})")
if pf[f] and L_on:
    print(f"   air:   drive {da[f]:+.4g} -> flows {'P to N' if da[f] > 0 else 'N to P'}; kr from the porous cell [L]: "
          f"{kr2f_L[f]:.4g} (upwind, the {src(upa[f])}: {kr2f_up[f]:.4g}; linear: {kr2f_lin[f]:.4g})")
else:
    print(f"   air:   drive {da[f]:+.4g} -> flows {'P to N' if da[f] > 0 else 'N to P'}; kr from the {src(upa[f])} [C]: "
          f"{kr2f_up[f]:.4g} (linear: {kr2f_lin[f]:.4g})")
print(f"   water flux {M1f[f] * dw[f]:+.4e}, air flux {M2f[f] * da[f]:+.4e}, sum {F[f]:+.4e};  solver phi {phi[f]:+.4e} m^3/s")

"""Step 5: the alpha equation of alphaEqn.H by hand: the alpha flux of each face type, MULES, the explicit update.

    ../.venv/bin/python step5_alphaEqn.py [--case bench] [--step 3] [--face 1404]

--step k is the k-th single step after the restart at 0.2 ms (default 3). The alpha equation of step k uses the
fields at the start of the step (write k-1: alpha, p, phi, nHatf) and the face mobilities that updateVariables.H made
at the end of step k-1 (kr of alpha at write k-1, upwind direction from the drives at write k-2). Step 1 starts from
the 6-digit fields of the 0.2 ms write, with kr from the owner cell (step 2, section 6) and a start-up flux correction:
expect differences of order 1e-6 there; from step 2 on the check is exact to round-off.
Printed:
  1. the settings that select the code path (fvSolution, fvSchemes) and the face types;
  2. the phase fluxes at the start of the step (phiWetting + phiNonWetting = phi on porous faces);
  3. the alpha flux before MULES on every internal face: the bounded upwind part phi*alpha_upwind plus a correction
     (interface compression on free/free faces, the drift term on porous/porous faces, phiWetting minus the upwind
     part on porous/free faces); in the yarns, the drift form against the water Darcy flux it stands for;
  4. MULES by hand (the Zalesak limiter of MULESTemplates.C, nLimiterIter iterations): lambda per face, the limited
     flux against the solver's alphaPhi0.wetting;
  5. the update alpha_new = alpha_old - dt/(eps V) * (sum of the limited face fluxes), against the solver's alpha;
  6. one face (--face) in full.
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field, step_writes, deltaT

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--step", type=int, default=3, help="which single step after the restart (default 3)")
ap.add_argument("--face", type=int, default=1404, help="an internal face to show in full (default 1404)")
a = ap.parse_args()

# --- coefficients and settings ---------------------------------------------------------------------------------
clean = lambda path: re.sub(r"//[^\n]*", "", open(path).read())
tp = clean(f"{a.case}/constant/transportProperties")
num = lambda key: float(re.search(rf"\b{key}\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))
pc0, m_vg, n_bc = num("pc0"), num("m"), num("n")
Smax_kr, Smax_pc = num("alpha.wettingmax"), num("alpha.wettingmaxpc")       # the minima are 0 here
blocks = dict(re.findall(r"\b(wetting|nonWetting)\s*\{([^}]*)\}", tp))
nu_rho = lambda ph: [float(re.search(rf"\b{k}\b.*?([-0-9.e+]+)\s*;", blocks[ph]).group(1)) for k in ("nu", "rho")]
nu_w, rho_w = nu_rho("wetting")
nu_a, rho_a = nu_rho("nonWetting")
mu_w, mu_a = nu_w * rho_w, nu_a * rho_a
switch = lambda key: (lambda m: bool(m) and m.group(1) in ("on", "yes", "true", "1"))(
    re.search(rf"\b{key}\s+(\w+)\s*;", tp))
G_on, L_on = switch("porousFreeDarcyFaces"), switch("porousFreeAirKrPorous")
g = np.array(re.search(r"value\s*\(([^)]*)\)", open(f"{a.case}/constant/g").read()).group(1).split(), float)

fvs = clean(f"{a.case}/system/fvSolution")
ablock = re.search(r'"alpha\.wetting\.\*"\s*\{([^}]*)\}', fvs).group(1)
aget = lambda k, d=None: (lambda m: m.group(1) if m else d)(re.search(rf"\b{k}\s+(\S+);", ablock))
cAlpha, nLimIter = float(aget("cAlpha")), int(aget("nLimiterIter", 3))
fsch = clean(f"{a.case}/system/fvSchemes")
sch = lambda k: re.search(rf"{re.escape(k)}\s+([^;]+);", fsch).group(1).split()
print(f"1. Settings: nAlphaCorr {aget('nAlphaCorr')}, nAlphaSubCycles {aget('nAlphaSubCycles')}, MULESCorr "
      f"{aget('MULESCorr', 'no')}, cAlpha {cAlpha:g}, nLimiterIter {nLimIter};  div(phi,alpha) {' '.join(sch('div(phi,alpha)'))}, "
      f"div(phirb,alpha) {' '.join(sch('div(phirb,alpha)'))}, ddt {' '.join(sch('default')[:1])}")
assert aget("MULESCorr", "no") in ("no", "off", "false") and aget("nAlphaSubCycles") == "1" and aget("nAlphaCorr") == "1"
assert sch("div(phi,alpha)")[1] == "upwind" and sch("div(phirb,alpha)")[1] == "upwind", "this script assumes upwind"
print(f"   -> one explicit MULES solve per step (MULES::explicitSolve, alphaEqn.H:325-340); free faces: upwind + "
      f"interface compression (cAlpha {cAlpha:g}, alphaScheme.H); porous faces: upwind")

def Se_of(S, Smax):
    return np.clip(S / Smax, 1e-4, 1 - 1e-4)

def kr_bc(S):
    Se = Se_of(S, Smax_kr)
    return Se**n_bc, (1 - Se)**n_bc

def pc_vg(S):
    Se = Se_of(S, Smax_pc)
    return pc0 * (Se**(-1 / m_vg) - 1)**(1 - m_vg)

# --- mesh and fields -------------------------------------------------------------------------------------------
mesh = read_mesh(a.case)
own_all, nei, C, Sf, V = mesh["owner"], mesh["neighbour"], mesh["C"], mesh["Sf"], mesh["V"]
nIn, nC = mesh["nInternalFaces"], mesh["nCells"]
own = own_all[:nIn]
ts = ["0.0002"] + step_writes(a.case)
k = a.step
assert 1 <= k < len(ts), f"--step between 1 and {len(ts) - 1}"
t_old, t_new = ts[k - 1], ts[k]
dt = deltaT(a.case, t_new)
rd = lambda t, n: read_field(f"{a.case}/{t}/{n}")
al0, alB = rd(t_old, "alpha.wetting")
p0 = rd(t_old, "p")[0]
phi, phiB = rd(t_old, "phi")
nHatf = rd(t_old, "nHatf")[0]
aPhi_solver, aPhiB_solver = rd(t_new, "alphaPhi0.wetting")
al1_solver = rd(t_new, "alpha.wetting")[0]
eps, K = rd(t_new, "eps")[0], rd(t_new, "K")[0]
porous = eps <= 0.99
Solid = porous.astype(float)

d = np.linalg.norm(C[nei] - C[own], axis=1)
magS = np.linalg.norm(Sf[:nIn], axis=1)
gS = Sf[:nIn] @ g
Solidf = (porous[own] & porous[nei]).astype(float)                    # step 3, [E]
pF = (porous[own] | porous[nei]).astype(float) if G_on else Solidf    # porousFace, [G]
surf = (pF - Solidf) > 0                                              # the yarn surface (porous/free)
pp, ff = Solidf > 0, pF == 0                                          # porous/porous, free/free
w = 0.5
k0f = np.where(pp, w * K[own] + (1 - w) * K[nei], 1 / (w / K[own] + (1 - w) / K[nei]))
k0f = np.where(pF > 0, k0f, w * K[own] + (1 - w) * K[nei])
print(f"   internal faces: {pp.sum()} porous/porous (Solidf = 1), {surf.sum()} porous/free (porousFace - Solidf = 1), "
      f"{ff.sum()} free/free (porousFace = 0);  step {k}: {t_old} -> {t_new}, dt {dt:.6g} s")

def drives(al, p):
    """water and air drives of alphaEqn.H:87-110 per unit mobility (as step 4)"""
    pc = pc_vg(al) * Solid
    sn = lambda x: (x[nei] - x[own]) / d
    alf, pcf = 0.5 * (al[own] + al[nei]), 0.5 * (pc[own] + pc[nei])
    dw = (-sn(p) + (1 - alf) * sn(pc) - pcf * sn(al)) * magS + rho_w * gS
    da = (-sn(p) - alf * sn(pc) - pcf * sn(al)) * magS + rho_a * gS
    return dw, da

up = lambda F, x: np.where(F >= 0, x[own], x[nei])       # upwind face value (OpenFOAM: pos0(F) -> owner)

# --- 2. phase fluxes at the start of the step ------------------------------------------------------------------
# Face mobilities of updateVariables.H at the end of step k-1 (step 4): kr of alpha_old, the direction of the
# previous alpha equation's phase fluxes (step 1: zero -> owner), air kr of the porous cell on the yarn surface [L].
kr1, kr2 = kr_bc(al0)
if k >= 2:
    dwp, dap = drives(rd(ts[k - 2], "alpha.wetting")[0], rd(ts[k - 2], "p")[0])
    upw, upa = dwp >= 0, dap >= 0
else:
    upw = upa = np.ones(nIn, bool)
kr1f = np.where(pF > 0, up(np.where(upw, 1., -1.), kr1), 0.5 * (kr1[own] + kr1[nei]))            # [C]
kr2f = np.where(pF > 0, up(np.where(upa, 1., -1.), kr2), 0.5 * (kr2[own] + kr2[nei]))
if L_on:
    kr2f = np.where(surf, np.where(porous[own], kr2[own], kr2[nei]), kr2f)                       # [L]
M1f, M2f = k0f * kr1f / mu_w, k0f * kr2f / mu_a
dw, da = drives(al0, p0)
phiW, phiNW = pF * M1f * dw, pF * M2f * da                # alphaEqn.H:87-110
err = np.abs(phiW + phiNW - phi)[pF > 0].max() / np.abs(phi).max()
print(f"\n2. Phase fluxes at the start of the step (alphaEqn.H:87-110), on the {int(pF.sum())} porous faces:")
if k >= 2:
    print(f"   phiWetting + phiNonWetting = phi of write {t_old} to {err:.1e} of the largest |phi| "
          f"(the same coefficients made phi in the pEqn of step {k - 1})")
else:
    print(f"   phiWetting + phiNonWetting - phi: up to {err:.2g} of the largest |phi|. At the first step they do not add up:"
          f" phi comes from the run before the restart, kr from the owner cell (step 2, section 6)")

# --- 3. the alpha flux before MULES ----------------------------------------------------------------------------
alf = 0.5 * (al0[own] + al0[nei])
epsf = 0.5 * (eps[own] + eps[nei])
BD = phi * up(phi, al0)                                   # bounded, first order: phi * alpha_upwind
# free/free: Gauss interfaceCompression upwind cAlpha (interfaceCompression.C)
vfc = cAlpha * np.where(phi >= 0, 1., -1.) * alf * (1 - alf) * nHatf / magS
F_free = phi * np.clip(up(phi, al0) + vfc, 0, 1)
# porous/porous: the drift form (alphaEqn.H:245-258), phirPore of change A (l. 111-118)
phirPore = (phiW / np.maximum(alf, 1e-3) - phiNW / np.maximum(1 - alf, 1e-3)) / epsf
R = phirPore * up(-phirPore, (1 - al0) * eps)             # -flux(-phirPore, alpha2*eps): (alpha2 eps) "downwind"
F_drift = BD + R * up(R, al0)                             # flux(R, alpha1): alpha1 upwind
# porous/free: the water Darcy flux itself [G] (l. 266)
F_un = (1 - pF) * F_free + Solidf * F_drift + (pF - Solidf) * phiW
corr = F_un - BD
print(f"\n3. The alpha flux before MULES = upwind part phi*alpha_up + correction:")
for name, m, what in (("free/free", ff, "interface compression"), ("porous/porous", pp, "drift: capillarity + gravity"),
                      ("porous/free", surf, "phiWetting - phi*alpha_up")):
    big = np.abs(F_un[m]).max()
    print(f"   {name:14s} correction = {what:30s}: nonzero on {np.sum(np.abs(corr[m]) > 1e-6 * big):4d} of {m.sum():4d} "
          f"faces; sum|corr| / sum|flux| = {np.abs(corr[m]).sum() / np.abs(F_un[m]).sum():.3f}")
rel = np.abs(F_drift - phiW)[pp] / np.abs(phiW[pp]).max()
j = np.flatnonzero(pp)[np.argmax(rel)]
print(f"   yarns: drift form against the water Darcy flux phiWetting it stands for: sum|difference| / sum|phiWetting| "
      f"{np.abs(F_drift - phiW)[pp].sum() / np.abs(phiW[pp]).sum():.3f}; largest difference "
      f"{rel.max():.2e} of the largest |phiWetting|, on face {j} (alpha {al0[own[j]]:.4g} / {al0[nei[j]]:.4g}); "
      f"faces differing by > 1 %: {np.sum(np.abs(F_drift - phiW)[pp] > 0.01 * np.abs(phiW[pp]))} of {pp.sum()}")

# --- 4. MULES by hand ------------------------------------------------------------------------------------------
# boundary: phiBD = phiPsi there (no correction): the patch value of alpha times phi (alpha BCs of the start of
# the step; front and back are 'empty': no faces in the fields)
bc_types = dict(re.findall(r"\n    (\w+)\s*\n    \{\s*type\s+(\w+);", open(f"{a.case}/{t_old}/alpha.wetting").read()))
fixes = {"fixedValue", "inletOutlet", "mixed", "uniformFixedValue"}            # fixesValue() true (mixed: true)
sumBD = np.zeros(nC); np.add.at(sumBD, own, BD); np.add.at(sumBD, nei, -BD)
pmax, pmin = np.zeros(nC), np.ones(nC)                   # psiMaxn = psiMin, psiMinn = psiMax at the start
np.maximum.at(pmax, own, al0[nei]); np.maximum.at(pmax, nei, al0[own])
np.minimum.at(pmin, own, al0[nei]); np.minimum.at(pmin, nei, al0[own])
FB = {}
for name, (ptype, start, n) in mesh["patches"].items():
    if ptype == "empty":
        continue
    fc = own_all[start:start + n]
    FB[name] = phiB[name] * (alB[name] if alB[name] is not None else al0[fc])
    np.add.at(sumBD, fc, FB[name])
    if bc_types.get(name) in fixes:
        np.maximum.at(pmax, fc, alB[name]); np.minimum.at(pmin, fc, alB[name])
pmax, pmin = np.minimum(pmax, 1), np.maximum(pmin, 0)    # extremaCoeff 0, global bounds [0, 1]
Qp = V * (eps / dt * pmax - eps / dt * al0) + sumBD      # largest net correction inflow keeping alpha <= pmax
Qm = V * (eps / dt * al0 - eps / dt * pmin) - sumBD      # largest net correction outflow keeping alpha >= pmin
out_ = np.zeros(nC); in_ = np.zeros(nC)                  # sumPhip (corrections leaving), mSumPhim (entering)
pos = corr > 0
np.add.at(out_, own[pos], corr[pos]); np.add.at(in_, nei[pos], corr[pos])
np.add.at(in_, own[~pos], -corr[~pos]); np.add.at(out_, nei[~pos], -corr[~pos])
lam = np.ones(nIn)
for it in range(nLimIter):
    lc = lam * corr
    lout, lin = np.zeros(nC), np.zeros(nC)
    q = lc > 0
    np.add.at(lout, own[q], lc[q]); np.add.at(lin, nei[q], lc[q])
    np.add.at(lin, own[~q], -lc[~q]); np.add.at(lout, nei[~q], -lc[~q])
    lam_in = np.clip((lout + Qp) / (in_ + 1e-150), 0, 1)     # share of the entering corrections a cell accepts
    lam_out = np.clip((lin + Qm) / (out_ + 1e-150), 0, 1)    # share of the leaving corrections a cell can give
    lam = np.where(pos, np.minimum(lam, np.minimum(lam_out[own], lam_in[nei])),
                   np.minimum(lam, np.minimum(lam_in[own], lam_out[nei])))
F_lim = BD + lam * corr
scale = np.abs(aPhi_solver).max()
print(f"\n4. MULES (limiter, {nLimIter} iterations): lambda in [0, 1] per face, flux = phi*alpha_up + lambda * correction")
for name, m in (("free/free", ff), ("porous/porous", pp), ("porous/free", surf)):
    act = m & (np.abs(corr) > 1e-6 * np.abs(F_un[m]).max())
    lim = act & (lam < 1 - 1e-9)
    cut = np.abs((1 - lam) * corr)[m].sum() / max(np.abs(corr[m]).sum(), 1e-300)
    print(f"   {name:14s} faces with a correction {act.sum():4d}, limited (lambda < 1) {lim.sum():4d}, "
          f"min lambda {lam[act].min() if act.any() else 1:.4g}; share of the correction removed {cut:.2e}")
print(f"   limited flux against the solver's alphaPhi0.wetting ({t_new}): largest |difference| / largest |flux| = "
      f"{np.abs(F_lim - aPhi_solver).max() / scale:.1e} (internal faces)")
bmax = max(np.abs(FB[n] - aPhiB_solver[n]).max() for n in FB)
print(f"   boundary faces (phi_b * alpha_b, not limited): largest |difference| = {bmax:.1e} m^3/s")
for name, m in (("free/free", ff), ("porous/porous", pp), ("porous/free", surf)):
    act = m & (np.abs(corr) > 1e-6 * np.abs(F_un[m]).max()) & (lam < 1 - 1e-9)
    if act.any():
        j = np.flatnonzero(act)[np.argmin(lam[act])]
        print(f"   smallest lambda, {name:13s}: face {j} (cells {own[j]}/{nei[j]}, alpha {al0[own[j]]:.4g} / "
              f"{al0[nei[j]]:.4g}): lambda {lam[j]:.4g}, correction {corr[j]:+.3e}, upwind part {BD[j]:+.3e} m^3/s")

# --- 5. the explicit update ------------------------------------------------------------------------------------
div = np.zeros(nC); np.add.at(div, own, F_lim); np.add.at(div, nei, -F_lim)
for name, (ptype, start, n) in mesh["patches"].items():
    if ptype != "empty":
        np.add.at(div, own_all[start:start + n], FB[name])
al1 = al0 - dt / (eps * V) * div                          # MULES::explicitSolve with rho = eps, Su = Sp = 0
F_nolim = F_un
div0 = np.zeros(nC); np.add.at(div0, own, F_nolim); np.add.at(div0, nei, -F_nolim)
for name, (ptype, start, n) in mesh["patches"].items():
    if ptype != "empty":
        np.add.at(div0, own_all[start:start + n], FB[name])
al1_nolim = al0 - dt / (eps * V) * div0
print(f"\n5. alpha_new = alpha_old - dt/(eps V) * sum of the limited face fluxes (MULES::explicitSolve):")
print(f"   against the solver's alpha ({t_new}): largest |difference| {np.abs(al1 - al1_solver).max():.1e}")
print(f"   alpha_new in [{al1.min():.6g}, {al1.max():.6g}];  without the limiter (lambda = 1): "
      f"[{al1_nolim.min():.6g}, {al1_nolim.max():.6g}], largest change from the limiter {np.abs(al1 - al1_nolim).max():.2e}")
for name, m in (("free", ~porous), ("porous", porous)):
    hi, lo = m & (al1_nolim > 1), m & (al1_nolim < 0) & (al1_nolim < -1e-12)
    txt = f"   without the limiter, {name:6s} cells above 1: {hi.sum():3d}"
    if hi.any():
        c = np.flatnonzero(hi)[np.argmax(al1_nolim[hi])]
        txt += f" (largest {al1_nolim[c]:.6g} in cell {c}, alpha_old {al0[c]:.4g})"
    txt += f";  below -1e-12: {lo.sum():3d}"
    if lo.any():
        c = np.flatnonzero(lo)[np.argmin(al1_nolim[lo])]
        txt += f" (lowest {al1_nolim[c]:.3g} in cell {c}, alpha_old {al0[c]:.3g})"
    print(txt)

# --- 6. one face in full ---------------------------------------------------------------------------------------
f = a.face
P, N = own[f], nei[f]
kind = "porous/porous" if pp[f] else ("porous/free" if surf[f] else "free/free")
print(f"\n6. Face {f} ({kind}): owner {P} (alpha {al0[P]:.6g}, eps {eps[P]:g}), neighbour {N} "
      f"(alpha {al0[N]:.6g}, eps {eps[N]:g})")
print(f"   phi {phi[f]:+.4e} m^3/s -> upwind cell {'owner' if phi[f] >= 0 else 'neighbour'}, "
      f"upwind part phi*alpha_up {BD[f]:+.4e}")
if ff[f]:
    print(f"   nHatf/|S| {nHatf[f] / magS[f]:+.4f}, alpha_f(1 - alpha_f) {alf[f] * (1 - alf[f]):.4f}: face alpha "
          f"{up(phi, al0)[f]:.4g} (upwind) + {vfc[f]:+.4g} (compression) -> {np.clip(up(phi, al0)[f] + vfc[f], 0, 1):.4g}")
elif pp[f]:
    print(f"   phiWetting {phiW[f]:+.4e}, phiNonWetting {phiNW[f]:+.4e}, phirPore {phirPore[f]:+.4e}; "
          f"drift form {F_drift[f]:+.4e} (= phiWetting {'exactly' if F_drift[f] == phiW[f] else f'within {abs(F_drift[f] - phiW[f]) / max(abs(phiW[f]), 1e-300):.1e}'})")
else:
    print(f"   phiWetting {phiW[f]:+.4e}, phiNonWetting {phiNW[f]:+.4e}: alpha flux = phiWetting [G]")
print(f"   before MULES {F_un[f]:+.4e}, correction {corr[f]:+.4e}, lambda {lam[f]:.6g}, after {F_lim[f]:+.4e}; "
      f"solver alphaPhi0 {aPhi_solver[f]:+.4e} m^3/s")

"""Step 7: the momentum equation (UEqn.H) and the cell velocity rebuilt at the end of pEqn.H, checked on the bench.

    ../.venv/bin/python step7_momentum.py [--case bench] [--step 3]

--step k is the k-th single step after the restart at 0.2 ms (default: the last one, 12, a normal step at the Coats
limit; steps 1-8 still carry the restart, step 2 section 6). Printed:
  1. the settings that decide what UEqn.H does (momentum predictor, laminar, schemes);
  2. the cell velocity U against the face fluxes phi: U rebuilt from phi alone (fvc::reconstruct) equals the written U
     exactly in the yarn cells [F, B: DarcyCell], closely in most gap cells, and not in some air cells;
  3. change I on the yarn-surface faces: the viscous coupling of the gap cell to the yarn, without and with I,
     against a real wall (2 mu_free at half a cell);
  4. change F': the factor the old F would put on the yarn-face flux in the gap-cell velocity (rAU/Mf);
  5. the drag of the yarn cells against their inertia: why the momentum path cannot give Darcy flow [B].
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field, step_writes, deltaT

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--step", type=int, default=-1, help="which single step after the restart (1 ... 12; default: the last)")
a = ap.parse_args()

nocomment = lambda f: re.sub(r"//[^\n]*", "", open(f).read())
tp = nocomment(f"{a.case}/constant/transportProperties")
fvSol, fvSch = nocomment(f"{a.case}/system/fvSolution"), nocomment(f"{a.case}/system/fvSchemes")
word = lambda txt, key: (re.search(rf"\b{re.escape(key)}\s+([^;]+);", txt) or [None, "-"])[1].strip()
blocks = dict(re.findall(r"\b(wetting|nonWetting)\s*\{([^}]*)\}", tp))
nu_rho = lambda ph: [float(re.search(rf"\b{k}\b.*?([-0-9.e+]+)\s*;", blocks[ph]).group(1)) for k in ("nu", "rho")]
nu_w, rho_w = nu_rho("wetting")
nu_a, rho_a = nu_rho("nonWetting")
mu_w, mu_a = nu_w * rho_w, nu_a * rho_a
n_bc = float(re.search(r"\bn\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))
Smax_kr = float(re.search(r"\balpha.wettingmax\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))

# --- 1. settings ------------------------------------------------------------------------------------------------
print("1. Settings")
print(f"   PIMPLE momentumPredictor {word(fvSol, 'momentumPredictor')}: the U equation is built (A and H), not solved")
print(f"   nOuterCorrectors {word(fvSol, 'nOuterCorrectors')}, nCorrectors {word(fvSol, 'nCorrectors')}; "
      f"momentumTransport: {word(nocomment(a.case + '/constant/momentumTransport'), 'simulationType')}")
print(f"   div(rhoPhiByEps,U): {word(fvSch, 'div(rhoPhiByEps,U)')}")
print(f"   porousFreeFluxForce {word(tp, 'porousFreeFluxForce')} [F'], porousFreeNoSlip {word(tp, 'porousFreeNoSlip')} [I]")

# --- mesh and fields --------------------------------------------------------------------------------------------
m = read_mesh(a.case)
own, nei, Sf, C = m["owner"], m["neighbour"], m["Sf"], m["C"]
nIn, nC = m["nInternalFaces"], m["nCells"]
ts = ["0.0002"] + step_writes(a.case)
t = ts[a.step]
a.step = ts.index(t)
dt = deltaT(a.case, t)
rd = lambda n: read_field(f"{a.case}/{t}/{n}")
U = rd("U")[0]
eps, K, al = rd("eps")[0], rd("K")[0], rd("alpha.wetting")[0]
phi_i, phi_b = rd("phi")
por = eps <= 0.99
o, n = own[:nIn], nei
npor = np.zeros(nC, int)
np.add.at(npor, o, por[n])
np.add.at(npor, n, por[o])

# --- 2. U against reconstruct(phi) -------------------------------------------------------------------------------
# fvc::reconstruct(phi) = inv(sum_f Shat_f S_f) . sum_f Shat_f phi_f   (Shat = S/|S|): the cell vector whose face
# components best match the face fluxes. On a box cell: the mean of the two face velocities in each direction.
phi = np.zeros(len(own))
phi[:nIn] = phi_i
faces = list(range(nIn))
for name, (typ, st, nf) in m["patches"].items():
    if typ == "empty":
        continue
    v = phi_b.get(name)
    phi[st:st + nf] = 0.0 if v is None else np.broadcast_to(v, (nf,))
    faces += range(st, st + nf)
faces = np.array(faces)
S = Sf[faces]
mag = np.linalg.norm(S, axis=1)
SS = np.einsum("fi,fj->fij", S, S) / mag[:, None, None]
Sp = S / mag[:, None] * phi[faces][:, None]
M = np.zeros((nC, 3, 3))
b = np.zeros((nC, 3))
np.add.at(M, own[faces], SS)
np.add.at(b, own[faces], Sp)
inner = faces < nIn
np.add.at(M, nei[faces[inner]], SS[inner])
np.add.at(b, nei[faces[inner]], Sp[inner])
dims = [i for i in range(3) if M[:, i, i].max() > 0]           # 2D bench: x and z (y is empty)
R = np.zeros((nC, 3))
R[:, dims] = np.linalg.solve(M[:, dims][:, :, dims], b[:, dims][..., None])[..., 0]
d = np.linalg.norm(U - R, axis=1)
Umax = np.linalg.norm(U, axis=1).max()
print(f"\n2. Cell velocity U against the face fluxes (step {a.step}, write {t}); largest |U| {Umax:.3f} m/s")
print("   cells                       n     max |U - R(phi)| [m/s]   median      cells off by > 1 % of max |U|")
for name, sel in (("yarn (porous)", por), ("gap, next to a yarn", ~por & (npor > 0)), ("gap, away from yarns", ~por & (npor == 0))):
    print(f"   {name:24s} {sel.sum():5d}   {d[sel].max():.3g}{'':16s}{np.median(d[sel]):.2g}{'':6s}{np.sum(sel & (d > 0.01 * Umax))}")
big = ~por & (d > 0.01 * Umax)
print(f"   gap cells off by > 1 %: {big.sum()}, of which air (alpha < 0.01) {np.sum(big & (al < 0.01))}")
print("   largest differences:  x [mm]   z [mm]   alpha      |U|     |R(phi)|   yarn faces")
for i in np.argsort(-d * ~por)[:4]:
    print(f"                         {C[i, 0] * 1e3:6.3f}   {C[i, 2] * 1e3:6.3f}   {al[i]:.2e}   {np.linalg.norm(U[i]):.3f}   "
          f"{np.linalg.norm(R[i]):.3f}      {npor[i]}")

# --- 3. change I: viscous coupling on the yarn-surface faces ------------------------------------------------------
pf = por[o] ^ por[n]                                            # yarn-surface faces (porous/free)
fc = np.where(por[o], n, o)[pf]                                 # the gap cell of each one
pc_ = np.where(por[o], o, n)[pf]                                # its yarn cell
mix_mu = lambda x: np.clip(x, 0, 1) * mu_w + (1 - np.clip(x, 0, 1)) * mu_a   # mixture.mu(): alpha mu_w + (1-alpha) mu_a
mu_f, mu_p = mix_mu(al[fc]), mix_mu(al[pc_])
old = 0.5 * (mu_f + mu_p)                                       # interpolate(mu) over the full cell distance
new = old + np.maximum(4 * 0.5 * mu_f - old, 0)                 # UEqn.H:27-37: = max(2 mu_free, old)
wall = 2 * mu_f                                                 # a real wall: mu_free over half a cell
print(f"\n3. Change I on the {pf.sum()} yarn-surface faces: viscous coupling of the gap cell to the yarn cell")
print("   (coefficient over the centre-to-centre distance; a real wall = 2 mu_free: mu_free over half a cell)")
print("   gap cell / yarn cell      faces   without I / wall      with I / wall")
for gname, gsel in (("water", al[fc] > 0.5), ("air", al[fc] <= 0.5)):
    for yname, ysel in (("wet yarn", al[pc_] > 0.5), ("dry yarn", al[pc_] <= 0.5)):
        s = gsel & ysel
        if s.any():
            r0, r1 = old[s] / wall[s], new[s] / wall[s]
            print(f"   {gname:5s} / {yname:9s}        {s.sum():4d}    {r0.min():6.3f} - {r0.max():<8.3f}   {r1.min():7.3f} - {r1.max():.3f}")

# --- 4. change F': what F alone would do on the yarn-surface faces ------------------------------------------------
# F: on a Darcy face the force in the U correction is the Darcy driving force = phi/Mf per |S|, multiplied by the
# cell's rAU: the face contributes (rAU/Mf) x its face velocity. F': (phi - HbyA_f.S)/rAUf: the face velocity itself.
Se = np.clip(al / Smax_kr, 1e-4, 1 - 1e-4)
kr1, kr2 = Se**n_bc, (1 - Se)**n_bc
k0f = 1 / (0.5 / K[o][pf] + 0.5 / K[n][pf])                     # harmonic K on the yarn surface [G]
Mf = k0f * (np.maximum(kr1[fc], kr1[pc_]) / mu_w + kr2[pc_] / mu_a)  # order of magnitude (upwinded kr: step 4)
rho_f = np.clip(al[fc], 0, 1) * rho_w + (1 - np.clip(al[fc], 0, 1)) * rho_a
rAU = dt / rho_f                                                # inertia dominates A in the gap (section 5)
fac = rAU / Mf
print(f"\n4. Change F': factor rAU/Mf that F alone puts on the yarn-face velocity in the gap-cell velocity (F': 1)")
print(f"   dt {dt:.3g} s; rAU ~ dt/rho of the gap cell; Mf = Darcy mobility of the face (K {k0f.min():.2g} m^2 harmonic)")
for gname, gsel in (("water gap cell", al[fc] > 0.5), ("air gap cell", al[fc] <= 0.5)):
    if gsel.any():
        print(f"   {gname:15s} {gsel.sum():4d} faces: {fac[gsel].min():.2g} to {fac[gsel].max():.2g}")
print(f"   impermeable walls (K 1e-20, slit tests): Mf ~ 1e-20/mu -> rAU/Mf ~ {dt / rho_w / (2e-20 / mu_w):.1g} (water)")

# --- 5. the drag of the yarn cells ---------------------------------------------------------------------------------
# UEqn.H:6, :12: (1/eps) rho/dt (Euler, implicit) + Drag, Drag = average over the faces of 1/MfLinear (updateVariables.H)
kr1f = 0.5 * (kr1[o] + kr1[n])
kr2f = 0.5 * (kr2[o] + kr2[n])
kl = np.where(por[o] & por[n], 0.5 * (K[o] + K[n]), 1 / (0.5 / K[o] + 0.5 / K[n]))
Dragf = 1 / (kl * (kr1f / mu_w + kr2f / mu_a))
ar = np.linalg.norm(Sf[:nIn], axis=1)
num_, den_ = np.zeros(nC), np.zeros(nC)
for cells in (o, n):
    np.add.at(num_, cells, ar * Dragf)
    np.add.at(den_, cells, ar)
Drag = num_ / np.maximum(den_, 1e-300)                         # internal faces only (boundary faces left out)
rho_c = np.clip(al, 0, 1) * rho_w + (1 - np.clip(al, 0, 1)) * rho_a
inert = rho_c / (eps * dt)
r = Drag[por] / inert[por]
print(f"\n5. Yarn cells: drag mu/(K kr) against inertia rho/(eps dt) in the momentum coefficient A")
print(f"   drag {Drag[por].min():.2g} to {Drag[por].max():.2g},  inertia {inert[por].min():.2g} to {inert[por].max():.2g} kg/(m^3 s)")
print(f"   drag / inertia: {r.min():.2g} (wet) to {r.max():.2g} (dry), median {np.median(r):.2g}: on the momentum path a yarn face would follow")
print(f"   inertia, not Darcy; B replaces that path by the Darcy flux on every yarn face (step 3: all are Darcy faces)")

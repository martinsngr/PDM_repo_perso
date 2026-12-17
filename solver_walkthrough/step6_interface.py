"""Step 6: surface tension and the contact angle (porousInterfaceProperties.C, calculateK), by hand.

    ../.venv/bin/python step6_interface.py [--case bench] [--step 3] [--row 11]

--step k: the write of the k-th single step after the restart (default 3). The solver writes nHatf and the curvature
(interfaceProperties:K) of the end of that step (function object writeInterface of bench/system/controlDict).
Printed:
  1. the settings (sigma, theta0, the H keywords) and what Laplace's law gives for the gap;
  2. the interface normal and the curvature rebuilt from alpha (with the rules of change H), against the solver's;
  3. the contact angle on the yarn-surface faces at the meniscus: the angle of the normal before and after;
  4. one row along the gap (--row): alpha, curvature, pressure: the pressure jump across the meniscus;
  5. the pull of the meniscus: the x-force of surface tension on the water, summed over the gap, against 2 sigma cos(theta),
     recomputed for other contact angles on the same alpha field.
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field, step_writes

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--step", type=int, default=3, help="which single step after the restart (default 3)")
ap.add_argument("--row", type=int, default=11, help="z row of cells along the gap for section 4 (gap: rows 8-15)")
a = ap.parse_args()

clean = lambda path: re.sub(r"//[^\n]*", "", open(path).read())
tp = clean(f"{a.case}/constant/transportProperties")
num = lambda key, d=None: (lambda m: float(m.group(1)) if m else d)(re.search(rf"\b{key}\b[^;]*?([-0-9.e+]+)\s*;", tp))
sigma, theta0 = num("sigma"), num("theta0", 90.0)
H = num("activatePorousContactAngle", 0) == 1 and num("porousContactAngleWallLike", 0) == 1
C_smooth = num("alphaSmoothingCoeff", 1.0)
assert C_smooth == 1, "this script assumes no alpha smoothing (alphaSmoothingCoeff 1)"
assert H, "this script follows the code path of change H"

# --- mesh and fields -------------------------------------------------------------------------------------------
mesh = read_mesh(a.case)
own_all, nei, C, Sf, V, Cf = mesh["owner"], mesh["neighbour"], mesh["C"], mesh["Sf"], mesh["V"], mesh["Cf"]
nIn, nC = mesh["nInternalFaces"], mesh["nCells"]
own = own_all[:nIn]
t = (["0.0002"] + step_writes(a.case))[a.step]
rd = lambda n: read_field(f"{a.case}/{t}/{n}")
al, alB = rd("alpha.wetting")
p = rd("p")[0]
eps = rd("eps")[0]
nHatf_solver, nHatfB_solver = rd("nHatf")
K_solver = rd("interfaceProperties:K")[0]
porous = eps <= 0.99
Solid = porous.astype(float)
magS = np.linalg.norm(Sf, axis=1)
dx = np.linalg.norm(C[nei] - C[own], axis=1)
depth = (mesh["points"][:, 1].max() - mesh["points"][:, 1].min())           # 2D: one cell thick in y
patches = [(n, s, k) for n, (ty, s, k) in mesh["patches"].items() if ty != "empty"]
deltaN = 1e-8 / np.mean(V) ** (1 / 3)
pf = porous[own] != porous[nei]                           # porous/free faces (interpolated Solid = 0.5)
ff = ~porous[own] & ~porous[nei]                          # free/free faces
x_col = lambda c: int(round(C[c, 0] / 2e-5 - 0.5))

w_gap = 8 * 2e-5
print(f"1. sigma {sigma:g} N/m, theta0 {theta0:g} deg, change H on; deltaN {deltaN:.3g} 1/m (vs |grad alpha| ~ 1/dx = {1 / 2e-5:.0f} 1/m)")
print(f"   Laplace for the gap (a slit, width w = {w_gap * 1e6:.0f} um): curvature 2 cos(theta)/w = "
      f"{2 * np.cos(np.radians(theta0)) / w_gap:.0f} 1/m, pressure jump 2 sigma cos(theta)/w = "
      f"{2 * sigma * np.cos(np.radians(theta0)) / w_gap:.0f} Pa, pull per unit depth 2 sigma cos(theta) = "
      f"{2 * sigma * np.cos(np.radians(theta0)):.4f} N/m")

# --- 2. normal and curvature by hand ---------------------------------------------------------------------------
# alpha used for the normal (l. 182-222): alpha itself (no smoothing); with H, porous cells take the area mean of the
# alpha of their free neighbours (0 if they have none). Patch values stay the alpha patch values.
full = lambda v, k: np.broadcast_to(np.atleast_1d(np.asarray(v, float)), (k,)).copy()
aB = {n: (full(alB[n], k) if alB[n] is not None else al[own_all[s:s + k]]) for n, s, k in patches}
nHatfB_solver = {n: full(nHatfB_solver[n], k) for n, s, k in patches}
aS = al.copy()
num_ = np.zeros(nC); den_ = np.zeros(nC)
afree = np.where(porous[own], al[nei], al[own])           # alpha of the free cell of a porous/free face
for cell, m in ((own, pf & porous[own]), (nei, pf & porous[nei])):
    np.add.at(num_, cell[m], afree[m] * magS[:nIn][m])
    np.add.at(den_, cell[m], magS[:nIn][m])
aS[porous] = np.where(den_[porous] > 0, num_[porous] / np.maximum(den_[porous], 1e-300), 0)

def normals(theta_deg):
    """nHatf (internal, {patch: values}) and the curvature K, as calculateK() with change H"""
    # Gauss linear cell gradient (l. 226)
    g = np.zeros((nC, 3))
    af = 0.5 * (aS[own] + aS[nei])
    np.add.at(g, own, af[:, None] * Sf[:nIn]); np.add.at(g, nei, -af[:, None] * Sf[:nIn])
    for n, s, k in patches:
        np.add.at(g, own_all[s:s + k], aB[n][:, None] * Sf[s:s + k])
    g /= V[:, None]
    # face gradient (l. 229): linear inside; on porous/free faces the free cell's gradient [H] (l. 235-242)
    gf = 0.5 * (g[own] + g[nei])
    gfree = np.where(porous[own][:, None], g[nei], g[own])
    gf = np.where(pf[:, None], gfree, gf)
    # patch faces: the boundary value of the cell gradient (Gauss grad corrects its normal part to the patch snGrad)
    gB = {}
    for n, s, k in patches:
        c = own_all[s:s + k]
        nf = Sf[s:s + k] / magS[s:s + k, None]
        dc = 1 / np.abs(((Cf[s:s + k] - C[c]) * nf).sum(axis=1))
        sn = (aB[n] - aS[c]) * dc
        gB[n] = g[c] + nf * (sn - (g[c] * nf).sum(axis=1))[:, None]
    unit = lambda v: v / (np.linalg.norm(v, axis=1)[:, None] + deltaN)
    nh = unit(gf)                                                                 # l. 245
    # contact angle on porous/free faces [H] (l. 252-266): rotate the normal in the plane (wall normal, normal)
    # until it makes the angle theta with the wall normal (pointing into the porous cell)
    th = np.radians(theta_deg)
    nW = np.where(porous[nei], 1., -1.)[:, None] * Sf[:nIn] / magS[:nIn, None]
    a12 = np.clip((nh * nW).sum(axis=1), -1, 1)
    b2 = np.cos(np.arccos(a12) - th)
    det = np.maximum(1 - a12**2, 1e-12)
    nCA = unit(((np.cos(th) - a12 * b2) / det)[:, None] * nW + ((b2 - a12 * np.cos(th)) / det)[:, None] * nh)
    nh_ca = np.where(pf[:, None], nCA, nh)
    nHf = (nh_ca * Sf[:nIn]).sum(axis=1)                                          # l. 272
    nHfB = {n: (unit(gB[n]) * Sf[s:s + k]).sum(axis=1) for n, s, k in patches}   # no contact-angle patches here
    # curvature K = -div(nHatf) (l. 275)
    d = np.zeros(nC); np.add.at(d, own, nHf); np.add.at(d, nei, -nHf)
    for n, s, k in patches:
        np.add.at(d, own_all[s:s + k], nHfB[n])
    return nHf, nHfB, -d / V, nh, a12

nHf, nHfB, K, nh_before, a12 = normals(theta0)
free = ~porous
print(f"\n2. Normal and curvature rebuilt from alpha (write {t}):")
print(f"   nHatf, internal faces: largest |difference| / |S| = {np.abs(nHf - nHatf_solver).max() / magS[:nIn].max():.1e}; "
      f"patch faces: {max(np.abs(nHfB[n] - nHatfB_solver[n]).max() for n, s, k in patches) / magS.max():.1e}")
print(f"   curvature K, free cells: largest |difference| = {np.abs(K - K_solver)[free].max():.1e} 1/m "
      f"(largest |K| {np.abs(K_solver[free]).max():.3g} 1/m); porous cells: {np.abs(K - K_solver)[porous].max():.1e}")
print("   (K in porous cells is not used: the force is applied on free/free faces only, section 5)")

# --- 3. the contact angle at the yarn surface ------------------------------------------------------------------
inter = lambda c: (al[c] > 0.01) & (al[c] < 0.99)
fcell = np.where(porous[own], nei, own)                   # free cell of each face (meaningful on pf faces)
j = np.flatnonzero(pf & inter(fcell))
print(f"\n3. Contact angle on the {pf.sum()} yarn-surface faces; at the meniscus (free cell with 0.01 < alpha < 0.99): {len(j)} faces")
print("   face   free cell  x col  alpha   angle of the normal with the wall normal: before -> after")
for f in j[np.argsort(fcell[j])][:10]:
    print(f"   {f:5d}  {fcell[f]:8d}  {x_col(fcell[f]):5d}  {al[fcell[f]]:.3f}   "
          f"{np.degrees(np.arccos(a12[f])):6.1f} -> {theta0:.1f} deg")

# --- 4. one row along the gap ----------------------------------------------------------------------------------
row = [c for c in range(nC) if int(round(C[c, 2] / 2e-5 - 0.5)) == a.row]
row = sorted(row, key=lambda c: C[c, 0])[:12]
print(f"\n4. Row {a.row} along the gap (cells at x = 10, 30, ... um):")
print("   x col  alpha    K [1/m]     sigma K [Pa]   p [Pa]")
for c in row:
    print(f"   {x_col(c):5d}  {al[c]:.4f}  {K_solver[c]:10.4g}  {sigma * K_solver[c]:10.4g}   {p[c]:10.5g}")
wat = [c for c in row if al[c] > 0.99]
air = [c for c in row if al[c] < 0.01]
if wat and air:
    i0, i1 = row.index(wat[-1]), row.index(air[0])
    csf = sum(-sigma * 0.5 * (K_solver[row[i]] + K_solver[row[i + 1]]) * (al[row[i + 1]] - al[row[i]]) for i in range(i0, i1))
    print(f"   pressure jump across the meniscus: p (last water cell, x col {x_col(wat[-1])}) - p (first air cell, "
          f"x col {x_col(air[0])}) = {p[wat[-1]] - p[air[0]]:.1f} Pa")
    print(f"   what surface tension alone gives along this row (sum of -sigma K_f * jump of alpha): {csf:.1f} Pa;  "
          f"Laplace: {-2 * sigma * np.cos(np.radians(theta0)) / w_gap:.0f} Pa (the water is below the air)")

# --- 5. the pull of the meniscus -------------------------------------------------------------------------------
# Force of surface tension on the face (pEqn.H:38, interfaceProperties::surfaceTensionForce): sigma K_f snGrad(alpha),
# on free/free faces only. Its x-component summed over the gap: sum over x-faces of sigma K_f (alpha_N - alpha_P) |S|.
xf = ff & (np.abs(Sf[:nIn, 0]) > 0.5 * magS[:nIn])

def pull(Kc):
    Kf = 0.5 * (Kc[own] + Kc[nei])
    return np.sum((sigma * Kf * (al[nei] - al[own]) * magS[:nIn])[xf]) / depth

print(f"\n5. Pull of the meniscus = x-force of surface tension on the water, summed over the gap, per unit depth:")
print(f"   solver's curvature, theta {theta0:g}: {pull(K_solver):.4f} N/m   (2 sigma cos(theta) = "
      f"{2 * sigma * np.cos(np.radians(theta0)):.4f}; sign: + pulls the water towards +x, out of the bath)")
print("   same alpha field, curvature recomputed with another contact angle at the yarn surface:")
for th in (0, 30, 60, 90, 120):
    print(f"     theta {th:3d} deg: pull {pull(normals(th)[2]):+.4f} N/m   (2 sigma cos(theta) = {2 * sigma * np.cos(np.radians(th)):+.4f})")

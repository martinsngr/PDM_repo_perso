"""Step 3: the cell and face labels and the face permeability, recomputed by hand on the bench.

    ../.venv/bin/python step3_labels.py [--case bench] [--face 1404]

Everything here is computed once at start-up (createPorousMediaFields.H) from eps and K, which do not change.
Printed:
  1. Solid of the cells from eps (l. 99-120), against the written Solid;
  2. Solidf = interpolate(Solid) before and after the clip of binarySolidf.H [E], and porousFace (porousFace.H [G]),
     with the count of each face kind against the log line 'porousFreeDarcyFaces: ...';
  3. the face permeability k0f: linear interpolate(k0) (l. 35) and the harmonic value of the porous/free faces
     (l. 212 [G]), per face kind;
  4. the Darcy number Da = k0f deltaCoeffs^2 and the Darcy faces (l. 253-288 [B]), internal and boundary, against
     the log line 'Darcy faces ...'; the boundary factor 0.25 on and off;
  5. DarcyCell (l. 345-373 [F]): porous cells whose faces are all Darcy faces;
  6. one face (--face, default 1404 of steps 0-1) in full, and what the original solver used there after its
     first step (Solidf 0.5, linear k0f, the free cell's Van Genuchten pc) [E].
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--face", type=int, default=1404, help="an internal face to show in full (default 1404)")
a = ap.parse_args()

mesh = read_mesh(a.case)
own_all, nei, C, Cf, Sf = mesh["owner"], mesh["neighbour"], mesh["C"], mesh["Cf"], mesh["Sf"]
nIn, nCells = mesh["nInternalFaces"], mesh["nCells"]
own = own_all[:nIn]                                  # owners of the internal faces
small = 1e-15                                        # OpenFOAM's 'small' (double precision)

# coefficients from transportProperties (comments removed)
tp = re.sub(r"//[^\n]*", "", open(f"{a.case}/constant/transportProperties").read())
num = lambda key: float(re.search(rf"\b{key}\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))
maxDa = num("darcyFaceMaxDa")
G = re.search(r"\bporousFreeDarcyFaces\s+(\w+)\s*;", tp).group(1) in ("on", "yes", "true", "1")

# the latest write (eps, K and Solid are the same in every write)
t = max((d for d in os.listdir(a.case) if re.fullmatch(r"[0-9.e+-]+", d)), key=float)
eps, eps_b = read_field(f"{a.case}/{t}/eps")
K, K_b = read_field(f"{a.case}/{t}/K")
Solid_w, Solid_wb = read_field(f"{a.case}/{t}/Solid")

# patches that have faces in the finite-volume sense ('empty' patches have none: 2D front and back)
patches = {n: (typ, s, k) for n, (typ, s, k) in mesh["patches"].items() if typ != "empty"}

def bval(field_b, name, internal):
    """boundary values of a vol field on a patch; a patch that writes no value (zeroGradient) takes the value
    of the cell next to it"""
    typ, s, k = patches[name]
    v = field_b.get(name)
    return np.asarray(v, float) if v is not None and np.size(v) == k else internal[own_all[s:s + k]]

print(f"case {a.case}, write {t}: {nCells} cells, {nIn} internal faces, "
      + ", ".join(f"{n} {k} ({typ})" for n, (typ, s, k) in patches.items()))
print(f"transportProperties: porousFreeDarcyFaces {'on' if G else 'off'}, darcyFaceMaxDa {maxDa}")

# --- 1. Solid of the cells ---------------------------------------------------------------------------------
print("\n1. Solid = 0 where eps > 0.99 (free), 1 otherwise (porous)   createPorousMediaFields.H:99-120")
Solid = np.where(eps > 0.99, 0.0, 1.0)
print(f"   {int(Solid.sum())} porous cells, {int(nCells - Solid.sum())} free cells; "
      f"equal to the written Solid: {np.array_equal(Solid, Solid_w)}")
Solid_b = {}
for n in patches:
    Solid_b[n] = np.where(bval(eps_b, n, eps) > 0.99, 0.0, 1.0)
    print(f"   patch {n:7s}: Solid = 1 on {int(Solid_b[n].sum()):3d} of {len(Solid_b[n])} faces "
          f"(from the boundary value of eps)")

# --- 2. Solidf and porousFace ------------------------------------------------------------------------------
# uniform mesh: interpolation weight w = 0.5 on every internal face (w = d_N/(d_P + d_N))
dP = np.linalg.norm(Cf[:nIn] - C[own], axis=1)
dN = np.linalg.norm(Cf[:nIn] - C[nei], axis=1)
w = dN / (dP + dN)
Solidf_raw = w * Solid[own] + (1 - w) * Solid[nei]            # fvc::interpolate(Solid), l. 122
Solidf = np.where(Solidf_raw < 1, 0.0, 1.0)                    # binarySolidf.H [E]
porousFace = np.where(Solidf_raw > (small if G else 1 - small), 1.0, 0.0)   # porousFace.H [G]

kind = np.full(nIn, "free/free     ", dtype=object)
kind[(Solid[own] == 1) & (Solid[nei] == 1)] = "porous/porous "
kind[Solid[own] != Solid[nei]] = "porous/free   "
kinds = ["free/free     ", "porous/porous ", "porous/free   "]
print(f"\n2. Face labels (internal faces), w = {w.min():.6g} to {w.max():.6g}")
print("   kind            count   interpolate(Solid)   Solidf after the clip [E]   porousFace [G]")
vals = lambda x: " ".join(f"{v:g}" for v in np.unique(np.round(x, 12)))   # rounded: w = 0.5 +- round-off
for k in kinds:
    m = kind == k
    print(f"   {k} {m.sum():6d}   {vals(Solidf_raw[m]):20s} {vals(Solidf[m]):27s} {vals(porousFace[m])}")
nPF = int(((porousFace > 0.5) & (Solidf < 0.5)).sum())
print(f"   porous/free faces = porousFace 1 and Solidf 0: {nPF}")
log = open(f"{a.case}/log.steps").read() if os.path.exists(f"{a.case}/log.steps") else ""
for key in ("porousFreeDarcyFaces: ", "Darcy faces ("):
    line = next((l for l in log.splitlines() if l.startswith(key)), None)
    if line:
        print(f"   log: {line}")
        break

# --- 3. face permeability k0f ------------------------------------------------------------------------------
print("\n3. Face permeability k0f [m^2]")
k0f_lin = w * K[own] + (1 - w) * K[nei]                         # interpolate(k0, "k0"): scheme 'linear', l. 35
k0f_harm = 1 / (w / K[own] + (1 - w) / K[nei])                  # l. 212 [G]
k0f = np.where((porousFace > 0.5) & (Solidf < 0.5), k0f_harm, k0f_lin) if G else k0f_lin
print("   kind            linear (l. 35)          harmonic (l. 212)       used by the solver")
for k in kinds:
    m = kind == k
    rng = lambda x: " ".join(f"{v:.4g}" for v in np.unique(np.round(x[m] / x[m].max(), 12)) * x[m].max())
    print(f"   {k} {rng(k0f_lin):22s}  {rng(k0f_harm):22s}  {rng(k0f)}")
print("   (harmonic of two equal values = the value: only the porous/free faces change)")

# --- 4. Darcy number and Darcy faces ------------------------------------------------------------------------
# deltaCoeffs = 1/|d|, d = vector between the cell centres (internal), cell centre to face centre (boundary)
dc = 1 / np.linalg.norm(C[nei] - C[own], axis=1)
Da = k0f * dc**2
DarcyFace = np.where((porousFace > 1 - small) & (Da < maxDa), 1.0, 0.0)
print(f"\n4. Darcy number Da = k0f * deltaCoeffs^2 and Darcy faces (porousFace = 1 and Da < {maxDa})  l. 253-288")
print("   kind            Da (internal)          Darcy faces")
for k in kinds:
    m = kind == k
    print(f"   {k} {Da[m].min():<22.6g} {int(DarcyFace[m].sum())} of {m.sum()}")
print(f"   internal: {int(DarcyFace.sum())} of {nIn} Darcy faces")
nb = nbD = nbD_nof = 0
DarcyFace_b = {}
print("   boundary (non-coupled: deltaCoeffs = 1/(cell centre to face) = 2/dx; factor f = 0.25 [B fix]):")
for n, (typ, s, k) in patches.items():
    pf_b = Solid_b[n]                                            # porousFace on a non-coupled patch = Solid_b
    K_bn = bval(K_b, n, K)                                       # k0f on the patch = boundary value of K
    dc_b = 1 / np.linalg.norm(Cf[s:s + k] - C[own_all[s:s + k]], axis=1)
    Da_b = K_bn * dc_b**2
    D = np.where((pf_b > 1 - small) & (0.25 * Da_b < maxDa), 1.0, 0.0)
    D_nof = np.where((pf_b > 1 - small) & (Da_b < maxDa), 1.0, 0.0)
    DarcyFace_b[n] = D
    nb += k; nbD += int(D.sum()); nbD_nof += int(D_nof.sum())
    if pf_b.sum():
        Dap = Da_b[pf_b > 0.5]
        print(f"     {n:7s} porous faces {int(pf_b.sum()):3d}: Da {Dap.max():.17g}, "
              f"f*Da {0.25 * Dap.max():.4g} -> {int(D.sum())} Darcy faces (without f: {int(D_nof.sum())})")
    else:
        print(f"     {n:7s} no porous face")
print(f"   boundary: {nbD} of {nb} Darcy faces (without the factor 0.25: {nbD_nof})")
line = next((l for l in log.splitlines() if l.startswith("Darcy faces (")), None)
if line:
    print(f"   log: {line}")

# --- 5. DarcyCell ------------------------------------------------------------------------------------------
print("\n5. DarcyCell: start from Solid, set 0 in both cells of every non-Darcy face   l. 345-373")
U_b = read_field(f"{a.case}/{t}/U")[1]
utype = dict(re.findall(r"\n    (\S+)\s*\n    \{\s*\n\s*type\s+(\S+);",
                        open(f"{a.case}/{t}/U").read().split("boundaryField", 1)[1]))
# fixesValue() is true for fixedValue and for the mixed types (directionMixed, mixed, inletOutlet, ...)
fixes = {"fixedValue", "noSlip", "pressureInletOutletVelocity", "inletOutlet", "pressureInletVelocity",
         "flowRateInletVelocity", "movingWallVelocity"}           # the types of our cases
DarcyCell = Solid.copy()
bad = DarcyFace < 0.5
DarcyCell[own[bad]] = 0
DarcyCell[nei[bad]] = 0
print(f"   after the internal faces: {int(DarcyCell.sum())} of {int(Solid.sum())} porous cells")
for n, (typ, s, k) in patches.items():
    ut = utype.get(n, "?")
    skip = ut in fixes
    note = "U fixes its value (fixesValue() true): skipped" if skip else "checked"
    if not skip:
        DarcyCell[own_all[s:s + k][DarcyFace_b[n] < 0.5]] = 0
    print(f"     {n:7s} U {ut:28s} {note}")
print(f"   DarcyCell = 1 in {int(DarcyCell.sum())} cells")

# --- 6. one face in full, and the original solver ------------------------------------------------------------
f = a.face
P, N = own[f], nei[f]
print(f"\n6. Face {f}: owner {P} (eps {eps[P]:g}, K {K[P]:g}), neighbour {N} (eps {eps[N]:g}, K {K[N]:g}), "
      f"centre {Cf[f] * 1e3} mm")
print(f"   interpolate(Solid) {Solidf_raw[f]:g} -> Solidf {Solidf[f]:g}, porousFace {porousFace[f]:g}, "
      f"kind {kind[f].strip()}")
print(f"   k0f: linear {k0f_lin[f]:.6g}, harmonic {k0f_harm[f]:.6g}, used {k0f[f]:.6g} m^2; "
      f"Da {Da[f]:.6g}; DarcyFace {DarcyFace[f]:g}")
if kind[f].startswith("porous/free"):
    # the original after its first step: Solidf = interpolate(Solid) unclipped (0.5), k0f linear, and the
    # Van Genuchten pc of the free cell (no pc = 0 in free cells without G)
    pc0, m = num("pc0"), num("m")
    Smax = num("alpha.wettingmaxpc") if re.search(r"\balpha.wettingmaxpc\b", tp) else 0.999
    alpha, _ = read_field(f"{a.case}/{t}/alpha.wetting")
    free = N if Solid[N] == 0 else P
    for al in (alpha[free], 0.002, 0.0):
        Se = np.clip(al / Smax, 1e-4, 1 - 1e-4)
        pc = pc0 * (Se**(-1 / m) - 1)**(1 - m)
        print(f"   original, free cell {free} at alpha {al:.4g}: Van Genuchten pc {pc:.4g} Pa (ours: 0)")
    print(f"   original after its first step: Solidf 0.5 (porous terms at half weight), "
          f"k0f {k0f_lin[f]:.4g} m^2 = {k0f_lin[f] / k0f_harm[f]:.3g} x ours")

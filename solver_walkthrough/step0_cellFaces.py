"""Step 0: how OpenFOAM stores a cell, its faces and the face fluxes, on one cell of the bench.

    ../.venv/bin/python step0_cellFaces.py [--case bench] [--time T] [--cell N]

Prints, for one cell C (default: the free cell of the gap row next to the lower wall whose alpha is
closest to 0.5, i.e. where the meniscus touches the wall):
  - its centre, volume, porosity and alpha;
  - each of its faces: internal (neighbour cell F) or boundary (patch), the sign s (+1 if C is the owner,
    -1 if it is the neighbour), the outward area vector s*Sf, the stored flux phi and the outflow s*phi;
  - the sum of the outflows (continuity: about 0 for an incompressible flow);
  - for one internal face: the interpolation weight w, the deltaCoeff 1/|d_CF|, and by hand
    interpolate(alpha) and snGrad(alpha), the two face operators used everywhere in the solver.
"""
import argparse
import os
import numpy as np
from foam import read_mesh, read_field, step_writes

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--time", default=None, help="time folder (default: the second single-step write)")
ap.add_argument("--cell", type=int, default=None)
a = ap.parse_args()

m = read_mesh(a.case)
t = a.time or step_writes(a.case)[1]
alpha, _ = read_field(f"{a.case}/{t}/alpha.wetting")
eps, _ = read_field(f"{a.case}/{t}/eps")
phi, phiB = read_field(f"{a.case}/{t}/phi")
C, V, Sf, Cf = m["C"], m["V"], m["Sf"], m["Cf"]
own, nei, nIn = m["owner"], m["neighbour"], m["nInternalFaces"]

c = a.cell
if c is None:   # free cell in the first gap row above the lower wall (z 0.16-0.18 mm), alpha closest to 0.5
    row = np.where((eps > 0.99) & (C[:, 2] > 0.16e-3) & (C[:, 2] < 0.18e-3) & (C[:, 0] < 1.94e-3))[0]
    c = row[np.argmin(abs(alpha[row] - 0.5))]

kind = lambda i: "porous" if eps[i] <= 0.99 else "free"
print(f"time {t}")
print(f"cell C = {c}: centre ({C[c, 0]*1e3:.3f}, {C[c, 1]*1e3:.3f}, {C[c, 2]*1e3:.3f}) mm, "
      f"V = {V[c]:.4e} m3, {kind(c)} (eps {eps[c]:g}), alpha = {alpha[c]:.6f}")
print()

# the faces of C: internal faces where C is owner or neighbour, boundary faces where C is owner
faces = [f for f in range(len(m["faces"])) if own[f] == c or (f < nIn and nei[f] == c)]
print(f"{'face':>6} {'type':<28} {'s':>3} {'outward area vector s*Sf [m2]':>36} {'phi [m3/s]':>12} {'s*phi':>12}")
total, gross = 0.0, 0.0
for f in faces:
    s = 1 if own[f] == c else -1
    if f < nIn:
        F = nei[f] if s == 1 else own[f]
        what, flux = f"internal, F = {F} ({kind(F)})", phi[f]
    else:
        name = next(p for p, (ty, start, n) in m["patches"].items() if start <= f < start + n)
        ty, start, n = m["patches"][name]
        val = phiB.get(name)
        if ty == "empty" or val is None:
            what, flux = f"{name} (empty: 2D)", 0.0
        else:
            what, flux = f"patch {name}", float(np.broadcast_to(val, (n,))[f - start])
    out = s * Sf[f]
    print(f"{f:>6} {what:<28} {s:>+3d} ({out[0]:+.1e}, {out[1]:+.1e}, {out[2]:+.1e}) {flux:>12.4e} {s*flux:>12.4e}")
    total += s * flux
    gross += abs(flux)
print(f"\nsum of the outflows s*phi = {total:.3e} m3/s   (sum of |phi| = {gross:.3e}: "
      f"relative {abs(total)/max(gross, 1e-300):.1e})")

# one internal face of C, in OpenFOAM's (P = owner, N = neighbour) and Moukalled's (C, F) notation
f = next(f for f in faces if f < nIn)
P, N = own[f], nei[f]
w = abs(Sf[f] @ (C[N] - Cf[f])) / (abs(Sf[f] @ (Cf[f] - C[P])) + abs(Sf[f] @ (C[N] - Cf[f])))
dc = 1 / np.linalg.norm(C[N] - C[P])
print(f"\nface {f}: owner P = {P}, neighbour N = {N}, |Sf| = {np.linalg.norm(Sf[f]):.4e} m2")
print(f"  weight w = {w:.6f} (OpenFOAM mesh.weights(), weight of the owner P; Moukalled g_f = 1 - w), deltaCoeff = 1/|d_PN| = {dc:.6e} 1/m")
print(f"  interpolate(alpha) = w*alpha_P + (1-w)*alpha_N = {w*alpha[P] + (1-w)*alpha[N]:.6f}"
      f"   (alpha_P {alpha[P]:.6f}, alpha_N {alpha[N]:.6f})")
print(f"  snGrad(alpha) = (alpha_N - alpha_P)*deltaCoeff = {(alpha[N] - alpha[P])*dc:.6e} 1/m")

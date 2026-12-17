"""Step 2: one time step of the solver, checked by hand on the single-step writes of the bench.

    ../.venv/bin/python step2_timeLoop.py [--case bench] [--step 3]

--step k is the k-th single step after the restart at 0.2 ms (1, 2 or 3; default 3). Printed:
  0. the log lines of that step, with the line of code that prints each;
  1. the time step: Courant numbers from phi and alpha of the previous step, the dSmax limit of coatsTimeStep,
     and the new deltaT by the formula of setDeltaT.H, against the log and <t>/uniform/time;
  2. the alpha update: explicit Euler with the porosity, alpha_new = alpha_old - dt/(eps V) sum_f s_f alphaPhi_f,
     with the alphaPhi0.wetting written in the new folder, in every cell;
  3. which phi the alpha flux was built from: free faces between two cells full of water (alpha = 1 exactly) carry
     alphaPhi = phi of the previous step, not the phi of the same folder;
  4. continuity of the new phi in every cell, against the 'time step continuity errors' line of the log;
  5. the first step after the restart: kr from the owner cell (phiWettingUp = 0 at start-up).
"""
import argparse
import os
import re
import numpy as np
from foam import read_mesh, read_field, step_writes, deltaT

ap = argparse.ArgumentParser()
ap.add_argument("--case", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"),
                help="case folder (default: bench/ next to this script)")
ap.add_argument("--step", type=int, default=3, help="which single step after the restart (1, 2, 3)")
a = ap.parse_args()

mesh = read_mesh(a.case)
own, nei, V, nIn = mesh["owner"], mesh["neighbour"], mesh["V"], mesh["nInternalFaces"]
nCells, nFaces = mesh["nCells"], len(mesh["owner"])
restart = "0.0002"                                   # the 6-digit write the single steps start from
ts = [restart] + step_writes(a.case)                 # ts[k] = the folder written by single step k
k = a.step
t_old, t_new = ts[k - 1], ts[k]

def vol(t, name):
    return read_field(f"{a.case}/{t}/{name}")[0]

def surf(t, name):
    """a surface field on all faces (internal, then the patches in order); 0 on patches that write no value"""
    internal, boundary = read_field(f"{a.case}/{t}/{name}")
    full = np.zeros(nFaces)
    full[:nIn] = internal
    for pname, (typ, start, n) in mesh["patches"].items():
        b = boundary.get(pname)
        if b is not None and np.size(b) == n:
            full[start:start + n] = b
    return full

def outflow_sum(F):
    """sum over the faces of each cell of s_f F_f (s_f = +1 for the owner, -1 for the neighbour)"""
    s = np.zeros(nCells)
    np.add.at(s, own, F)
    np.add.at(s, nei, -F[:nIn])
    return s

def sum_abs(F):
    s = np.zeros(nCells)
    np.add.at(s, own, abs(F))
    np.add.at(s, nei, abs(F[:nIn]))
    return s

eps = vol(t_new, "eps")
porous = eps <= 0.99

# --- 0. the log of this step -------------------------------------------------------------------------
# A block starts with the Coats line (coatsTimeStep runs in pimple.run(), before the step) and ends with
# ExecutionTime. Block k belongs to single step k.
log = open(f"{a.case}/log.steps").read().splitlines()
starts = [i for i, l in enumerate(log) if l.startswith("Coats CFL")]
block = log[starts[k - 1]:starts[k]]
where = [
    ("Coats CFL", "function object coatsTimeStep, from pimple.run(runTime)   hybridPorousInterFoam.C:81"),
    ("Courant Number", "CourantNo.H                                              hybridPorousInterFoam.C:91"),
    ("Interface Courant", "alphaCourantNo.H                                         hybridPorousInterFoam.C:92"),
    ("deltaT =", "setDeltaT.H                                              hybridPorousInterFoam.C:93"),
    ("Time =", "after runTime++                                          hybridPorousInterFoam.C:98"),
    ("MULES:", "MULES::explicitSolve                                     alphaEqn.H:329"),
    ("Phase-1", "end of the alpha equation                                alphaEqn.H:382"),
    ("Selecting relativePermeability", "kr model, rebuilt at every call                          updateVariables.H:2"),
    ("Selecting capillarity", "pc model, rebuilt at every call                          updateVariables.H:89"),
    ("GAMG:", "pressure solve                                           pEqn.H:100"),
    ("time step continuity", "continuityErrs.H                                         pEqn.H:145"),
    ("ExecutionTime", "end of the step, after runTime.write()                   hybridPorousInterFoam.C:163"),
]
print(f"=== 0. log of single step {k}: {t_old} -> {t_new}")
for line in block:
    if not line.strip():
        continue
    tag = next((w for key, w in where if line.startswith(key)), "")
    short = line if len(line) <= 70 else line[:67] + "..."
    print(f"  {short:<70} | {tag}")
coats = block[0]
log_Co = [float(x) for x in re.findall(r"Courant Number mean: (\S+) max: (\S+)", "\n".join(block))[0]]
log_aCo = float(re.search(r"Interface Courant Number mean: \S+ max: (\S+)", "\n".join(block)).group(1))
log_cont = re.findall(r"sum local = (\S+), global = (\S+),", "\n".join(block))[-1]

# --- 1. the time step ---------------------------------------------------------------------------------
cd = open(f"{a.case}/system/controlDict").read()
num = lambda key: float(re.search(rf"^{key}\s+(\S+);", cd, re.M).group(1))
maxCo, maxAlphaCo, dSmax = num("maxCo"), num("maxAlphaCo"), num("dSmax")
dt_old, dt_new = deltaT(a.case, t_old), deltaT(a.case, t_new)
phi_old, alpha_old = surf(t_old, "phi"), vol(t_old, "alpha.wetting")
sphi = sum_abs(phi_old)
Co = 0.5 * (sphi / V).max() * dt_old
Co_mean = 0.5 * sphi.sum() / V.sum() * dt_old
near = (alpha_old >= 0.01) & (alpha_old <= 0.99)        # mixture.nearInterface(): free AND porous cells
aCo = 0.5 * (near * sphi / V).max() * dt_old
maxDeltaT = float(re.search(r"maxDeltaT = (\S+)", coats).group(1))
f = min(maxCo / (Co + 1e-15), maxAlphaCo / (aCo + 1e-15))
fact = min(min(f, 1 + 0.1 * f), 1.2)
dt_formula = min(fact * dt_old, maxDeltaT)
print(f"\n=== 1. time step of single step {k} (fields of {t_old}, the previous dt {dt_old:.6e} s)")
print(f"  Courant (all cells)       mean {Co_mean:.10e}  max {Co:.10e}   log: {log_Co[0]:.10e} {log_Co[1]:.10e}")
print(f"  Courant (0.01<=alpha<=0.99) max {aCo:.10e}   log: {log_aCo:.10e}   "
      f"({near.sum()} cells, of them {np.sum(near & porous)} porous)")
print(f"  factor min(maxCo/Co, maxAlphaCo/Co_alpha) = {f:.4g} -> min(f, 1 + 0.1 f, 1.2) = {fact:.4g}")
print(f"  maxDeltaT from coatsTimeStep (log): {maxDeltaT:.10e}")
print(f"  dt = min({fact:.4g} x {dt_old:.6e}, {maxDeltaT:.6e}) = {dt_formula:.10e}"
      f"   uniform/time: {dt_new:.10e}   {'limited by maxDeltaT' if maxDeltaT < fact * dt_old else 'limited by the x1.2 growth'}")
if k == 1:
    print("  (step 1: phi of 0.2 ms is written with 6 digits, and the start-up pcorr solve, initCorrectPhi.H, changes"
          " it: the Courant numbers match the log to 4 digits only)")
if k >= 2:
    a_prev = vol(ts[k - 2], "alpha.wetting")
    dSdt = (abs(alpha_old - a_prev) / dt_old)[porous].max()
    log_dtdS = float(re.search(r"dtdS = (\S+)", coats).group(1))
    note = "  (alpha of 0.2 ms has 6 digits)" if ts[k - 2] == restart else ""
    print(f"  dSmax limit: max over porous cells |alpha({t_old}) - alpha({ts[k-2]})| / dt = {dSdt:.6e} 1/s"
          f" -> dSmax/that = {dSmax / dSdt:.6e} s   log dtdS: {log_dtdS:.6e}{note}")
else:
    print("  dSmax limit: off in the first step after a start or restart (alpha.oldTime() = alpha: dtdS "
          + re.search(r"dtdS = (\S+)", coats).group(1) + " in the log)")

# --- 2. the alpha update ------------------------------------------------------------------------------
alpha_new = vol(t_new, "alpha.wetting")
aphi = surf(t_new, "alphaPhi0.wetting")
pred = alpha_old - dt_new * outflow_sum(aphi) / (eps * V)
err = abs(pred - alpha_new)
print(f"\n=== 2. alpha update, explicit Euler: alpha_new = alpha_old - dt/(eps V) sum_f s_f alphaPhi_f")
print(f"  all {nCells} cells: max |formula - written alpha| = {err.max():.2e}   (max |alpha change| {abs(alpha_new - alpha_old).max():.2e})")
for c in [805, int(np.argmax(np.where(porous, abs(alpha_new - alpha_old), 0)))]:
    print(f"  cell {c:4d} ({'porous' if porous[c] else 'free'}, eps {eps[c]:.2g}): alpha_old {alpha_old[c]:.15f}"
          f"  sum s_f alphaPhi {outflow_sum(aphi)[c]:+.6e} m3/s  formula {pred[c]:.15f}  written {alpha_new[c]:.15f}")

# --- 3. which phi is inside the alpha flux ------------------------------------------------------------
phi_new = surf(t_new, "phi")
free_f = (eps[own[:nIn]] > 0.99) & (eps[nei] > 0.99)
water_f = np.where(free_f & (alpha_old[own[:nIn]] == 1) & (alpha_old[nei] == 1))[0]
print(f"\n=== 3. free faces between two cells with alpha = 1 at {t_old}: {len(water_f)} faces")
if len(water_f):
    print(f"  max |alphaPhi({t_new}) - phi({t_old})| = {abs(aphi[water_f] - phi_old[water_f]).max():.2e}")
    print(f"  max |alphaPhi({t_new}) - phi({t_new})| = {abs(aphi[water_f] - phi_new[water_f]).max():.2e}"
          f"   (max |phi| on them {abs(phi_old[water_f]).max():.2e} m3/s)")
    print("  -> the alpha flux of a step is built from the phi of the end of the previous step")
    if k == 1:
        print("  (step 1: phi of 0.2 ms has 6 digits and was changed by the start-up pcorr solve: use --step 2 or 3)")

# --- 4. continuity ------------------------------------------------------------------------------------
div = outflow_sum(phi_new) / V
print(f"\n=== 4. continuity of phi({t_new}): (1/V) sum_f s_f F_f in every cell")
print(f"  sum local = dt * (volume mean of |div|) = {dt_new * np.sum(abs(div) * V) / V.sum():.10e}   log: {log_cont[0]}")
print(f"  global    = dt * (volume mean of div)   = {dt_new * np.sum(div * V) / V.sum():.10e}   log: {log_cont[1]}")
print(f"  largest |sum_f s_f F_f| in a cell: {abs(div * V).max():.2e} m3/s, against the largest sum_f |F_f| "
      f"{sum_abs(phi_new).max():.2e}")

# --- 5. the first step after the restart --------------------------------------------------------------
tp = re.sub(r"//[^\n]*", "", open(f"{a.case}/constant/transportProperties").read())
tpnum = lambda key: float(re.search(rf"\b{key}\b[^;]*?([-0-9.e+]+)\s*;", tp).group(1))
n_bc, Smax = tpnum("n"), tpnum("alpha.wettingmax")
kr_w = lambda S: np.clip(S / Smax, 1e-4, 1 - 1e-4) ** n_bc
print(f"\n=== 5. the steps around the restart (writes {', '.join(ts)})")
print(f"  {'step':>4} {'dt [s]':>12} {'max porous |dalpha|':>20} {'cell':>5}")
for j in range(1, len(ts)):
    d = abs(vol(ts[j], "alpha.wetting") - vol(ts[j - 1], "alpha.wetting"))
    c = int(np.argmax(np.where(porous, d, 0)))
    print(f"  {j:4d} {deltaT(a.case, ts[j]):12.4e} {d[c]:20.3e} {c:5d}")
# the yarn-surface face of the cell that jumped in step 1
a0, a1 = vol(ts[0], "alpha.wetting"), vol(ts[1], "alpha.wetting")
c = int(np.argmax(np.where(porous, abs(a1 - a0), 0)))
faces = np.where(((own[:nIn] == c) & ~porous[nei]) | ((nei == c) & ~porous[own[:nIn]]))[0]
for fi in faces:
    o, n = own[fi], nei[fi]
    print(f"  face {fi} (owner {o} {'porous' if porous[o] else 'free'}, neighbour {n} "
          f"{'porous' if porous[n] else 'free'}): alphaPhi0 in each write")
    for t in ts:
        print(f"    {t:>18}  {surf(t, 'alphaPhi0.wetting')[fi]:+.4e} m3/s")
    up = n if surf(ts[0], "alphaPhi0.wetting")[fi] < 0 else o
    print(f"  at {ts[0]}: water kr of the owner {o} (alpha {a0[o]:.4f}) {kr_w(a0[o]):.4e}, of the upstream cell {up} "
          f"(alpha {a0[up]:.4f}) {kr_w(a0[up]):.4e}, ratio {kr_w(a0[o]) / kr_w(a0[up]):.0f}")
    r = surf(ts[1], "alphaPhi0.wetting")[fi] / surf(ts[0], "alphaPhi0.wetting")[fi]
    print(f"  flux of step 1 / flux of the last step before the restart (fields one step earlier): {r:.0f}")

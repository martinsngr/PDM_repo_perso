"""Step 1: what interface compression does, on a 1D toy (not the solver).

    ../.venv/bin/python step1_compression.py [--C 1] [--steps 250] [--courant 0.2]

A row of 100 free cells. Water fills the first 20, the rest is air. The flow goes to the right at a uniform
speed, and water keeps entering at the left. Courant number Co = |v| dt / dx (the fraction of a cell the fluid
crosses in one step). Each step updates every cell with the explicit balance of step 0:

    alpha_C(new) = alpha_C + Co * (alpha_f,left - alpha_f,right)

The face value alpha_f is
  - upwind:              alpha_f = alpha of the upstream cell
  - upwind + compression: alpha_f = alpha_upwind + C * a(1 - a) * sign(alpha_N - alpha_P),  a = (alpha_P + alpha_N)/2
    i.e. the solver's interfaceCompression (step1.md, section 4) in 1D: the extra flux moves water toward the
    side with more water, and only where both fluids are present (a(1 - a) = 0 in a full or empty cell).
Compression alone can push a cell above 1. A simple bound stops that here; in the solver, MULES does it (step 6).
"""
import argparse
import os
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--C", type=float, default=1.0, help="compression coefficient C_alpha (cAlpha in fvSolution)")
ap.add_argument("--steps", type=int, default=250)
ap.add_argument("--courant", type=float, default=0.2)
a_ = ap.parse_args()


def run(C, n=100, steps=a_.steps, co=a_.courant):
    alpha = np.where(np.arange(n) < 20, 1.0, 0.0)
    for _ in range(steps):
        af = np.empty(n + 1)              # face values: face f is between cells f-1 and f
        af[0] = 1.0                       # inlet: water
        af[n] = alpha[-1]                 # outlet: upwind
        for f in range(1, n):
            P, N = alpha[f - 1], alpha[f]                 # flow from P to N
            mean = 0.5 * (P + N)
            v = P + C * mean * (1 - mean) * np.sign(N - P)
            v = max(v, af[f - 1] - (1 - P) / co)          # bound: cell P must not go above 1
            af[f] = min(max(v, 0.0), 1.0)
        alpha += co * (af[:-1] - af[1:])
    return alpha


if 20 + a_.steps * a_.courant > 85:
    print("the interface would reach the end of the 100-cell row: lower --steps or --courant")
print(f"{a_.steps} steps at Courant {a_.courant}: the interface moved {a_.steps * a_.courant:g} cells "
      f"(from 20 to {20 + a_.steps * a_.courant:g})")
for C, label in ((0.0, "upwind only"), (a_.C, f"upwind + compression, C = {a_.C:g}")):
    alpha = run(C)
    smeared = np.sum((alpha > 0.01) & (alpha < 0.99))
    print(f"\n{label}: {smeared} cells with 0.01 < alpha < 0.99; total water {alpha.sum():.6f} cells; "
          f"alpha in [{alpha.min():.3g}, {alpha.max():.3g}]")
    lo = int(20 + a_.steps * a_.courant) - 8
    print("  cells", lo, "to", lo + 15, ":", " ".join(f"{x:.2f}" for x in alpha[lo:lo + 16]))

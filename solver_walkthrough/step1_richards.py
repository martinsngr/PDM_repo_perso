"""Step 1, section 5 (link to Richards): 1D Richards' equation, horizontal (no gravity), bath at alpha 0.99 at z = 0,
initial alpha 0.002, for three pairs of yarn inputs (pc, kr): the rates and the shape of the saturation profile.

    phi d(alpha)/dt = d/dz( D(alpha) d(alpha)/dz ),   D = (k0 kr / mu) |dpc/dalpha|

Without gravity the solution depends on z / sqrt(t) only: the shape is set by D(alpha), i.e. by the pc and kr curves.
Solved dimensionless (D~ = kr |d(pc/pc0)/dalpha|, time unit mu phi L^2 / (k0 pc0)); the rates come out as numbers times
sqrt(k0 pc0 t / (mu phi)). Finite volumes, mean face D, implicit (scipy BDF). Se = alpha / 0.999 clipped to
[1e-4, 1 - 1e-4], as the solver library. Check: the template values give the 1D similarity solution of
NOTES_solver.md (front at alpha 0.1: 18.04 mm/sqrt(s), uptake 6.105 mm/sqrt(s)).

    ../.venv/bin/python step1_richards.py            (~1 min)
"""
import numpy as np
from scipy.integrate import solve_ivp
from scipy.sparse import diags

ALPHA_IN, ALPHA_0, N = 0.99, 0.002, 600


def diffusivity(m, kr_law, n=3):
    """D~(alpha) = kr |d(pc/pc0)/dalpha|, Van Genuchten pc; kr Brooks-Corey (Se^n) or Mualem (with the pc's m)."""
    def se(a):
        return np.clip(a / 0.999, 1e-4, 1 - 1e-4)

    def dpc(a):                         # |d(pc/pc0)/dalpha|, pc/pc0 = (Se^(-1/m) - 1)^(1-m)
        s = se(a)
        return (1 - m) * (s ** (-1 / m) - 1) ** (-m) * (1 / m) * s ** (-1 / m - 1) / 0.999

    def kr(a):
        s = se(a)
        if kr_law == "Brooks-Corey":
            return s ** n
        return np.sqrt(s) * (1 - (1 - s ** (1 / m)) ** m) ** 2      # Mualem
    return lambda a: kr(a) * dpc(a)


def solve(D, T):
    """alpha(z) at time T on z in [0, 1] (dimensionless)."""
    dz = 1.0 / N
    def rhs(t, a):
        ax = np.concatenate([[ALPHA_IN], a, [a[-1]]])         # bath face value, closed far end
        Dc = D(ax)
        q = -0.5 * (Dc[1:] + Dc[:-1]) * np.diff(ax) / np.r_[dz / 2, np.full(N, dz)]
        return -(q[1:] - q[:-1]) / dz
    sol = solve_ivp(rhs, (0, T), np.full(N, ALPHA_0), method="BDF", rtol=1e-6, atol=1e-9,
                    jac_sparsity=diags([1, 1, 1], [-1, 0, 1], shape=(N, N)))
    return (np.arange(N) + 0.5) * dz, sol.y[:, -1]


def front(z, a, level):
    i = np.argmax(a < level)
    return z[i - 1] + (a[i - 1] - level) / (a[i - 1] - a[i]) * (z[i] - z[i - 1])


CASES = [("template REV (tensorA): VG m 0.5, Brooks-Corey n 3", 0.5, "Brooks-Corey", 5000.0),
         ("f256 pore morphology: m 0.656, Brooks-Corey n 3", 0.6557, "Brooks-Corey", 6640.0),
         ("f256 pore morphology: m 0.656, Mualem", 0.6557, "Mualem", 6640.0)]
K0, MU, PHI = 1e-11, 1e-3, 0.5          # the template's K along the y-yarns, water, yarn porosity

print("Rates (front at alpha 0.1, uptake phi * integral of (alpha - alpha0) dz), per sqrt(t):")
print(f"  {'inputs':52s} {'front':>7s} {'uptake':>7s}   (x sqrt(k0 pc0 t / (mu phi)))   at k0 1e-11 and its pc0")
shapes = []
for lab, m, kr, pc0 in CASES:
    D = diffusivity(m, kr)
    T = 0.01
    z, a = solve(D, T)                                # front at ~0.1-0.2 of the domain: far end not reached
    zf = front(z, a, 0.1)
    cf, cu = zf / np.sqrt(T), ((a - ALPHA_0).sum() / N) / np.sqrt(T)
    scale = np.sqrt(K0 * pc0 / (MU * PHI))            # m / sqrt(s) per unit
    print(f"  {lab:52s} {cf:7.3f} {cu:7.3f}   front {cf * scale * 1e3:5.2f} mm/sqrt(s), uptake {PHI * cu * scale * 1e3:5.3f} mm/sqrt(s)")
    shapes.append((lab, z, a, zf))
print("  check: template = the 1D similarity solution of NOTES_solver.md (18.04 and 6.105 mm/sqrt(s))")

print("\nShape of the profile (the same at any time: z / sqrt(t) only):")
print(f"  {'inputs':52s} {'alpha at zf/4, zf/2, 3zf/4':>26s} {'mean behind':>12s} {'z(0.5)/zf':>10s} {'z(0.8)/zf':>10s}")
for lab, z, a, zf in shapes:
    at = " / ".join(f"{np.interp(f * zf, z, a):.2f}" for f in (0.25, 0.5, 0.75))
    print(f"  {lab:52s} {at:>26s} {a[z <= zf].mean():12.2f} {front(z, a, 0.5) / zf:10.2f} {front(z, a, 0.8) / zf:10.2f}")
print("  zf = front at alpha 0.1. A sharp front: z(0.5) and z(0.8) close to zf, alpha near 0.99 behind it.")

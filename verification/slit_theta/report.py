"""Contact angle 0 and 50 deg on the slit (README.md): meniscus height (as slitReport.py) against the analytical
slit rise (Bosanquet), lead of the wall rows over the mid-gap row, wall front, max |U|.

    .venv/bin/python verification/slit_theta/report.py [case ...]     (from the repo root)

A case is a folder of this directory or of meshing_strat_trial/slit_test (the stored theta 60 runs).
"""
import os, re, sys, numpy as np
from scipy.integrate import solve_ivp
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "solver_walkthrough"))
from foam import read_field
SP = HERE
REF = os.path.join(HERE, "..", "..", "meshing_strat_trial", "slit_test")
DX, NXC, SIG, RHO, MU, G = 20e-6, 100, 0.072, 1000., 1e-3, 9.81

def info(c):
    d = dict(l.split() for l in open(f"{c}/slit.info")); return int(d["w"]), float(d["theta"]), int(d["NW"]), int(d["nz"]), d["walls"]

def times(c): return sorted((t for t in os.listdir(c) if re.fullmatch(r"[0-9.e+-]+", t) and t != "0"), key=float)

def h_of(g):
    x = (np.arange(NXC) + 0.5) * DX; i = np.where(g < 0.5)[0]
    if not len(i): return NXC * DX
    i = i[0]; return 0.0 if i == 0 else x[i-1] + (g[i-1] - 0.5) / (g[i-1] - g[i]) * DX

def analytic(w, th, T=2e-3):
    A = 2*SIG*np.cos(np.radians(th))/(RHO*w); B = 12*MU/(RHO*w**2)
    s = solve_ivp(lambda t, y: [y[1]/y[0], A - B*y[1] - G*y[0]], (0, T), [1e-4, 0.], dense_output=True, rtol=1e-9, atol=1e-13)
    return lambda t: s.sol(t)[0]

def run(c, label):
    w, th, nw, nz, walls = info(c); nw = nw if walls == "porous" else 0
    ana = analytic(w*DX, th); rows = []; umax = 0.
    for t in times(c):
        a = np.asarray(read_field(f"{c}/{t}/alpha.wetting")[0]).reshape(nz, NXC)
        U = np.asarray(read_field(f"{c}/{t}/U")[0]); u = np.abs(U).max()
        if float(t) > 2e-4: umax = max(umax, u)
        gap = a[nw:nw+w]; h = h_of(gap.mean(0)); hw = max(h_of(gap[0]), h_of(gap[-1])); hm = h_of(gap[w//2])
        wf = np.nan
        if nw:
            gw = np.concatenate([a[:nw], a[nw+w:]]).mean(0); j = np.where(gw < 0.1)[0]; wf = (j[0] if len(j) else NXC)*DX
        rows.append((float(t), h, ana(float(t)), hw - hm, wf, u))
    log = open(f"{c}/log.hybridPorousInterFoam").read(); sg = re.findall(r"^stopGuard: (.*)$", log, re.M)
    print(f"\n{label}  ({c.split('/')[-1]}, theta {th:.0f}, walls {walls}{'' if not nw else ', K '+open(c+'/slit.info').read().split('K ')[1].split()[0]})  end {rows[-1][0]*1e3:.2f} ms  {sg[-1] if sg else 'no stopGuard'}")
    print("   t[ms]   h sim   h Bosanquet  sim/ana   wall-row lead[mm]  wall front[mm]  max|U|[m/s]")
    for t, h, ha, lead, wf, u in rows:
        if any(abs(t - s) < 1e-9 for s in (5e-4, 1e-3, 1.5e-3, 2e-3)):
            print(f"   {t*1e3:4.2f}  {h*1e3:6.3f}  {ha*1e3:8.3f}   {h/ha:7.3f}   {lead*1e3:10.3f}   {wf*1e3:10.3f}   {u:8.2f}")
    print(f"   max |U| after 0.2 ms: {umax:.2f} m/s")
    return {round(r[0]*1e4)/1e4: r for r in rows}

R = {}
for c in sys.argv[1:] or sorted(d for d in os.listdir(SP) if os.path.isfile(f"{SP}/{d}/slit.info")):
    p = c if c.startswith("/") else (f"{SP}/{c}" if os.path.isdir(f"{SP}/{c}") else f"{REF}/{c}")
    R[c] = run(p, c)

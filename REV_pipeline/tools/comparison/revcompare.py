"""Compare vertical REV runs on their own meshes (any weave, density, K, bath set-up).


Used by `compareRuns.ipynb` in this folder.

Rules of every quantity:
1. a sum, a mean or an extreme over a set of cells defined the same way on each mesh (yarn cells, the yarns along the
   wicking direction, free cells of the fabric box, the first cell row above the bath plane). Never cell by cell;
2. physical units (mm, mm³, mm², mm²/√s), each mesh with its own cell volumes; amounts of water per unit fabric width
   (what a strip test weighs per cm of strip width; a thicker fabric box must not count as more uptake).

Assumptions (vertical set-up of `REV_pipeline/cases/vertical`, `tensorA`, job 3068, study 2g):
- wicking along +y, the bath plane at the lowest y of the blockMesh vertices, x across the fabric (its width);
- z: padding | fabric box | padding as three blockMesh blocks (4 distinct z vertices). With only 2 the whole mesh is the box;
- fixed fields in `0/`: `eps` (porous cell: eps <= 0.99, as the solver), `yarnID`, and `C`, `V` (written by
  `postProcess -func writeCellCentres / writeCellVolumes` if missing: needs OpenFOAM in the environment);
- `waterBudget.csv` from `tools/waterBudget` (columns time, water_m3, in_<patch>, imbalance);
- ASCII fields. Not for the horizontal set-up (wicking along z: `tools/horizUptake.py`).

Limits:
- `cap_gap` (load_mesh) counts every free cell of the fabric box, and the box runs crest to crest (the thickness a gauge
  measures, the textile convention for fabric porosity). It includes the open valleys between the surface crests, which
  hold no meniscus and stayed dry in every run so far: an upper bound on the gap water, whose looseness depends on the weave
  (twill box 0.3075 mm against 0.282 mm plain: cap_gap +18 %, while twillA held half of tensorA's gap water). Option, not
  written: a capacity inside the fabric envelope (free cells between the lowest and highest yarn cell of each (x, y)
  column; columns without yarn need a rule). The water quantities (uptake, up_yarn, up_gap, front) do not depend on it.
"""
import csv
import os
import re
import subprocess

import numpy as np
from scipy.optimize import curve_fit


# ---------------------------------------------------------------------------------------------------------------------
# Reading

def read_field(path, n=None, vector=False):
    """internalField of an ASCII OpenFOAM field file as a numpy array, one entry per cell: shape (n,) for a scalar,
    (n, 3) for a vector. n is needed only for a 'uniform' field (it gives no cell count)."""
    txt = open(path).read()
    body = txt.split("internalField", 1)[1]               # everything after the keyword
    if body.lstrip().startswith("uniform"):               # 'uniform 0.5;' or 'uniform (0 0 0);'
        value = body.split("uniform", 1)[1].split(";", 1)[0]
        v = np.array(value.replace("(", " ").replace(")", " ").split(), float)
        return np.tile(v, (n, 1)) if vector else np.full(n, v[0])
    head, rest = body.split("(", 1)                       # head = ' nonuniform List<scalar> \n254163\n'
    count = int(head.split()[-1])
    if vector:                                            # lines '(x y z)'; the list ends with ')' alone on a line
        values = rest.split("\n)", 1)[0].replace("(", " ").replace(")", " ")
        a = np.array(values.split(), float).reshape(-1, 3)
    else:                                                 # numbers; the list ends at the first ')'
        a = np.array(rest.split(")", 1)[0].split(), float)
    assert len(a) == count, f"{path}: read {len(a)} values, the file says {count}"
    return a        #the value of the field in every cell, in the mesh's cell order. The position in the array is the cell number: a[i] is the value in cell i


def block_vertices(run):     
    """sorted distinct x, y and z of the blockMesh vertices: the domain bounds and, in z, the planes between
    the padding layers and the fabric box"""
    txt = open(f"{run}/system/blockMeshDict").read()
    v = txt.split("vertices", 1)[1].split(");", 1)[0]
    pts = np.array(re.findall(r"\(\s*([-\d.e+]+)\s+([-\d.e+]+)\s+([-\d.e+]+)\s*\)", v), float)
    return [np.unique(pts[:, i]) for i in range(3)]


def writes(run, t_max=np.inf):
    """time folders with an alpha.wetting file, up to t_max [ms] (folder names, sorted by time)"""
    ts = [x for x in os.listdir(run) if re.fullmatch(r"[0-9.e+-]+", x)
          and os.path.isfile(f"{run}/{x}/alpha.wetting") and float(x) * 1e3 <= t_max + 1e-9]
    return sorted(ts, key=float)


def water_budget(run):
    """waterBudget.csv as {time [ms]: row}; a restart repeats a time, the last row is kept"""
    out = {}
    for row in csv.DictReader(open(f"{run}/waterBudget.csv")):
        out[round(float(row["time"]) * 1e3, 6)] = {k: float(v) for k, v in row.items()}
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Mesh: fixed fields, masks, yarn directions

def load_mesh(run):
    """fixed fields and masks of one run (dict). Masks are boolean arrays with one entry per cell:
    P porous, F free, box (z between the padding layers), row0 (first cell row above the bath plane)."""
    for name, func in (("C", "writeCellCentres"), ("V", "writeCellVolumes")):     #cell centers and cell volume computed by openFOAM postProcess -func writeCellCentres
        if not os.path.isfile(f"{run}/0/{name}"):
            try:
                subprocess.run(["postProcess", "-func", func, "-time", "0"], cwd=run, check=True,
                               stdout=subprocess.DEVNULL)
            except FileNotFoundError:
                raise RuntimeError(f"{run}/0/{name} is missing and postProcess is not found: run "
                                   f"'postProcess -func {func} -time 0' once in that case with OpenFOAM sourced")
    C = read_field(f"{run}/0/C", vector=True)
    n = len(C)
    m = dict(run=run, n=n, C=C, V=read_field(f"{run}/0/V", n), eps=read_field(f"{run}/0/eps", n),
             yid=read_field(f"{run}/0/yarnID", n).astype(int))                                         #fixed files of the run                              
    xv, yv, zv = block_vertices(run)
    m["width"] = xv[-1] - xv[0]                          # fabric width, across the wicking direction [m]
    m["y0"], m["y1"] = yv[0], yv[-1]                     # bath plane, closed end [m]
    m["length"]=m["y1"] - m["y0"]                        # fabric lenght from the bath to the closed top 
    m["zbox"] = (zv[1], zv[-2]) if len(zv) >= 4 else (zv[0], zv[-1])   # fabric box between the padding layers [m]
    m["P"] = m["eps"] <= 0.99                            # porous (yarn) cells      A mask is a boolean array with one True/False
    m["F"] = ~m["P"]                                     # free cells
    m["box"] = (C[:, 2] > m["zbox"][0]) & (C[:, 2] < m["zbox"][1])
    half_dy = C[:, 1].min() - yv[0]                      # first cell centre = bath plane + dy/2
    m["row0"] = C[:, 1] < yv[0] + 2 * half_dy            # first cell row above the bath plane
    m["d"] = [np.median(np.diff(np.unique(np.round(C[:, i], 9)))) for i in range(3)]   # cell size dx, dy, dz [m]
    m["y_last"] = C[:, 1].max()                          # centre of the last cell row (closed end) [m]
    yarn_directions(m)
    m["area"]= m["width"]*m["length"]
    m["cap_yarn"]= ((m["eps"] * m["V"])[m["P"]].sum())/(m["area"]) *1e3 # capacity in mm 
    m["cap_gap"] = ((m["V"])[m["F"] & m["box"]].sum())/(m["area"]) *1e3 # capacity in mm 
    return m


def yarn_directions(m):
    """split the yarns into those along y (the wicking direction) and the crossing ones, from the extent of each
    yarn's porous cells; crossing yarns sorted by their mean height above the bath plane (X1 = the first above it).
    Stores m['along'], m['crossing'], m['yarns'] (one line of text per yarn), m['ymid'] [mm]."""
    along, crossing, ymid, lines = [], [], {}, []
    for k in sorted(set(m["yid"][m["P"]])):
        c = m["C"][m["P"] & (m["yid"] == k)]
        ext = (c.max(axis=0) - c.min(axis=0)) * 1e3
        if ext[1] > ext[0]:
            along.append(int(k))
        else:
            crossing.append(int(k))
            ymid[int(k)] = (c[:, 1].mean() - m["y0"]) * 1e3
        lines.append(f"yarn {k}: {len(c):6,} porous cells, extent x {ext[0]:.3f}  y {ext[1]:.3f}  z {ext[2]:.3f} mm"
                     f"  -> along {'y' if ext[1] > ext[0] else 'x'}")
    m["along"] = along
    m["crossing"] = sorted(crossing, key=ymid.get)
    m["ymid"] = ymid
    m["yarns"] = lines


def describe(name, m, yarns=False):
    """print what a mesh contains"""
    V, P, F, box = m["V"], m["P"], m["F"], m["box"]
    print(f"{name}: {m['n']:,} cells ({P.sum():,} porous, {F.sum():,} free)")
    print("   cell {:.2f} x {:.2f} x {:.2f} um, volume {:.4e} m3 (min/max {:.6f})".format(
        *(np.array(m["d"]) * 1e6), V.mean(), V.min() / V.max()))
    print(f"   width {m['width'] * 1e3:.4f} mm, bath plane y {m['y0'] * 1e3:.4f} mm, closed end {m['y1'] * 1e3:.4f} mm, "
          f"fabric box z {m['zbox'][0] * 1e3:.4f} to {m['zbox'][1] * 1e3:.4f} mm "
          f"({(m['zbox'][1] - m['zbox'][0]) * 1e3:.4f} mm thick)")
    print(f"   yarn volume {V[P].sum() * 1e9:.4f} mm3 (pore space {(m['eps'] * V)[P].sum() * 1e9:.4f} mm3), "
          f"free volume in the box {V[F & box].sum() * 1e9:.4f} mm3; capacity per fabric area: yarns {m['cap_yarn']:.4f} mm, "
          f"gaps {m['cap_gap']:.4f} mm (gaps: free box cells, crest to crest: upper bound)")
    print(f"   first fabric row: {(F & box & m['row0']).sum()} free cells, {(P & m['row0']).sum()} porous cells")
    print(f"   yarns along y {m['along']}; crossing "
          + ", ".join(f"X{i} = yarn {k} ({m['ymid'][k]:.3f} mm)" for i, k in enumerate(m["crossing"], start=1))
          + " above the bath plane")
    if yarns:
        print("   " + "\n   ".join(m["yarns"]))


# ---------------------------------------------------------------------------------------------------------------------
# Quantities at every write

QUANTITIES = """\
front     [mm]   largest y of a porous cell of the yarns along y with alpha > 0.1 (absolute y)
h         [mm]   front - bath plane
w_yarn    [mm3]  sum eps*alpha*V over the porous cells
w_gap     [mm3]  sum alpha*V over the free cells of the fabric box
w_pad     [mm3]  sum alpha*V over the free cells of the padding layers
w_total   [mm3]  w_yarn + w_gap + w_pad (= water_m3 of waterBudget.csv)
uptake    [mm2]  w_total / fabric width: the water above the bath plane per unit width of fabric
up_yarn   [mm2]  w_yarn / fabric width
up_gap    [mm2]  w_gap / fabric width
h_eq      [mm]   up_yarn / cap_yarn: the height the yarns would reach if fully saturated up to a sharp front
S_behind  [-]    water / pore space of the yarn cells (all yarns) from the bath plane up to the front row
X1, X2..  [-]    mean alpha of the porous cells of crossing yarn 1, 2.. (X1 the first above the bath plane)
row0_wet  [-]    free box cells of the first row with alpha > 0.5 (the gaps that still touch the bath)
U_free, U_por [m/s], a_min, a_max: extremes over the free / porous cells, over all cells"""


def per_write(m, t):
    """the quantities of one write of one run (QUANTITIES); t is the time folder name"""
    a = read_field(f"{m['run']}/{t}/alpha.wetting", m["n"])
    U = read_field(f"{m['run']}/{t}/U", m["n"], vector=True)
    Umag = np.linalg.norm(U, axis=1)
    C, V, P, F, box, yid = m["C"], m["V"], m["P"], m["F"], m["box"], m["yid"]
    wet_y = P & np.isin(yid, m["along"]) & (a > 0.1)          # wet cells of the yarns along y
    width = m["width"] * 1e3                                  # [mm]
    r = dict(t=float(t) * 1e3,
             front=C[wet_y, 1].max() * 1e3 if wet_y.any() else np.nan,
             w_yarn=(m["eps"] * a * V)[P].sum() * 1e9,
             w_gap=(a * V)[F & box].sum() * 1e9,
             w_pad=(a * V)[F & ~box].sum() * 1e9,
             row0_wet=int((F & box & m["row0"] & (a > 0.5)).sum()),
             U_free=Umag[F].max(), U_por=Umag[P].max(), a_min=a.min(), a_max=a.max())
    r["w_total"] = r["w_yarn"] + r["w_gap"] + r["w_pad"]
    r["uptake"] = r["w_total"] / width                        # mm3 / mm = mm2
    r["up_yarn"] = r["w_yarn"] / width
    r["up_gap"] = r["w_gap"] / width
    r["h"] = r["front"] - m["y0"] * 1e3
    r["h_eq"]= r["up_yarn"] / m["cap_yarn"]       #the height the yarns would reach if they were fully saturated up to a sharp front
    behind = P & (C[:, 1] <= r["front"] * 1e-3 + 1e-9)       # yarn cells from the bath plane up to the front row (1e-9 m: rounding of mm -> m)
    r["S_behind"] = (m["eps"] * a * V)[behind].sum() / (m["eps"] * V)[behind].sum() if behind.any() else np.nan   # their mean saturation (water / pore space)
    for i, k in enumerate(m["crossing"], start=1):
        r[f"X{i}"] = a[P & (yid == k)].mean()
    return r


def load_run(m, t_max=np.inf):
    """the quantities at every write up to t_max [ms]: {quantity: numpy array over the writes}"""
    rows = [per_write(m, t) for t in writes(m["run"], t_max)]         #rows[0] is time 0, rows[1] 0.5 ms, and so on.
    return {k: np.array([r[k] for r in rows]) for k in rows[0]}


def common_end(runs):
    """last write time [ms] reached by every run (runs: {name: case folder})"""
    return min(float(writes(run)[-1]) * 1e3 for run in runs.values())


def index_at(s, t):
    """index of the write at time t [ms] in s = R[name], None if there is none, R["tensorA"]["uptake"][10] is the uptake at 5 ms the index is 10, depend on the write frequency """
    i = np.nonzero(np.isclose(s["t"], t))[0]
    return i[0] if i.size else None


# ---------------------------------------------------------------------------------------------------------------------
# Checks of the tool and of the run's validity

def check_budget(name, m, s):
    """fields against the solver's water budget, imbalance and water lost through the open top/bottom faces.
    Expected: fields / solver within a few 1e-6 (6-digit writes); larger = wrong mask, volume or misread file."""
    B = water_budget(m["run"])
    w_solver = np.array([B[round(t, 6)]["water_m3"] * 1e9 for t in s["t"]])
    rel = np.abs(s["w_total"] / w_solver - 1)
    last = B[round(s["t"][-1], 6)]
    lost = -(last.get("in_top", 0) + last.get("in_bottom", 0)) * 1e9       # in_ = inflow, so minus = lost [mm3]
    bath = last.get("in_inlet", np.nan) * 1e9                                # water in through the bath [mm3]
    print(f"{name}: fields / solver water, largest relative difference {rel.max():.1e} (at {s['t'][rel.argmax()]:.1f} ms)")
    print(f"   at {s['t'][-1]:.1f} ms: imbalance {last['imbalance']:.2e} m3, in through the bath {bath:.4f} mm3, "
          f"lost through top/bottom {lost:.2e} mm3 = {lost / bath * 100:.2f} % of it "
          f"= {lost * 1e-9 / m['V'].mean():.1f} cell volumes of this mesh")


# ---------------------------------------------------------------------------------------------------------------------
# Tables

#R                          dict: one entry per run
#└─ R["tensorA"]            dict: one entry per quantity
   #├─ R["tensorA"]["t"]        array: the write times [ms]   [0.0, 0.5, 1.0, ...]
   #├─ R["tensorA"]["front"]    array: the front [mm]         [0.604, 0.885, 1.005, ...]
   #└─ R["tensorA"]["uptake"]   array: ...

def side_by_side(R, times, cols):
    """every run at the given times [ms].
    cols: list of (quantity, header, format)(e.g. ("front", "front", "{:7.3f}"); a quantity a run does not have (e.g. X4) is left blank."""
    def width(f):
        return len(f.format(0))
    name_w = max(8, max(len(n) for n in R))
    print(f"t [ms]  {'run':{name_w}s} " + " ".join(f"{h:>{width(f)}}" for _, h, f in cols))
    for t in times:
        idx = {name: index_at(s, t) for name, s in R.items()}
        if any(i is None for i in idx.values()):
            continue
        for name, s in R.items():
            print(f"{t:6.1f}  {name:{name_w}s} " + " ".join(
                f.format(s[q][idx[name]]) if q in s else " " * width(f) for q, _, f in cols))
        print()


def window_edges(first, start, step, t_end):
    """window edges [ms]: first, then start, start + step, ... up to t_end; every edge must be a write time"""
    return [first] + list(range(start, int(round(t_end)) + 1, step))


def window_coeff(s, t1, t2, q="uptake"):
    """growth coefficient of quantity q between the writes t1 and t2 [ms]: dq / d(sqrt t), t in s
    (q in mm2 -> mm2/sqrt(s))"""
    i1, i2 = index_at(s, t1), index_at(s, t2)         #index_at turns both times into positions
    assert i1 is not None and i2 is not None, f"no write at {t1} or {t2} ms"
    return (s[q][i2] - s[q][i1]) / (np.sqrt(t2 * 1e-3) - np.sqrt(t1 * 1e-3))   # time: ms → s.


def window_table(R, edges, q="uptake"):
    """dq/d(sqrt t) of every run in each window between consecutive edges"""
    windows = list(zip(edges[:-1], edges[1:]))
    w = max(10, max(len(n) for n in R))
    units = {"uptake": "mm2", "up_yarn": "mm2", "up_gap": "mm2", "h_eq": "mm", "front": "mm", "h": "mm"}
    print(f"d{q}/d(sqrt t) per window [{units[q]}/sqrt(s)]")
    print("window [ms]  " + " ".join(f"{n:>{w}s}" for n in R))
    for t1, t2 in windows:
        print(f"{t1:4g} - {t2:<4g}  " + " ".join(f"{window_coeff(s, t1, t2, q):{w}.3f}" for s in R.values()))


# ---------------------------------------------------------------------------------------------------------------------
# Fits 

#first fit assuming a power law with n=0.5 (Lucas-Washburn)
def fit_rate(s,q,t1,t2): 
    fit = {}
    win = (s["t"] >= t1 - 1e-9) & (s["t"] <= t2 + 1e-9)    #s["t"][win]→  [5.0, 5.5, ..., 20.0]  the times in the window, it is called a mask
    y = s[q][win]
    x = np.sqrt(s["t"][win]*1e-3) 
    a , b = np.polyfit(x, y, 1) 
    residual = (a*x + b) - y 
    rms = np.sqrt(np.mean(residual**2))
    R_square = 1 - np.sum(residual**2) / np.sum((y - y.mean())**2)
    fit["a"] = a
    fit["b"] = b
    fit["rms"] = rms
    fit["R_square"] = R_square

    # second fit, free exponent: q = c + a_n * t**n (t in s). Only n is kept: a_n is in units of 1/s**n, so it cannot be
    # compared between runs with different n; the rate stays the a of the n = 0.5 fit. Started from that fit.
    def power_law(t, c, a_n, n):
        return c + a_n * t**n
    t_s = s["t"][win] * 1e-3                                    # times in s
    popt, pcov = curve_fit(power_law, t_s, y, p0=[b, a, 0.5])
    fit["n"] = popt[2]
    fit["n_err"] = np.sqrt(np.diag(pcov))[2]                    # standard error of n (assumes random residuals: indicative)

    return fit

# ---------------------------------------------------------------------------------------------------------------------
# Plots

# categorical colours in a fixed order (validated reference palette of the dataviz guidelines, light background):
# run i always gets colour i, whatever is plotted; more than 8 runs: split them over several figures
RUN_COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
CROSSING_STYLES = ["-", "--", ":", "-."]                       # crossing yarns X1, X2, X3, X4


def plot_runs(R, first, t_end, q_fit="h_eq"):
    """six panels, one line per run: uptake and h_eq (with its n = 0.5 fit, dashed, over first-t_end) and the front height
    against sqrt(t); gap water, crossing-yarn saturation and S_behind against t. Returns the figure."""
    import matplotlib.pyplot as plt
    assert len(R) <= len(RUN_COLOURS), f"{len(R)} runs: at most {len(RUN_COLOURS)} per figure"
    fig, ax = plt.subplots(2, 3, figsize=(13, 7.5), constrained_layout=True)
    ax = ax.ravel()
    for colour, (name, s) in zip(RUN_COLOURS, R.items()):
        sq = np.sqrt(s["t"])                                   # sqrt(ms)
        ax[0].plot(sq, s["uptake"], color=colour, lw=1.8, label=name)
        ax[1].plot(sq, s["h_eq"], color=colour, lw=1.8)
        fit = fit_rate(s, q_fit, first, t_end)
        t_fit = np.linspace(first, t_end, 50)
        ax[1].plot(np.sqrt(t_fit), fit["a"] * np.sqrt(t_fit * 1e-3) + fit["b"], color=colour, lw=1, ls=(0, (4, 3)))
        ax[2].plot(sq, s["h"], color=colour, lw=1.8, drawstyle="steps-post")
        ax[3].plot(s["t"], s["up_gap"], color=colour, lw=1.8)
        for i, style in enumerate(CROSSING_STYLES, start=1):
            if f"X{i}" in s:
                ax[4].plot(s["t"], s[f"X{i}"], color=colour, lw=1.5, ls=style)
        ax[5].plot(s["t"], s["S_behind"], color=colour, lw=1.8)
    titles = ["uptake per fabric width", "equivalent saturated height h_eq (dashed: a·√t + b)",
              "front height above the bath (yarns along y, S > 0.1)", "gap water per fabric width",
              "saturation of the crossing yarns", "yarn saturation behind the front"]
    ylabels = ["uptake [mm²]", "h_eq [mm]", "h [mm]", "up_gap [mm²]", "mean S [-]", "S_behind [-]"]
    for k, a in enumerate(ax):
        a.set_title(titles[k], fontsize=10, loc="left")
        a.set_ylabel(ylabels[k])
        a.set_xlabel("√t [√ms]" if k < 3 else "t [ms]")
        a.grid(True, color="0.9", lw=0.6)
        a.spines[["top", "right"]].set_visible(False)
        a.set_xlim(left=0)
    for a in (ax[4], ax[5]):
        a.set_ylim(0, 1)
    ax[0].legend(frameon=False, fontsize=9)
    n_x = max(sum(f"X{i}" in s for i in range(1, 5)) for s in R.values())
    ax[4].legend([plt.Line2D([], [], color="0.3", ls=st, lw=1.5) for st in CROSSING_STYLES[:n_x]],
                 [f"X{i}" for i in range(1, n_x + 1)], frameon=False, fontsize=9, ncol=n_x, loc="upper center",
                 bbox_to_anchor=(0.5, -0.17))                # under the panel: the curves fill it
    return fig

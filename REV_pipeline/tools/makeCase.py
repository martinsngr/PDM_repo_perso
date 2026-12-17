#!/usr/bin/env python3
"""makeCase.py  -  a REV case folder from the yarn inputs (REV_pipeline, step 3 of the main script, ../README.md).

    ../.venv/bin/python tools/makeCase.py [case ...] [--force]        (from REV_pipeline/)

Reads inputs/<case>.json, copies the template case (cases/<template>, e.g. vertical) to cases/<case> and writes into the
copy what the inputs give: yarn porosity and K (Gebart from the fibres, or given), Van Genuchten pc (from a pore-morphology
fit, rescaled, or given), kr, the gap contact angle, end time, writes, cores, job name. Every other setting stays the
template's (mesh, bath, fluids, solver keywords, initial state). Without arguments: every inputs/*.json whose case folder
does not exist yet. --force rebuilds an existing case folder, unless it holds results (processor*, time folders, logs).
Nothing is run: next ./Allpre and a short test (laptop), then sbatch job.slurm (cluster).

Input file (inputs/<case>.json; keys marked * are optional):
{
  "template": "vertical",
  "description": "what the case is for (goes into job.slurm and caseInputs.json)",
  "yarn": {
    "vf": 0.5,                    fibre volume fraction in the yarns: eps = 1 - vf (build_fields.py --vf)
    "r_fibre": 4.25e-6,           fibre radius [m]: Gebart, and the pc rescaling of a fit
    "packing": "hex",             Gebart packing, hex or quad
    "K": "gebart",                or {"par": 1e-11, "perp": 2.2e-12} [m2] (given values replace Gebart)
    "pc": {"fit": "f256_vf050_relax", "sigma": 0.0412, "theta_fibre": 36},
                                  a results folder of ../parametrization/poreMorphology: m as fitted, pc0 rescaled
                                  exactly by sigma*cos(theta_fibre)/r_fibre against the fit's (pore morphology: pc ~
                                  sigma cos(theta) / R); its vf must equal yarn.vf.  Or {"pc0": 6640, "m": 0.6557}.
    "kr": {"model": "BrooksAndCorey", "n": 3}     or {"model": "VanGenuchten"} (Mualem, with the pc's m)
  },
  "gap": {"theta0": 60},          contact angle of the gap water on the yarn surfaces (change H) [deg]
  "run": {"end": 0.02, "write": 5e-4, "cores": 8},
  "solver"*: {"darcyFaceMaxDa": 0.5},  only if Kpar/dx^2 exceeds the template's value (the run stops otherwise)
  "geometry"*: {"stl": "Textiles/TW-22-15-0.4-0.5.stl", "domain": "rev_domain_TW.json", "mid_gap": true}
                                  paths in geometry/; without this block the template's STL and box. domain: the box of
                                  inspect_stl.py for that STL. mid_gap* (wicking along y): the box moved along y by half
                                  the crossing-yarn spacing, so that the bath plane lies in the middle of a gap (as
                                  rev_domain_midbath.json); true takes the crossing yarns per cm from the STL name
                                  <weave>-<D1>-<D2>-..., a number gives them. Written to cases/<case>/rev_domain.json.
}
Checks: the box file was made from that STL; the STL covers the box in x and y; the box holds a whole number of
crossing-yarn spacings (mid_gap); the STL is periodic over the box (geometry/stl_periodicity.py, warning above 5 um).
build_fields.py is run once on the case's Allpre line into a temporary folder (~15 s): its porous and free cell counts go
into job.slurm (the job stops if its own build differs) and caseInputs.json, and the K it writes must equal the inputs'.
Written into the case: caseInputs.json (the inputs and the derived values: Kpar, Kperp, Darcy number, pc0, m, source,
geometry and cell counts).
Python: the repo .venv (numpy for build_fields.py's gebart()).
"""
import argparse
import importlib.util
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(HERE)                                     # REV_pipeline
INPUTS = os.path.join(PIPE, "inputs")
CASES = os.path.join(PIPE, "cases")
FITS = os.path.join(os.path.dirname(PIPE), "parametrization", "poreMorphology", "results")
GEOMETRY = os.path.join(PIPE, "geometry")
TEMPLATE_FILES = ("0.orig", "constant", "system", "Allpre", "caseSetup", "clean", "run", "job.slurm", "job_restart.slurm")


def load_build_fields():
    spec = importlib.util.spec_from_file_location("build_fields", os.path.join(HERE, "build_fields.py"))
    bf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bf)
    return bf


def fail(msg):
    sys.exit(f"makeCase: {msg}")


def sub_once(text, pattern, repl, what, flags=re.M):
    """Replace the single match of pattern; stop if there is none or more than one."""
    n = len(re.findall(pattern, text, flags))
    if n != 1:
        fail(f"{what}: expected one match of {pattern!r} in the template, found {n}")
    return re.sub(pattern, repl, text, count=1, flags=flags)


def has_results(case_dir):
    for name in os.listdir(case_dir):
        if name.startswith("processor") or name.startswith("log.hybridPorousInterFoam"):
            return True
        if name != "0" and re.fullmatch(r"[0-9][0-9.e+-]*", name) and os.path.isdir(os.path.join(case_dir, name)):
            return True
    return False


def derive(name, inp, bf):
    """Check the inputs and compute K, pc0, m; returns the dict of derived values."""
    y = inp["yarn"]
    vf = float(y["vf"])
    if not 0.0 < vf < 1.0:
        fail(f"{name}: yarn.vf must lie in (0, 1)")
    d = {"eps_yarn": 1.0 - vf}
    # permeability
    if y["K"] == "gebart":
        kpar, kperp = bf.gebart(vf, float(y["r_fibre"]), y.get("packing", "hex"))
        d["K_source"] = f"Gebart ({y.get('packing', 'hex')}, vf {vf}, r_fibre {y['r_fibre']} m)"
    else:
        kpar, kperp = float(y["K"]["par"]), float(y["K"]["perp"])
        d["K_source"] = "given"
    d["Kpar"], d["Kperp"] = kpar, kperp
    # capillary pressure
    pc = y["pc"]
    if "fit" in pc:
        fit_file = os.path.join(FITS, pc["fit"], "fit.json")
        if not os.path.isfile(fit_file):
            fail(f"{name}: no {fit_file} (run the pore-morphology pipeline first)")
        fit = json.load(open(fit_file))
        rev = fit["inputs"]["rev"]
        if abs(rev["vf"] - vf) > 1e-9:
            fail(f"{name}: the fit {pc['fit']} is at vf {rev['vf']}, the yarn at vf {vf}")
        scale = (pc["sigma"] * math.cos(math.radians(pc["theta_fibre"])) / float(y["r_fibre"])) / \
                (rev["sigma"] * math.cos(math.radians(rev["theta_w"])) / (rev["radius"] * 1e-6))
        d["pc0"], d["m"] = fit["pc0"] * scale, fit["m"]
        d["pc_source"] = (f"pore-morphology fit {pc['fit']} (R {rev['radius']} um, vf {rev['vf']}, sigma {rev['sigma']}, "
                          f"theta {rev['theta_w']} deg: pc0 {fit['pc0']:.1f} Pa, m {fit['m']:.4f}) x {scale:.4f} "
                          f"(sigma {pc['sigma']}, theta_fibre {pc['theta_fibre']} deg, r_fibre {y['r_fibre']} m)")
    else:
        d["pc0"], d["m"] = float(pc["pc0"]), float(pc["m"])
        d["pc_source"] = "given"
    if not 0.0 < d["m"] < 1.0:
        fail(f"{name}: Van Genuchten m must lie in (0, 1)")
    kr = y["kr"]
    if kr["model"] not in ("BrooksAndCorey", "VanGenuchten"):
        fail(f"{name}: kr model {kr['model']} (BrooksAndCorey or VanGenuchten; tools/coatsTimeStep knows only these)")
    # Darcy number of the faces along the yarns (the largest), on the cells of build_fields.py
    d["Da_max"] = kpar / bf.DX**2
    return d


def derive_geometry(name, inp, tpl):
    """STL and REV box of the case (the template's unless inp['geometry'] is given); the mid-gap shift of the box."""
    allpre = open(os.path.join(tpl, "Allpre")).read()
    mo = re.search(r"--stl (\S+) --domain (\S+)", allpre)
    if not mo:
        fail(f"{name}: no '--stl ... --domain ...' in the template's Allpre")
    g = inp.get("geometry")
    if g is None:                                   # the template's geometry, unchanged
        return {"stl_arg": mo.group(1), "domain_arg": mo.group(2), "box": None, "custom": False,
                "summary": f"template geometry ({os.path.basename(mo.group(1))}, {os.path.basename(mo.group(2))})"}
    stl_rel, dom_rel = g["stl"], g["domain"]                       # relative to REV_pipeline/geometry
    stl_abs, dom_abs = os.path.join(GEOMETRY, stl_rel), os.path.join(GEOMETRY, dom_rel)
    for f in (stl_abs, dom_abs):
        if not os.path.isfile(f):
            fail(f"{name}: no {f}")
    dom = json.load(open(dom_abs))
    if os.path.basename(dom["stl_file"]) != os.path.basename(stl_rel):
        fail(f"{name}: {dom_rel} was made from {dom['stl_file']}, not from {stl_rel}")
    lo, hi = list(dom["min_m"]), list(dom["max_m"])
    shift, note = 0.0, "box as given"
    mid = g.get("mid_gap", False)
    if mid:
        if "shift_m" in dom or "midbath" in os.path.basename(dom_rel):
            fail(f"{name}: {dom_rel} is already shifted; give the box of inspect_stl.py with mid_gap")
        if not re.search(r"--wick-axis y\b", allpre):
            fail(f"{name}: mid_gap shifts the box along y; the template does not wick along y")
        if mid is True:                             # crossing yarns per cm from the STL name <weave>-<D1>-<D2>-...
            mn = re.match(r"[A-Za-z]+-([\d.]+)-([\d.]+)-", os.path.basename(stl_rel))
            if not mn:
                fail(f"{name}: no picks per cm in the STL name {stl_rel}: give \"mid_gap\": <crossing yarns per cm>")
            d2 = float(mn.group(2))
        else:
            d2 = float(mid)
        ly = hi[1] - lo[1]
        n = ly / (0.01 / d2)                        # crossing-yarn spacings in the box
        if abs(n - round(n)) > 0.01 or round(n) < 1:
            fail(f"{name}: box length {ly * 1e3:.4f} mm is not a whole number of crossing-yarn spacings "
                 f"({0.01 / d2 * 1e3:.4f} mm at {d2:g} per cm)")
        shift = ly / (2 * round(n))                 # half a spacing, from the box itself (exact multiple of L_y)
        lo[1] += shift
        hi[1] += shift
        note = (f"y shifted by +{shift * 1e3:.4f} mm (half the crossing-yarn spacing, {d2:g} per cm): "
                f"bath plane in the middle of a gap")
    # the STL must cover the box in x and y (the yarns run past the box, as funge.py writes them)
    import trimesh
    b = trimesh.load(stl_abs).bounds * dom["stl_scale"]
    for a, ax in ((0, "x"), (1, "y")):
        if lo[a] < b[0][a] - 1e-9 or hi[a] > b[1][a] + 1e-9:
            fail(f"{name}: the box {lo[a] * 1e3:.4f}-{hi[a] * 1e3:.4f} mm in {ax} is not covered by the STL "
                 f"({b[0][a] * 1e3:.4f}-{b[1][a] * 1e3:.4f} mm)")
    box = None
    if shift:
        box = dict(dom, min_m=lo, max_m=hi, shifted_from=dom_rel, shift_m=shift, note=note + " (tools/makeCase.py)")
    return {"stl_arg": "../../geometry/" + stl_rel, "domain_arg": "rev_domain.json" if box else "../../geometry/" + dom_rel,
            "box": box, "custom": True, "stl_abs": stl_abs, "shift_m": shift,
            "summary": f"{stl_rel}, box {dom_rel}" + (f", {note}" if shift else "")}


def count_cells(name, out):
    """Run the case's build_fields.py line into a temporary folder: porous and free cells, and the K it writes."""
    allpre = open(os.path.join(out, "Allpre")).read().replace("\\\n", " ")
    mo = re.search(r'build_fields\.py (.*?)>', allpre)
    if not mo:
        fail(f"{name}: no build_fields.py line in Allpre")
    args = shlex.split(mo.group(1))
    if not args or args[0] != ".":
        fail(f"{name}: build_fields.py in Allpre does not build the case folder '.'")
    with tempfile.TemporaryDirectory(prefix=f"makeCase_{name}_") as tmp:
        r = subprocess.run([sys.executable, os.path.join(HERE, "build_fields.py"), tmp] + args[1:], cwd=out,
                           capture_output=True, text=True)
    if r.returncode != 0:
        return None, r.stdout + r.stderr
    mc = re.search(r"Porous cells \(eps <= [^)]*\): ([\d,]+),.*free cells: ([\d,]+)", r.stdout)
    mk = re.search(r"Kpar = (\S+) m2, Kperp = (\S+) m2", r.stdout)
    if not mc or not mk:
        return None, r.stdout
    return {"porous": int(mc.group(1).replace(",", "")), "free": int(mc.group(2).replace(",", "")),
            "Kpar_built": float(mk.group(1)), "Kperp_built": float(mk.group(2))}, r.stdout


def periodicity(stl_abs, dom_abs):
    """Largest distance [um] between the STL and its copy moved by one period, at the x and the y planes of the box."""
    r = subprocess.run([sys.executable, "-I", os.path.join(GEOMETRY, "stl_periodicity.py"), stl_abs, dom_abs],
                       capture_output=True, text=True)
    mx = [float(v) for v in re.findall(r"all:\s+\d+,\s+\S+ /\s+\S+ /\s+(\S+),", r.stdout)]
    return mx if r.returncode == 0 and len(mx) == 2 else None


def edit(path, func):
    s = open(path).read()
    s = func(s)
    open(path, "w").write(s)


def build(name, force, bf):
    inp = json.load(open(os.path.join(INPUTS, name + ".json")))
    tpl = os.path.join(CASES, inp["template"])
    out = os.path.join(CASES, name)
    if not os.path.isdir(tpl):
        fail(f"{name}: no template {tpl}")
    d = derive(name, inp, bf)
    geo = derive_geometry(name, inp, tpl)
    y, gap, run = inp["yarn"], inp["gap"], inp["run"]
    tag = f"// {name}: tools/makeCase.py, inputs/{name}.json"

    # Darcy faces: Kpar/dx^2 must stay below darcyFaceMaxDa (a tensor K stops the run otherwise)
    tp_tpl = open(os.path.join(tpl, "constant", "transportProperties")).read()
    da_tpl = float(re.search(r"^darcyFaceMaxDa\s+(\S+);", tp_tpl, re.M).group(1))
    da_lim = float(inp.get("solver", {}).get("darcyFaceMaxDa", da_tpl))
    if d["Da_max"] >= da_lim:
        fail(f"{name}: Kpar/dx^2 = {d['Da_max']:.3f} >= darcyFaceMaxDa {da_lim}: the porous faces would not be Darcy "
             f"faces. Set \"solver\": {{\"darcyFaceMaxDa\": ...}} above it (validated up to 0.1 on 20 um cells; "
             f"sqrt(K) = {math.sqrt(d['Kpar']) * 1e6:.1f} um against dx {bf.DX * 1e6:g} um)")

    if os.path.exists(out):
        if not force:
            fail(f"{name}: {out} exists (--force rebuilds it)")
        if has_results(out):
            fail(f"{name}: {out} holds results: not rebuilt")
        shutil.rmtree(out)
    os.makedirs(out)
    for f in TEMPLATE_FILES:
        src = os.path.join(tpl, f)
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(out, f))
    open(os.path.join(out, name + ".foam"), "w").close()
    if geo["box"]:                                  # the shifted REV box, kept in the case (Allpre --domain rev_domain.json)
        json.dump(geo["box"], open(os.path.join(out, "rev_domain.json"), "w"), indent=2)

    # constant/transportProperties: gap angle, pc, kr (and darcyFaceMaxDa)
    def tp(s):
        s = sub_once(s, r"^theta0\s+\S+;.*$", f"theta0                     {gap['theta0']:g};  {tag}", "theta0")
        vg = re.search(r"VanGenuchtenCoeffs\s*\{[^}]*\}", s)
        if not vg:
            fail(f"{name}: no VanGenuchtenCoeffs block in the template")
        blk = vg.group(0)
        blk = sub_once(blk, r"^(\s*)pc0 pc0 (\[[^\]]*\]) \S+;.*$",
                       lambda mo: f"{mo.group(1)}pc0 pc0 {mo.group(2)} {d['pc0']:.0f};  {tag}: {d['pc_source']}", "pc0")
        blk = sub_once(blk, r"^(\s*)m \S+;.*$", lambda mo: f"{mo.group(1)}m {d['m']:.4g};", "m")
        s = s.replace(vg.group(0), blk)
        s = sub_once(s, r"^relativePermeabilityModel\s+\S+;.*$",
                     f"relativePermeabilityModel  {y['kr']['model']};  {tag}", "relativePermeabilityModel")
        if y["kr"]["model"] == "BrooksAndCorey":
            bc = re.search(r"BrooksAndCoreyCoeffs\s*\{[^}]*\}", s)
            if not bc:
                fail(f"{name}: no BrooksAndCoreyCoeffs block in the template")
            s = s.replace(bc.group(0), sub_once(bc.group(0), r"^(\s*)n \S+;.*$",
                                                 lambda mo: f"{mo.group(1)}n {y['kr']['n']:g};", "kr n"))
        if "solver" in inp and "darcyFaceMaxDa" in inp["solver"]:
            s = sub_once(s, r"^darcyFaceMaxDa\s+\S+;.*$", f"darcyFaceMaxDa  {da_lim:g};  {tag}", "darcyFaceMaxDa")
        return s
    edit(os.path.join(out, "constant", "transportProperties"), tp)

    # Allpre: yarn porosity and K options of build_fields.py
    if y["K"] == "gebart":
        kopt = f"--k-mode tensor --vf {y['vf']:g} --r-fibre {float(y['r_fibre']):g} --packing {y.get('packing', 'hex')}"
    else:
        kopt = f"--k-mode tensor --vf {y['vf']:g} --k-par {d['Kpar']:g} --k-perp {d['Kperp']:g}"

    def allpre(s):
        if geo["custom"]:
            s = sub_once(s, r"--stl \S+ --domain \S+", f"--stl {geo['stl_arg']} --domain {geo['domain_arg']}",
                         "--stl/--domain in Allpre")
        s = sub_once(s, r"--k-mode \S+(?: --vf \S+)?(?: --r-fibre \S+)?(?: --packing \S+)?(?: --k-par \S+ --k-perp \S+)?"
                        r"(?: --k-scalar \S+)?", kopt, "build_fields.py options in Allpre")
        return sub_once(s, r"^(\. \"\$WM_PROJECT_DIR/bin/tools/RunFunctions\"\n)",
                        lambda mo: mo.group(1) + f"\n# {name}: generated by tools/makeCase.py from inputs/{name}.json "
                                                 f"(template cases/{inp['template']}); caseInputs.json has the values.\n",
                        "RunFunctions line of Allpre")
    edit(os.path.join(out, "Allpre"), allpre)

    # system/controlDict: end time and writes
    def cd(s):
        s = sub_once(s, r"^endTime(\s+)\S+;", lambda mo: f"endTime{mo.group(1)}{run['end']:g};", "endTime")
        return sub_once(s, r"^writeInterval(\s+)\S+;", lambda mo: f"writeInterval{mo.group(1)}{run['write']:g};",
                        "writeInterval")
    edit(os.path.join(out, "system", "controlDict"), cd)

    # cores: caseSetup and both job files; job name and header
    edit(os.path.join(out, "caseSetup"), lambda s: sub_once(s, r"^N\s+\d+;", f"N {int(run['cores'])};", "N"))

    # the mesh this Allpre builds (build_fields.py once, ~15 s): cell counts for the job's check, K as written
    cnt, log = count_cells(name, out)
    if cnt is None:
        shutil.rmtree(out)
        fail(f"{name}: build_fields.py failed on the case's Allpre line (case folder removed):\n{log[-3000:]}")
    for k in ("Kpar", "Kperp"):
        if abs(cnt[k + "_built"] / d[k] - 1) > 1e-3:
            shutil.rmtree(out)
            fail(f"{name}: build_fields.py wrote {k} {cnt[k + '_built']:.4g}, the inputs give {d[k]:.4g} (case folder removed)")
    cnt["cells"] = cnt["porous"] + cnt["free"]
    d["geometry"] = dict(summary=geo["summary"], stl=geo["stl_arg"], domain=geo["domain_arg"],
                         shift_m=geo.get("shift_m", 0.0), cells=cnt["cells"], porous=cnt["porous"], free=cnt["free"])
    warn = ""
    if geo["custom"]:
        dom_abs = os.path.join(out, "rev_domain.json") if geo["box"] else os.path.join(GEOMETRY, inp["geometry"]["domain"])
        per = periodicity(geo["stl_abs"], dom_abs)
        d["geometry"]["periodicity_max_um"] = per
        if per is None:
            warn = "  WARNING: geometry/stl_periodicity.py did not run; check the STL's periodicity by hand\n"
        elif max(per) > 5.0:
            warn = (f"  WARNING: the STL is not periodic over the box: up to {max(per):.1f} um across the x / y planes "
                    f"(plain weave 0.7 um); see geometry/stl_periodicity.py\n")
    counts = f"porous {cnt['porous']:,}, free {cnt['free']:,}"
    head = (f"# SLURM job of {name} (REV_pipeline, made by tools/makeCase.py from inputs/{name}.json, template "
            f"cases/{inp['template']}):\n# {inp.get('description', '')}\n"
            f"# Yarn: eps {d['eps_yarn']:g}, Kpar {d['Kpar']:.4g}, Kperp {d['Kperp']:.4g} m2 ({d['K_source']}); "
            f"Van Genuchten pc0 {d['pc0']:.0f} Pa, m {d['m']:.4f};\n# kr {y['kr']['model']}; theta0 {gap['theta0']:g} deg; "
            f"{run['end']:g} s, writes every {run['write']:g} s, {int(run['cores'])} cores.\n"
            f"# Geometry: {geo['summary']}.\n")
    for job in ("job.slurm", "job_restart.slurm"):
        def js(s, job=job):
            s = sub_once(s, r"^#SBATCH --ntasks=\d+", f"#SBATCH --ntasks={int(run['cores'])}", "--ntasks")
            s = sub_once(s, r"^#SBATCH --job-name=\S+", f"#SBATCH --job-name={name}", "--job-name")
            if job == "job.slurm":
                i0 = s.index("\n# SLURM job of ") + 1
                i1 = s.index("# The job builds the case itself")
                s = s[:i0] + head + s[i1:]
                s = re.sub(r"^# \(~[^\n]*\)\n", "", s, flags=re.M)        # the template's run-time estimate
                s = sub_once(s, r"^# \(porous [\d,]+, free [\d,]+, [\d,]+ cells[^\n]*\)$",
                             f"# ({counts}, {cnt['cells']:,} cells: build_fields.py run by tools/makeCase.py)",
                             "cell counts comment in job.slurm")
                s = sub_once(s, r'grep -q "porous [\d,]+, free [\d,]+" log\.initFields',
                             f'grep -q "{counts}" log.initFields', "cell count check in job.slurm")
            return s
        edit(os.path.join(out, job), js)

    json.dump({"inputs": inp, "derived": d}, open(os.path.join(out, "caseInputs.json"), "w"), indent=2)
    print(f"{name}: cases/{name} from cases/{inp['template']}\n"
          f"  yarn eps {d['eps_yarn']:g}; Kpar {d['Kpar']:.4g}, Kperp {d['Kperp']:.4g} m2 ({d['K_source']}); "
          f"Kpar/dx^2 {d['Da_max']:.3f} (darcyFaceMaxDa {da_lim:g})\n"
          f"  pc0 {d['pc0']:.0f} Pa, m {d['m']:.4f} ({d['pc_source']})\n"
          f"  kr {y['kr']['model']}{' n ' + format(y['kr']['n'], 'g') if 'n' in y['kr'] else ''}; theta0 {gap['theta0']:g} deg; "
          f"end {run['end']:g} s, writes {run['write']:g} s, {int(run['cores'])} cores\n"
          f"  geometry: {geo['summary']}\n"
          f"  mesh: {cnt['cells']:,} cells, {counts} (checked by job.slurm)"
          + (f"; STL periodic within {max(d['geometry']['periodicity_max_um']):.2f} um"
             if d["geometry"].get("periodicity_max_um") else "") + "\n" + warn, end="")


def main():
    ap = argparse.ArgumentParser(description="REV case folders from inputs/<case>.json")
    ap.add_argument("cases", nargs="*", help="input names (default: every inputs/*.json without a case folder)")
    ap.add_argument("--force", action="store_true", help="rebuild existing case folders that hold no results")
    a = ap.parse_args()
    names = a.cases or sorted(f[:-5] for f in os.listdir(INPUTS) if f.endswith(".json")
                              and not os.path.exists(os.path.join(CASES, f[:-5])))
    if not names:
        print("makeCase: nothing to build (every inputs/*.json has its case folder; name one with --force to rebuild)")
    bf = load_build_fields()
    for name in names:
        build(name, a.force, bf)


if __name__ == "__main__":
    main()

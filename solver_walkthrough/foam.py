"""Minimal readers for the ASCII OpenFOAM files of the walkthrough bench (numpy only).

read_mesh(case)        the mesh: points, faces, owner, neighbour, patches and the geometry the solver uses
read_field(path)       a written field: internal values + one array per patch
step_writes(case)      the time folders of the single-step writes (written with 17 digits by ./run)
"""
import os
import re
import numpy as np


def _strip_header(txt):
    """text after the FoamFile {...} header (and without // comments)"""
    txt = re.sub(r"//[^\n]*", "", txt)
    return txt.split("}", 1)[1] if "FoamFile" in txt else txt


def _read_list(path):
    """an OpenFOAM list file (points, faces, owner, neighbour): the text between the outer '(' and ')'"""
    body = _strip_header(open(path).read())
    head, rest = body.split("(", 1)
    n = int(head.split()[-1])
    return n, rest.rsplit(")", 1)[0]


def read_mesh(case):
    """dict with
    points (nPoints, 3), faces (list of point-index arrays), owner (nFaces,), neighbour (nInternalFaces,),
    patches {name: (type, startFace, nFaces)},
    and the geometry (exact for the box cells of our meshes):
    Cf face centres, Sf face area vectors (pointing from owner to neighbour, out of the domain on a patch),
    C cell centres, V cell volumes."""
    d = os.path.join(case, "constant", "polyMesh")
    n, s = _read_list(os.path.join(d, "points"))
    points = np.array(s.replace("(", " ").replace(")", " ").split(), float).reshape(n, 3)
    n, s = _read_list(os.path.join(d, "faces"))
    faces = [np.array(f.split(), int) for f in re.findall(r"\d+\(([^)]*)\)", s)]
    assert len(faces) == n
    n, s = _read_list(os.path.join(d, "owner"))
    owner = np.array(s.split(), int)
    n, s = _read_list(os.path.join(d, "neighbour"))
    neighbour = np.array(s.split(), int)

    patches = {}
    body = _strip_header(open(os.path.join(d, "boundary")).read())
    for name, block in re.findall(r"(\w+)\s*\{([^}]*)\}", body):
        get = lambda k: re.search(rf"\b{k}\s+(\S+);", block).group(1)
        patches[name] = (get("type"), int(get("startFace")), int(get("nFaces")))

    # face centre = mean of the corners, area vector = half the cross product of the diagonals
    # (exact for flat quadrilaterals; OpenFOAM splits each face into triangles, same result here)
    Cf = np.array([points[f].mean(axis=0) for f in faces])
    Sf = np.array([0.5 * np.cross(points[f[2]] - points[f[0]], points[f[3]] - points[f[1]]) for f in faces])

    nCells = owner.max() + 1
    # cell volume by the Gauss theorem: V = 1/3 sum over the faces of Cf . (outward area vector)
    V = np.zeros(nCells)
    np.add.at(V, owner, (Cf * Sf).sum(axis=1) / 3)
    nIn = len(neighbour)
    np.add.at(V, neighbour, -(Cf[:nIn] * Sf[:nIn]).sum(axis=1) / 3)
    # cell centre = mean of its corners (exact for boxes)
    corners = [set() for _ in range(nCells)]
    for fi, f in enumerate(faces):
        corners[owner[fi]].update(f)
        if fi < nIn:
            corners[neighbour[fi]].update(f)
    C = np.array([points[sorted(c)].mean(axis=0) for c in corners])

    return dict(points=points, faces=faces, owner=owner, neighbour=neighbour, patches=patches,
                Cf=Cf, Sf=Sf, C=C, V=V, nCells=nCells, nInternalFaces=nIn)


def _values(entry, n=None):
    """numbers of 'uniform x', 'uniform (x y z)' or 'nonuniform List<...> n (...)' as an array"""
    entry = entry.strip()
    if entry.startswith("uniform"):
        v = np.array(entry[len("uniform"):].replace("(", " ").replace(")", " ").split(), float)
        if n is None:
            return v if len(v) > 1 else v[0]
        return np.tile(v, (n, 1)) if len(v) > 1 else np.full(n, v[0])
    head, rest = entry.split("(", 1)
    count = int(head.split()[-1])
    vector = "vector" in head
    rest = rest.rsplit(")", 1)[0]
    a = np.array(rest.replace("(", " ").replace(")", " ").split(), float)
    a = a.reshape(-1, 3) if vector else a
    assert len(a) == count, f"read {len(a)} values, the file says {count}"
    return a


def read_field(path):
    """(internal, boundary) of a written vol or surface field: internal has one value per cell (vol field) or
    per internal face (surface field); boundary = {patch: array of the patch-face values, or None when the
    patch writes no value (empty, zeroGradient)}"""
    body = _strip_header(open(path).read())
    internal_txt, bf = body.split("boundaryField", 1)
    internal = _values(internal_txt.split("internalField", 1)[1].split(";", 1)[0])
    boundary = {}
    for name, block in re.findall(r"\n    (\S+)\s*\n    \{\n(.*?)\n    \}", bf, re.S):
        m = re.search(r"\bvalue\s+(.*?);", block, re.S)
        boundary[name] = _values(m.group(1)) if m else None
    return internal, boundary


def step_writes(case):
    """time folders written by the single-step part of ./run (after 0.2 ms), sorted by time"""
    ts = [d for d in os.listdir(case) if re.fullmatch(r"[0-9.e+-]+", d) and float(d) > 2e-4 + 1e-12]
    return sorted(ts, key=float)


def deltaT(case, t):
    """time step that produced the write t (from <t>/uniform/time, full precision)"""
    txt = open(os.path.join(case, t, "uniform", "time")).read()
    return float(re.search(r"\bdeltaT\s+(\S+);", txt).group(1))

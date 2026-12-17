#!/usr/bin/env python3
"""tile_stl.py  -  lengthen a periodic TexGen weave STL along y by one shifted copy (2026-12-16, user: a tall, narrow REV,
"meniscus" case, ../README.md).

    python tile_stl.py <in.stl> <out.stl> --shift S --cut C          (S, C in the STL's units, cm for TexGen)

Bodies (connected pieces, one per yarn) along y (warps) are cut at y = C: the original keeps y < C, the copy shifted by S
keeps y > C, each piece closed by a flat cap on the plane, so no yarn volume is counted twice (build_fields.py sums the
yarn fractions of the bodies: two overlapping copies would double the fraction of a cut cell and move the binary yarn
surface). Bodies along x (wefts) of the copy are kept only if no original weft sits at the same y (within 1 % of S).
S must be a whole number of y periods of the weave (2 picks: 2/D2 cm for a plain weave of D2 picks/cm), C inside the y range
of every warp of both the original and the copy.

The cut is done here, without trimesh's slice_plane (it needs shapely and a triangulation package, not in the repo .venv):
triangles crossing the plane are clipped (Sutherland-Hodgman), and the cap is a fan of triangles from the mean of the cut
points. A fan is valid for a star-shaped section (a yarn section is a convex lens): the script stops if the fan triangles
do not all have the same orientation, if a piece is not watertight, if the two sides of a cut warp (or of its copy) do not
add up to its volume (relative 1e-6), or if a mesh vertex lies within 1e-5 of the warp's y extent from the plane (TexGen puts
nodes at the mid-gap positions: a cut there leaves near-coincident points; the tall plain weave is cut at 3.1 mm).
Made with it (2026-12-16): Textiles/PW-22-15-0.4-0.5-tall.stl = tile_stl.py Textiles/PW-22-15-0.4-0.5.stl
Textiles/PW-22-15-0.4-0.5-tall.stl --shift 0.26666667 --cut 0.31 (2 weave periods of 15 picks/cm; 19 bodies, y -0.667 to 6 mm).
"""
import argparse

import numpy as np
import trimesh


def clip(body, c, keep):
    """Part of the closed mesh body on the side keep*(y - c) > 0, closed by a fan cap on the plane y = c."""
    V, F = body.vertices, body.faces
    s = keep * (V[:, 1] - c)
    if np.abs(s).min() < 1e-5 * np.ptp(V[:, 1]):
        raise SystemExit(f"a vertex lies within 1e-5 of the y extent of the cut plane y = {c}: choose another --cut")
    side = s[F] > 0
    tris = [V[F[side.all(axis=1)]]]                       # triangles fully on the kept side
    segs = []
    for f in F[side.any(axis=1) & ~side.all(axis=1)]:     # crossing triangles
        P, d = V[f], s[f]
        out, cut = [], {}
        for i in range(3):
            a, b, da, db = P[i], P[(i + 1) % 3], d[i], d[(i + 1) % 3]
            if da > 0:
                out.append(a)
            if (da > 0) != (db > 0):
                q = a + da / (da - db) * (b - a)
                q[1] = c                                  # exactly on the plane
                out.append(q)
                cut["exit" if da > 0 else "enter"] = q
        tris.append(np.array([out[:3]]))
        if len(out) == 4:
            tris.append(np.array([[out[0], out[2], out[3]]]))
        segs.append([cut["exit"], cut["enter"]])          # the clipped triangle's edge on the plane runs exit -> enter
    segs = np.array(segs)                                 # (n, 2, 3)
    ctr = segs.reshape(-1, 3).mean(axis=0)
    cap = np.stack([np.broadcast_to(ctr, segs[:, 0].shape), segs[:, 1], segs[:, 0]], axis=1)
    nrm = np.cross(cap[:, 1] - cap[:, 0], cap[:, 2] - cap[:, 0])[:, 1]
    want = -keep                                          # cap normal points out of the kept part
    if not (np.all(nrm * want > 0) or np.all(nrm * want < 0)):
        raise SystemExit(f"cut at y = {c}: the section is not star-shaped from its centre (fan cap invalid)")
    if np.all(nrm * want < 0):
        cap = cap[:, ::-1]
    T = np.concatenate(tris + [cap])
    m = trimesh.Trimesh(vertices=T.reshape(-1, 3), faces=np.arange(3 * len(T)).reshape(-1, 3), process=True)
    m.merge_vertices()
    if not (m.is_watertight and m.is_winding_consistent and m.volume > 0):
        raise SystemExit(f"cut at y = {c}: piece not closed (watertight {m.is_watertight}, "
                         f"winding {m.is_winding_consistent}, volume {m.volume:.3g})")
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("stl_in")
    ap.add_argument("stl_out")
    ap.add_argument("--shift", type=float, required=True, help="y shift of the copy (STL units), whole y periods")
    ap.add_argument("--cut", type=float, required=True, help="y of the cut plane of the warps (STL units)")
    a = ap.parse_args()

    mesh = trimesh.load(a.stl_in, force="mesh")
    bodies = mesh.split(only_watertight=False)
    if not all(b.is_watertight for b in bodies):
        raise SystemExit("input bodies are not all closed")
    ext = [np.ptp(b.bounds, axis=0) for b in bodies]
    warps = [b for b, e in zip(bodies, ext) if e[1] > e[0]]
    wefts = [b for b, e in zip(bodies, ext) if e[1] <= e[0]]
    yw = [b.bounds[:, 1].mean() for b in wefts]
    out, log = [], []
    for b in warps:
        if not (b.bounds[0, 1] < a.cut < b.bounds[1, 1] and b.bounds[0, 1] + a.shift < a.cut < b.bounds[1, 1] + a.shift):
            raise SystemExit(f"--cut {a.cut} is outside a warp or its copy (y {b.bounds[:, 1]})")
        lo = clip(b, a.cut, -1)
        cp = b.copy()
        cp.apply_translation([0, a.shift, 0])
        hi = clip(cp, a.cut, +1)
        # each mesh cut at the plane must give back its own volume: kept piece + the other side
        err = max(abs(lo.volume + clip(b, a.cut, +1).volume - b.volume) / b.volume,
                  abs(hi.volume + clip(cp, a.cut, -1).volume - cp.volume) / cp.volume)
        if err > 1e-6:
            raise SystemExit(f"warp at x {b.bounds[:, 0].mean():.4g}: the two sides of the cut do not add up to "
                             f"the warp volume (relative {err:.2g})")
        out += [lo, hi]
        log.append(f"warp x {b.bounds[:, 0].mean():8.4f}: y {b.bounds[0, 1]:.4f}..{a.cut:.4f} | {a.cut:.4f}.."
                   f"{b.bounds[1, 1] + a.shift:.4f}  (volume error {err:.1e})")
    out += wefts
    for b, y in zip(wefts, yw):
        if all(abs(y + a.shift - y2) > 0.01 * a.shift for y2 in yw):
            cp = b.copy()
            cp.apply_translation([0, a.shift, 0])
            out.append(cp)
            log.append(f"weft y {y:8.4f} -> copy at {y + a.shift:.4f}")
        else:
            log.append(f"weft y {y:8.4f}: copy at {y + a.shift:.4f} skipped (an original weft is there)")
    trimesh.util.concatenate(out).export(a.stl_out)
    print("\n".join(log))
    # check what build_fields.py will see: one closed body per piece
    back = trimesh.load(a.stl_out, force="mesh").split(only_watertight=False)
    print(f"{a.stl_out}: {len(back)} bodies (expected {len(out)}), all closed: {all(b.is_watertight for b in back)}, "
          f"y {min(b.bounds[0, 1] for b in back):.4f} to {max(b.bounds[1, 1] for b in back):.4f}")
    if len(back) != len(out) or not all(b.is_watertight for b in back):
        raise SystemExit("the written STL does not split into the expected closed bodies")


if __name__ == "__main__":
    main()

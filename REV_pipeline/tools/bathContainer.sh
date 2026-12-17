#!/bin/bash
# bathContainer.sh --level Y  -  the bath of the meniscus case (2026-12-16, user: a tall, narrow REV in a container, to see
# the outer meniscus at the waterline and the gap rise above it; ../README.md, Meniscus case).
# 1. moves the faces of inletPad (the padding part of the bath bottom) into inlet: the bath bottom is fed over the whole
#    width, fabric and padding;
# 2. moves the faces of bottom and top (the outer z faces of the padding) whose centre lies below y = Y [m] to a closed
#    patch containerWall: the bath is a container, closed below Y and open to air above it (water touching an open face
#    leaves: the leak of every earlier bath set-up, so the walls stand above the waterline);
# 3. gives every field of 0/ that lists its patches one by one (build_fields.py: eps, K, fYarn, yarnID) a containerWall
#    entry (zeroGradient) and removes its inletPad entry; U and p must set containerWall themselves (0.orig).
# Run it from the case folder in Allpre, after build_fields.py (--zpad, --wick-axis y) and blockMesh, before
# writeCellCentres and initFields.py (--closed-patch containerWall). Stops if a patch does not have the expected faces, or
# if 0/alpha.wetting already exists.
set -e
LEVEL=
while [ $# -gt 0 ]; do
    case "$1" in
        --level) LEVEL=$2; shift 2 ;;
        *) echo "bathContainer.sh: unknown option $1"; exit 1 ;;
    esac
done
[ -n "$LEVEL" ] || { echo "bathContainer.sh: give --level Y [m], the top of the container walls"; exit 1; }
. "$WM_PROJECT_DIR/bin/tools/RunFunctions"
PY=${PY:-$(dirname "$0")/../../.venv/bin/python}
[ -x "$PY" ] || PY=python3
if [ ! -f constant/polyMesh/owner ] || [ ! -f system/blockMeshDict ] || [ ! -f 0/eps ]; then
    echo "bathContainer.sh: no mesh or no 0/eps: run build_fields.py and blockMesh first."
    exit 1
fi
if [ -f 0/alpha.wetting ]; then
    echo "bathContainer.sh: 0/alpha.wetting exists: run bathContainer.sh before initFields.py (with --closed-patch containerWall)."
    exit 1
fi
grep -q "inletPad" constant/polyMesh/boundary || { echo "bathContainer.sh: no inletPad patch (build_fields.py --zpad)"; exit 1; }
rm -f log.topoSet.bathContainer log.createPatch.bathContainer log.checkMesh.bathContainer
cat > system/topoSetDict <<EOF
FoamFile { version 2.0; format ascii; class dictionary; object topoSetDict; }
actions
(
    { name container; type faceSet; action new;    source patchToFace; sourceInfo { name bottom; } }
    { name container; type faceSet; action add;    source patchToFace; sourceInfo { name top; } }
    { name container; type faceSet; action subset; source boxToFace;   sourceInfo { boxes ((-1 -1 -1) (1 $LEVEL 1)); } }
);
EOF
cat > system/createPatchDict <<'EOF'
FoamFile { version 2.0; format ascii; class dictionary; object createPatchDict; }
pointSync false;
patches
(
    { name inlet;         patchInfo { type patch; } constructFrom patches; patches (inletPad); }
    { name containerWall; patchInfo { type patch; } constructFrom set;     set container; }
);
EOF
runApplication -s bathContainer topoSet
runApplication -s bathContainer createPatch -overwrite
rm -rf constant/polyMesh/sets
runApplication -s bathContainer checkMesh

"$PY" - "$LEVEL" <<'PYEOF'
import os, re, sys
import numpy as np
level = float(sys.argv[1])
b = open("constant/polyMesh/boundary").read()
pat = {m.group(1): int(m.group(2))
       for m in re.finditer(r"\n\s*(\w+)\s*\{[^}]*?nFaces\s+(\d+);", b)}
v = open("system/blockMeshDict").read()
blocks = [tuple(map(int, k)) for k in re.findall(r"hex\s*\([^)]*\)\s*\((\d+)\s+(\d+)\s+(\d+)\)", v)]
assert len(blocks) == 3, f"expected 3 blocks stacked in z (build_fields.py --zpad), got {blocks}"
nx, ny = blocks[0][0], blocks[0][1]
nz = sum(k[2] for k in blocks)
pts = [tuple(map(float, t.split())) for t in re.findall(r"\(\s*([-\d.e+]+\s+[-\d.e+]+\s+[-\d.e+]+)\s*\)",
                                                         v.split("vertices", 1)[1].split(");", 1)[0])]
y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
yc = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny                 # row centres (uniform in y)
nb = int((yc < level).sum())
assert "inletPad" not in pat, "inletPad still in the mesh"
assert pat["inlet"] == nx * nz, f"inlet has {pat['inlet']} faces, expected the whole bath bottom {nx * nz}"
assert pat["containerWall"] == 2 * nx * nb, f"containerWall has {pat['containerWall']} faces, expected {2 * nx * nb}"
assert pat["bottom"] == pat["top"] == nx * (ny - nb), f"bottom/top have {pat['bottom']}/{pat['top']} faces"
print(f"bathContainer: inlet {pat['inlet']} faces (the whole bath bottom); containerWall {pat['containerWall']} faces "
      f"({nb} rows per side, y < {level:g} m: rows up to {yc[nb - 1]:.6g} m); bottom, top {pat['top']} faces open above")
entry = "    containerWall\n    {\n        type zeroGradient;\n    }\n"
for f in sorted(os.listdir("0")):
    path = os.path.join("0", f)
    if not os.path.isfile(path):
        continue
    s = open(path).read()
    if "containerWall" in s or '".*"' in s:
        continue
    assert f not in ("U", "p"), f"0/{f} does not set containerWall: put it in 0.orig/{f}"
    s, n = re.subn(r"\n    inletPad\n    \{\n.*?\n    \}\n", "\n", s, count=1, flags=re.S)
    m = re.search(r"\n    top\n    \{\n.*?\n    \}\n", s, re.S)
    assert m, f"0/{f}: no top entry to put containerWall next to"
    open(path, "w").write(s[:m.end()] + entry + s[m.end():])
    print(f"bathContainer: 0/{f}: containerWall entry added (zeroGradient)" + (", inletPad entry removed" if n else ""))
PYEOF

#!/bin/bash
# SLURM job of f256_vf050_mualem (REV_pipeline, made by tools/makeCase.py from inputs/f256_vf050_mualem.json, template cases/vertical):
# f256_vf050 with the Mualem kr (Van Genuchten kr with the pc's m: the consistent pore-morphology pair of Maier et al. 2025) instead of Brooks-Corey n 3: the kr law against the shape of the saturation profile (Parada's sharp fronts), README section 'Gap contact angle and the f256 yarn'.
# Yarn: eps 0.5, Kpar 1.363e-12, Kperp 2.955e-13 m2 (Gebart (hex, vf 0.5, r_fibre 4.25e-06 m)); Van Genuchten pc0 6640 Pa, m 0.6557;
# kr VanGenuchten; theta0 60 deg; 0.06 s, writes every 0.001 s, 8 cores.
# Geometry: template geometry (PW-22-15-0.4-0.5.stl, rev_domain_midbath.json).
# The job builds the case itself (./Allpre: mesh, eps/K, initial alpha) from the pulled repo, then runs it.
# Needs on the cluster: the repo .venv with numpy, scipy, trimesh==5.1.0, rtree, embreex (at the repo root) and the
# solver of9-port 4bb5d2e or later (change T: tensor K).
# Submit from this folder with sbatch job.slurm after checking the load with squeue; never ./run there.
#SBATCH --job-name=f256_vf050_mualem
#SBATCH --partition=global
#SBATCH --nodes=1
#SBATCH --ntasks=8
#SBATCH --mem=16G
#SBATCH --open-mode=append
#SBATCH --time=72:00:00
# After a node crash SLURM may requeue the job (seen 2026-10-30): it then continues from the last complete write (below).
#SBATCH --output=Log_%x_%j.log
#SBATCH --error=Err_%x_%j.err
#SBATCH --mail-user=martin.sinegre@gmail.com
#SBATCH --mail-type=END,FAIL

# OpenFOAM 9 environment (sourced before set -e: the bashrc may return non-zero)
source /opt/OpenFOAM-9/etc/bashrc

set -e
cd "${SLURM_SUBMIT_DIR}"

echo "Job ID: ${SLURM_JOB_ID}  Host: $(hostname)  Directory: $(pwd)"
echo "Allocated tasks: ${SLURM_NTASKS}  Solver: $(which hybridPorousInterFoam)  Start: $(date)"

# requeued after a crash (or submitted again on a run in progress): continue it, never rerun ./Allpre, which deletes the
# results; ./clean first for a fresh start
if [ -d processor0 ]; then
    echo "processor0 exists: continuing with job_restart.slurm"
    exec bash job_restart.slurm
fi

N=$(foamDictionary -entry N -value caseSetup)
if [ "$N" -ne "${SLURM_NTASKS}" ]; then
    echo "ERROR: N = $N in caseSetup but --ntasks = ${SLURM_NTASKS}"
    exit 1
fi
if ! ../../../.venv/bin/python -c "import numpy, trimesh, rtree" 2>/dev/null; then
    echo "ERROR: no repo .venv with numpy, trimesh and rtree (see the top of this file)."
    exit 1
fi

chmod +x Allpre run clean
# mesh and initial fields from the repo scripts (~20 s); the counts must match the laptop build
# (porous 78,489, free 163,571, 242,060 cells: build_fields.py run by tools/makeCase.py)
./Allpre
grep -q "porous 78,489, free 163,571" log.initFields || { echo "ERROR: mesh differs from the laptop build"; exit 1; }
# solver log in ./logs during the run (not the node /tmp), filtered at the end to every 100th step + the
# last 400 lines (../../tools/runTools.sh)
LOG_DIR=logs LOG_EVERY=100 ./run

echo "End: $(date)"

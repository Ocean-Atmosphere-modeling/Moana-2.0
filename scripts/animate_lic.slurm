#!/bin/bash
#SBATCH --job-name=animate-lic
#SBATCH --partition=main
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=/scratch/ss4338/Project/Moana-2.0/video/animate_lic_%j.log
#
# Render the flow-texture animation of the surface current (misc_scripts/animate_run_lic.py).
# The frames are rendered one after the other; each one uses all the cpus of the task through numba.
#
#   sbatch scripts/animate_lic.slurm 0 72          # from the repository root; hours 0 to 71 (first, stop)
#   sbatch scripts/animate_lic.slurm               # the whole run (745 hours)
#   sbatch scripts/animate_lic.slurm 0 72 --single # single-hue temperature scale
#
# Writes video/run_currents_lic.mp4 (or run_currents_lic_single.mp4).

source ~/miniconda3/etc/profile.d/conda.sh
conda activate moana_python
export NUMBA_NUM_THREADS=${SLURM_CPUS_PER_TASK}

cd /scratch/ss4338/Project/Moana-2.0
echo "node: $(hostname)   cpus: ${SLURM_CPUS_PER_TASK}   start: $(date)"
/usr/bin/time -v python misc_scripts/animate_run_particle.py "$@"
echo "end: $(date)"

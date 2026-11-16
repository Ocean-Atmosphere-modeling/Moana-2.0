#!/bin/bash
#SBATCH --job-name=make-film
#SBATCH --partition=main
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=06:00:00
#SBATCH --output=/scratch/ss4338/Project/Moana-2.0/video/film/logs/make_film_%j.log
#
# Render the film "Where Two Oceans Meet" (misc_scripts/make_film.py); the arguments are passed through.
#
#   sbatch scripts/make_film.slurm preview all    # from the repository root: one still per shot
#   sbatch scripts/make_film.slurm draft 3        # half-size motion check of shot 3
#   sbatch scripts/make_film.slurm render all     # every clip at full quality
#   sbatch scripts/make_film.slurm join           # the film

source ~/miniconda3/etc/profile.d/conda.sh
conda activate moana_python
export NUMBA_NUM_THREADS=${SLURM_CPUS_PER_TASK}

cd /scratch/ss4338/Project/Moana-2.0
mkdir -p video/film/logs
echo "node: $(hostname)   cpus: ${SLURM_CPUS_PER_TASK}   args: $*   start: $(date)"
/usr/bin/time -v python misc_scripts/make_film.py "$@"
echo "end: $(date)"

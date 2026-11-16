#!/bin/bash
#SBATCH --job-name=film-v3
#SBATCH --partition=main
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=20:00:00
#SBATCH --exclude=halk[0001-0159]
#SBATCH --output=/scratch/ss4338/Project/Moana-2.0/video/film/v3/logs/film_v3_%j.log
#
# Render "New Zealand - A Month of Currents" v3 (misc_scripts/make_film_v3.py); the arguments are passed through.
#
#   sbatch scripts/make_film_v3.slurm storyboard      # from the repository root: every still + contact sheet
#   sbatch scripts/make_film_v3.slurm preview 5 --at 25
#   sbatch scripts/make_film_v3.slurm draft           # half size, every 4th frame
#   sbatch scripts/make_film_v3.slurm render          # the film at 3840 x 2160 (many hours; resume: render --from N)

source ~/miniconda3/etc/profile.d/conda.sh
conda activate moana_python
export NUMBA_NUM_THREADS=${SLURM_CPUS_PER_TASK} OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1

cd /scratch/ss4338/Project/Moana-2.0
mkdir -p video/film/v3/logs
echo "node: $(hostname)   cpus: ${SLURM_CPUS_PER_TASK}   args: $*   start: $(date)"
/usr/bin/time -v python misc_scripts/make_film_v3.py "$@"
echo "end: $(date)"


#!/bin/bash
#SBATCH --job-name=make-std
#SBATCH --partition=p_omg_1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=48:00:00
#SBATCH --output=/projects/f_omg_1/moa/moana/4DVar_input/std/make_std_%A_%a.log
#
# Make the 4D-Var initial-conditions STD file for one month (scripts/make_std.py).
# Settings (years, stride, folders) are at the top of make_std.py.
#
#   mkdir -p /projects/f_omg_1/moa/moana/4dvar_input/std      # the log folder must exist
#   sbatch --array=1 scripts/make_std.slurm       # January only: look at the seconds per sample first
#   sbatch --array=1-12 scripts/make_std.slurm    # all months, from the repository root
#
# The log has the time of each sample (from make_std.py) and the total wall time and
# peak memory (from /usr/bin/time).

source ~/miniconda3/etc/profile.d/conda.sh
conda activate moana_python

echo "node: $(hostname)   month: ${SLURM_ARRAY_TASK_ID}   start: $(date)"
/usr/bin/time -v python scripts/make_std.py "${SLURM_ARRAY_TASK_ID}"
echo "end: $(date)"

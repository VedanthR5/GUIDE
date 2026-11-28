#!/bin/bash
#SBATCH --account=bjop-delta-gpu
#SBATCH --partition=gpuA100x4
#SBATCH --nodes=1
#SBATCH --gpus-per-node=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --job-name=guide-t5-test
#SBATCH --no-requeue

set -euo pipefail
umask 077
private="${1:?Provide the staged private Delta directory}"
mkdir -p "$private/output"
exec 9>"$private/output/.worker.lock"
flock -n 9 || { printf '%s\n' 'A worker already owns the Delta output directory.' >&2; exit 1; }
export HF_HOME="$private/hf" HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
export PYTHONPATH="$private/code/src"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
cd "$private/code"
"$private/env/bin/python" scripts/t5_delta.py worker --inputs "$private/input" --out "$private/output"

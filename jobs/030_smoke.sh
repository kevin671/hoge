#!/usr/bin/env bash
# TIMEOUT: 40m
# First contact with the simulator: does the task run, and do the released
# checkpoints reproduce the paper's numbers (BC about 5%, residual RL about 99%)?
source "$REPO/agent/env.sh"
cd "$RR" || exit 1
BC=$(find "$CKPT" -path "*bc*" -path "*peg*" -name "*.pt" | head -1)
RL=$(find "$CKPT" -path "*rppo*" -path "*peg*" -name "*.pt" | head -1)
echo "BC=$BC"; echo "RL=$RL"
[ -n "$RL" ] || { echo "no residual-RL checkpoint found"; exit 3; }
python -m pil.evalpol --ckpt "$RL" ${BC:+"$BC"} --tag teacher ${BC:+bc50} --clearance orig --n-envs 128 --rounds 1 --verbose 2>&1 | grep -v "^\s*$" | tail -150
nvidia-smi --query-gpu=memory.used,memory.total --format=csv

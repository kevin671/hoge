#!/usr/bin/env bash
# TIMEOUT: 10m
# What machine is this? No secrets are printed.
echo "== gpu"; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv 2>&1
echo "== os"; cat /etc/os-release 2>/dev/null | head -4; uname -r
echo "== cpu/mem/disk"; nproc; free -g | head -2; df -h / /workspace 2>/dev/null
echo "== python"; which python python3 conda mamba 2>&1; python3 --version 2>&1
echo "== tools"; for t in git wget curl tmux unzip aws runpodctl gcc g++ make cmake; do printf "%s: " $t; which $t 2>/dev/null || echo "-"; done
echo "== libs"; ldconfig -p 2>/dev/null | grep -E "libpython3\.8|libGL\.so|libEGL|libvulkan" | head
echo "== vulkan icd"; ls /usr/share/vulkan/icd.d /etc/vulkan/icd.d 2>&1 | head
echo "== net"; for u in https://developer.nvidia.com/isaac-gym-preview-4 https://repo.anaconda.com https://github.com https://api.wandb.ai https://iai-robust-rearrangement.s3.us-east-2.amazonaws.com; do printf "%s -> " $u; curl -s -o /dev/null -m 15 -w "%{http_code}\n" -I "$u" 2>&1; done
echo "== env names"; env | cut -d= -f1 | grep -i -E "runpod|cuda|nvidia|conda" | sort | tr '\n' ' '
echo; echo "WORK=$WORK"; ls -la "$WORK" 2>&1 | head

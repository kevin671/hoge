#!/usr/bin/env bash
# TIMEOUT: 15m
# How does the peg actually approach the hole? Read the trajectories saved by 041.
source "$REPO/agent/env.sh"
cd "$REPO" || exit 1
for f in "$WORK"/traj/041_evalsweep_teacher_orig.npz "$WORK"/traj/041_evalsweep_bc50_orig.npz "$WORK"/traj/041_evalsweep_teacher_c1000.npz; do
  [ -f "$f" ] && python -c "
import sys, types; sys.modules['isaacgym']=types.ModuleType('isaacgym')
sys.argv=['dump','$f','2']
import runpy; runpy.run_module('pil.dump', run_name='__main__')" 2>&1 | cut -c1-300
done

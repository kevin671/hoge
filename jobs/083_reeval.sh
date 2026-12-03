#!/usr/bin/env bash
# TIMEOUT: 2h
# (second try; the first lacked a main guard) Several runs finished training but lost their evaluation workers (broken pipe). Their saved
# policies are evaluated again here, one after another, 300 episodes each.
source "$REPO/agent/env_ms.sh"
cd "$REPO" || exit 1
python -m ms.evalck peg 300 peg_uni_s0 peg_uni_s1 peg_scrimw_s0 peg_scrimw_s1 2>&1 | grep -E "^\[|Trace|Error" | cut -c1-200
python -m ms.evalck stack 300 small_uni_s0 small_w_s0 small_uni_s1 small_w_s1 short_uni_s0 short_w_s0 short_uni_s1 short_w_s1 2>&1 | grep -E "^\[|Trace|Error" | cut -c1-260
python -m ms.fig4 "$MS_RUNS/peg_scrim/scores.npy" peg_uni_s0 peg_uni_s1 peg_scrimw_s0 peg_scrimw_s1

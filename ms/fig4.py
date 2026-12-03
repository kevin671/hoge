"""Action error vs criticality on the demonstrations (the paper's Figure 4 analysis).
  python -m ms.fig4 SCORES.npy RUN_TAG [RUN_TAG ...]
Prints, per run: Spearman correlation between the policy's action error at a demo state and that
state's criticality score, and the mean error on the 10% most critical states vs the rest."""
import os
import sys
from pathlib import Path

import numpy as np


def rank(x):
    r = np.empty(len(x)); r[np.argsort(x, kind="stable")] = np.arange(len(x)); return r


sc = np.load(sys.argv[1])
top = sc >= np.percentile(sc, 90)
for tag in sys.argv[2:]:
    p = Path(os.environ["MS_RUNS"]) / tag / "demo_action_error.npy"
    if not p.exists():
        print(tag, "missing"); continue
    e = np.load(p)
    n = min(len(e), len(sc)); e, s, t = e[:n], sc[:n], top[:n]
    rho = float(np.corrcoef(rank(e), rank(s))[0, 1])
    print(f"{tag:28s} spearman {rho:+.3f} | error: all {e.mean():.5f}  top-10% critical {e[t].mean():.5f}  rest {e[~t].mean():.5f} | p50 {np.percentile(e,50):.5f} p99 {np.percentile(e,99):.5f}")

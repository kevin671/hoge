"""How noisy is the teacher? Two independently loaded copies of the teacher are queried at
the same visited states (copy A acts, copy B only labels). Their disagreement is the part of
the 'imitation error' that no student can remove, because the teacher's base policy samples.
  python -m pil.noise --teacher PATH --clearance orig --n-envs 512
"""
import argparse

from pil import common as C  # isaacgym first
import numpy as np

from pil import geom
from pil import data as D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--clearance", default="orig")
    ap.add_argument("--n-envs", type=int, default=512)
    a = ap.parse_args()
    env = C.make_env(a.n_envs, a.clearance)
    A, _ = C.load_actor(a.teacher)
    B, _ = C.load_actor(a.teacher)
    d = C.collect(env, A, teacher=B, beta=0.0, seed=4242)
    diff = d["actor_action"] - d["teacher_action"]  # (N,T,10): pos3, rot6d, gripper
    live = np.arange(diff.shape[1])[None, :] <= d["t_success"][:, None]
    crit = D.criticality(d["parts_poses"].reshape(-1, d["parts_poses"].shape[-1]), "gate").reshape(live.shape) > 0
    pos = np.linalg.norm(diff[..., :3], axis=-1) * 1e3
    # position within the 8-step chunk at which each step falls (both copies replan together)
    phase = np.arange(diff.shape[1]) % 8
    out = dict(success=float(d["success"].mean()), clearance=a.clearance)
    for name, m in [("all", live), ("crit", live & crit), ("noncrit", live & ~crit)]:
        out[f"pos_diff_mm_mean_{name}"] = float(pos[m].mean())
        out[f"pos_diff_mm_p50_{name}"] = float(np.percentile(pos[m], 50))
        out[f"pos_diff_mm_p90_{name}"] = float(np.percentile(pos[m], 90))
    out["pos_diff_mm_by_chunk_phase"] = [float(pos[:, phase == k][live[:, phase == k]].mean()) for k in range(8)]
    out["per_axis_std_mm_crit"] = (diff[..., :3][live & crit].std(axis=0) * 1e3).round(3).tolist()
    # how far apart are consecutive executed targets (scale of the motion itself)
    step = np.linalg.norm(np.diff(d["action"][..., :3], axis=1), axis=-1) * 1e3
    out["executed_step_mm_p50_crit"] = float(np.percentile(step[(live & crit)[:, 1:]], 50))
    out["executed_step_mm_p50_noncrit"] = float(np.percentile(step[(live & ~crit)[:, 1:]], 50))
    C.save_json(out, f"teacher_noise_{a.clearance}.json")
    C.log(out)
    C.log("NOISE_DONE")


if __name__ == "__main__":
    main()

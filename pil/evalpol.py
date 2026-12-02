"""Evaluate one policy on one peg variant. Writes a summary JSON (small) into RESULT_DIR
and the full trajectories (large) into $WORK/traj/.

  python -m pil.evalpol --ckpt PATH --clearance orig --n-envs 256 --rounds 1 --tag teacher
"""
import argparse
import os
from pathlib import Path

from pil import common as C  # isaacgym first
import numpy as np
import torch

from pil import geom, pegs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True, nargs="+", help="one or more checkpoints, evaluated in the same simulator")
    ap.add_argument("--tag", required=True, nargs="+")
    ap.add_argument("--clearance", default="orig")
    ap.add_argument("--randomness", default="low")
    ap.add_argument("--n-envs", type=int, default=256)
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--max-steps", type=int, default=C.MAX_STEPS)
    ap.add_argument("--save-traj", action="store_true")
    ap.add_argument("--action-horizon", type=int, nargs="*", default=[None], help="execute only this many steps of each predicted chunk before replanning")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    assert len(a.ckpt) == len(a.tag)

    import time

    t0 = time.time()
    env = C.make_env(a.n_envs, a.clearance, a.randomness, verbose=a.verbose)
    C.log(f"env created in {time.time()-t0:.0f}s; device {env.device}; num_envs {env.num_envs}")
    out_all = {}
    for path, tag0, ah in [(p, t, h) for p, t in zip(a.ckpt, a.tag) for h in a.action_horizon]:
        actor, cfg = C.load_actor(path)
        tag = tag0 if ah is None else f"{tag0}_ah{ah}"
        if ah is not None:
            actor.action_horizon = ah
        C.log(f"[{tag}] loaded {path}: {type(actor).__name__}, obs_h={actor.obs_horizon} pred_h={actor.pred_horizon} act_h={actor.action_horizon}")
        rs = []
        for r in range(a.rounds):
            t1 = time.time()
            d = C.collect(env, actor, max_steps=a.max_steps, seed=1000 + r)
            dt = time.time() - t1
            C.log(f"[{tag}] round {r}: success {d['success'].mean():.3f}  ({a.n_envs*a.max_steps/dt:.0f} env-steps/s, {dt:.0f}s)")
            rs.append(d)
        d = {k: np.concatenate([x[k] for x in rs], axis=0) for k in rs[0]}
        g = geom.gate(d["parts_poses"])
        s = d["success"]
        summ = dict(
            tag=tag, ckpt=str(path), clearance=a.clearance, clearance_mm=pegs.clearance_mm(a.clearance), randomness=a.randomness,
            n=int(len(s)), success_rate=float(s.mean()), reached_gate=float(g["reached"].mean()),
            t_success_p50=float(np.percentile(d["t_success"][s], 50)) if s.any() else None,
            gate_all=geom.summarize_gate(g), gate_success=geom.summarize_gate(g, s), gate_fail=geom.summarize_gate(g, ~s),
            first_parts_poses=d["parts_poses"][0, 0].round(4).tolist(), last_parts_poses=d["parts_poses"][0, -1].round(4).tolist(),
            first_robot_state=d["robot_state"][0, 0].round(4).tolist(), first_action=d["action"][0, 0].round(4).tolist(),
            moved_mm=[float(np.linalg.norm(d["parts_poses"][:, -1, i:i+3] - d["parts_poses"][:, 0, i:i+3], axis=-1).mean() * 1e3) for i in (0, 7, 14)],
            init_pos_std_mm=(d["parts_poses"][:, 0, :3].std(axis=0) * 1e3).round(3).tolist(),
        )
        out_all[tag] = summ
        C.save_json(summ, f"eval_{tag}_{a.clearance}.json")
        C.log(f"[{tag}] {a.clearance}: success {summ['success_rate']:.3f}; gate(all) {summ['gate_all']}")
        if a.save_traj:
            p = Path(os.environ.get("WORK", ".")) / "traj"
            p.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(p / f"{os.environ.get('JOB_NAME','job')}_{tag}_{a.clearance}.npz", **d)
        del actor
        torch.cuda.empty_cache()
    C.log("EVAL_DONE")


if __name__ == "__main__":
    main()

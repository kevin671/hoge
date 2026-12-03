"""Train a student on one peg variant, offline or with DAgger, optionally with
criticality weights, and measure success and imitation error as training proceeds.

Offline : n_demos successful teacher episodes, then `steps` gradient steps.
DAgger  : round 0 is identical to offline with n_demos episodes; each later round
          runs a student/teacher mixture, labels every visited state with the teacher's
          action, adds those episodes, and trains `steps_per_round` more steps.

Everything small goes to RESULT_DIR (metrics_<tag>.json); checkpoints go to $WORK/runs/<tag>/.
"""
import argparse
import copy
import os
import time
from pathlib import Path

from pil import common as C  # isaacgym first
import numpy as np
import torch
from omegaconf import OmegaConf

from pil import data as D
from pil import geom, pegs


class EMA:
    def __init__(self, module, decay=0.999):
        self.m, self.decay = module, decay
        self.shadow = [p.detach().clone() for p in module.parameters()]
        self.backup = None

    @torch.no_grad()
    def update(self):
        for s, p in zip(self.shadow, self.m.parameters()):
            s.mul_(self.decay).add_(p.detach(), alpha=1 - self.decay)

    @torch.no_grad()
    def swap_in(self):
        self.backup = [p.detach().clone() for p in self.m.parameters()]
        for s, p in zip(self.shadow, self.m.parameters()):
            p.copy_(s)

    @torch.no_grad()
    def swap_out(self):
        for b, p in zip(self.backup, self.m.parameters()):
            p.copy_(b)
        self.backup = None


def weighted_loss(actor, batch):
    """Same loss as DiffusionPolicy.compute_loss, with a per-window weight."""
    if hasattr(actor, "per_sample_loss"):  # per-step deterministic student
        per = actor.per_sample_loss(batch)
        w = batch["weight"]
        return (per * w).sum() / w.sum(), per.detach()
    nact = batch["action"]
    obs_cond = actor._training_obs({"obs": batch["obs"].clone(), "action": nact}, flatten=actor.flatten_obs)
    noise = torch.randn_like(nact)
    ts = torch.randint(0, actor.train_noise_scheduler.config.num_train_timesteps, (nact.shape[0],), device=nact.device).long()
    noisy = actor.train_noise_scheduler.add_noise(nact, noise, ts)
    pred = actor.model(noisy, ts, global_cond=obs_cond.float())
    per = actor.loss_fn(pred, noise)
    per = per.mean(dim=list(range(1, per.dim()))) if per.dim() > 1 else per
    w = batch["weight"]
    return (per * w).sum() / w.sum(), per.detach()


@torch.no_grad()
def demo_error(actor, chunks, n=4096, seed=0):
    """Imitation error on held-in demonstration states: mean distance (mm) between the
    student's sampled target position and the label, over the steps it would execute."""
    g = torch.Generator(device=chunks.dev); g.manual_seed(seed)
    b = chunks.sample(min(n, chunks.n_windows), generator=g)
    if hasattr(actor, "per_sample_loss"):
        act = actor.normalizer(actor.predict(b["obs"]), "action", forward=False)
        e = (act[:, :3] - b["action_raw"][:, 0, :3]).norm(dim=-1) * 1e3
        c = b["crit"] > 0
        f = lambda x: float(x.mean()) if x.numel() else None
        return dict(demo_err_mm=f(e), demo_err_mm_crit=f(e[c]), demo_err_mm_noncrit=f(e[~c]))
    nobs = actor._training_obs({"obs": b["obs"].clone()}, flatten=actor.flatten_obs)
    actor.prev_naction = None
    nact = actor._normalized_action(nobs)
    actor.prev_naction = None
    act = actor.normalizer(nact, "action", forward=False)
    A = chunks.act_h
    e = (act[:, :A, :3] - b["action_raw"][:, :A, :3]).norm(dim=-1).mean(dim=1) * 1e3
    c = b["crit"] > 0
    f = lambda x: float(x.mean()) if x.numel() else None
    return dict(demo_err_mm=f(e), demo_err_mm_crit=f(e[c]), demo_err_mm_noncrit=f(e[~c]))


def rollout_stats(d):
    """Success, arrival state at the gate, and on-policy imitation error (if a teacher was queried)."""
    s = d["success"]
    g = geom.gate(d["parts_poses"])
    out = dict(success_rate=float(s.mean()), reached_gate=float(g["reached"].mean()), gate=geom.summarize_gate(g))
    if "teacher_action" in d:
        e = np.linalg.norm(d["actor_action"][..., :3] - d["teacher_action"][..., :3], axis=-1) * 1e3  # (N,T) mm
        crit = D.criticality(d["parts_poses"].reshape(-1, d["parts_poses"].shape[-1]), "gate").reshape(e.shape) > 0
        live = np.arange(e.shape[1])[None, :] <= d["t_success"][:, None]  # ignore steps after success
        f = lambda m: float(e[m].mean()) if m.any() else None
        out.update(onpol_err_mm=f(live), onpol_err_mm_crit=f(live & crit), onpol_err_mm_noncrit=f(live & ~crit),
                   crit_step_frac=float((live & crit).sum() / max(live.sum(), 1)))
    return out


def get_demos(env, teacher, n, cache, max_rounds=40):
    """n successful pure-teacher episodes for this peg variant (cached on disk)."""
    store = None
    if cache.exists():
        z = np.load(cache)
        store = {k: z[k] for k in z.files}
        C.log(f"demo cache {cache}: {len(store['episode_ends'])} episodes")
    r = 0
    while store is None or len(store["episode_ends"]) < n:
        d = C.collect(env, teacher, seed=50_000 + r + (0 if store is None else len(store["episode_ends"])))
        C.log(f"teacher demos round {r}: success {d['success'].mean():.3f}")
        new = D.episodes_from_rollout(d, labels="action", keep="success")
        store = new if store is None else D.concat([store, new])
        r += 1
        assert r < max_rounds and store is not None, "teacher is not producing successful demos"
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, **store)
    return D.head(store, n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--template", default=None, help="checkpoint whose config defines the student architecture (chunked diffusion students)")
    ap.add_argument("--student", choices=["diffusion", "mlp"], default="diffusion")
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--start-delay", type=float, default=0.0, help="seconds to wait before creating the simulator (stagger parallel runs)")
    ap.add_argument("--clearance", default="orig")
    ap.add_argument("--randomness", default="low")
    ap.add_argument("--n-envs", type=int, default=512)
    ap.add_argument("--method", choices=["offline", "dagger"], default="offline")
    ap.add_argument("--n-demos", type=int, default=1000)
    ap.add_argument("--steps", type=int, default=20000, help="gradient steps on the initial demos")
    ap.add_argument("--rounds", type=int, default=0, help="DAgger rounds after the initial phase")
    ap.add_argument("--steps-per-round", type=int, default=2000)
    ap.add_argument("--per-round", type=int, default=None, help="episodes added per DAgger round (default: n-envs)")
    ap.add_argument("--beta", type=float, default=0.5, help="probability of executing the teacher's action in DAgger rounds")
    ap.add_argument("--keep", choices=["all", "success"], default="all")
    ap.add_argument("--weight", type=float, default=0.0, help="extra weight on critical windows (0 = plain BC)")
    ap.add_argument("--crit", default="gate")
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--ema", type=float, default=0.999)
    ap.add_argument("--eval-every", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only-demos", action="store_true", help="build the demo cache for this variant and exit")
    ap.add_argument("--override", nargs="*", default=[], help="dotlist overrides for the student config, e.g. actor.pred_horizon=16")
    a = ap.parse_args()

    torch.manual_seed(a.seed); np.random.seed(a.seed)
    dev = "cuda:0"
    W = Path(os.environ.get("WORK", "."))
    run_dir = W / "runs" / a.tag; run_dir.mkdir(parents=True, exist_ok=True)
    time.sleep(a.start_delay)
    env = C.make_env(a.n_envs, a.clearance, a.randomness)
    teacher, tcfg = C.load_actor(a.teacher, dev)

    if a.student == "mlp":
        from pil.mlp import MLPPolicy
        import copy as _copy
        student = MLPPolicy(_copy.deepcopy(teacher.normalizer), width=a.width, depth=a.depth, device=dev)
        cfg = OmegaConf.create(dict(kind="pil_mlp", **student.cfg))
    else:
        from src.behavior import get_actor
        tmpl = torch.load(a.template, map_location="cpu")
        cfg = OmegaConf.create(tmpl["config"]); OmegaConf.set_struct(cfg, False)
        cfg = OmegaConf.merge(cfg, OmegaConf.from_dotlist(a.override))
        student = get_actor(cfg=cfg, device=dev)
        student.normalizer.load_state_dict(teacher.normalizer.state_dict())  # one normaliser for every run
        student.to(dev)
    n_par = sum(p.numel() for p in student.model.parameters())
    C.log(f"student {type(student).__name__}: {n_par/1e6:.1f}M params, obs_h={student.obs_horizon} pred_h={student.pred_horizon} act_h={student.action_horizon}")

    demos = get_demos(env, teacher, a.n_demos, W / "demos" / f"{a.clearance}_{a.randomness}.npz")
    if a.only_demos:
        C.log(f"demo cache ready: {len(demos['episode_ends'])} episodes"); return
    stores = [demos]
    mk = lambda: D.Chunks(D.concat(stores), student.normalizer, student.obs_horizon, student.pred_horizon, student.action_horizon, crit_spec=a.crit, device=dev)
    chunks = mk()
    demo_chunks = chunks
    C.log(f"data: {chunks.n_episodes} episodes, {chunks.n_steps} steps, {chunks.n_windows} windows, critical fraction {chunks.crit_frac:.3f}")

    params = [p for p in student.model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=1e-6)
    total = a.steps + a.rounds * a.steps_per_round
    warm = min(500, max(1, total // 20))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / warm) * 0.5 * (1 + np.cos(np.pi * min(s, total) / total)))
    ema = EMA(student.model, a.ema)
    meta = dict(vars(a), n_params=n_par, clearance_mm=pegs.clearance_mm(a.clearance), total_steps=total)
    log = dict(meta=meta, evals=[])
    step, t0, run_loss = 0, time.time(), []

    def save():
        C.save_json(log, f"metrics_{a.tag}.json")

    def evaluate(phase):
        student.eval(); ema.swap_in()
        try:
            d = C.collect(env, student, teacher=teacher, beta=0.0, seed=7_000_000 + step)
            m = dict(step=step, phase=phase, n_episodes=chunks.n_episodes, minutes=(time.time() - t0) / 60,
                     train_loss=float(np.mean(run_loss[-200:])) if run_loss else None)
            m.update(rollout_stats(d)); m.update(demo_error(student, demo_chunks))
        finally:
            ema.swap_out(); student.train()
        log["evals"].append(m); save()
        torch.save({"config": OmegaConf.to_container(cfg, resolve=True), "model_state_dict": student.state_dict(), "step": step}, run_dir / "last.pt")
        try:
            m["git"] = os.popen(f"git -C {os.environ.get('REPO', '.')} rev-parse --short HEAD").read().strip()
        except Exception:
            pass
        C.log(f"[{a.tag}] step {step} ({phase}) n_ep {m['n_episodes']}: success {m['success_rate']:.3f} | demo err {m['demo_err_mm']:.2f} (crit {m['demo_err_mm_crit']}) | on-policy err {m['onpol_err_mm']:.2f} (crit {m['onpol_err_mm_crit']}) | gate lat p90 {m['gate'].get('lat_mm_p90')}")
        return m

    def train(n):
        nonlocal step
        student.train()
        for _ in range(n):
            b = chunks.sample(a.batch, lam=a.weight)
            loss, _ = weighted_loss(student, b)
            opt.zero_grad(set_to_none=True); loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step(); sched.step(); ema.update()
            run_loss.append(loss.item()); step += 1
            if step % 1000 == 0:
                C.log(f"[{a.tag}] step {step}/{total} loss {np.mean(run_loss[-1000:]):.4f} ({(time.time()-t0)/step*1000:.0f}s per 1k steps)")
            if step % a.eval_every == 0 and step <= a.steps:
                evaluate("train")

    # the teacher's own numbers on this variant, for reference
    d = C.collect(env, teacher, seed=123)
    log["teacher"] = dict(success_rate=float(d["success"].mean()), gate=geom.summarize_gate(geom.gate(d["parts_poses"])))
    C.log(f"teacher on {a.clearance}: success {log['teacher']['success_rate']:.3f}; gate {log['teacher']['gate']}")
    save()

    train(a.steps)
    if not log["evals"] or log["evals"][-1]["step"] != step:
        evaluate("offline_end")
    else:
        log["evals"][-1]["phase"] = "offline_end"; save()
    for r in range(1, a.rounds + 1):
        student.eval(); ema.swap_in()
        d = C.collect(env, student, teacher=teacher, beta=a.beta, seed=9_000_000 + r)
        ema.swap_out(); student.train()
        if a.per_round is not None and a.per_round < env.num_envs:
            d = {k: v[: a.per_round] for k, v in d.items()}
        new = D.episodes_from_rollout(d, labels="teacher_action", keep=a.keep)
        C.log(f"[{a.tag}] round {r}: mixture (beta={a.beta}) success {d['success'].mean():.3f}; adding {0 if new is None else len(new['episode_ends'])} episodes")
        if new is not None:
            stores.append(new); chunks = mk()
        train(a.steps_per_round)
        evaluate(f"dagger_round_{r}")
    log["done"] = True; save()
    C.log("RUN_DONE")


if __name__ == "__main__":
    main()

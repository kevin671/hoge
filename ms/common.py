"""ManiSkill2 helpers for the SCRIM reproduction: data, policy, parallel evaluation."""
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

CONTROL = "pd_ee_delta_pose"
DEMO = "{root}/v0/rigid_body/{task}/trajectory.state.pd_ee_delta_pose.h5"
TASKS = {"stack": "StackCube-v0", "peg": "PegInsertionSide-v0"}


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def result_dir():
    d = Path(os.environ.get("RESULT_DIR", ".")); d.mkdir(parents=True, exist_ok=True); return d


def save_json(obj, name):
    (result_dir() / name).write_text(json.dumps(obj, indent=1, default=float))


def load_demos(task, root=None, only_success=True):
    """Returns a list of episodes: dict(obs (T,D), act (T,A)). obs[t] is the state before act[t]."""
    import h5py

    root = root or os.environ["MS_DEMOS"]
    p = DEMO.format(root=root, task=TASKS.get(task, task))
    eps = []
    with h5py.File(p, "r") as f:
        for k in sorted(f.keys(), key=lambda s: int(s.split("_")[-1])):
            g = f[k]
            obs, act = g["obs"][:], g["actions"][:]
            ok = bool(g["success"][-1]) if "success" in g else True
            if only_success and not ok:
                continue
            eps.append(dict(obs=obs[: len(act)].astype(np.float32), act=act.astype(np.float32)))
    return eps


class Policy(nn.Module):
    """Deterministic policy on a window of the last H observations (zero-padded at episode start
    by repeating the first observation). Normalisation statistics are stored in the module."""

    def __init__(self, obs_dim, act_dim, hist=1, width=512, depth=4, chunk=1):
        super().__init__()
        self.hist, self.obs_dim, self.act_dim, self.chunk = hist, obs_dim, act_dim, chunk
        self.register_buffer("mu", torch.zeros(obs_dim)); self.register_buffer("sd", torch.ones(obs_dim))
        layers, d = [], obs_dim * hist
        for _ in range(depth):
            layers += [nn.Linear(d, width), nn.Mish()]; d = width
        self.net = nn.Sequential(*layers, nn.Linear(d, act_dim * chunk))
        self.cfg = dict(obs_dim=obs_dim, act_dim=act_dim, hist=hist, width=width, depth=depth, chunk=chunk)

    def forward(self, obs_hist):  # (B, H, D) raw observations -> (B, A) or, with chunks, (B, K, A)
        x = (obs_hist - self.mu) / self.sd
        y = self.net(x.flatten(1))
        return y if self.chunk == 1 else y.view(len(y), self.chunk, self.act_dim)

    @torch.no_grad()
    def act(self, obs_hist):
        """The next action only (the first of the chunk)."""
        y = self.forward(obs_hist).clamp(-1, 1)
        return y if self.chunk == 1 else y[:, 0]

    @torch.no_grad()
    def act_chunk(self, obs_hist):
        """(B, K, A): the actions to execute before looking again."""
        y = self.forward(obs_hist).clamp(-1, 1)
        return y[:, None] if self.chunk == 1 else y


def chunk_targets(eps, chunk):
    """(M, K, A): the next K demonstrated actions at every step, padded by repeating the last one."""
    out = []
    for e in eps:
        a = e["act"]
        pa = np.concatenate([a, np.repeat(a[-1:], chunk - 1, axis=0)], axis=0)
        out.append(pa[np.arange(len(a))[:, None] + np.arange(chunk)[None]])
    return np.concatenate(out)


class Runner:
    """Executes a policy on n parallel environments, re-querying it only when an environment's
    queue of chunked actions is empty. For chunk=1 this is plain closed-loop control."""

    def __init__(self, pol, n):
        self.pol, self.q = pol, [[] for _ in range(n)]

    def reset(self, i):
        self.q[i] = []

    def __call__(self, hists, device="cpu"):
        need = [i for i, q in enumerate(self.q) if not q]
        if need:
            x = torch.from_numpy(np.stack([np.stack(hists[i][-self.pol.hist:]) for i in need])).to(device)
            ch = self.pol.act_chunk(x) if hasattr(self.pol, "act_chunk") else self.pol.act(x)[:, None]
            for i, c in zip(need, ch):
                self.q[i] = list(c)
        return torch.stack([q.pop(0) for q in self.q])


def windows(eps, hist, seq=False):
    """Flat training set: X (M,H,D), Y (M,A), plus episode id and step index per sample.
    With seq=True, Y is (M,H,A): the action at every position of the window."""
    X, Y, E, T = [], [], [], []
    for i, e in enumerate(eps):
        o, a = e["obs"], e["act"]
        pad = np.concatenate([np.repeat(o[:1], hist - 1, axis=0), o], axis=0)
        idx = np.arange(len(a))[:, None] + np.arange(hist)[None]
        X.append(pad[idx]); E.append(np.full(len(a), i)); T.append(np.arange(len(a)))
        if seq:
            pa = np.concatenate([np.repeat(a[:1], hist - 1, axis=0), a], axis=0)
            Y.append(pa[idx])
        else:
            Y.append(a)
    return np.concatenate(X), np.concatenate(Y), np.concatenate(E), np.concatenate(T)


def save_policy(pol, path, extra=None):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save(dict(cfg=pol.cfg, sd={k: v.cpu() for k, v in pol.state_dict().items()}, extra=extra or {}), path)


def load_policy(path, device="cpu"):
    c = torch.load(path, map_location="cpu")
    if c["cfg"].get("kind") == "bet":
        from ms.bet import BeT
        pol = BeT(**c["cfg"])
    else:
        pol = Policy(**c["cfg"])
    pol.load_state_dict(c["sd"]); pol.to(device).eval()
    return pol


# ---------- parallel evaluation: each worker owns one CPU environment and a CPU copy of the policy

def _worker(args):
    task, ckpt, seeds, noise = args
    import gymnasium as gym
    import mani_skill2.envs  # noqa: F401

    torch.set_num_threads(1)
    pol = load_policy(ckpt)
    env = gym.make(TASKS.get(task, task), obs_mode="state", control_mode=CONTROL)
    rng = np.random.default_rng(seeds[0])
    out = []
    for s in seeds:
        o, _ = env.reset(seed=int(s))
        h = [o.astype(np.float32)] * pol.hist
        succ, steps, ever = False, 0, {}
        run = Runner(pol, 1)
        while True:
            a = run([h])[0].numpy()
            if noise > 0:
                a = np.clip(a + rng.uniform(-noise, noise, size=a.shape), -1, 1)
            o, r, term, trunc, info = env.step(a)
            h.append(o.astype(np.float32)); steps += 1
            for k_, v_ in info.items():  # which sub-goals were ever reached (grasped, placed, ...)
                if isinstance(v_, (bool, np.bool_)):
                    ever[k_] = ever.get(k_, False) or bool(v_)
            if info.get("success", False):
                succ = True; break
            if term or trunc:
                break
        out.append((int(s), bool(succ), steps, ever))
    env.close()
    return out


def evaluate(task, ckpt, n=100, procs=20, seed0=10_000, noise=0.0):
    """Success rate over n episodes with fixed seeds (same initial states for every policy)."""
    import multiprocessing as mp

    seeds = np.arange(seed0, seed0 + n)
    chunks = [c for c in np.array_split(seeds, procs) if len(c)]
    with mp.get_context("spawn").Pool(len(chunks)) as pool:
        res = pool.map(_worker, [(task, str(ckpt), c.tolist(), noise) for c in chunks])
    flat = [x for r in res for x in r]
    succ = np.array([x[1] for x in flat])
    keys = sorted({k for x in flat for k in x[3]})
    ever = {k: float(np.mean([x[3].get(k, False) for x in flat])) for k in keys}
    return dict(success_rate=float(succ.mean()), n=int(len(succ)), mean_steps=float(np.mean([x[2] for x in flat])), ever=ever)

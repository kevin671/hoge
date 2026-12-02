"""Episode store and chunk sampling for training (torch, lives on the GPU)."""
import numpy as np
import torch

from pil import geom

PAD_AFTER_SUCCESS = 30  # same padding the original pipeline keeps after the success step


def episodes_from_rollout(d, labels="action", keep="success", max_steps=None):
    """Turn a collect() result into a flat episode store.
    labels: which recorded action is the training target ('action' = executed, 'teacher_action').
    keep  : 'success' (only successful episodes) or 'all'."""
    N, T = d["reward"].shape
    sel = np.where(d["success"])[0] if keep == "success" else np.arange(N)
    obs, act, pp, ends, n = [], [], [], [], 0
    for i in sel:
        L = min(int(d["t_success"][i]) + 1 + PAD_AFTER_SUCCESS, T) if d["success"][i] else T
        obs.append(np.concatenate([d["robot_state"][i, :L], d["parts_poses"][i, :L]], axis=-1))
        act.append(d[labels][i, :L])
        pp.append(d["parts_poses"][i, :L])
        n += L
        ends.append(n)
    if not ends:
        return None
    return dict(obs=np.concatenate(obs).astype(np.float32), action=np.concatenate(act).astype(np.float32),
                parts_poses=np.concatenate(pp).astype(np.float32), episode_ends=np.asarray(ends, dtype=np.int64))


def concat(stores):
    stores = [s for s in stores if s is not None]
    out, off, ends = {}, 0, []
    for k in ["obs", "action", "parts_poses"]:
        out[k] = np.concatenate([s[k] for s in stores])
    for s in stores:
        ends.append(s["episode_ends"] + off)
        off += len(s["obs"])
    out["episode_ends"] = np.concatenate(ends)
    return out


def head(store, n_episodes):
    """First n episodes of a store."""
    e = store["episode_ends"][:n_episodes]
    m = int(e[-1])
    return dict(obs=store["obs"][:m], action=store["action"][:m], parts_poses=store["parts_poses"][:m], episode_ends=e)


def criticality(parts_poses, spec):
    """Per-step 0/1 marker of the precision-critical phase.
    'gate' : the peg bottom is within 10 mm above the hole top or already inside, and over the hole block.
    'none' : all zeros."""
    if spec in (None, "none"):
        return np.zeros(len(parts_poses), dtype=np.float32)
    r = geom.rel(parts_poses)
    if spec == "gate":
        c = (r["dz"] <= geom.HOLE_DEPTH + 10e-3) & (np.abs(r["dx"]) < 12.5e-3) & (np.abs(r["dy"]) < 12.5e-3)
        return c.astype(np.float32)
    raise ValueError(spec)


class Chunks:
    """Uniform sampler over (state, action-chunk) windows with optional per-window weights."""

    def __init__(self, store, normalizer, obs_h, pred_h, act_h, robot_dim=16, crit_spec="gate", device="cuda:0"):
        self.obs_h, self.pred_h, self.act_h, self.dev = obs_h, pred_h, act_h, device
        obs = torch.from_numpy(store["obs"]).to(device)
        act = torch.from_numpy(store["action"]).to(device)
        with torch.no_grad():
            nrs = normalizer(obs[:, :robot_dim], "robot_state", forward=True)
            npp = normalizer(obs[:, robot_dim:], "parts_poses", forward=True)
            self.nobs = torch.cat([nrs, npp], dim=-1).float()
            self.nact = normalizer(act, "action", forward=True).float()
        self.act_raw = act
        ends = store["episode_ends"]
        starts = np.r_[0, ends[:-1]]
        M = len(obs)
        ep_first = np.zeros(M, dtype=np.int64)
        ep_last = np.zeros(M, dtype=np.int64)
        ok = np.zeros(M, dtype=bool)
        for s, e in zip(starts, ends):
            ep_first[s:e], ep_last[s:e] = s, e - 1
            ok[s:max(s + 1, e - act_h + 1)] = True  # a window may be padded by at most pred_h - act_h steps
        self.ep_first = torch.from_numpy(ep_first).to(device)
        self.ep_last = torch.from_numpy(ep_last).to(device)
        self.valid = torch.from_numpy(np.where(ok)[0]).to(device)
        self.crit_step = torch.from_numpy(criticality(store["parts_poses"], crit_spec)).to(device)
        # a window is critical if any step it will execute (the first act_h) is critical
        c = self.crit_step[(self.valid[:, None] + torch.arange(act_h, device=device)[None]).clamp(max=M - 1).minimum(self.ep_last[self.valid][:, None])]
        self.crit_window = c.max(dim=1).values
        self.n_episodes, self.n_steps, self.n_windows = len(ends), M, len(self.valid)
        self.crit_frac = float(self.crit_window.mean())

    def sample(self, B, lam=0.0, generator=None):
        j = torch.randint(0, self.n_windows, (B,), device=self.dev, generator=generator)
        return self.get(j, lam)

    def get(self, j, lam=0.0):
        i = self.valid[j]
        ai = (i[:, None] + torch.arange(self.pred_h, device=self.dev)[None]).minimum(self.ep_last[i][:, None])
        oi = (i[:, None] + torch.arange(-(self.obs_h - 1), 1, device=self.dev)[None]).maximum(self.ep_first[i][:, None])
        crit = self.crit_window[j]
        return dict(obs=self.nobs[oi], action=self.nact[ai], action_raw=self.act_raw[ai], crit=crit, weight=1.0 + lam * crit)

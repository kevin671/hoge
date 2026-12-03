"""SCRIM (Ciftci et al., CoRL 2026), reimplemented from the paper's text (Sec. 4, App. A.1, A.4).

Phase 1: freeze the base policy pi. Train, with SAC, an adversary that adds a bounded disturbance
         delta = eps * tanh(mu(s)) to pi's action, and a twin critic Q(s, executed action).
         Reward: -1 at the step the task succeeds (episode ends), 0 otherwise. The adversary
         maximises return, i.e. it tries to prevent success.
Phase 2: score every demonstration state around the expert action:
         dQ(s) = Qbar(s, a_E + delta_pi(s)) - Qbar(s, a_E),  Qbar = min of the target critics.
Then    : z-score the scores, softmax with a temperature chosen so that the effective sample size
         of the resulting distribution hits a target (ESS%), and save it as sampling weights.

  python -m ms.scrim --task stack --base RUN/last.pt --tag stack_scrim --eps 0.005 --steps 200000 --ess 44.7

Not specified in the paper and chosen here: discount 0.99, network sizes, learning rates,
16 parallel environments, one gradient step per environment step.
"""
import argparse
import multiprocessing as mp
import os
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from ms import common as C


def _env_worker(conn, task, seed):
    import gymnasium as gym
    import mani_skill2.envs  # noqa: F401

    env = gym.make(C.TASKS.get(task, task), obs_mode="state", control_mode=C.CONTROL)
    rng = np.random.default_rng(seed)
    o, _ = env.reset(seed=int(rng.integers(1 << 30)))
    conn.send(o.astype(np.float32))
    while True:
        a = conn.recv()
        if a is None:
            break
        o2, r, term, trunc, info = env.step(a)
        succ = bool(info.get("success", False))
        done = succ or term or trunc
        nxt = o2
        if done:
            nxt, _ = env.reset(seed=int(rng.integers(1 << 30)))
        conn.send((o2.astype(np.float32), succ, done, nxt.astype(np.float32)))
    env.close()


class VecEnv:
    def __init__(self, task, n, seed=0):
        ctx = mp.get_context("spawn")
        self.conns, self.procs = [], []
        for i in range(n):
            a, b = ctx.Pipe()
            p = ctx.Process(target=_env_worker, args=(b, task, seed * 1000 + i), daemon=True)
            p.start(); self.conns.append(a); self.procs.append(p)
        self.obs = np.stack([c.recv() for c in self.conns])

    def step(self, acts):
        for c, a in zip(self.conns, acts):
            c.send(a)
        res = [c.recv() for c in self.conns]
        o2 = np.stack([r[0] for r in res]); succ = np.array([r[1] for r in res]); done = np.array([r[2] for r in res])
        self.obs = np.stack([r[3] for r in res])
        return o2, succ, done

    def close(self):
        for c in self.conns:
            c.send(None)


def mlp(i, o, w=256, ln=False):
    L = [nn.Linear(i, w)] + ([nn.LayerNorm(w)] if ln else []) + [nn.ReLU(), nn.Linear(w, w), nn.ReLU(), nn.Linear(w, o)]
    return nn.Sequential(*L)


class Adversary(nn.Module):
    def __init__(self, obs_dim, act_dim, eps, mu, sd):
        super().__init__()
        self.net = mlp(obs_dim, 2 * act_dim)
        self.eps = eps
        self.register_buffer("mu", mu.clone()); self.register_buffer("sd", sd.clone())

    def dist(self, s):
        m, ls = self.net((s - self.mu) / self.sd).chunk(2, -1)
        return m, ls.clamp(-5, 2)

    def sample(self, s):
        m, ls = self.dist(s)
        u = m + ls.exp() * torch.randn_like(m)
        t = torch.tanh(u)
        logp = (-0.5 * ((u - m) / ls.exp()) ** 2 - ls - 0.9189385).sum(-1) - torch.log(1 - t ** 2 + 1e-6).sum(-1)
        return self.eps * t, logp

    def mean(self, s):
        return self.eps * torch.tanh(self.dist(s)[0])


class Critic(nn.Module):
    def __init__(self, obs_dim, act_dim, mu, sd):
        super().__init__()
        self.q1, self.q2 = mlp(obs_dim + act_dim, 1, ln=True), mlp(obs_dim + act_dim, 1, ln=True)
        self.register_buffer("mu", mu.clone()); self.register_buffer("sd", sd.clone())

    def forward(self, s, a):
        x = torch.cat([(s - self.mu) / self.sd, a], -1)
        return self.q1(x).squeeze(-1), self.q2(x).squeeze(-1)

    def qmin(self, s, a):
        return torch.min(*self.forward(s, a))


def ess_weights(scores, target_pct):
    """Softmax of z-scored scores at the temperature whose ESS% equals target_pct (bisection)."""
    z = (scores - scores.mean()) / (scores.std() + 1e-8)

    def p_of(T):
        x = z / T; x = x - x.max(); p = np.exp(x); return p / p.sum()

    def ess(T):
        p = p_of(T); return 100.0 / (len(p) * (p ** 2).sum())

    lo, hi = 1e-3, 1e4
    for _ in range(100):
        mid = np.sqrt(lo * hi)
        if ess(mid) < target_pct:
            lo = mid
        else:
            hi = mid
    T = np.sqrt(lo * hi)
    return p_of(T), T, ess(T)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--eps", type=float, default=0.005)
    ap.add_argument("--steps", type=int, default=200_000)
    ap.add_argument("--ess", type=float, nargs="+", default=[44.7])
    ap.add_argument("--gamma", type=float, default=0.99)
    ap.add_argument("--n-envs", type=int, default=16)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--warmup", type=int, default=5000)
    ap.add_argument("--clean-steps", type=int, default=30000, help="first run the base policy without any disturbance, to check its success rate in this loop")
    ap.add_argument("--utd", type=float, default=0.25, help="gradient steps per environment step")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="cuda:0")
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    dev = a.device
    pi = C.load_policy(a.base, dev)
    D, A, H = pi.obs_dim, pi.act_dim, pi.hist
    adv = Adversary(D, A, a.eps, pi.mu, pi.sd).to(dev)
    crit = Critic(D, A, pi.mu, pi.sd).to(dev); targ = Critic(D, A, pi.mu, pi.sd).to(dev); targ.load_state_dict(crit.state_dict())
    # A second critic without the entropy bonus, evaluated on the deterministic adversary: its
    # values stay in [-1, 0] (minus the discounted probability of success), which the SAC soft
    # critic's do not. Scores are saved from both.
    pc = Critic(D, A, pi.mu, pi.sd).to(dev); pt_ = Critic(D, A, pi.mu, pi.sd).to(dev); pt_.load_state_dict(pc.state_dict())
    opc = torch.optim.Adam(pc.parameters(), 3e-4)
    log_alpha = torch.zeros((), device=dev, requires_grad=True)
    oa, oc, oal = (torch.optim.Adam(adv.parameters(), 3e-4), torch.optim.Adam(crit.parameters(), 3e-4), torch.optim.Adam([log_alpha], 3e-4))
    cap = a.steps + a.n_envs
    B = dict(s=torch.zeros(cap, D), ab=torch.zeros(cap, A), dl=torch.zeros(cap, A), r=torch.zeros(cap), d=torch.zeros(cap), s2=torch.zeros(cap, D), ab2=torch.zeros(cap, A))
    B = {k: v.to(dev) for k, v in B.items()}
    n = 0
    env = VecEnv(a.task, a.n_envs, a.seed)
    hist = [[o] * H for o in env.obs]
    ep_succ, ep_n, last_log, stats = 0, 0, 0, []
    run = Path(os.environ.get("MS_RUNS", ".")) / a.tag; run.mkdir(parents=True, exist_ok=True)

    runner = C.Runner(pi, a.n_envs)

    def base_act(hists, peek=False):
        """Base action for every environment. peek=True: what the base policy would do at these
        states without consuming its queued chunk (used only for the bootstrap target)."""
        with torch.no_grad():
            if peek:
                fresh = pi.act(torch.from_numpy(np.stack([np.stack(h[-H:]) for h in hists])).to(dev))
                return torch.stack([(q[0].to(dev) if q else fresh[i]) for i, q in enumerate(runner.q)])
            return runner(hists, dev).to(dev)

    ab = base_act(hist)
    # sanity check: the undisturbed base policy in exactly this loop
    cs, cn, c = 0, 0, 0
    while c < a.clean_steps:
        o2, succ, done = env.step(ab.cpu().numpy())
        h2 = [h + [o] for h, o in zip(hist, o2)]
        for i in np.where(done)[0]:
            runner.reset(i)
        hist = [([env.obs[i]] * H if done[i] else h2[i][-H:]) for i in range(len(o2))]
        ab = base_act(hist); cs += int(succ.sum()); cn += int(done.sum()); c += len(o2)
    clean = cs / max(cn, 1)
    C.log(f"[{a.tag}] clean base policy in this loop: success {clean:.2f} over {cn} episodes")
    carry = 0.0
    while n < a.steps:
        s = torch.from_numpy(env.obs).to(dev)
        with torch.no_grad():
            dl = adv.sample(s)[0] if n >= a.warmup else a.eps * (2 * torch.rand(len(s), A, device=dev) - 1)
            act = (ab + dl).clamp(-1, 1)
        o2, succ, done = env.step(act.cpu().numpy())
        # base action at the true next state (needed for the bootstrap target)
        h2 = [h + [o] for h, o in zip(hist, o2)]
        ab2 = base_act(h2, peek=True)
        k = len(s)
        B["s"][n:n + k] = s; B["ab"][n:n + k] = ab; B["dl"][n:n + k] = act - ab  # store the clipped residual
        B["r"][n:n + k] = torch.from_numpy(-succ.astype(np.float32)).to(dev)
        B["d"][n:n + k] = torch.from_numpy(done.astype(np.float32)).to(dev)
        B["s2"][n:n + k] = torch.from_numpy(o2).to(dev); B["ab2"][n:n + k] = ab2
        n += k
        ep_succ += int(succ.sum()); ep_n += int(done.sum())
        for i in np.where(done)[0]:
            runner.reset(i)
        hist = [([env.obs[i]] * H if done[i] else h2[i][-H:]) for i in range(k)]
        ab = base_act(hist)
        if n >= a.warmup:
            carry += k * a.utd
            for _ in range(int(carry)):
                j = torch.randint(0, n, (a.batch,), device=dev)
                s_, ab_, dl_, r_, d_, s2_, ab2_ = (B[x][j] for x in ["s", "ab", "dl", "r", "d", "s2", "ab2"])
                alpha = log_alpha.exp().detach()
                with torch.no_grad():
                    d2, lp2 = adv.sample(s2_)
                    y = r_ + a.gamma * (1 - d_) * (targ.qmin(s2_, (ab2_ + d2).clamp(-1, 1)) - alpha * lp2)
                    yp = r_ + a.gamma * (1 - d_) * pt_.qmin(s2_, (ab2_ + adv.mean(s2_)).clamp(-1, 1))
                q1, q2 = crit(s_, (ab_ + dl_).clamp(-1, 1))
                lc = F.mse_loss(q1, y) + F.mse_loss(q2, y)
                oc.zero_grad(set_to_none=True); lc.backward(); oc.step()
                p1, p2 = pc(s_, (ab_ + dl_).clamp(-1, 1))
                lp_ = F.mse_loss(p1, yp) + F.mse_loss(p2, yp)
                opc.zero_grad(set_to_none=True); lp_.backward(); opc.step()
                dn, lp = adv.sample(s_)
                la = (alpha * lp - crit.qmin(s_, (ab_ + dn).clamp(-1, 1))).mean()
                oa.zero_grad(set_to_none=True); la.backward(); oa.step()
                lal = -(log_alpha * (lp.detach() - A).mean())  # target entropy = -dim(A)
                oal.zero_grad(set_to_none=True); lal.backward(); oal.step()
                with torch.no_grad():
                    for p, pt in zip(crit.parameters(), targ.parameters()):
                        pt.mul_(0.995).add_(p, alpha=0.005)
                    for p, pt in zip(pc.parameters(), pt_.parameters()):
                        pt.mul_(0.995).add_(p, alpha=0.005)
            carry -= int(carry)
        if n - last_log >= 20000:
            sr = ep_succ / max(ep_n, 1)
            stats.append(dict(steps=n, success_under_adversary=sr, episodes=ep_n, alpha=float(log_alpha.exp())))
            C.log(f"[{a.tag}] {n}/{a.steps}: success under the adversary {sr:.2f} over {ep_n} episodes, alpha {float(log_alpha.exp()):.4f}")
            ep_succ, ep_n, last_log = 0, 0, n
    env.close()
    torch.save(dict(adv=adv.state_dict(), targ=targ.state_dict(), args=vars(a)), run / "scrim.pt")

    # Phase 2: score demonstration states around the expert action
    eps_d = C.load_demos(a.task)
    X, Y, E, T = C.windows(eps_d, 1)
    S, AE = torch.from_numpy(X[:, 0]).to(dev), torch.from_numpy(Y).to(dev)
    with torch.no_grad():
        sc = torch.cat([targ.qmin(S[i:i + 8192], (AE[i:i + 8192] + adv.mean(S[i:i + 8192])).clamp(-1, 1)) - targ.qmin(S[i:i + 8192], AE[i:i + 8192]) for i in range(0, len(S), 8192)]).cpu().numpy()
        q0 = torch.cat([targ.qmin(S[i:i + 8192], AE[i:i + 8192]) for i in range(0, len(S), 8192)]).cpu().numpy()
        scp = torch.cat([pt_.qmin(S[i:i + 8192], (AE[i:i + 8192] + adv.mean(S[i:i + 8192])).clamp(-1, 1)) - pt_.qmin(S[i:i + 8192], AE[i:i + 8192]) for i in range(0, len(S), 8192)]).cpu().numpy()
        qp0 = torch.cat([pt_.qmin(S[i:i + 8192], AE[i:i + 8192]) for i in range(0, len(S), 8192)]).cpu().numpy()
    np.save(run / "scores.npy", sc); np.save(run / "scores_plain.npy", scp)
    out = dict(args=vars(a), clean_success=clean, train=stats, n_states=len(sc), score_mean=float(sc.mean()), score_p50=float(np.percentile(sc, 50)), score_p90=float(np.percentile(sc, 90)), score_p99=float(np.percentile(sc, 99)), frac_negative=float((sc < 0).mean()), q_expert_mean=float(q0.mean()))
    # where along a demonstration is criticality high? (normalised time, 10 bins)
    frac = T / np.maximum(np.bincount(E)[E] - 1, 1)
    out["score_by_time_decile"] = [float(sc[(frac >= i / 10) & (frac <= (i + 1) / 10)].mean()) for i in range(10)]
    out["q_expert_by_time_decile"] = [float(q0[(frac >= i / 10) & (frac <= (i + 1) / 10)].mean()) for i in range(10)]
    out["plain"] = dict(score_mean=float(scp.mean()), score_p90=float(np.percentile(scp, 90)), score_p99=float(np.percentile(scp, 99)), frac_negative=float((scp < 0).mean()),
                        q_expert_mean=float(qp0.mean()), corr_with_soft=float(np.corrcoef(sc, scp)[0, 1]),
                        score_by_time_decile=[float(scp[(frac >= i / 10) & (frac <= (i + 1) / 10)].mean()) for i in range(10)],
                        q_expert_by_time_decile=[float(qp0[(frac >= i / 10) & (frac <= (i + 1) / 10)].mean()) for i in range(10)])
    for tgt in a.ess:
        p, Tm, e = ess_weights(scp.astype(np.float64), tgt)
        np.save(run / f"weights_plain_ess{tgt:g}.npy", p)
    for tgt in a.ess:
        p, Tm, e = ess_weights(sc.astype(np.float64), tgt)
        np.save(run / f"weights_ess{tgt:g}.npy", p)
        out[f"ess{tgt:g}"] = dict(temperature=float(Tm), ess_pct=float(e), max_weight_times_N=float(p.max() * len(p)))
    C.save_json(out, f"scrim_{a.tag}.json")
    C.log(f"[{a.tag}] scores: mean {out['score_mean']:.4f} p90 {out['score_p90']:.4f} p99 {out['score_p99']:.4f}; by time decile {np.round(out['score_by_time_decile'], 3).tolist()}")
    C.log("SCRIM_DONE")


if __name__ == "__main__":
    main()

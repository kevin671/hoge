"""Behaviour cloning on ManiSkill2 demonstrations, uniform or with per-sample sampling weights.
  python -m ms.bc --task stack --tag stack_bc_h1 --hist 1 --steps 100000
Weights: --weights FILE.npy holds one non-negative number per demonstration step (same order as
ms.common.windows); minibatches are drawn from that distribution with replacement, as in SCRIM A.4.
"""
import argparse
import os
from pathlib import Path

import numpy as np
import torch

from ms import common as C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--policy", choices=["mlp", "bet"], default="mlp")
    ap.add_argument("--hist", type=int, default=1)
    ap.add_argument("--k", type=int, default=64)
    ap.add_argument("--chunk", type=int, default=1, help="predict and execute this many actions at a time (MLP only)")
    ap.add_argument("--width", type=int, default=512)
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--steps", type=int, default=100_000)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--weights", default=None)
    ap.add_argument("--min-std", type=float, default=1e-2, help="floor on the per-dimension observation scale")
    ap.add_argument("--n-demos", type=int, default=None, help="use only the first n demonstrations")
    ap.add_argument("--eval-every", type=int, default=25_000)
    ap.add_argument("--n-eval", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="cuda:0")
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    eps = C.load_demos(a.task)[: a.n_demos]
    X, Y, E, T = C.windows(eps, a.hist, seq=(a.policy == "bet"))
    C.log(f"{a.task}: {len(eps)} demos, {len(X)} steps, obs {X.shape[-1]}, act {Y.shape[-1]}, mean length {len(X)/len(eps):.1f}")
    dev = a.device
    if a.policy == "mlp" and a.chunk > 1:
        Y = C.chunk_targets(eps, a.chunk)
    Xt, Yt = torch.from_numpy(X).to(dev), torch.from_numpy(Y).to(dev)
    if a.policy == "bet":
        from ms.bet import BeT
        pol = BeT(X.shape[-1], Y.shape[-1], a.hist, a.k).to(dev)
        pol.fit_actions(Yt[:, -1])
    else:
        pol = C.Policy(X.shape[-1], Y.shape[-1], a.hist, a.width, a.depth, a.chunk).to(dev)
    flat = Xt[:, -1]
    sd = flat.std(0)
    C.log(f"obs std: min {float(sd.min()):.2e}, dims below 1e-2: {int((sd < 1e-2).sum())} of {len(sd)}")
    pol.mu.copy_(flat.mean(0)); pol.sd.copy_(sd.clamp_min(a.min_std))
    if a.weights:
        w = torch.from_numpy(np.load(a.weights).astype(np.float64)).to(dev)
        w = w[: len(Xt)]  # with --n-demos, the first demonstrations' steps come first
        assert len(w) == len(Xt), (len(w), len(Xt))
        p = w / w.sum()
        C.log(f"weights: ESS% = {100.0 / (len(p) * float((p ** 2).sum())):.1f}")
    else:
        p = None
    predict = (lambda x: pol.act_mode(x)) if a.policy == "bet" else (lambda x: pol(x) if a.chunk == 1 else pol(x)[:, 0])
    last = (lambda y: y[:, -1]) if a.policy == "bet" else (lambda y: y if a.chunk == 1 else y[:, 0])
    opt = torch.optim.AdamW(pol.parameters(), lr=a.lr, weight_decay=1e-6)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.steps)
    run = Path(os.environ.get("MS_RUNS", ".")) / a.tag; run.mkdir(parents=True, exist_ok=True)
    log = dict(args=vars(a), n_demos=len(eps), n_steps=len(X), evals=[])
    losses = []
    for step in range(1, a.steps + 1):
        idx = torch.multinomial(p, a.batch, replacement=True) if p is not None else torch.randint(0, len(Xt), (a.batch,), device=dev)
        loss = pol.loss_per_sample(Xt[idx], Yt[idx]).mean() if a.policy == "bet" else ((pol(Xt[idx]) - Yt[idx]) ** 2).mean()
        opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step()
        losses.append(loss.item())
        if step % a.eval_every == 0 or step == a.steps:
            pol.eval(); C.save_policy(pol, run / "last.pt", dict(step=step)); pol.train()
            ev = C.evaluate(a.task, run / "last.pt", n=a.n_eval)
            with torch.no_grad():
                pol.eval(); sl = slice(None, None, max(1, len(Xt) // 20000))
                err = ((predict(Xt[sl]) - last(Yt[sl])) ** 2).mean().item(); pol.train()
            log["evals"].append(dict(step=step, loss=float(np.mean(losses[-2000:])), demo_mse=err, **ev))
            C.save_json(log, f"bc_{a.tag}.json")
            C.log(f"[{a.tag}] step {step}: loss {np.mean(losses[-2000:]):.5f} success {ev['success_rate']:.2f} (mean steps {ev['mean_steps']:.0f}) ever {ev['ever']}")
    # per-step action error of the final policy on the demonstrations (for the Figure 4 style analysis)
    with torch.no_grad():
        pol.eval()
        e = torch.cat([((predict(Xt[i:i + 4096]) - last(Yt[i:i + 4096])) ** 2).sum(-1).sqrt() for i in range(0, len(Xt), 4096)]).cpu().numpy()
    np.save(run / "demo_action_error.npy", e)
    C.log("BC_DONE")


if __name__ == "__main__":
    main()

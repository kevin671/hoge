"""Create SCRIM variants of two Policy Decorator scripts by patching copies of them.
  python pdport/make.py /path/to/policy_decorator
Writes online/scrim_bet.py (adversary + demo scoring) and offline/bet_weighted.py (weighted sampling).
Every replacement must match exactly once, otherwise this stops: the upstream code is not edited."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def patch(src, dst, reps):
    s = (root / src).read_text()
    for old, new in reps:
        assert s.count(old) == 1, f"{src}: expected exactly one match, found {s.count(old)}: {old[:70]!r}"
        s = s.replace(old, new)
    (root / dst).write_text(s)
    print("wrote", dst)


# ---------------------------------------------------------------- adversary + scoring
patch("online/pi_dec_bet_maniskill2.py", "online/scrim_bet.py", [
    ('    parser.add_argument("--res-scale", type=float, default=0.2) # alpha, need to tune',
     '    parser.add_argument("--res-scale", type=float, default=0.2) # here: the disturbance bound epsilon\n'
     '    parser.add_argument("--demo-path", type=str, default=None)\n'
     '    parser.add_argument("--score-out", type=str, default=None)\n'
     '    parser.add_argument("--eval-only", type=int, default=0, help="evaluate the undisturbed base policy for this many episodes and exit")'),
    ('    checkpoint = torch.load(args.base_policy_ckpt)', '    checkpoint = torch.load(args.base_policy_ckpt, weights_only=True)'),
    ('    # Automatic entropy tuning\n',
     '    if args.eval_only:\n'
     '        global_step = 0\n'
     '        _eps, args.res_scale = args.res_scale, 0.0\n'
     '        _r = evaluate(args.eval_only, base_policy, res_actor, eval_envs, device)\n'
     '        print(f"BASE_EVAL success {np.mean(_r[\'success\']):.4f} over {len(_r[\'success\'])} episodes", flush=True)\n'
     '        sys.exit(0)\n'
     '    # Automatic entropy tuning\n'),
    ('            rewards = rewards - 1.0 # negative reward + bootstrap at truncated yields best results',
     '            rewards = -rewards  # SCRIM: -1 at the step the task succeeds, 0 otherwise; the adversary maximises return'),
    ('            result = evaluate(args.num_eval_episodes, base_policy, res_actor, eval_envs, device)\n            for k, v in result.items():\n                writer.add_scalar(f"eval/{k}", np.mean(v), global_step)',
     '            result = evaluate(args.num_eval_episodes, base_policy, res_actor, eval_envs, device)\n'
     '            print(f"ADV_EVAL step {global_step} success under the adversary {np.mean(result[\'success\']):.4f} alpha {sac_alpha:.5f}", flush=True)\n'
     '            for k, v in result.items():\n                writer.add_scalar(f"eval/{k}", np.mean(v), global_step)'),
    ('    envs.close()\n    writer.close()',
     '    # ---- SCRIM phase 2: score demonstration states around the expert action (Eq. 6)\n'
     '    if args.demo_path and args.score_out:\n'
     '        from utils.ms2_data import load_demo_dataset\n'
     '        _d = load_demo_dataset(args.demo_path, concat=False)\n'
     '        _sc, _q0, _len = [], [], []\n'
     '        with torch.no_grad():\n'
     '            for _o, _a in zip(_d["observations"], _d["actions"]):\n'
     '                _o = torch.Tensor(_o[: len(_a)]).to(device); _a = torch.Tensor(_a).to(device)\n'
     '                _dl = args.res_scale * res_actor.get_eval_action(_o)\n'
     '                _qe = torch.min(qf1_target(_o, _a), qf2_target(_o, _a)).view(-1)\n'
     '                _qd = torch.min(qf1_target(_o, _a + _dl), qf2_target(_o, _a + _dl)).view(-1)\n'
     '                _sc.append((_qd - _qe).cpu().numpy()); _q0.append(_qe.cpu().numpy()); _len.append(len(_a))\n'
     '        np.savez(args.score_out, scores=np.concatenate(_sc), q_expert=np.concatenate(_q0), lengths=np.asarray(_len))\n'
     '        _s = np.concatenate(_sc); _q = np.concatenate(_q0)\n'
     '        _frac = np.concatenate([np.arange(n) / max(n - 1, 1) for n in _len])\n'
     '        print("SCORES n", len(_s), "mean %.4f p50 %.4f p90 %.4f p99 %.4f frac<0 %.3f" % (_s.mean(), np.percentile(_s, 50), np.percentile(_s, 90), np.percentile(_s, 99), (_s < 0).mean()))\n'
     '        print("SCORES by time decile", [round(float(_s[(_frac >= i / 10) & (_frac <= (i + 1) / 10)].mean()), 4) for i in range(10)])\n'
     '        print("Q_EXPERT mean %.3f min %.3f max %.3f; by time decile" % (_q.mean(), _q.min(), _q.max()), [round(float(_q[(_frac >= i / 10) & (_frac <= (i + 1) / 10)].mean()), 3) for i in range(10)], flush=True)\n'
     '    envs.close()\n    writer.close()'),
    ('import argparse\n', 'import argparse\nimport sys\n'),
])

# ---------------------------------------------------------------- weighted behaviour cloning
patch("offline/bet_maniskill2.py", "offline/bet_weighted.py", [
    ("    parser.add_argument(\"--num-demo-traj\", type=int, default=None)",
     "    parser.add_argument(\"--num-demo-traj\", type=int, default=None)\n"
     "    parser.add_argument(\"--scores\", type=str, default=None, help=\"npz from scrim_bet.py; sample windows by criticality\")\n"
     "    parser.add_argument(\"--ess\", type=float, default=44.7, help=\"target effective sample size, percent\")"),
    ("    agent.net._fit_kmeans_from_action_dataset(action_dataset)\n    model = agent\n",
     "    agent.net._fit_kmeans_from_action_dataset(action_dataset)\n    model = agent\n"
     "    if args.init_ckpt:\n"
     "        # continue training from a released policy (its action clusters come with the weights)\n"
     "        _ck = torch.load(args.init_ckpt, weights_only=True)\n"
     "        _k = [k for k in ['ema_agent', 'agent'] if k in _ck][0]\n"
     "        agent.load_state_dict(_ck[_k]); print('INIT from', args.init_ckpt, _k, flush=True)\n"
     "    if args.err_out:\n"
     "        # paper Fig. 4: action error of the (loaded) policy at each demonstration state vs its criticality\n"
     "        agent.eval(); _e = []\n"
     "        with torch.no_grad():\n"
     "            for _j in range(0, len(_OBS), 8192):\n"
     "                _pa, _, _ = agent.net(_OBS[_j:_j + 8192].to(device), None, None)\n"
     "                _e.append((_pa[:, -1] - _ACT[_j:_j + 8192, -1].to(device)).norm(dim=-1).cpu().numpy())\n"
     "        _e = np.concatenate(_e); _out = {'err': _e}\n"
     "        print('ERR n', len(_e), 'mean %.5f p50 %.5f p90 %.5f' % (_e.mean(), np.percentile(_e, 50), np.percentile(_e, 90)), flush=True)\n"
     "        if args.scores:\n"
     "            from scipy.stats import spearmanr\n"
     "            _out['score'] = _g; _top = _g >= np.percentile(_g, 90)\n"
     "            print('ERR_VS_CRIT spearman %.4f | mean err top-10%% critical %.5f, rest %.5f' % (spearmanr(_g, _e)[0], _e[_top].mean(), _e[~_top].mean()), flush=True)\n"
     "        np.savez(args.err_out, **_out); sys.exit(0)\n"),
    ("    parser.add_argument(\"--total-iters\", type=int, default=200_000,",
     "    parser.add_argument(\"--init-ckpt\", type=str, default=None)\n"
     "    parser.add_argument(\"--total-iters\", type=int, default=200_000,"),
    ("    sampler = RandomSampler(dataset, replacement=False)",
     "    if args.scores:\n"
     "        from torch.utils.data import WeightedRandomSampler\n"
     "        _z = np.load(args.scores); _off = np.concatenate([[0], np.cumsum(_z['lengths'])])\n"
     "        # a window's weight is the criticality of its last (current) state\n"
     "        _g = np.array([_z['scores'][_off[i] + end - 1] for (i, start, end) in dataset.slices], dtype=np.float64)\n"
     "        _zs = (_g - _g.mean()) / (_g.std() + 1e-8)\n"
     "        def _p(T):\n"
     "            x = _zs / T; x = x - x.max(); p = np.exp(x); return p / p.sum()\n"
     "        _lo, _hi = 1e-3, 1e4\n"
     "        for _ in range(100):\n"
     "            _m = np.sqrt(_lo * _hi)\n"
     "            if 100.0 / (len(_g) * (_p(_m) ** 2).sum()) < args.ess: _lo = _m\n"
     "            else: _hi = _m\n"
     "        _pp = _p(np.sqrt(_lo * _hi))\n"
     "        print(f'WEIGHTS temperature {np.sqrt(_lo * _hi):.3f} ESS% {100.0 / (len(_g) * (_pp ** 2).sum()):.1f} max weight x N {_pp.max() * len(_pp):.1f}', flush=True)\n"
     "        sampler = WeightedRandomSampler(torch.as_tensor(_pp), num_samples=len(dataset), replacement=True)\n"
     "    else:\n"
     "        sampler = RandomSampler(dataset, replacement=False)"),
    # fast data path: the original builds each batch from 4096 Python-level slices; index stacked tensors instead
    ("    train_dataloader = DataLoader(\n        dataset,\n        batch_sampler=batch_sampler,\n        num_workers=args.num_dataload_workers,\n        worker_init_fn=lambda worker_id: worker_init_fn(worker_id, base_seed=args.seed),\n    )",
     "    _OBS = torch.stack([dataset.trajectories['observations'][i][s_:e_] for (i, s_, e_) in dataset.slices])\n"
     "    _ACT = torch.stack([dataset.trajectories['actions'][i][s_:e_] for (i, s_, e_) in dataset.slices])\n"
     "    print('FAST loader: windows', tuple(_OBS.shape), tuple(_ACT.shape), flush=True)\n"
     "    train_dataloader = ({'observations': _OBS[_idx], 'actions': _ACT[_idx]} for _idx in batch_sampler)"),
    ("    torch.backends.cudnn.deterministic = args.torch_deterministic\n",
     "    torch.backends.cudnn.deterministic = args.torch_deterministic\n"
     "    torch.backends.cuda.matmul.allow_tf32 = True; torch.backends.cudnn.allow_tf32 = True\n"),
    ("    parser.add_argument(\"--output-dir\", type=str, default='output')",
     "    parser.add_argument(\"--err-out\", type=str, default=None)\n"
     "    parser.add_argument(\"--output-dir\", type=str, default='output')"),
    ("import argparse\n", "import argparse\nimport sys\n"),
    ("            sr = np.mean(result['success'])\n",
     "            sr = np.mean(result['success'])\n            print(f'EVAL iter {cur_iter} success {sr:.4f} over {len(result[\"success\"])}', flush=True)\n"),
])

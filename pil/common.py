"""Shared helpers: simulator creation with a chosen peg, policy loading, stepping.

Import order matters: Isaac Gym must be imported before torch.
"""
import isaacgym  # noqa: F401  (must come first)
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from omegaconf import OmegaConf

from pil import pegs

TASK = "factory_peg_hole"
MAX_STEPS = 200  # the paper's rollout length for this task


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def result_dir():
    d = Path(os.environ.get("RESULT_DIR", "."))
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_json(obj, name):
    p = result_dir() / name
    p.write_text(json.dumps(obj, indent=1, default=float))
    return p


def make_env(n_envs, clearance="orig", randomness="low", gpu=0, verbose=False):
    """One simulator instance. Isaac Gym allows only one per process."""
    import furniture_bench  # noqa: F401
    from furniture_bench.config import config
    from furniture_bench.envs import furniture_rl_sim_env as M

    made = pegs.make(M.ASSET_ROOT)
    config["furniture"][TASK]["factory_peg"]["asset_file"] = pegs.urdf_rel(clearance)
    log(f"peg variant {clearance}: per-side clearance (mm) {pegs.clearance_mm(clearance)}; asset {pegs.urdf_rel(clearance)}")
    # Same call as src.gym.get_rl_env, except graphics_device_id=-1: this machine has no
    # working Vulkan, and state-based runs need no rendering.
    from furniture_bench.envs.furniture_rl_sim_env import FurnitureRLSimEnv
    from src.gym.observation import FULL_OBS
    from src.common.context import suppress_all_output

    obs_keys = [k for k in FULL_OBS if "image" not in k]
    with suppress_all_output(not verbose):
        env = FurnitureRLSimEnv(
            furniture=TASK,
            num_envs=n_envs,
            resize_img=False,
            concat_robot_state=False,
            headless=True,
            obs_keys=obs_keys,
            compute_device_id=gpu,
            graphics_device_id=-1,
            init_assembled=False,
            np_step_out=False,
            channel_first=False,
            randomness=randomness,
            high_random_idx=-1,
            save_camera_input=False,
            record=False,
            max_env_steps=5_000,
            act_rot_repr="rot_6d",
            ctrl_mode="diffik",
            action_type="pos",
            verbose=verbose,
        )
    return env


def load_actor(path, device="cuda:0"):
    """Load a released or locally trained checkpoint ({'config', 'model_state_dict'})."""
    from src.behavior import get_actor
    from src.behavior.diffusion import DiffusionPolicy

    ckpt = torch.load(path, map_location="cpu")
    if isinstance(ckpt.get("config"), dict) and ckpt["config"].get("kind") == "pil_mlp":
        from pil.mlp import MLPPolicy
        from src.dataset.normalizer import LinearNormalizer

        c = ckpt["config"]
        norm = LinearNormalizer()
        sd = ckpt["model_state_dict"]
        import torch.nn as nn
        for k, v in sd.items():  # keys look like normalizer.stats.<name>.<min|max>
            if k.startswith("normalizer.stats."):
                _, _, name, stat = k.split(".")
                if name not in norm.stats:
                    norm.stats[name] = nn.ParameterDict()
                norm.stats[name][stat] = nn.Parameter(v.clone(), requires_grad=False)
        actor = MLPPolicy(norm, c["obs_dim"], c["action_dim"], c["width"], c["depth"], device)
        actor.load_state_dict(sd)
        actor.eval()
        return actor, OmegaConf.create(c)
    cfg = OmegaConf.create(ckpt["config"])
    OmegaConf.set_struct(cfg, False)
    # the same field fixes that src/eval/evaluate_model.py applies
    if "base_policy" in cfg:
        cfg.action_dim = cfg.base_policy.action_dim
    if "student_policy" in cfg:
        cfg.action_dim = cfg.student_policy.action_dim
    if "critic" in cfg:
        cfg.actor.critic = cfg.critic
        cfg.actor.init_logstd = cfg.init_logstd
        cfg.discount = cfg.base_policy.discount
    actor = get_actor(cfg=cfg, device=device)
    sd = ckpt["model_state_dict"] if "model_state_dict" in ckpt else ckpt
    actor.load_state_dict(sd)
    actor.eval()
    actor.to(device)
    if isinstance(actor, DiffusionPolicy):
        actor.inference_steps = 4
    try:
        from src.common.tasks import task2idx

        actor.set_task(task2idx[TASK])
    except Exception as e:  # not needed for single-task state policies
        log("set_task skipped:", repr(e))
    return actor, cfg


def prep_obs(env, obs):
    """The simulator returns the robot state as a dict; policies want one tensor."""
    if isinstance(obs["robot_state"], dict):
        obs["robot_state"] = env.filter_and_concat_robot_state(obs["robot_state"])
    return obs


def robot_state_6d(rs):
    """14-dim robot state (quaternion) -> 16-dim (6D rotation), as the policies use."""
    if rs.shape[-1] != 14:
        return rs
    from src.common.geometry import proprioceptive_quat_xyzw_to_rot_6d

    return proprioceptive_quat_xyzw_to_rot_6d(rs)


@torch.no_grad()
def collect(env, actor, teacher=None, beta=0.0, max_steps=MAX_STEPS, seed=None):
    """Run one batch of episodes (one per parallel environment).

    actor   : the policy whose behaviour we are measuring / training.
    teacher : optional second policy that is queried at every visited state.
    beta    : per-step probability that the teacher's action is executed instead
              of the actor's (beta=0: pure actor; beta=1: pure teacher).

    Returns numpy arrays, time-major trimmed to (N, T, ...):
      robot_state (N,T,16), parts_poses (N,T,14), action (N,T,10) = executed action,
      actor_action, teacher_action (if teacher), from_teacher (N,T), reward (N,T).
    """
    if seed is not None:
        torch.manual_seed(seed)
    N, dev = env.num_envs, env.device
    obs = prep_obs(env, env.reset())
    actor.reset()
    if teacher is not None:
        teacher.reset()
    for a in (actor, teacher):
        if a is not None and getattr(a, "prev_naction", None) is not None:
            a.prev_naction = None  # diffusion warm start must not leak across episodes
    buf = {k: [] for k in ["robot_state", "parts_poses", "action", "actor_action", "teacher_action", "from_teacher", "reward"]}
    for t in range(max_steps):
        rs, pp = obs["robot_state"], obs["parts_poses"]
        a_act = actor.action(obs)
        if teacher is not None:
            a_tea = teacher.action(obs)
            use_t = torch.rand(N, 1, device=dev) < beta
            a = torch.where(use_t, a_tea, a_act)
        else:
            a_tea, use_t, a = None, torch.zeros(N, 1, dtype=torch.bool, device=dev), a_act
        buf["robot_state"].append(robot_state_6d(rs).float().cpu())
        buf["parts_poses"].append(pp.float().cpu())
        buf["action"].append(a.float().cpu())
        buf["actor_action"].append(a_act.float().cpu())
        if a_tea is not None:
            buf["teacher_action"].append(a_tea.float().cpu())
        buf["from_teacher"].append(use_t.view(-1).cpu())
        obs, reward, done, _ = env.step(a, sample_perturbations=False)
        obs = prep_obs(env, obs)
        buf["reward"].append(reward.view(-1).float().cpu())
    out = {k: torch.stack(v, dim=1).numpy() for k, v in buf.items() if len(v)}
    out["success"] = out["reward"].sum(axis=1) >= 1
    # first step index at which the success reward was given (max_steps if never)
    hit = out["reward"] > 0
    out["t_success"] = np.where(hit.any(axis=1), hit.argmax(axis=1), max_steps).astype(np.int32)
    return out

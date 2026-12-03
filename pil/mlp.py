"""A per-step, deterministic student: one state in, one action out, squared-error loss.
No action chunks and no sampling, so 'imitation error at a state' has its plain meaning."""
import torch
import torch.nn as nn


class MLPPolicy(nn.Module):
    obs_horizon = 1
    pred_horizon = 1
    action_horizon = 1
    flatten_obs = True

    def __init__(self, normalizer, obs_dim=37, action_dim=10, width=1024, depth=4, device="cuda:0"):
        super().__init__()
        layers, d = [], obs_dim
        for _ in range(depth):
            layers += [nn.Linear(d, width), nn.Mish()]
            d = width
        layers += [nn.Linear(d, action_dim)]
        self.model = nn.Sequential(*layers)
        self.normalizer = normalizer
        self.cfg = dict(obs_dim=obs_dim, action_dim=action_dim, width=width, depth=depth)
        self.device = device
        self.prev_naction = None
        self.to(device)

    def reset(self):
        pass

    def predict(self, nobs):
        """Normalised observation (B, obs_dim) -> normalised action (B, action_dim)."""
        return self.model(nobs.flatten(1))

    def per_sample_loss(self, batch):
        pred = self.predict(batch["obs"])
        return ((pred - batch["action"][:, 0]) ** 2).mean(dim=1)

    @torch.no_grad()
    def action(self, obs):
        from pil.common import robot_state_6d

        rs = robot_state_6d(obs["robot_state"]).float()
        nobs = torch.cat([self.normalizer(rs, "robot_state", forward=True),
                          self.normalizer(obs["parts_poses"].float(), "parts_poses", forward=True)], dim=-1)
        return self.normalizer(self.predict(nobs.float()), "action", forward=False)

"""A small Behavior Transformer (Shafiullah et al., 2022), written from the paper's description:
actions are clustered with k-means; a causal transformer over the last H observations predicts a
categorical distribution over clusters (focal loss) and a residual offset per cluster (squared
error on the offset of the true cluster). At test time a cluster is sampled and its offset added.
Sizes are our choice; SCRIM only states 'Behavior Transformer with 20 time-steps of history'."""
import torch
import torch.nn as nn
import torch.nn.functional as F


def kmeans(x, k, iters=50, seed=0):
    g = torch.Generator(device=x.device); g.manual_seed(seed)
    c = x[torch.randperm(len(x), generator=g, device=x.device)[:k]].clone()
    for _ in range(iters):
        a = torch.cdist(x, c).argmin(1)
        for j in range(k):
            m = a == j
            if m.any():
                c[j] = x[m].mean(0)
    return c


class BeT(nn.Module):
    kind = "bet"

    def __init__(self, obs_dim, act_dim, hist=20, k=64, emb=256, layers=4, heads=4, offset_scale=100.0, **_):
        super().__init__()
        self.hist, self.obs_dim, self.act_dim, self.k, self.offset_scale = hist, obs_dim, act_dim, k, offset_scale
        self.register_buffer("mu", torch.zeros(obs_dim)); self.register_buffer("sd", torch.ones(obs_dim))
        self.register_buffer("centers", torch.zeros(k, act_dim))
        self.register_buffer("ascale", torch.ones(act_dim))
        self.inp = nn.Linear(obs_dim, emb)
        self.pos = nn.Parameter(torch.zeros(1, hist, emb))
        layer = nn.TransformerEncoderLayer(emb, heads, 4 * emb, dropout=0.1, batch_first=True, norm_first=True)
        self.tr = nn.TransformerEncoder(layer, layers)
        self.ln = nn.LayerNorm(emb)
        self.head_bin = nn.Linear(emb, k)
        self.head_off = nn.Linear(emb, k * act_dim)
        self.register_buffer("mask", torch.triu(torch.full((hist, hist), float("-inf")), diagonal=1))
        self.cfg = dict(kind="bet", obs_dim=obs_dim, act_dim=act_dim, hist=hist, k=k, emb=emb, layers=layers, heads=heads, offset_scale=offset_scale)

    def fit_actions(self, actions):
        """k-means on scaled actions (each dimension divided by its standard deviation)."""
        self.ascale.copy_(actions.std(0).clamp_min(1e-3))
        self.centers.copy_(kmeans(actions / self.ascale, self.k))

    def trunk(self, obs_hist):
        x = self.inp((obs_hist - self.mu) / self.sd) + self.pos
        return self.ln(self.tr(x, mask=self.mask))

    def loss_per_sample(self, obs_hist, act_hist):
        """obs_hist (B,H,D), act_hist (B,H,A). Returns one loss per window (mean over positions)."""
        h = self.trunk(obs_hist)
        B, H, _ = h.shape
        logits = self.head_bin(h)
        off = self.head_off(h).view(B, H, self.k, self.act_dim)
        a = act_hist / self.ascale
        tgt = torch.cdist(a.reshape(B * H, -1), self.centers).argmin(1).view(B, H)
        logp = F.log_softmax(logits, -1).gather(-1, tgt[..., None]).squeeze(-1)
        focal = -((1 - logp.exp()) ** 2) * logp
        o = off.gather(2, tgt[..., None, None].expand(B, H, 1, self.act_dim)).squeeze(2)
        res = a - self.centers[tgt]
        return (focal + self.offset_scale * ((o - res) ** 2).mean(-1)).mean(1)

    @torch.no_grad()
    def _pred(self, obs_hist, sample):
        h = self.trunk(obs_hist)[:, -1]
        logits = self.head_bin(h)
        j = torch.distributions.Categorical(logits=logits).sample() if sample else logits.argmax(-1)
        off = self.head_off(h).view(len(h), self.k, self.act_dim)[torch.arange(len(h), device=h.device), j]
        return ((self.centers[j] + off) * self.ascale).clamp(-1, 1)

    def act(self, obs_hist):
        return self._pred(obs_hist, sample=True)

    def act_mode(self, obs_hist):
        return self._pred(obs_hist, sample=False)

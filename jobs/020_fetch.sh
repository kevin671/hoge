#!/usr/bin/env bash
# TIMEOUT: 60m
# Download the peg-in-hole demonstrations and the released checkpoints, and print what is inside.
source "$REPO/agent/env.sh"
cd "$WORK" || exit 1
python - <<'PY'
import os, boto3
from botocore import UNSIGNED
from botocore.client import Config
s3 = boto3.client("s3", config=Config(signature_version=UNSIGNED), region_name="us-east-2")
B = "iai-robust-rearrangement"
def ls(prefix):
    out = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=B, Prefix=prefix):
        out += [(o["Key"], o["Size"]) for o in page.get("Contents", [])]
    return out
print("== top-level prefixes")
r = s3.list_objects_v2(Bucket=B, Delimiter="/")
print([p["Prefix"] for p in r.get("CommonPrefixes", [])])
ck = ls("checkpoints/")
print("== all checkpoints"); [print(f"  {k}  {s/1e6:.0f} MB") for k, s in ck]
want = [(k, s) for k, s in ck if "peg" in k]
data = [(k, s) for k, s in ls("data/processed/diffik/sim/factory_peg_hole/")]
print("== peg data keys:", len(data), "total MB:", sum(s for _, s in data) / 1e6)
tops = sorted({"/".join(k.split("/")[:9]) for k, _ in data}); [print("  ", t) for t in tops[:40]]
W = os.environ["WORK"]
for k, s in want:
    dst = os.path.join(W, "ckpt", k[len("checkpoints/"):])
    if not (os.path.exists(dst) and os.path.getsize(dst) == s):
        os.makedirs(os.path.dirname(dst), exist_ok=True); s3.download_file(B, k, dst)
    print("ckpt ->", dst)
for k, s in data:
    dst = os.path.join(W, "data", k[len("data/"):])
    if not (os.path.exists(dst) and os.path.getsize(dst) == s):
        os.makedirs(os.path.dirname(dst), exist_ok=True); s3.download_file(B, k, dst)
print("data downloaded")
PY
echo "== files"; find "$CKPT" -type f | head -20; find "$DATA_DIR_PROCESSED" -maxdepth 8 -name "*.zarr" | head -20
python - <<'PY'
import os, glob, torch, zarr, numpy as np
from omegaconf import OmegaConf
for p in sorted(glob.glob(os.environ["CKPT"] + "/**/*.pt", recursive=True)):
    print("\n==== checkpoint", p)
    try:
        c = torch.load(p, map_location="cpu")
        print("keys:", list(c.keys())[:20] if isinstance(c, dict) else type(c))
        sd = c.get("model_state_dict", c)
        ks = list(sd.keys()); print("n tensors:", len(ks), "| first:", ks[:6])
        print("normalizer:", {k: tuple(v.shape) for k, v in sd.items() if "normalizer" in k})
        if "config" in c:
            cfg = OmegaConf.create(c["config"])
            y = OmegaConf.to_yaml(cfg); open(p + ".config.yaml", "w").write(y)
            print("config top keys:", list(cfg.keys()))
            for k in ["actor", "control", "data", "base_policy", "critic", "action_dim", "robot_state_dim", "parts_poses_dim", "observation_type", "task", "discount", "init_logstd"]:
                if k in cfg:
                    s = OmegaConf.to_yaml(cfg[k]) if OmegaConf.is_config(cfg[k]) else str(cfg[k])
                    print(f"--- {k}:\n{s[:1500]}")
        for k in ["epoch", "global_step", "best_success_rate", "best_test_loss"]:
            if isinstance(c, dict) and k in c: print(k, "=", c[k])
    except Exception as e:
        import traceback; traceback.print_exc()
for z in sorted(glob.glob(os.environ["DATA_DIR_PROCESSED"] + "/**/*.zarr", recursive=True)):
    print("\n==== zarr", z)
    try:
        g = zarr.open(z, "r"); print(g.tree())
        ee = g["episode_ends"][:]; print("episodes:", len(ee), "frames:", int(ee[-1]), "lengths:", np.diff(np.r_[0, ee])[:10])
        for k in ["robot_state", "parts_poses", "action/pos", "action/delta", "success", "task", "furniture"]:
            try:
                a = g[k]; print(k, a.shape, a.dtype, "first:", np.array2string(np.asarray(a[0]), precision=4, max_line_width=200))
            except Exception as e: print(k, "missing")
        print("attrs:", dict(g.attrs))
    except Exception as e:
        import traceback; traceback.print_exc()
PY
echo FETCH_DONE

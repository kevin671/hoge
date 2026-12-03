#!/usr/bin/env bash
# TIMEOUT: 30m
# Which released checkpoints exist for the other tasks (lamp, one_leg, round_table, mug_rack)?
# Writes the full list to checkpoints.txt and downloads the lamp and one_leg teachers.
set -o pipefail
source "$REPO/agent/env.sh"
python - <<'PY'
import os, boto3, torch
from botocore import UNSIGNED
from botocore.client import Config
from omegaconf import OmegaConf
s3 = boto3.client("s3", config=Config(signature_version=UNSIGNED), region_name="us-east-2")
B = "iai-robust-rearrangement"
keys = []
for page in s3.get_paginator("list_objects_v2").paginate(Bucket=B, Prefix="checkpoints/"):
    keys += [(o["Key"], o["Size"]) for o in page.get("Contents", [])]
open(os.path.join(os.environ["RESULT_DIR"], "checkpoints.txt"), "w").write("\n".join(f"{k}\t{s/1e6:.0f}MB" for k, s in keys))
print("n checkpoints:", len(keys))
for k, s in keys: print(" ", k, f"{s/1e6:.0f}MB")
W = os.environ["WORK"]
for k, s in keys:
    if any(t in k for t in ("/lamp/", "/one_leg/")) and "/low/" in k and ("rppo" in k or "/bc/" in k):
        dst = os.path.join(W, "ckpt", k[len("checkpoints/"):])
        if not (os.path.exists(dst) and os.path.getsize(dst) == s):
            os.makedirs(os.path.dirname(dst), exist_ok=True); s3.download_file(B, k, dst)
        c = torch.load(dst, map_location="cpu"); cfg = OmegaConf.create(c["config"])
        a = cfg.get("actor", {}); bp = cfg.get("base_policy", {})
        print("downloaded", dst, "| keys", list(c.keys())[:8], "| parts_poses_dim", cfg.get("parts_poses_dim"), "| actor", a.get("name"), "pred_h", a.get("pred_horizon", bp.get("actor", {}).get("pred_horizon") if bp else None), "| best", c.get("best_success_rate"))
PY

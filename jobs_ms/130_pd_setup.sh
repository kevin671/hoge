#!/usr/bin/env bash
# TIMEOUT: 2h
# Policy Decorator (Yuan et al., ICLR 2025; MIT licence): the code SCRIM's residual-RL baseline comes
# from, with Behavior Transformer training for the same ManiSkill2 tasks, released base-policy
# checkpoints and demonstration files. Fetch the code and the two Google Drive folders the README
# links, and print what is inside. Checkpoints are opened with weights_only=True.
source "$REPO/agent/env_ms.sh"
cd "$WORK" || exit 1
[ -d pd ] || git clone -q https://github.com/tongzhoumu/policy_decorator pd || exit 2
cd pd && git rev-parse --short HEAD
pip install -q gdown einops tensorboard 2>&1 | tail -1
mkdir -p checkpoints data
[ -n "$(ls checkpoints 2>/dev/null)" ] || gdown -q --folder "https://drive.google.com/drive/folders/1W0jwgVP9W1odt_F6vrwtYcnksdbwF1gi" -O checkpoints 2>&1 | tail -5
[ -n "$(ls data 2>/dev/null)" ] || gdown -q --folder "https://drive.google.com/drive/folders/1nLcuqx_7hUgel3-iXDS6MgZwKIZ0r0JH" -O data 2>&1 | tail -5
echo "== checkpoints"; find checkpoints -type f | head -40 | while read f; do echo "$(du -h "$f" | cut -f1) $f"; done
echo "== data"; find data -type f | head -40 | while read f; do echo "$(du -h "$f" | cut -f1) $f"; done
python - <<'PY' 2>&1 | cut -c1-400 | tail -60
import glob, json, h5py, numpy as np, torch
for p in sorted(glob.glob("checkpoints/**/*.pt", recursive=True)):
    if "bet" not in p.lower(): continue
    try:
        c = torch.load(p, map_location="cpu", weights_only=True)
        print("\nCKPT", p, "top keys:", list(c.keys())[:10] if isinstance(c, dict) else type(c))
        for k, v in (c.items() if isinstance(c, dict) else []):
            if isinstance(v, dict): print("  ", k, "->", len(v), "entries; first:", list(v.keys())[:4])
            elif not hasattr(v, "shape"): print("  ", k, "=", str(v)[:200])
    except Exception as e:
        print("CKPT", p, "weights_only load failed:", repr(e)[:300])
for p in sorted(glob.glob("data/**/*.h5", recursive=True)):
    try:
        f = h5py.File(p, "r"); ks = list(f.keys()); g = f[ks[0]]
        print("\nDATA", p, "episodes:", len(ks), "keys:", list(g.keys()), "obs", g["obs"].shape if "obs" in g else None, "actions", g["actions"].shape)
        L = [f[k]["actions"].shape[0] for k in ks]; print("   length mean/min/max:", round(float(np.mean(L)), 1), min(L), max(L))
        jp = p.replace(".h5", ".json")
        try: print("   env_info:", json.load(open(jp)).get("env_info"))
        except Exception: pass
    except Exception as e:
        print("DATA", p, "failed:", repr(e)[:200])
PY
sed -n 1,60p online/pi_dec_bet_maniskill2.py | grep -n "import\|add_argument" | head -30

"""Print how the peg approaches the hole in saved trajectories (numpy only, no simulator).
  python -m pil.dump FILE.npz [n_episodes]
"""
import sys
import numpy as np
from pil import geom

f = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
z = np.load(f)
pp, succ, ts = z["parts_poses"], z["success"], z["t_success"]
r = geom.rel(pp)
print(f"== {f}: N={len(succ)} success={succ.mean():.3f}")
g = geom.gate(pp)
print("t_success percentiles (successes):", np.percentile(ts[succ], [5, 50, 95]).tolist() if succ.any() else None)
print("t_success - t_gate (successes):", np.percentile((ts - g["t_gate"])[succ & g["reached"]], [5, 50, 95]).tolist() if succ.any() else None)
# state at the step the success reward fires
idx = np.arange(len(ts)); tt = np.minimum(ts, pp.shape[1] - 1)
for k in ["dx", "dy", "dz"]:
    v = r[k][idx, tt][succ] * 1e3
    if len(v): print(f"at success: {k} mm  p5/p50/p95 = {np.percentile(v,[5,50,95]).round(3).tolist()}")
for k in ["yaw", "tilt"]:
    v = np.degrees(r[k][idx, tt][succ])
    if len(v): print(f"at success: {k} deg p5/p50/p95 = {np.percentile(v,[5,50,95]).round(2).tolist()}")
# lateral offset as a function of height above the hole top, pooled over successful episodes
h = (r["dz"] - geom.HOLE_DEPTH) * 1e3
lat = np.hypot(r["dx"], r["dy"]) * 1e3
live = np.arange(pp.shape[1])[None, :] <= ts[:, None]
print("height above hole top (mm) -> lateral offset p50 / p90 (mm), |yaw| p90 (deg), tilt p50 (deg), count   [successful episodes]")
for lo, hi in [(20, 50), (10, 20), (5, 10), (2, 5), (1, 2), (0.3, 1), (-0.3, 0.3), (-1, -0.3), (-2, -1), (-4, -2), (-9, -4)]:
    m = live & succ[:, None] & (h >= lo) & (h < hi) & (lat < 30)
    if m.sum() > 5:
        print(f"  [{lo:5}, {hi:5}): {np.percentile(lat[m],50):6.3f} / {np.percentile(lat[m],90):6.3f}   {np.degrees(np.percentile(np.abs(r['yaw'][m]),90)):6.2f}   {np.degrees(np.percentile(r['tilt'][m],50)):5.2f}   {int(m.sum())}")
if (~succ).any():
    print("same table, failed episodes")
    for lo, hi in [(10, 20), (5, 10), (2, 5), (1, 2), (0.3, 1), (-0.3, 0.3), (-1, -0.3), (-4, -1)]:
        m = (~succ[:, None]) & (h >= lo) & (h < hi) & (lat < 30)
        if m.sum() > 5:
            print(f"  [{lo:5}, {hi:5}): {np.percentile(lat[m],50):6.3f} / {np.percentile(lat[m],90):6.3f}   {np.degrees(np.percentile(np.abs(r['yaw'][m]),90)):6.2f}   {np.degrees(np.percentile(r['tilt'][m],50)):5.2f}   {int(m.sum())}")
    print("failed episodes: lowest height reached above hole top (mm) p5/p50/p95:", np.percentile(h[~succ].min(axis=1), [5, 50, 95]).round(2).tolist())
for i in np.where(succ)[0][:n].tolist() + np.where(~succ)[0][:1].tolist():
    t1 = int(min(ts[i] + 3, pp.shape[1] - 1)); t0 = max(0, t1 - 22)
    print(f"-- episode {i} success={bool(succ[i])} t_success={int(ts[i])}:  t | height above top mm | dx mm | dy mm | yaw deg | tilt deg | peg z | hole z | grip")
    for t in range(t0, t1 + 1):
        print(f"   {t:3d} | {h[i,t]:8.3f} | {r['dx'][i,t]*1e3:7.3f} | {r['dy'][i,t]*1e3:7.3f} | {np.degrees(r['yaw'][i,t]):7.2f} | {np.degrees(r['tilt'][i,t]):6.2f} | {pp[i,t,2]*1e3:7.2f} | {pp[i,t,9]*1e3:7.2f} | {z['action'][i,t,9]:5.2f}")

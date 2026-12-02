"""Peg pose relative to the hole, from the recorded part poses (numpy only).

parts_poses is (..., 21): [peg pos(3), peg quat xyzw(4), hole pos(3), hole quat xyzw(4), obstacle pose(7)].
Only the first 14 numbers are used.
Both parts have their origin at the centre of their bottom face with z along the peg /
hole axis, so the assembled relative pose is the identity. The hole is 8.99 mm deep.
"""
import numpy as np

HOLE_DEPTH = 8.992e-3


def _rot(q):
    x, y, z, w = [q[..., i] for i in range(4)]
    n = np.sqrt(x * x + y * y + z * z + w * w) + 1e-12
    x, y, z, w = x / n, y / n, z / n, w / n
    R = np.empty(q.shape[:-1] + (3, 3), dtype=np.float64)
    R[..., 0, 0] = 1 - 2 * (y * y + z * z); R[..., 0, 1] = 2 * (x * y - z * w); R[..., 0, 2] = 2 * (x * z + y * w)
    R[..., 1, 0] = 2 * (x * y + z * w); R[..., 1, 1] = 1 - 2 * (x * x + z * z); R[..., 1, 2] = 2 * (y * z - x * w)
    R[..., 2, 0] = 2 * (x * z - y * w); R[..., 2, 1] = 2 * (y * z + x * w); R[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return R


def rel(parts_poses):
    """Returns dict of arrays with the leading shape of parts_poses:
    dx, dy, dz : peg bottom-centre position in the hole frame (m). dz = height above hole bottom.
    yaw        : rotation of the peg about the hole axis (rad), folded to (-pi/2, pi/2]
                 because the rectangular peg fits in two orientations.
    tilt       : angle between the peg axis and the hole axis (rad).
    """
    p = np.asarray(parts_poses, dtype=np.float64)
    pp, pq, hp, hq = p[..., 0:3], p[..., 3:7], p[..., 7:10], p[..., 10:14]
    Rh, Rp = _rot(hq), _rot(pq)
    d = np.einsum("...ji,...j->...i", Rh, pp - hp)  # Rh^T (pp - hp)
    Rr = np.einsum("...ji,...jk->...ik", Rh, Rp)  # Rh^T Rp
    tilt = np.arccos(np.clip(Rr[..., 2, 2], -1, 1))
    yaw = np.arctan2(Rr[..., 1, 0], Rr[..., 0, 0])
    yaw = (yaw + np.pi / 2) % np.pi - np.pi / 2
    return dict(dx=d[..., 0], dy=d[..., 1], dz=d[..., 2], yaw=yaw, tilt=tilt)


def gate(parts_poses, margin=1.0e-3):
    """State at the 'gate': the first step at which the peg bottom is within `margin`
    above the hole's top plane while laterally over the hole block (|dx|,|dy| < 12.5 mm).
    parts_poses: (N, T, 14). Returns per-episode arrays; reached=False if never there."""
    r = rel(parts_poses)
    near = (r["dz"] <= HOLE_DEPTH + margin) & (np.abs(r["dx"]) < 12.5e-3) & (np.abs(r["dy"]) < 12.5e-3)
    reached = near.any(axis=1)
    t = np.where(reached, near.argmax(axis=1), near.shape[1] - 1)
    idx = np.arange(near.shape[0])
    out = {k: v[idx, t] for k, v in r.items()}
    out["reached"], out["t_gate"] = reached, t
    out["min_dz"] = r["dz"].min(axis=1)
    return out


def summarize_gate(g, mask=None):
    """Robust spread of the arrival state at the gate, in mm and degrees."""
    m = g["reached"] if mask is None else (g["reached"] & mask)
    if m.sum() < 2:
        return dict(n=int(m.sum()))
    q = lambda a, p: float(np.percentile(a[m], p))
    lat = np.hypot(g["dx"][m], g["dy"][m]) * 1e3
    return dict(
        n=int(m.sum()),
        dx_mm_std=float(np.std(g["dx"][m]) * 1e3), dy_mm_std=float(np.std(g["dy"][m]) * 1e3),
        dx_mm_mean=float(np.mean(g["dx"][m]) * 1e3), dy_mm_mean=float(np.mean(g["dy"][m]) * 1e3),
        lat_mm_p50=float(np.percentile(lat, 50)), lat_mm_p90=float(np.percentile(lat, 90)), lat_mm_p99=float(np.percentile(lat, 99)),
        absdx_mm_p90=q(np.abs(g["dx"]) * 1e3, 90), absdy_mm_p90=q(np.abs(g["dy"]) * 1e3, 90),
        yaw_deg_std=float(np.degrees(np.std(g["yaw"][m]))), absyaw_deg_p90=float(np.degrees(np.percentile(np.abs(g["yaw"][m]), 90))),
        tilt_deg_p50=float(np.degrees(np.percentile(g["tilt"][m], 50))), tilt_deg_p90=float(np.degrees(np.percentile(g["tilt"][m], 90))),
        t_gate_p50=float(np.percentile(g["t_gate"][m], 50)),
    )

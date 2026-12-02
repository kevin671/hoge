"""Peg variants with a controlled clearance.

The task uses the 16 mm rectangular hole and the "tight" rectangular peg.
Measured from the mesh files:
  hole opening half-widths: 8.109 mm (x), 5.079 mm (y)
  tight peg half-widths:    8.000 mm (x), 5.000 mm (y)
so the released task has a per-side clearance of 0.109 mm (x) and 0.079 mm (y).

A variant with per-side clearance c (mm) shrinks the peg cross-section so that
both axes have exactly c of room on each side. The hole is never modified.
"""
from pathlib import Path

HOLE_HALF = (8.109e-3, 5.079e-3)
PEG_HALF = (8.000e-3, 5.000e-3)
BASE = "factory_rectangular_peg_16mm_tight"
BASE_OBJ = f"{BASE}_subdiv_3x.obj"
# name -> per-side clearance in mm (None = the released peg, untouched)
VARIANTS = {"orig": None, "c0100": 0.10, "c0250": 0.25, "c0500": 0.50, "c1000": 1.00, "c2000": 2.00}


def clearance_mm(name):
    """Per-side clearance (x, y) in mm for a variant name."""
    c = VARIANTS[name]
    if c is None:
        return ((HOLE_HALF[0] - PEG_HALF[0]) * 1e3, (HOLE_HALF[1] - PEG_HALF[1]) * 1e3)
    return (c, c)


def urdf_rel(name):
    """Asset path (relative to the simulator's asset root) for a variant."""
    stem = BASE if VARIANTS[name] is None else f"{BASE}_{name}"
    return f"furniture/scans/urdf/{stem}.urdf"


def _write(path, text):
    """Write only if needed, and atomically: several runs may start at the same time."""
    import os
    if path.exists() and path.read_text() == text:
        return
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(text)
    os.replace(tmp, path)


def make(asset_root):
    """Write the variant meshes and URDFs next to the originals. Idempotent."""
    root = Path(asset_root)
    mesh_dir = root / "furniture/scans/mesh/factory_insertion"
    urdf_dir = root / "furniture/scans/urdf"
    src = (mesh_dir / BASE_OBJ).read_text().splitlines()
    made = {}
    for name, c in VARIANTS.items():
        if c is None:
            continue
        sx = (HOLE_HALF[0] - c * 1e-3) / PEG_HALF[0]
        sy = (HOLE_HALF[1] - c * 1e-3) / PEG_HALF[1]
        out = []
        for line in src:
            if line.startswith("v "):
                p = line.split()
                x, y, z = float(p[1]) * sx, float(p[2]) * sy, float(p[3])
                out.append(f"v {x:.8f} {y:.8f} {z:.8f}")
            else:
                out.append(line)  # normals of an axis-aligned box are unaffected by axis scaling
        stem = f"{BASE}_{name}"
        obj = f"{stem}_subdiv_3x.obj"
        _write(mesh_dir / obj, "\n".join(out) + "\n")
        _write(urdf_dir / f"{stem}.urdf", 
            f"""<?xml version="1.0"?>
<robot name="{stem}">
    <link name="{stem}">
        <visual>
            <geometry>
                <mesh filename="../mesh/factory_insertion/{obj}"/>
            </geometry>
        </visual>
        <collision>
            <geometry>
                <mesh filename="../mesh/factory_insertion/{obj}"/>
            </geometry>
            <sdf resolution="256"/>
        </collision>
    </link>
</robot>
"""
        )
        made[name] = (sx, sy)
    return made


if __name__ == "__main__":
    import sys

    for k, v in make(sys.argv[1]).items():
        print(k, "scale x,y = %.5f %.5f" % v, "clearance per side (mm):", clearance_mm(k))

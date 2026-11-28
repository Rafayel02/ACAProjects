#!/usr/bin/env python3
"""
Generate a printable brain-style DualSense (PS5) controller holder STL.

Official DualSense size (Sony): ~160 x 66 x 106 mm (W x H x D), excl. projections.
Cradle includes ~2 mm clearance for an easy FDM fit.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from trimesh.creation import box, cylinder, icosphere
from trimesh.transformations import rotation_matrix

# --- DualSense cradle (mm) ---
CTRL_W = 160.0
CLEAR = 2.0

CRADLE_W = CTRL_W + CLEAR * 2  # ~164 — grip span + clearance
CRADLE_D = 50.0  # front-back pocket for grip bottoms
CRADLE_H = 46.0  # pocket depth
LEAN_DEG = 12.0
MIN_SIDE_WALL = 12.0  # keep brain wider than cradle by this on each side

# Outer brain envelope — wide enough for DualSense + walls
BRAIN_RX = CRADLE_W / 2 + MIN_SIDE_WALL + 14.0  # ~110
BRAIN_RY = 78.0
BRAIN_RZ = 62.0
BASE_FLAT_Z = 6.0

OUT_DIR = Path(__file__).resolve().parent


def _fbm(x: np.ndarray, y: np.ndarray, z: np.ndarray, octaves: int = 5) -> np.ndarray:
    """Deterministic multi-octave value noise from hashed trigs."""
    v = np.zeros_like(x)
    amp = 1.0
    freq = 1.0
    for i in range(octaves):
        v += amp * (
            np.sin(freq * (2.1 * x + 0.7 * y + 1.3 * z + i * 1.7))
            * np.cos(freq * (1.4 * x - 1.9 * y + 0.6 * z + i * 2.3))
            + 0.55
            * np.sin(freq * (0.9 * x + 2.4 * y - 1.1 * z + i * 0.9))
            * np.cos(freq * (-1.6 * x + 0.8 * y + 2.0 * z + i * 1.1))
        )
        amp *= 0.52
        freq *= 2.03
    return v


def make_brain_mesh(subdivisions: int = 5) -> trimesh.Trimesh:
    """Organic brain ellipsoid with gyri displacement + longitudinal fissure."""
    sphere = icosphere(subdivisions=subdivisions, radius=1.0)
    v = sphere.vertices.copy()

    v[:, 0] *= BRAIN_RX
    v[:, 1] *= BRAIN_RY
    v[:, 2] *= BRAIN_RZ

    # Anterior bulge
    front = np.clip(v[:, 1] / BRAIN_RY, -1.0, 1.0)
    v[:, 1] += 7.0 * (front**2) * np.clip(v[:, 2] / BRAIN_RZ, 0, 1)

    # Longitudinal fissure (midline groove on top)
    fissure = np.exp(-((v[:, 0] / 9.0) ** 2)) * np.clip(v[:, 2] / BRAIN_RZ, 0, 1)
    v[:, 2] -= 8.0 * fissure
    v[:, 0] += np.sign(v[:, 0] + 1e-9) * 2.8 * fissure

    tmp = trimesh.Trimesh(vertices=v, faces=sphere.faces, process=False)
    normals = tmp.vertex_normals

    nx = v[:, 0] / BRAIN_RX
    ny = v[:, 1] / BRAIN_RY
    nz = v[:, 2] / BRAIN_RZ
    noise = _fbm(nx * 3.4, ny * 3.4, nz * 3.4, octaves=5)
    fold_mask = 0.30 + 0.70 * np.clip(nz + 0.15, 0, 1)
    displacement = (4.2 + 2.6 * noise) * fold_mask

    # Calm the surface where the cradle will sit so walls stay thick
    cradle_band = np.exp(-(((v[:, 1] - 6.0) / 32.0) ** 2)) * np.exp(
        -((np.abs(v[:, 0]) / (CRADLE_W * 0.58)) ** 2)
    )
    displacement *= 1.0 - 0.65 * cradle_band * np.clip(nz, 0, 1)

    v = v + normals * displacement[:, None]
    brain = trimesh.Trimesh(vertices=v, faces=sphere.faces, process=True)
    brain.remove_unreferenced_vertices()
    return brain


def make_cradle_cutter() -> trimesh.Trimesh:
    """
    DualSense pocket cutter: rounded trough + upward exit.
    Kept narrower than the brain so left/right walls remain.
    """
    w = CRADLE_W
    d = CRADLE_D
    h = CRADLE_H + 30.0  # extends above the brain so the pocket opens

    trough = box(extents=[w, d, h])
    trough.apply_translation([0, 0, h / 2])

    # Rounded grip ends
    r = d * 0.45
    for side in (-1.0, 1.0):
        cyl = cylinder(radius=r, height=h, sections=64)
        cyl.apply_translation([side * (w / 2 - r * 0.35), 0, h / 2])
        trough = trough.union(cyl, engine="manifold")

    # Slightly deeper mid-body channel (DualSense center block)
    mid = box(extents=[78.0, d + 14.0, h])
    mid.apply_translation([0, 5.0, h / 2])
    trough = trough.union(mid, engine="manifold")

    # Upward exit — only above the trough, not wider than cradle
    chimney = box(extents=[w * 0.98, d + 22.0, 90.0])
    chimney.apply_translation([0, 6.0, h + 25.0])
    trough = trough.union(chimney, engine="manifold")

    lean = rotation_matrix(np.radians(LEAN_DEG), [1, 0, 0], point=[0, 0, 0])
    trough.apply_transform(lean)
    # Pocket sits in the upper-front lobe
    trough.apply_translation([0.0, 4.0, 18.0])
    return trough


def flatten_bottom(mesh: trimesh.Trimesh, z_cut: float) -> trimesh.Trimesh:
    cutter = box(extents=[700, 700, 200])
    cutter.apply_translation([0, 0, z_cut - 100])
    return mesh.difference(cutter, engine="manifold")


def make_base_rim(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Low oval foot for desk stability without filling the cradle."""
    extents = mesh.extents
    pad = cylinder(radius=min(extents[0], extents[1]) * 0.38, height=BASE_FLAT_Z, sections=72)
    pad.vertices[:, 0] *= 1.18
    pad.vertices[:, 1] *= 0.92
    z0 = mesh.bounds[0, 2]
    pad.apply_translation([0.0, -4.0, z0 + BASE_FLAT_Z / 2])
    return pad


def build_holder() -> trimesh.Trimesh:
    brain = make_brain_mesh(subdivisions=5)
    brain.apply_translation([0, 0, BRAIN_RZ * 0.12])

    cradle = make_cradle_cutter()
    body = brain.difference(cradle, engine="manifold")

    z_min = body.bounds[0, 2]
    body = flatten_bottom(body, z_min + BASE_FLAT_Z)

    pad = make_base_rim(body)
    body = body.union(pad, engine="manifold")

    body.merge_vertices()
    body.update_faces(body.nondegenerate_faces())
    body.update_faces(body.unique_faces())
    body.remove_unreferenced_vertices()
    if not body.is_winding_consistent:
        body.fix_normals()

    body.apply_translation(
        [
            -(body.bounds[0, 0] + body.bounds[1, 0]) / 2,
            -(body.bounds[0, 1] + body.bounds[1, 1]) / 2,
            -body.bounds[0, 2],
        ]
    )
    return body


def write_readme(stl_path: Path, mesh: trimesh.Trimesh) -> None:
    extents = mesh.extents
    (OUT_DIR / "README.md").write_text(
        f"""# PS5 DualSense brain-style controller holder

Printable desk stand shaped like a stylized brain with a DualSense cradle cut into the top.

## Controller fit

| Spec | Value |
|------|-------|
| DualSense (Sony, approx.) | **160 × 66 × 106 mm** (W × H × D) |
| Cradle width | **{CRADLE_W:.0f} mm** (~{CLEAR:.0f} mm clearance) |
| Cradle depth (front–back) | **{CRADLE_D:.0f} mm** |
| Lean | **{LEAN_DEG:.0f}°** |

Place the controller grips into the pocket; it rests angled against the back of the cradle.

## Files

| File | Description |
|------|-------------|
| `{stl_path.name}` | Binary STL ready to slice |
| `generate_brain_holder.py` | Regenerates the STL |

## Model size

Bounding box: **{extents[0]:.1f} × {extents[1]:.1f} × {extents[2]:.1f} mm** (X × Y × Z)

## Print tips (FDM)

- **Material:** PLA or PETG
- **Layer height:** 0.2 mm
- **Walls:** 3–4 perimeters
- **Infill:** 15–25% gyroid
- **Orientation:** flat base on the bed (as exported)
- **Supports:** usually none; enable only if your slicer flags cradle overhangs
- Tight fit → scale XY to **101%** or lightly sand the cradle

## Regenerate

```bash
pip install trimesh manifold3d numpy
python3 generate_brain_holder.py
```
""",
        encoding="utf-8",
    )


def main() -> None:
    print("Building brain-style DualSense holder…")
    print(f"Brain radii: {BRAIN_RX:.1f} x {BRAIN_RY:.1f} x {BRAIN_RZ:.1f} mm")
    print(f"Cradle: {CRADLE_W:.1f} W x {CRADLE_D:.1f} D x {CRADLE_H:.1f} H mm")
    mesh = build_holder()

    out = OUT_DIR / "ps5_dualsense_brain_holder.stl"
    mesh.export(out)
    write_readme(out, mesh)

    print(f"Wrote {out}")
    print(f"Extents mm: {mesh.extents}")
    print(f"Faces: {len(mesh.faces)}  Vertices: {len(mesh.vertices)}")
    print(f"Watertight: {mesh.is_watertight}  Volume: {mesh.volume:.0f} mm³")


if __name__ == "__main__":
    main()

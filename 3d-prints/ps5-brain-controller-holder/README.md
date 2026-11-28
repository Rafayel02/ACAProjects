# PS5 DualSense brain-style controller holder

Printable desk stand shaped like a stylized brain with a DualSense cradle cut into the top.

## Controller fit

| Spec | Value |
|------|-------|
| DualSense (Sony, approx.) | **160 × 66 × 106 mm** (W × H × D) |
| Cradle width | **164 mm** (~2 mm clearance) |
| Cradle depth (front–back) | **50 mm** |
| Lean | **12°** |

Place the controller grips into the pocket; it rests angled against the back of the cradle.

## Files

| File | Description |
|------|-------------|
| `ps5_dualsense_brain_holder.stl` | Binary STL ready to slice |
| `generate_brain_holder.py` | Regenerates the STL |

## Model size

Bounding box: **220.9 × 160.8 × 117.3 mm** (X × Y × Z)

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

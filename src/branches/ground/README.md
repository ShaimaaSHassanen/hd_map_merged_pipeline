# `branches/ground/` — 2.5D ground branch

Registry name: **`ground_2_5d`**.

Operates on the 3-channel BEV image (intensity, max-z, min-z @ 0.05 m/px) to detect ground elements: lane markings, marking attributes/color, stop lines, and zebra crossings. Modeled after THMA's BEV branch (§"Automatic Ground Element Detection").

## Heads

| Registry name | File | Element types | Description |
|---|---|---|---|
| `ground_2_5d:lane_marking` | [heads/lane_marking.py](heads/lane_marking.py) | `LANE_MARKING` | Lane line types — solid / dashed / bike / pedestrian polylines |
| `ground_2_5d:marking_attributes` | [heads/marking_attributes.py](heads/marking_attributes.py) | `LANE_MARKING`, `MARKING_POLYGON` | Color (white / yellow), subtype, dashed/solid |
| `ground_2_5d:stop_line_zebra` | [heads/stop_line_zebra.py](heads/stop_line_zebra.py) | `STOP_LINE`, `ZEBRA_CROSSING` | Polygon ground markings |

## Configuration — `configs/branches/ground.yaml`

| Key | Default | Meaning |
|---|---|---|
| `name` | `ground_2_5d` | Branch registry name |
| `backbone_variant` | `MiT-B2` | SegFormer variant (`MiT-B0`/`B1`/`B2`/`B3`/`B4`/`B5`) |
| `enabled_heads` | `[lane_marking, marking_attributes, stop_line_zebra]` | Which heads to instantiate |
| `heads.<name>.enabled` | `true` | Per-head opt-in (future per-head hyperparams nested here) |

## Implementation plan

### Backbone

[backbone.py](backbone.py) — **SegFormer** (Xie et al. 2021), MiT-B2 default. THMA argues SegFormer's hierarchical transformer encoder + lightweight MLP decoder gives larger receptive fields than CNN encoders without the cost. Fixed input size: BEV at 1024×1024×3.

Output: a feature pyramid `[F1, F2, F3, F4]` at strides 4, 8, 16, 32 (channels e.g. 64, 128, 320, 512). Heads concatenate / interpolate as needed.

### Pre-training schedule (THMA-style)

1. **Self-supervised pre-training (MAE)** — train an encoder–decoder masked autoencoder on a large pool of unlabeled BEV crops (3DHD covers >127 km of road; also pull from the production data once available). Random patch masking (75%), pixel-recon loss. After pre-training, discard the decoder and keep the encoder weights as backbone init.
2. **Weakly-supervised fine-tune** — train on noisy labels generated from single-trajectory 3DHD samples (no multi-pass merging). Loss tolerates label noise (e.g. label smoothing, generalized Dice).
3. **Supervised fine-tune** — train on the full multi-pass 3DHD HD_Map labels. Per-head losses summed with learned task weights.

`training/trainer_2_5d.py` orchestrates these as configurable phases.

### Per-head decoders

Each head is a lightweight MLP-decoder branch that consumes the SegFormer feature pyramid:

- **Lane Marking** — semantic segmentation mask + a vectorization step (e.g. polyline fitting via least-squares per connected component) to emit `Polyline3D` elements.
- **Marking Attributes** — classification head conditioned on lane-marking outputs (one feature vector per detected marking, predicts color + subtype). Stores results in `MapElement.attributes`.
- **Stop Line / Zebra** — instance segmentation → polygon contour extraction → `Polygon3D` elements.

### Loss

Multi-task loss with learned per-head weights (`L = Σ wᵢ Lᵢ`). Per-head:
- Segmentation heads: `Dice + CE`
- Classification head: `weighted CE`
- Vectorization step: training-time L1 on polyline endpoints + Chamfer distance on intermediate vertices.

### Confidence

Per-pixel softmax max → mean over each detected element's mask. `MapElement.confidence` ∈ [0, 1].

### Inference geometry

Heads emit `MapElement.geometry` in the **VRF** frame initially. The branch back-projects into UTM using `Sample.sample_pose` (yaw + UTM translation) before returning to the runner. WGS84 lat/lon is computed lazily by exporters (see `loaders/coords.py`).

## What's wired today

- `GroundBranch` skeleton + 3 head skeletons, all registered to the registry.
- `forward` and `compute_loss` raise `NotImplementedError` with pointers to this README.
- Trainer plumbing in [training/trainer_2_5d.py](../../training/trainer_2_5d.py) is wired but stops at the model-forward step (training smoke test passes with `--dry-run`).

## What's left

Replace the `NotImplementedError` bodies in:
- [backbone.py](backbone.py) — SegFormer encoder + MLP decoder
- [heads/lane_marking.py](heads/lane_marking.py) — segmentation + polyline fitting
- [heads/marking_attributes.py](heads/marking_attributes.py) — classifier + attribute fill-in
- [heads/stop_line_zebra.py](heads/stop_line_zebra.py) — instance segmentation + polygon extraction
- [branch.py](branch.py) — `forward` (run backbone, dispatch to enabled heads, concat results) and `compute_loss` (sum per-head losses)

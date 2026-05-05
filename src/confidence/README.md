# `confidence/` — scoring and routing

Two pieces:

1. **Scorer** ([scorer.py](scorer.py)) — normalizes raw head scores to `[0, 1]`. Default is "clamp + NaN-to-0"; heads emitting non-sigmoid scores can register custom normalizers (TBD).
2. **Router** ([router.py](router.py)) — uses per-element-type thresholds (`core.confidence.ThresholdConfig`) to split elements into:
   - **Export set**: confidence ≥ threshold → flows to exporters (Lanelet2 / NDS).
   - **Review set**: confidence < threshold → flows to the human-review queue.

## Configuration — `configs/pipeline.yaml > confidence`

| Key | Default | Meaning |
|---|---|---|
| `default` | `0.7` | Fallback threshold for any `ElementType` not listed in `thresholds` |
| `thresholds.<element_type>` | per-type defaults below | Override for a specific element type |

Per-element-type defaults shipped in `configs/pipeline.yaml`:

| `ElementType` | Default threshold | Why |
|---|---|---|
| `traffic_sign` / `traffic_light` | `0.85` | False positives are expensive in maps — keep only confident detections |
| `pole` | `0.75` | Moderately confident; pole position errors visible to drivers |
| `lane_marking` | `0.65` | Geometry can be noisy, but cheap to fix in review |
| `stop_line` / `zebra_crossing` | `0.7` | Moderate — visible features, fairly distinct in BEV |
| `construction_obstacle` / `construction_site` | `0.6` | Often ambiguous; expect more review traffic |
| `marking_polygon` / `curb` | `0.7` | Moderate |
| `lane` | `0.75` | Lane topology errors propagate downstream — be strict |
| `relation` | `0.8` | Relations need both endpoints correct, so apply a higher bar |

```yaml
confidence:
  default: 0.7
  thresholds:
    traffic_sign: 0.85
    traffic_light: 0.85
    pole: 0.75
    lane_marking: 0.65
    stop_line: 0.7
    zebra_crossing: 0.7
    construction_obstacle: 0.6
    construction_site: 0.6
    marking_polygon: 0.7
    curb: 0.7
    lane: 0.75
    relation: 0.8
```

Defaults are starting points — tune after each branch is trained, ideally on the val split's
PR curves (3DHDNet §V-A reports F1 max around `Θ_score ≈ 0.34-0.40` on the test set, but those
are post-NMS thresholds; ours are post-normalization confidences).

## What's wired today

The router is functional. The scorer's default normalizer is a clamp; per-head custom
normalizers and a `--calibrate` script that picks thresholds from a val-split PR curve are
follow-up work.

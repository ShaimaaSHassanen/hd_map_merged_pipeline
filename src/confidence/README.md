# `confidence/` — scoring and routing

Two pieces:

1. **Scorer** ([scorer.py](scorer.py)) — normalizes raw head scores to `[0, 1]`. Default is "clamp + NaN-to-0"; heads emitting non-sigmoid scores can register custom normalizers (TBD).
2. **Router** ([router.py](router.py)) — uses `ThresholdConfig` (in [core/confidence.py](../core/confidence.py)) to split elements:
   - **Export set**: `confidence ≥ threshold(element)` → flows to exporters.
   - **Review set**: below threshold → flows to the human-review queue.

## Configuration — `configs/pipeline.yaml > confidence`

Lookup precedence (per element, by `ThresholdConfig.for_element`):

1. **`thresholds[attributes.kind]`** — per-class (preferred; e.g. `arrow_left`, `dashed`, `pedestrian_crossing`)
2. **`thresholds[element_type.value]`** — per-shape fallback (e.g. `marking_line`, `traffic_sign`)
3. **`default`**

The `thresholds` dict is flat — both per-class and per-shape keys live in the same map.

| Key | Default | Meaning |
|---|---|---|
| `default` | `0.7` | Fallback for elements with no matching key |
| `thresholds.<key>` | per-key defaults below | Per-class (preferred) or per-shape override |

Per-class / per-shape defaults shipped in `configs/pipeline.yaml`:

| Key | Default | Why |
|---|---|---|
| `arrow_*` (8 classes) | `0.85` | False arrow detections cause routing errors downstream — be strict |
| `pedestrian_crossing` / `chevron` | `0.7` | Moderate — visible features, fairly distinct in BEV |
| `solid` / `dashed` | `0.65` | Geometry can be noisy, but cheap to fix in review |
| `stop_line` | `0.7` | Moderate — important for intersection topology |
| `traffic_sign` / `traffic_light` | `0.85` | Map FPs are expensive |
| `pole` | `0.75` | Position errors visible to drivers |
| `curb` | `0.7` | Moderate |
| `marking_line` / `marking_polygon` | `0.65` / `0.7` | Per-shape fallback if a kind is missing |
| `construction_obstacle` / `construction_site` | `0.6` | Often ambiguous; expect more review traffic |
| `lane` | `0.75` | Lane topology errors propagate downstream — be strict |
| `relation` | `0.8` | Relations need both endpoints correct |

Defaults are starting points — tune per-class after each head is trained, ideally on the val split's PR curves. 3DHDNet §V-A reports F1 max around `Θ_score ≈ 0.34–0.40` on the test set, but those are post-NMS thresholds; ours are post-normalization confidences.

## Per-class fine-tuning support

When the review queue accumulates corrections for a specific class (say `arrow_left`), the per-class fine-tuner ([training/head_finetuner.py](../training/head_finetuner.py)) can train **only that class's classifier weights** without touching shared queries / decoder weights or other classes — call `QueryHead.freeze_all_except_class(class_name)` (the default impl delegates to `PerClassClassifier.freeze_all_except` in [heads/_classifier.py](../heads/_classifier.py)). The new threshold then gets re-tuned for that class only, leaving the rest of the routing untouched.

## What's wired today

The router is functional with `for_element` precedence. The scorer's default normalizer is a clamp; per-head custom normalizers and a `--calibrate` script that picks thresholds from a val-split PR curve are follow-up work.

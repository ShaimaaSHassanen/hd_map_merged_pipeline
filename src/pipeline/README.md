# `pipeline/` — runner and stages

End-to-end orchestrator. Reads `pipeline.yaml` to decide:
- Which dataset (`three_dhd` or `production`)
- Which branches (`ground_2_5d`, `aerial_3d`)
- Which heads per branch
- Which exporters (`lanelet2`, `nds`)
- Per-element-type confidence thresholds

Then iterates the dataset, runs each branch, fuses outputs, routes by confidence, and writes export files + review queue.

## Stages per sample

```
sample → for branch in branches: branch.forward(sample) → list[MapElement]
       → fusion.build_unified_descriptor(*branch_outputs) → UnifiedDescriptor
       → fusion.deduplicate_across_branches(descriptor)   → UnifiedDescriptor
       → confidence.ConfidenceRouter.route(descriptor)    → (export_set, review_set)
       → review_queue.append(review_set)
                                                            ↓
                                               (after all samples)
                                                            ↓
       → for exporter in exporters: exporter.export(all_export_elements, …)
```

Per-stage timing is captured in `SampleResult.timings`.

## Configuration — `configs/pipeline.yaml`

| Key | Default | Meaning |
|---|---|---|
| `dataset.name` | `three_dhd` | Registry name; resolves to `ThreeDHDDataset` / `ProductionDataset` / custom |
| `dataset.root` | — | Path to the dataset root (env-resolvable) |
| `dataset.crs` | `EPSG:32632` | Single CRS for on-disk + working frame (see [data/README.md#configuration](../data/README.md#configuration) for the full dataset param list) |
| `dataset.split` | `test` | (3DHD only) which split JSON to load |
| `branches[].name` | — | Branch registry name (`ground_2_5d` / `aerial_3d`) |
| `branches[].enabled_heads` | — | List of head short-names (without `<branch>:` prefix) |
| `exporters` | `[lanelet2, nds]` | List of exporter registry names |
| `confidence.default` | `0.7` | Fallback threshold for unlisted element types |
| `confidence.thresholds` | (see [confidence/README.md](../confidence/README.md)) | Per-`ElementType` threshold overrides |
| `fusion.distance_threshold_m` | `0.5` | Spatial dedup radius across branches |
| `out_dir` | `outputs/run_001` | Where exports + review queue land |
| `skip_branch_inference` | `false` | If `true`, branches aren't invoked — used by the foundation smoke test before model code lands |

Example:

```yaml
# configs/pipeline.yaml
dataset:
  name: three_dhd
  root: ${oc.env:HD_MAP_DATASET_ROOT}
  split: test
  crs: "EPSG:32632"

branches:
  - name: ground_2_5d
    enabled_heads:
      - curbs
      - marking_line_detector
      - marking_line_classifier
      - marking_polygon_detector
      - marking_polygon_classifier
  - name: aerial_3d
    enabled_heads: [traffic_sign, pole, construction]

exporters: [lanelet2, nds]

confidence:
  default: 0.7
  thresholds:
    # per-class (preferred)
    solid: 0.65
    dashed: 0.65
    arrow_left: 0.85
    pedestrian_crossing: 0.7
    # per-shape fallback
    traffic_sign: 0.85
    pole: 0.75

fusion:
  distance_threshold_m: 0.5

out_dir: outputs/run_001
skip_branch_inference: true   # flip to false once branches are implemented
```

## What's wired today

- Dataset → branch loop with per-stage timing.
- Fusion + confidence routing.
- Review-queue append.
- Per-exporter output to `<out_dir>/export/<exporter_name>{.osm | /<bundle>}`.
- `build_runner_from_config(cfg)` factory that constructs the runner from a parsed YAML dict.
- `skip_branch_inference: true` lets the foundation smoke test produce empty exports without hitting `NotImplementedError`.

## What's left

When the branches' `forward` lands, the runner needs no changes — it already calls `branch.forward(sample)` and gracefully handles `NotImplementedError`. The first real run just stops returning empty lists.

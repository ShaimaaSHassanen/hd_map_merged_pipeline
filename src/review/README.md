# `review/` — human-in-the-loop feedback

Closes the active-learning loop (THMA Fig. 2):

1. The router queues every low-confidence element to `outputs/<run>/review/queue.jsonl`.
2. A human reviewer opens the queue (in any tool — JSON-aware editor, custom UI, or programmatic), corrects each element's `geometry` / `attributes` / `element_type`, sets `confidence = 1.0`, optionally adds `attributes.reviewer = "<name>"`, and writes the result to `reviewed.jsonl`.
3. `scripts/ingest_review.py` calls `ingest_reviewed(...)` to apply both halves of the loop:
   - **Patch the current export** with the corrected elements.
   - **Append rows to the training DB** so per-head fine-tuners pull them in the next training run.

## Schemas

### Review-queue / reviewed JSONL

One JSON object per line, structurally identical to `MapElement`:

```json
{
  "element_id": "abc123…",
  "element_type": "traffic_sign",
  "geometry": {"kind": "oriented_box", "center": {"x": 564282.24, "y": 5935899.64, "z": 56.58, "frame": "utm"},
               "width": 0.838, "height": 0.978, "depth": 0.1, "yaw": 1.752},
  "attributes": {"cls": "267", "shape": "circle", "reviewer": "alice"},
  "confidence": 1.0,
  "descriptor": null,
  "source": {"branch": "aerial_3d", "head": "traffic_sign", "sample_id": "OP_1/000001",
             "pose_id": null, "model_version": "v0.1.0"}
}
```

The reviewer **must keep `element_id` stable** for the export-patch step to find the original.

### Training-DB rows

```json
{"head": "aerial_3d:traffic_sign", "reviewer": "alice", "element": { …MapElement-shaped JSON… }}
```

Per-head fine-tuners (`training/head_finetuner.py`) read only rows where `head == "<branch>:<head_name>"`.

## Files

| File | Purpose |
|---|---|
| [queue.py](queue.py) | `ReviewQueue` — append-only JSONL writer + iterator with `MapElement` (de)serialization |
| [training_db.py](training_db.py) | `TrainingDB` — append-only, per-head readback for fine-tunes |
| [feedback.py](feedback.py) | `ingest_reviewed(...)` — entry point used by `scripts/ingest_review.py` |

## What's wired today

- Round-trippable JSONL serialization for all geometry types.
- `ReviewQueue.append` / iteration; `TrainingDB.append` / `rows_for_head`.
- `ingest_reviewed` pushes to the training DB and writes a `review_patches.jsonl` manifest. Per-exporter patch logic (rewrite the OSM-XML / NDS bundle in place) is follow-up work — once the exporters land their `patch(...)` method, `feedback.py` will route through them.

## Roadmap Tasks

This section tracks task-level work that lands in `review/`. See the [root README Roadmap](../../README.md#roadmap) for phase-level acceptance criteria.

Status legend: ⬜ not started · 🟡 in progress · ✅ done · 🔴 blocked

### Phase 2 — Production samples produce review-queue elements

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Verify `ConfidenceRouter.route()` works on production samples** — production has no GT, but the router doesn't need GT; it only thresholds on confidence. | ⬜ | Production fixture run end-to-end → `outputs/<run>/review/queue.jsonl` populated with low-confidence elements | `pipeline/README.md` Phase 2 |
| **Pre-tuned thresholds for production** — production-data confidence distributions may differ from 3DHD's. Configure per-class thresholds with separate keys for production deployment. | ⬜ | `configs/pipeline.yaml` documents how per-deployment threshold overrides work | `confidence/README.md` |

### Phase 5 — Production fine-tuning loop (active-learning operational maturity)

Builds on Phase 4's active-learning foundation (review queue → label ingest → per-head fine-tune trigger wiring) and the Phase 3 architectural per-head fine-tune seam. This phase closes the loop and proves it operationally.

**Open question** (decided in roadmap): production data has no validation labels. Two paths:

1. **In-repo (this phase)**: route low-confidence elements to humans, treat their corrections as both training-set additions AND held-out labels for measuring improvement (k-fold against the labeled subset).
2. **External labeling tool** (out of scope, separate repo): build a dedicated review/labeling UI that consumes our review-queue JSONL, hands a reviewer a 3D viewer + label palette, and emits reviewed JSONL we ingest. **The labeling UI is out of scope for this repo**; the JSONL contract is owned here. When the time comes to build the UI, start a sibling repo and have it consume `<run_dir>/review/queue.jsonl` and emit `<run_dir>/review/reviewed.jsonl`.

| Task | Status | Acceptance | Cross-folder deps |
|---|---|---|---|
| **Freeze the review-queue JSONL schema as v1** — add a `schema_version: "1"` field to every emitted record; document the schema explicitly in this README (currently inferred from `_element_to_jsonable`). External labeling tools depend on this contract being stable. | ⬜ | `tests/review/test_queue_roundtrip.py` asserts `schema_version == "1"`; the schema is documented in this file (not just the code) | None |
| **Promote `HeadFineTuner` from `NotImplementedError` to working** — pull reviewed rows from the training DB matching `<head>:<class>`; freeze everything except the target class's weights via `head.freeze_all_except_class(class_name)`; run a short fine-tune. | ⬜ | Test: route 10 synthetic low-confidence elements to the queue → ingest "reviewed" version with corrections → fine-tune the target head's target class → verify (a) only target weights moved, (b) target-class predictions improved on the original samples | `branches/README.md` Phase 1 (the `freeze_all_except_class` API on `QueryHead`) |
| **Per-exporter patch routing** — when reviewed JSONL ingests, ask each exporter to patch its output file in place rather than just writing a manifest. Today `feedback.py` writes a placeholder `review_patches.jsonl`. | ⬜ | `Lanelet2Exporter.patch(elements, out_path)` rewrites the OSM-XML; same for NDS; `ingest_reviewed` calls each registered exporter's `patch` method | `export/README.md` |
| **Active-learning improvement metric** — when no production GT exists, measure per-head F1 against the *reviewed subset* (held out as a pseudo-val set). Track over time as more samples get reviewed. | ⬜ | Per-fine-tune-cycle metrics report exists in `outputs/<run>/active_learning_metrics.jsonl`; tracks F1 on the held-out reviewed subset | `training/README.md` |
| **Document the JSONL contract for sibling labeling-tool repo** — schema spec sufficient to implement an external UI. Cover: which fields are reviewer-editable, which must round-trip unchanged, how `confidence` should be set after review (1.0 = accepted, removed-from-set = rejection). | ⬜ | This README has a "JSONL contract for external labeling tools" section that the sibling repo can implement against | None |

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

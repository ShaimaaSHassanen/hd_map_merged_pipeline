# `branches/` — detection branches and modular per-element heads

Two reference branches:

| Registry name | Path | Domain | Backbone (planned) | Heads |
|---|---|---|---|---|
| `ground_2_5d` | [ground/](ground/) | Ground elements (2.5D BEV) | SegFormer + MAE pre-train + weakly-supervised fine-tune; **detect-then-classify** with per-class independent weights | `curbs`, `marking_line_detector`, `marking_line_classifier`, `marking_polygon_detector`, `marking_polygon_classifier` |
| `aerial_3d` | [aerial/](aerial/) | Aerial / vertical elements (3D PC) | Voxel encoder + 3D U-Net + knowledge distillation | `traffic_sign`, `pole`, `construction` |

> Directory names are `ground/` and `aerial/` (not `2_5d/` and `3d/`) because Python identifiers can't start with a digit. The branch *registry names* (`ground_2_5d`, `aerial_3d`) preserve the dimensionality for clarity in configs and logs.

The ground branch's `forward` / `forward_batch` / `compute_loss_batch` are wired end-to-end (SegFormer backbone + 5 heads + target rasterizer + per-head losses). The aerial branch's `forward` / `compute_loss` still raise `NotImplementedError` — see each branch's README for status and the implementation plan.

## Branch / Head ABCs

[base.py](base.py) defines the contract:

```python
class Branch(nn.Module):
    name: str
    enabled_heads: list[str]
    def register_head(self, head: Head) -> None: ...
    def forward(self, sample: Sample) -> list[MapElement]: ...           # inference
    def compute_loss(self, sample: Sample) -> dict[str, Tensor]: ...      # training
    def load_weights(self, ckpt_dir: Path) -> None: ...
    def fine_tune_head(self, head_name, training_db) -> None: ...         # active-learning hook

class Head(nn.Module):
    name: str
    output_element_types: tuple[ElementType, ...]
    def forward_inference(self, features, sample) -> list[MapElement]: ...
    def compute_loss(self, features, sample) -> Tensor: ...
```

## Conventions

1. **Heads are one-per-file.** Each head lives at `branches/<branch>/heads/<head_name>.py` and registers itself with `@register_head("<branch>:<head_name>")`.
2. **Heads never import across branches.** A 2.5D head must not touch `branches/3d/` — cross-branch coordination happens in `fusion/`.
3. **Heads emit `MapElement`s only.** No tensors leaking into the runner.
4. **Confidence** is in `[0, 1]`. The router uses it to split into export vs review.
5. **Descriptors** (the `V_i` vector from THMA Eq. 1) are optional but encouraged — fusion uses them for cross-branch dedup.

## Adding a new head

Use the `head-author` agent — it scaffolds the file, registers it, adds the config entry + threshold, writes a test stub, and updates this README's branch table.

Manually, the steps are:

1. Confirm the target `ElementType` exists in [core/element_types.py](../core/element_types.py); add it if not.
2. Pick the branch and create `branches/<branch>/heads/<head>.py`. Subclass the branch's `Head*` ABC. Implement `forward_inference` and `compute_loss`.
3. Decorate the class with `@register_head("<branch>:<head>")`.
4. Import the new module from `branches/<branch>/heads/__init__.py` so the registry sees it on package import.
5. Add a config entry under `configs/branches/<branch>.yaml > heads: <head_name>`.
6. Add a confidence threshold under `configs/pipeline.yaml > confidence.thresholds.<element_type>`.
7. Update the head list in this README's branch table and in the branch's own README.

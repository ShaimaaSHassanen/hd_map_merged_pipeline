# `core/` — canonical types and registries

Framework-level abstractions that everything else depends on. **No ML, no IO, no I/O side effects.**

## Schemas

| Type | File | Purpose |
|---|---|---|
| `ElementType` | [element_types.py](element_types.py) | Closed enum of every element the pipeline knows about. New types must be added here first. |
| `Geometry` (`Point3D` / `Polyline3D` / `Polygon3D` / `OrientedBox3D`) | [geometry.py](geometry.py) | The geometric payload of a `MapElement`. Carries a `frame` (`utm`, `wgs84`, or `vrf`). |
| `MapElement` | [element.py](element.py) | The canonical element type that flows through branches → fusion → confidence → export. |
| `SourceInfo` | [element.py](element.py) | Provenance: which branch + head, which sample. |
| `UnifiedDescriptor` | [descriptor.py](descriptor.py) | THMA Eq. (1) wrapper — list of `MapElement`s plus the `(s_i, V_i)` activation/descriptor matrix. |
| `ConfidenceScore` / `ThresholdConfig` | [confidence.py](confidence.py) | Normalized scores and per-type routing thresholds. |
| `BBox2D` / `CropExtent3D` | [geometry.py](geometry.py) | Geometric helpers for region queries and VRF crops (defaults match 3DHDNet §III-C). |

`MapElement` is sacrosanct — every branch head emits it, every exporter consumes it. Schema changes should go through the `schema-keeper` agent.

## Registries

[registry.py](registry.py) exposes four decorators and a read-side accessor:

```python
from core import register_branch, register_head, register_dataset, register_exporter, registry

@register_head("2_5d:lane_marking")
class LaneMarkingHead(Head2_5D):
    ...

# Later, the runner:
HeadCls = registry.get_head("2_5d:lane_marking")
```

The runner consumes registry names from config — never import head/branch/dataset/exporter classes directly into orchestration code.

## Conventions

- `MapElement.attributes` is the escape hatch for type-specific fields (sign `cls`, marking `color`, …). Don't add typed fields to `MapElement` itself unless every element type uses them.
- Geometries are immutable (`frozen=True`). Updates produce new instances.
- Use `MapElement.with_confidence(new_value)` for routing — it preserves identity (`element_id`) so the review loop can match elements back.
- `ElementType` values are lowercase snake_case strings; serialization uses the string value.

## Adding a new element type

1. Add the variant to `ElementType` in [element_types.py](element_types.py).
2. Update `GROUND_TYPES` / `AERIAL_TYPES` if the new type fits one branch's domain.
3. Add a default threshold in `configs/pipeline.yaml` under `confidence.thresholds`.
4. Update the relevant exporter's `_ELEMENT_TYPE_TO_FORMAT` mapping (silently dropping unsupported types is fine; warn-log them).
5. Have the `schema-keeper` agent map dependents before merging.

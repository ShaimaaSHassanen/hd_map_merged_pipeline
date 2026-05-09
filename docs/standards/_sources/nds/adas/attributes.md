# ADAS Attributes

This package defines the attributes that are available in the ADAS attribute layers.

ADAS attributes such as slope and curvature values can be assigned to transitions, roads, road locations, or lanes using separate attribute layers. For more information about these layers, see ADAS Attribute Layers.

## Dependencies

```zserio
package nds.adas.attributes;

import nds.adas.types.*;
```

## Rules

### `adas-0crucj` — Assigning COMFORTABLE_SPEED_PATH Attribute
The `COMFORTABLE_SPEED_PATH` attribute shall only be assigned to the first road of a comfortable speed path.

### `adas-0kmxtr` — Assigning CURVATURE_PATH
The `CURVATURE_PATH` attribute shall only be assigned to transitions of reference type `TRANSITION_PATH` or `TRANSITION_GEO_PATH`.

### `adas-w9wini` — Assigning CURVATURE
The `CURVATURE` attribute shall always be assigned in both directions to a feature. In detail, this means the following:

- If `CURVATURE` is assigned to a road, `RoadReference.isDirected` shall be set to `false`.
- If `CURVATURE` is assigned to a road location, `RoadLocationReference.direction` shall be set to `IN_BOTH_DIRECTIONS`.
- If `CURVATURE` is assigned to a lane, `LaneValidityDirection` in `LaneGroupRangeValidity` shall be set to `IN_BOTH_DIRECTIONS` for that lane.

The stored curvature values apply in positive digitization direction. In negative digitization direction, an application shall interpret the values accordingly.

### `adas-jm8bpy` — Assigning SLOPE_ARRAY
The `SLOPE_ARRAY` attribute shall always be assigned in both directions to a feature. In detail, this means the following:

- If `SLOPE_ARRAY` is assigned to a road, `RoadReference.isDir
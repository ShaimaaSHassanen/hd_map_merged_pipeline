# Examples of ADAS Attributes

This package contains examples that demonstrate how to assign ADAS attributes to ADAS geometries.

```zserio
package nds.adas.examples;
```

## Modeling Curvature Across Intersections at Road Level

The curvature of a turn in an intersection can be modeled using the `TURN_GEOMETRY_CURVATURE` attribute.

> **Note:** If a curvature value of 0 is stored for the curvature point of the intersection and turn geometry is not available, then the application can assume that the transition is straight.

### Example 1

The following figure shows an intersection with four roads, A, B, C, and D, including ADAS geometry. Curvature values are available for all ADAS geometry points. Turn geometry curvature values are available for all turning transitions, for example, from A to B. For the straight transitions, no turn geometry data is available, for example, from A to C.

The following table shows the curvature values for road A.

| ADAS geometry point | Value (1/m) |
|--------------------:|------------:|
| 0                   | 0           |
| 1                   | 0           |
| 2                   | 0.01        |
| 3                   | 0           |
| 4                   | 0           |
| 5                   | 0           |

ADAS geometry point 5 on road A is not used for the transition from A to B because it indicates a straight transition. `TURN_GEOMETRY_CURVATURE` for the transition from A to B is set to 0.02. This turn geometry value is used for the transition.

The following figure shows the resulting curvature profile.

### Example 2

The following figure shows an intersection with four roads, A, B, C, and D, including ADAS geometry with curvature values for roads A and C. Roads B and D have no curvature profile.

No turn geometry curvature values are required because there are no turning transitions with curvature profiles.

### Example 3

The following figure shows an intersection with three roads, A, B, and C, including ADAS geometry for all roads.

Roads A and C have valid curvature data, including the end points. Road B has valid curvature values for ADAS geometry points B0 and B1 and the value `UNKNOWN` for end point B2, which is in the same location as A5.

No turn geometry curvature values are required. The curvature profile for the transition from A to B gets the value `UNKNOWN` for the transition point, indicating that the curvature value for this turn is unknown.

## Modeling Curvature Across Connected Lanes

The following figure shows three connected lane groups where the lanes A, B, C, D, and E are connected in the same position. Lanes A and B are stored in road lane group 1. Lane C is stored in road lane group 2, whereas lanes D and E are stored in road lane group 3. A fork lane group connects the three road lane groups. The fork lane group has only one logical lane, called F, which connects the lanes from the road lane groups.

The curvature across the connected lanes is modeled using the `CURVATURE` attributes of the lanes. Storing only one curvature value for the line position where the lanes are connected is not sufficient because the curvature along the different paths would not be smooth enough. Therefore, each lane has a list of curvature values that apply to the same line position.

### Curvature Point List for Lane A

After resolving the connectivity through the fork lane group, lane A has three previous lanes in the order C, D, and E. The `CurvaturePointList` of lane A contains three entries for curvature point 0, one for each of the connected lanes C, D, and E. The entries in the `CurvaturePointList` are stored in the same order as the previous lanes of lane A.

| Index | Line position | Curvature (1/m) | Description        |
|------:|--------------:|----------------:|--------------------|
| 0     | 0             |  0.02           | C --> A            |
| 1     | 0             |  0.01           | D --> A            |
| 2     | 0             |  0.005          | E --> A            |
| 3     | 1             |  0.0            | Line position A1   |
| 4     | 5             | -0.05           | Line position A5   |
| 5     | 13            | -0.07           | Line position A13  |

### Curvature Point List for Lane B

After resolving the connectivity through the fork lane group, lane B has three previous lanes in the order C, D, and E. The `CurvaturePointList` of lane B contains three entries for curvature point 0, one for each of the connected lanes C, D, and E. The entries in the `CurvaturePointList` are stored in the same order as the previous lanes of lane B.

| Index | Line position | Curvature (1/m) | Description |
|------:|--------------:|----------------:|-------------|
| 0     | 0             |  0.01           | C --> B     |
| 1     | 0             |  0.0            | D --> B     |
| 2     | 0             | -0.01           | E --> B     |

### Curvature Point List for Lane C

After resolving the connectivity through the fork lane group, lane C has two next lanes in the order A and B. The `CurvaturePointList` of lane C contains two entries for curvature point 9, one for each of the connected lanes A and B. The entries in the `CurvaturePointList` are stored in the same order as the next lanes of lane C.

| Index | Line position | Curvature (1/m) | Description       |
|------:|--------------:|----------------:|-------------------|
| 0     | 1             | -0.002          | Line position C1  |
| 1     | 7             | -0.003          | Line position C7  |
| 2     | 9             |  0.02           | C --> A           |
| 3     | 9             |  0.01           | C --> B           |
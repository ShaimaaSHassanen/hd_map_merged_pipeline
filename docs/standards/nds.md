# NDS.Live — module taxonomy and per-element fields

Survey of the [Navigation Data Standard NDS.Live](https://developer.nds.live/) data model. NDS.Live is the modular, service-oriented successor to NDS.Classic, distributed by the Navigation Data Standard e.V. consortium and used widely by automotive map providers and OEMs. It is **not strictly an HD-map standard**: NDS.Live covers SD road networks, HD lane models, points of interest, routing data, traffic, parking venues, indoor / parking-facility navigation, 2D and 3D map display, ADAS attributes, ODD-management ("driving automation clearance"), localization landmarks, and the service interfaces (smart layers / publish-subscribe / horizon) used to deliver this data to vehicles. The portal documentation is SSO-gated; the survey below was scraped from the developer portal pages for each module at version 2026.03 / 2026.04.

<!--
Coverage notes and gaps in the scraped material:

- Modules covered: adas, characteristics, core, display, display_details, display_reference, drivepath, instructions, lane, lane_reference, localization, name, poi, poi_reference, registry, road, road_reference, routing, routingdata, rules, search, signs, smart, system, traffic, vehicle, vehicle_reference, venue, venue_details, venue_reference. (29 modules — comprehensive for the published 2026.03/04 release train.)
- The Display module's `types.zs` page is missing from the scrape — the directory `_sources/nds/display/` contains only `_root.html`, `instantiations.html`, `layer.html`, and `metadata.html`; there is no `types.html`. As a result, the enum bodies of `DisplayAreaType`, `DisplayLineType`, `DisplayPointType` (used as the geometry-layer type tag for `AreaDisplayGeometryLayer` / `LineDisplayGeometryLayer` / `PointDisplayGeometryLayer`) are not in the local material. The few values that do appear in `display/metadata.html` (`DisplayAreaType.AREA_URBAN`, `AREA_WATER`, `AREA_PARK`, `DisplayLineType.LINE_ROAD`, `LINE_RAILWAY`, `DisplayPointType.POINT_TRAFFIC_LIGHT`, `POINT_MUNICIPALITY_SUBDIVISION_CENTER`) are illustrative examples in the "Default Drawing Order" section, not the full enumeration. The doc body below describes the long urban / building / land-use / agricultural / forest / water / administrative classification list that lives in `Additional3dFeatureClass` (in `display_details/types.html` lines 534+) — `Additional3dFeatureClass` is the additional feature-class enum specifically for 3D polygon meshes, not the same enum as `DisplayAreaType`. The `DisplayAreaType` / `DisplayLineType` / `DisplayPointType` values may overlap heavily with `Additional3dFeatureClass`, but the full lists need to be re-fetched from <https://developer.nds.live/schema/display/2025.11/types> to confirm.
- The Smart module's mesh / file-store / services pages, the Registry module's `node` / `services` / `filestore` pages, and the Vehicle module's horizon-service and topics pages were inspected at the index-page level; the full RPC method signatures and message schemas inside those service definitions are not exhaustively transcribed here (this doc focuses on the *data model*, not the service-call surface).
- The Search module's `services.zs` (RPC method signatures for the geocoding / text-search services) is described only at the level of request/response degrees-of-freedom, not field-by-field.

Re-checked and confirmed in the scrape (no longer gaps):
- `nds.rules.types` traffic-light enums are fully in `_sources/nds/rules/types.html`. Body summaries (this doc previously referenced them but did not list members):
  - `TrafficLightLensColor` ∈ {`UNKNOWN`, `RED`, `AMBER`, `GREEN`, `WHITE`, `BLUE`, `OTHER_COLOR`}
  - `TrafficLightInlayType` ∈ {`UNKNOWN`, `NONE`, `ARROW_UP`, `ARROW_DOWN`, `ARROW_LEFT`, `ARROW_UP_LEFT`, `ARROW_DOWN_LEFT`, `ARROW_RIGHT`, `ARROW_UP_RIGHT`, `ARROW_DOWN_RIGHT`, `ARROW_U_TURN`, `ARROW_LEFT_RIGHT`, `ARROW_STRAIGHT_LEFT`, `ARROW_STRAIGHT_RIGHT`, `ARROW_STRAIGHT_LEFT_RIGHT`, `PEDESTRIAN`, `BICYCLE`, `PEDESTRIAN_BICYCLE`, `HAND`, `TRAM`, `BUS`, `COUNTDOWN`, `BAR_HORIZONTAL`, `BAR_STRAIGHT`, `BAR_LEFT`, `BAR_RIGHT`, `BAR_DOUBLE_STRAIGHT`, `TRIANGLE`, `CIRCLE`, `PLUS`, `CROSS`, `CIRCLE_RING`, `CIRCLE_MATRIX`, `LETTER`, `TEXT`, `NUMBERS`, `OTHER`}
  - `TrafficLightLensType` ∈ {`SIMPLE`, `DOGHOUSE_SHARED`, `ANIMATED`, `MIXED`}
  - `TrafficLightConstructionType` ∈ {`HORIZONTAL`, `VERTICAL`, `DOGHOUSE_HORIZONTAL`, `DOGHOUSE_VERTICAL`}
  - `TrafficLightUsageType` ∈ {`INTERSECTION`, `RAMP_METER`, `TOLL_BOOTH`, `PEDESTRIAN_CROSSING`, `BICYCLE_CROSSING`, `TUNNEL`, `BRIDGE`, `LANE_CONTROL`, `RAILWAY_CROSSING`, `TRAM_CROSSING`, `SPEED_SIGN`, `WARNING_LIGHT`, `ADVANCE_WARNING_LIGHT`, `PEDESTRIAN`}
  - `TrafficLightTargetGroup` (bitmask) ∈ {`VEHICLE`, `PEDESTRIAN`, `BICYCLE`, `PUBLIC_TRANSPORT`, `RAILWAY`}
  - `TrafficLightPhaseMeaning` ∈ {`OFF`, `STOP_WAIT`, `GO`, `PROTECTED_GO`, `STOP_WAIT_EXPECTED`, `PREPARE_TO_GO`, `STOP_GO`}
  - `TrafficLightCycle` carries `numLenses` (bit:4) + `TrafficLightPhase[]`. `TrafficLightPhase` carries per-lens `activeLense[]` and `blinkingLense[]` boolean arrays + `TrafficLightPhaseMeaning meaning`.
-->

## Sources

NDS.Live is published per-module on the developer portal:

- Portal: <https://developer.nds.live/schema> — one page per module (Core, Road, Lane, POI, …). Each module has `_module`, `types`, `attributes`, `properties`, `metadata`, `instantiations`, `layer`, plus module-specific files (e.g. `road.road`, `lane.lanes`, `lane.lanegroups`, `lane.boundaries`, `lane.roadsurface`, `venue.parking`, `routing.route`, etc.).
- Schema language: [zserio](https://zserio.org/) (the schemas published in this format compile to a binary serialization; NDS.Live uses zserio BIN v1.\*). The portal renders the `.zs` source directly.
- Module versions cited in this document:
  - `CORE` 2026.03 (min 2024.03)
  - `ROAD` 2026.03 (min 2024.03)
  - `LANE` 2026.04 (min 2024.07)
  - `POI` 2026.03 / 2024.11
  - `ROUTING` 2024.09 / `ROUTING_DATA` 2025.09
  - `RULES` 2025.11 (min 2024.03)
  - `CHARACTERISTICS` 2026.04 (min 2024.03)
  - `ADAS` 2025.09 (min 2024.07)
  - `TRAFFIC` 2025.09 (min 2024.03)
  - `INSTRUCTIONS` 2025.09 (min 2024.07)
  - `SIGNS` 2025.11 (min 2024.03)
  - `LOCALIZATION` 2026.03
  - `DISPLAY` 2025.11 / `NAME` 2025.09
  - `VENUE` / `VENUE_DETAILS` / `VENUE_REFERENCE` 2024.09–2024.11
  - `SMART` / `SYSTEM` / `REGISTRY` / `SEARCH` / `VEHICLE` 2024.09–2025.11

## Top-level structure

NDS.Live is **module-centric**, not feature-centric. The data model is split into:

- **Feature modules** — define geometric/topological primitives and have their own ID space: `road`, `lane`, `poi`, `venue` (parking facilities), `display` (2D/3D display features), `drivepath` (planned-path features for autonomous driving), `localization` (landmarks / obstacles / occupancy grids / point-cloud objects).
- **Reference modules** — define how to refer to features in other modules and how to express attribute *validities* (range / position / percentage / direction): `road_reference`, `lane_reference`, `poi_reference`, `display_reference`, `vehicle_reference`, `venue_reference`.
- **Attribute modules** — define attributes that decorate references to features: `adas`, `characteristics`, `rules`, `traffic`, `routingdata`, `instructions`, `name`, `venue_details`, `display_details`. Attributes are stored separately from features in **attribute layers** keyed by reference + validity.
- **Container / service modules** — define how layers are packaged and delivered: `smart` (smart layer tiles / objects / paths / mesh), `system` (module identity / version metadata), `registry` (service-discovery), `search` (geocoding / text-search RPC), `vehicle` (e-horizon RPC and PubSub), `signs` (sign-code catalog used by attributes in other modules).
- **Core building blocks**: `core` (geometry, attribute templates, conditions, properties, locations, packaging, icons, language, color, vehicle, speech).

Every module declares `NAME`, `VERSION`, `MIN_VERSION` constants, and one or more `ModuleExtern` constants identifying the layer types it serves through the `smart` interface.

### Module-to-feature/attribute matrix

| Module type | Modules |
|---|---|
| Feature (own ID space) | `road`, `lane`, `poi`, `venue` (parking), `display`, `drivepath`, `localization` |
| Reference / validity | `road_reference`, `lane_reference`, `poi_reference`, `display_reference`, `venue_reference`, `vehicle_reference` |
| Attribute (decorates references) | `adas`, `characteristics`, `rules`, `traffic`, `routingdata`, `name`, `venue_details`, `display_details`, `instructions`, `signs` (catalog), `drivepath` (also publishes attributes) |
| Container / transport | `smart`, `registry`, `search`, `vehicle` |
| Foundational | `core`, `system` |

## Core module — building blocks

The `core` module supplies templates and primitive types reused by every other module.

### Geometry primitives (`core.geometry`)

NDS.Live geometries are encoded with **NDS coordinates**: signed 32-bit longitude / latitude (full resolution 31 bits + sign), with optional **coordinate shift** (0–31 bits) per geometry layer to scale precision and **coordinate width** (0–31 bits) for delta encoding within a layer. Coordinates are stored according to WGS 84; the 180th meridian is encoded as -180 (positive 180 is excluded). Elevation is stored separately in centimeters above/below the WGS 84 reference ellipsoid (`Elevation = varint32`).

| Primitive | Storage | Notes |
|---|---|---|
| `Position2D(shift)` | longitude + latitude | full-resolution absolute position |
| `Position3D(shiftXY, shiftZ)` | longitude + latitude + elevation (cm) | absolute |
| `PositionOffset2D(numBits, shift)` / `PositionOffset3D(...)` | signed deltas | relative-to-base; used in position buffers |
| `Line2D(shift)` / `Line3D(shiftXY, shiftZ)` | packed list of positions, ≥2, no consecutive duplicates | digitization-direction-ordered |
| `LinePosition` (`varsize`) | index into a Line | starts at 0 |
| `LineRange2D / LineRange3D / LineRangeUnchecked` | start + end LinePosition | end > start |
| `LineRangeOffset2D / LineRangeOffset3D` | with start/end offsets | for sub-pixel positions on the line |
| `LinePositionOffset2D / LinePositionOffset3D` | line-position + offset | "after position N, with offset Δ" |
| `Ring2D = Line2D` / `Ring3D = Line3D` | closed line | non-self-intersecting; last position connects to first |
| `SimplePolygon2D = Ring2D` | counterclockwise outer ring | |
| `SimplePolygonSet2D` | list of CCW outlines + optional CW holes | a.k.a. multipolygon; rings non-overlapping |
| `BoundingBox2D` | SW corner + NE corner, full resolution | |
| `BoundingPolygon2D(shift)` | outline ring + optional holes | bounding polygon must lie inside bounding box |
| `BoundingPolygon3D(xyShift, zShift)` | planar 3D ring + optional holes | all vertices lie on one plane (right-hand-rule normal) |
| `SpatialExtent` / `SpatialExtentList` | BoundingBox + optional BoundingPolygon | spatial extent of a feature, e.g. for metadata |
| `Polygon2D(IndexBuffer)` / `PolyMesh3D(IndexBuffer, type)` | indexed | OpenGL-style: `TRIANGLES` / `TRIANGLE_STRIP` / `TRIANGLE_FAN`; degenerate triangles bridge separate strips |
| `Polygon2DBuffers` / `PolyMesh3DBuffers` | position buffer + index buffer + polygon-range list | for triangulated surfaces (water, sign faces, ground) |
| `IndexBuffer` / `IndexBufferEntry` | range-checked indices | size = numbits(positionBufferSize) per entry |

The `GeometryLayerType` enum catalogs the supported layer kinds: `POSITION_2D`, `POSITION_3D`, `LINE_2D`, `LINE_3D`, `POLYGON_2D`, `POLYGON_3D`, `MESH_3D`, `SIMPLE_POLYGON_2D`, `SIMPLE_POLYGON_SET_2D`. A `GeometryLayer<GEOMETRY_ID, GEOMETRY_TYPE>` template is parameterized by ID type and type tag and is instantiated per attribute module (e.g. `LaneCenterLineGeometryLayer`, `RoadGeometryLayer`, `IconGeometryLayer`).

Coordinate-shift / coordinate-width encoding (right-shift the full-resolution coordinate by `coordShift` bits, then optionally clip to `coordWidth` bits — applications shift back left to recover the value):

![Coordinate shift and width encoding](_sources/nds/core/geometry_files/geometry-coordinate-shift-width%281%29.png)

Position buffers store an absolute base position plus signed offset positions:

![Position buffer with absolute base + offsets](_sources/nds/core/geometry_files/geometry-position-buffers%281%29.png)

Triangulated polygons use OpenGL-style `TRIANGLES`, `TRIANGLE_STRIP`, or `TRIANGLE_FAN` index ordering:

![Polygon index types](_sources/nds/core/geometry_files/geometry-polygon-index-types%281%29.png)

Drawing order of triangle strips — applications must read vertices from the index buffer to ensure correct face orientation:

![Polygon drawing order](_sources/nds/core/geometry_files/geometry-polygon-drawing-order.png)

Triangle-strip combination — separate strips can be joined by inserting degenerate triangles (duplicate vertices) so a single index buffer represents disjoint polygon sets:

![Triangle strip combined](_sources/nds/core/geometry_files/geometry-triangle-strip-combined%281%29.png)

3D polygon surface-normal orientation derives from the right-hand rule applied to the first three vertices of the index buffer:

![3D triangle surface normal](_sources/nds/core/geometry_files/geometry-triangle-3D-surface-normal%281%29.png)

3D polygon mesh — vertices, edges, faces; the planar-vs-mesh distinction is carried by `PolyMesh3DType`:

![3D polygon mesh](_sources/nds/core/geometry_files/geometry_3d_polygon%281%29.png)

Simple polygon set (multipolygon) — outer rings stored CCW, inner rings (holes) CW:

![Simple polygon set with holes](_sources/nds/core/geometry_files/geometry-simple-polygon-set%281%29.png)

`MapProjectionMethod` enumerates `WGS_84_EPSG_4326` and `WEB_MERCATOR_EPSG_3857` (used for orthoimages / terrain).

### Attribute storage templates (`core.attributemap`)

Attributes are not stored on features directly — they are stored in **attribute maps** or **attribute sets** that reference features. The two storage modes:

- **Attribute map (`AttributeMap<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>`)**: column-store with two iterators. The **feature iterator** indexes parallel arrays of feature references, validities, and pointers into the attribute table. The **attribute iterator** indexes parallel arrays of attribute values, properties, and conditions. Many features can share an attribute value, so this is space-efficient when the same attribute is reused.
- **Attribute set (`AttributeSet<ATTR_T, ATTR_V, PROP_T, PROP_V>`)**: a self-contained bundle of full attributes (type code + value + properties + conditions). An `AttributeSetMap` assigns one set to a list of features. Useful when many features share the same combination of attributes.

An attribute map is a column store with two iterators (feature iterator on the left, attribute iterator on the right), wired together by the value-pointer column:

![Attribute map column store](_sources/nds/core/attributemap_files/attribute_map_column_store%286%29.png)

An attribute set map carries an `AttributeSet` plus a feature iterator — useful when many features share the same combination of attributes (the set is stored once, references repeat):

![Attribute set map](_sources/nds/core/attributemap_files/attribute_set_map.png)

`AttributeMapList` and `AttributeSetList` aggregate maps; `AttributeMetadata` declares which `ATTR_T` / `PROP_T` / `ConditionTypeCode` values appear in a list (acts as a header for skip / capability checking).

`PropertyList<PROP_T, PROP_V>` stores attribute properties. `ConditionList` stores conditions; conditions in one list are combined by logical AND, and condition types must be sorted ascending by `conditionTypeCode`.

`Validity(CoordShift)` is an empty prototype; each attribute module instantiates it with its own validity type (e.g. `RoadValidityType.RANGE`, `LanePositionChoice`).

### Conditions (`core.conditions`)

Conditions constrain attribute applicability. The `ConditionTypeCode` enum spans:

- **Time-based**: `TimeRangeOfDay`, `TimeRangeOfWeek`, `DateRangeOfYear`, `TimeRangeOfYear`, `DaysOfWeek`, `DaysOfMonth`, `DayOfYear`, `MonthsOfYear`, `WeekInMonth`, `WeekdayInMonth`, `CalendarWeek`, `OddOrEvenDays`, `TimeDuration`, `TimeDurationHours`, `FuzzyTimeDomain` (e.g. "early morning", "rush hour").
- **Environmental**: `WeatherCondition` (`Weather`, `Visibility`, `Surface`).
- **Vehicle-specific**: `FrequentlyUsedVehicleTypesCondition`, `SlowRoadUsersCondition`, `BigVehiclesCondition`, `PublicServiceVehiclesCondition`, `EmergencyMilitaryDetailCondition`, `EquipmentCondition`, `AuthorizationCondition` (e.g. fee paid, permit), `LoadCondition`, `NumAxles`, `NumAxlesTrailer`, `Occupancy` (HOV-lane qualifier), `EuroEmissionClassCondition`, `NumTrailersCondition`, `TrailerLengthMetricCondition`, etc.

Each `Condition` carries an `isInclusive` semantic so a condition can be either "applies during X" or "applies *except* during X". Conditions are evaluated using bitmasks where the underlying type is bit-packed.

Conditions are evaluated against the input domain (time, weather, vehicle profile) using a per-`ConditionTypeCode` formula:

![Attribute-map conditions formula](_sources/nds/core/conditions_files/attribute_map_conditions_formula.png)

`WeekInMonth` example — "second Monday in February" interpreted week-by-week:

![WeekInMonth — February example](_sources/nds/core/conditions_files/week_in_month_example_feb.png)

`WeekInMonth` evaluation when the same week-pattern hits September:

![WeekInMonth — September example](_sources/nds/core/conditions_files/week_in_month_example_sep.png)

### Properties (`core.properties`)

The Core `CorePropertyType` enum is a small set of cross-cutting attribute properties:

- `ATTRIBUTE_REASON` — reason why the attribute exists; `AttributeReasonType` ∈ {`DYNAMICALLY_CONTROLLED`, `POSTED` (sign / marking), `COUNTRY_DRIVING_RULES`, `LEARNED_FROM_BEHAVIOR`}, optionally with the position of the originating sign / object.
- `ATTRIBUTE_CONFIDENCE` — 0–100% confidence in trustworthiness (existence, accuracy, value).
- `ATTRIBUTE_AGE` — `TimeStamp` of capture / processing.
- `ATTRIBUTE_SOURCE` — `AttributeSourceType` ∈ {`CAPTURED`, `FLEET_DATA`, `ARTIFICIAL`}.
- `ICON_SET_REFERENCE`, `ICON_SET_REFERENCE_WITH_HEADING`, `GLOBAL_ICON_SET_REFERENCE`, `GLOBAL_ICON_SET_REFERENCE_WITH_HEADING` — render an icon at the attribute's position; the global variants live in a different smart layer container (with id ranges 0–65535 local, >65535 global).
- `TOLL_PAYMENT` — list of `TollPaymentMethod`s with optional providers (cash variants, credit / debit / travel cards, ETC, ETC transponder, ETC video camera, subscription, vignette, digital wallet, variable).
- `DISPUTED_ENTITY` — list of `Iso3166Codes` that require a value vs. that dispute it; used for politically disputed attribute values.

### Locations (`core.location`)

`RoadLocationId` is a globally unique 16-byte location identifier (UUID per RFC 4122, or 64-bit / 32-bit integer, or user-defined bytes per `RoadLocationIdDefinition`) plus a 1-byte `RoadLocationBranchId` (0 = no branch; non-zero used for parallel branches of the same location, e.g. multi-digitized roads). A road location is a logical, directed path along one or more real-world roads.

A `RoadLocationPath` carries:

- `LocationGeometry` — a 2D `Line2D(0)` (full resolution) describing the complete path geometry.
- A list of `LocationSegment`s. Each segment covers a `LocationPathRange = LineRange2D` of the path geometry, carries `AbsoluteBearing` at start and end (in steps of ~1.4°, 0 = north, increasing clockwise), measured by a reference point 15 m along the road geometry from the decision point, plus length in meters, and optional `FunctionalRoadClass`, `RoadType` bitmask, `roadName`, `roadNumber`.

`RoadLocationIdRange` specifies start/end positions in centimeters along a location.

A road location is a directed path along one or more real-world roads, with location segments delimited by decision points:

![Road location with location segments](_sources/nds/core/locations_files/location-road-location%281%29.png)

Absolute bearings are measured at decision points by following the road geometry 15 m and computing the angle relative to north:

![Absolute bearing measurement](_sources/nds/core/locations_files/location-absolute-bearing%281%29.png)

### Other core types

#### `core.types` — basic types and enumerations

Length / time / unit subtypes used throughout the standard:

- Length / distance: `LengthCentimeters` (varuint32), `LengthInch`, `LengthMeters`, `WidthCentimeters` / `WidthInch`, `HeightCentimeters` / `HeightInch`, `DistanceMeters`, `DistanceCentimeters`.
- Weight: `Weight10Kilogram` (10-kg units), `Weight10Lbs`.
- Time: `Milliseconds`, `Seconds`, `Minutes`, `Hours`, `QuarterHourTimeOffset`, `Year`, `YEAR_INFINITY` (constant), `IsoRevision`.
- Slope / scale / version: `Slope` (signed permille), `ScaleDenominator`, `ScaleRangeId`, `VersionId`.
- Speed: `Speed`, `SpeedKmh`, `SpeedMph`, with constants `SPEED_UNDEFINED`, `SPEED_UNLIMITED`, `SPEED_VARIABLE`.
- Toll cost: `TollCost` (smallest currency unit).
- Identifiers: `Var4ByteId`, `Var4ByteDirectedReference`, `GlobalSourceId` (cross-tile stable feature ID), `MortonCode` (z-order tile coordinate), `PackedTileId`, `RegionId`, `RelativeBlobOffset`.
- Locales: `IsoCountryCode`, `Iso3166Codes` (country + optional sub-country), `LanguageCode` (ISO 639), `UNDEFINED_LANGUAGE_CODE` constant.
- Direction: `Direction` enum, `IntersectionSector`.

`Currency` enum lists every ISO 4217 currency code (`AED`, `AFN`, `ALL`, …, through `ZAR`, `ZMK`, …).

`FunctionalRoadClass` is uint8 0–7 (0 = highest, used for primary highways; 7 = lowest, residential / driveway). `PriorityRoadClass` is uint8 0–15 (0 = highest). `RoadType` is a bitmask combining a `RoadForm` and a `RoadCharacter`:

- `RoadForm` ∈ {`ANY`, `NORMAL`, `DUAL_CARRIAGEWAY`, `SLIP_ROAD`, `RAMP`, `INTERCHANGE`, `ROUNDABOUT`, `ROUNDABOUT_INTERIOR`, `SQUARE`, `PEDESTRIAN_WAY`, `SPECIAL_TRAFFIC_FIGURE`, `PARALLEL_ROAD`, `SERVICE_ROAD`, `MINI_ROUNDABOUT`}.
- `RoadCharacter` ∈ {`URBAN`, `SERVICE_AREA`, `PARKING`, `COVERED`, `MOTORWAY`, `EXPRESSWAY`, `FERRY`, `TUNNEL`, `BRIDGE`, `MULTI_DIGITIZED`, `COMPLEX_INTERSECTION`, `IS_ELEVATED_ROAD`, `OVERPASS`, `UNDERPASS`, `RACE_TRACK`, `INSIDE_CITY_LIMITS`, `PEDESTRIAN_ZONE`, `CONTROLLED_ACCESS`, `PHYSICALLY_SEPARATED`, `TRACKS_ON_ROAD`, `BICYCLE_PATH`, `BUS_ROAD`, `HORSE_WAY`, `TAXI_ROAD`, `EMERGENCY_ROAD`, `TRUCK_ESCAPE_RAMP`, `EXPRESS_ROAD`, `STATION_PLAZA`, `HAS_SHOULDER_LANE`, `TOLL_ROAD`, `MAIN_ROAD`, `U_TURN_ROAD`}.

`LaneFunctionalType` ∈ {`NORMAL_LANE`, `EXIT_LANE`, `ENTRY_LANE`, `ENTRY_AND_EXIT_LANE`, `PARKING_LANE`, `TRUCK_PARKING_LANE`, `WAITING_LANE`, `ANY`, `U_TURN_LANE`, `TURN_LANE`, `CENTER_TURN_LANE`}.

Functional lane-type reference photos (`core/type_files/`):

- Parking: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Functional_Parking.jpg) Truck parking: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Functional_TruckParking.jpg)
- Turn lane: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Functional_TurnLane.png) U-turn: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Functional_UTurnLane.png) Center turn: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Functional_CenterTurnLane.png) Waiting: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Functional_WaitingLane.jpg)

`LaneAccessType` (bitmask) ∈ {`EXPRESS_LANE`, `TOLL_LANE`, `SLOW_LANE`, `CARPOOL_LANE`, `REGULATED_ACCESS_LANE`, `BICYCLE_LANE`, `BUS_LANE`, `TRAM_LANE`, `PASSING_LANE`, `DRIVABLE_SHOULDER_LANE`, `SOFT_SHOULDER_LANE`, `EMERGENCY_SHOULDER_LANE`, `EMERGENCY_SHOULDER_PARKING_BAY`, `TAXI_LANE`, `REVERSIBLE_LANE`}.

Access lane-type reference photos:

- Bicycle: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Bicycle%281%29.jpg) Bus: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Bus%281%29.jpg) Tram: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Tram%281%29.jpg) Express: ![](_sources/nds/core/type_files/Lanes_LaneTypes_Express%281%29.jpg) Regulated access: ![](_sources/nds/core/type_files/Lanes_LaneTypes_RegulatedAccess%281%29.jpg)

`TrafficEnforcementCameraType` ∈ {`FIXED_SPEED`, `MOBILE_SPEED`, `REDLIGHT`, `TOLLROAD`, `PECCANCY`, `SPECIAL_LANE`, `FIXED_SPEED_AND_RED_LIGHT`, `BUS_LANE`, `FAKE` (decoy camera), `PARKING_VIOLATION`, `TRAFFIC_ENFORCEMENT_ZONE_ENTRY`, `TRAFFIC_ENFORCEMENT_ZONE_EXIT`, `MARKING_VIOLATION`, `TRAFFIC_INFORMATION_COLLECTION`, `BUS_LANE_AND_FIXED_SPEED`, `SHOULDER_LANE`, `MERGING_TRAFFIC`, `RAMP_METERING`, `NON_MOTORIZED_VEHICLE`, `YIELD_TO_PEDESTRIANS`, `ILLEGAL_LANE_OCCUPATION`, `PHONE_USAGE`, `SEAT_BELT`, `HORN_USAGE`, `ILLEGAL_LAMP_USAGE`, `OTHER`}.

`TrafficEnforcementZoneType` ∈ {`AVERAGE_SPEED_ZONE`, `SPEED_ENFORCEMENT_ZONE`, `DANGER_ZONE`, `MOBILE_SPEED_HOTSPOT_ZONE`}.

`ElectricCurrent` ∈ {`AC`, `DC`}.

#### `core.vehicle` — vehicle taxonomy and condition operands

Vehicle dimensions: `VehicleLength`, `VehicleWidth`, `VehicleHeight`, `VehicleWeight`, `Heading`, `Pitch`, `NumAxles`, `AxleWeight`, `NumTrailers`, `TrailerLengthMetric` / `TrailerLengthImperial`, `TrailerWeightMetric` / `TrailerWeightImperial`.

Energy / consumption (used by ADAS + routing): `LitersPer100km`, `LitersPerHour`, `FuelLiters`, `EngineDisplacement`, `WattHrsPer100km`, `WattHrsPerKm`, `WattHrs`, `Watt`, `Voltage`, `Ampere`.

`FrequentlyUsedVehicleTypes` (bitmask): `MOTORIZED_VEHICLE`, `PERSONAL_CAR`, `TRUCK`, `MOTORCYCLE`, `BUS`, `NOT_LIGHT_MOTORIZED_VEHICLE`, `COMMERCIAL_VEHICLE`.

`BigVehicleTypes` (bitmask): `MINIVAN`, `ONE_BOX_TYPE_VEHICLE`, `LIGHT_TRUCK`, `NORMAL_TRUCK`, `TANK_TRUCK`, `RECREATION_VEHICLE`, `COACH`.

`PublicServiceVehicleTypes` (bitmask) and `PublicBusType` describe buses, taxis, trams, and public-service variants.

`SlowRoadUserTypes` (bitmask): `PEDESTRIAN`, `PEDESTRIAN_WITH_HANDCART`, `HORSE_DRIVEN_CARRIAGE`, `BICYCLE`, `SCOOTER`, `MOTORIZED_RICKSHAW`, `MOPED`, `RIDER`, `TRACTOR`.

`EmergencyMilitaryDetailTypes` (bitmask): `POLICE`, `FIRE_DEPARTMENT`, `AMBULANCE`, `MILITARY_PERSONAL_CAR`, `MILITARY_TRUCK`, `MILITARY_TANK`.

`Authorization` (bitmask) — used inside `AuthorizationCondition`: `RESIDENTIAL`, `AGRICULTURAL`, `FORESTRY`, `MILITARY`, `FACILITY`, `EMPLOYEES`, `DELIVERY`, `DISABLED_PERSONS`, `SPECIAL_AUTHORIZATION`, `FOREIGN_VEHICLE`, `LOCAL_VEHICLE`, `FEE_PAID`, `REGISTERED_LICENSE_PLATE`.

`EnergyType` (bitmask): `BIO_DIESEL`, `CNG`, `DIESEL`, `DIESEL_COMMERCIAL`, `ETHANOL`, `GASOLINE`, `HYDROGEN`, `LPG`, `ELECTRICITY`.

`VehicleEuroEmissionClass` (bitmask): `EURO_I`, `EURO_II`, `EURO_III`, `EURO_IV`, `EURO_V`, `EURO_VI`.

`Equipment` (bitmask): `TRAILER`, `CARAVAN`, `SEMI_TRAILER`, `SNOW_CHAINS`, `FOUR_WHEEL_DRIVE`, `PARTICULATE_FILTER`, `SEMI_TRAILER_AND_TRAILER`, `DOUBLE_SEMI_TRAILER`.

`LoadType` (bitmask): `WATER_POLLUTING`, `EXPLOSIVE`, `OTHER_DANGEROUS_GOODS`, `NO_LOAD`, `SPECIAL_LOAD`, `GAS`, `FLAMMABLE_LIQUIDS`, `FLAMMABLE_SOLIDS`, `OXIDIZERS_AND_ORGANIC_PEROXIDES`, `TOXIC_AND_INFECTIOUS_SUBSTANCES`, `RADIOACTIVE_SUBSTANCES`, `CORROSIVE_SUBSTANCES`, `ANIMALS`, `HAZARDOUS_MATERIALS`, `PERISHABLE_GOODS`.

`AdrTunnelRestriction` ∈ {`NONE`, `B`, `C`, `D`, `E`} — Accord Dangereux Routier hazardous-goods tunnel categories.

`DriverAssistFunctions` (bitmask) — supported / required driver-assist functions for a vehicle profile.

#### `core.icons` — icon images and sets

`IconImage` carries:

- `IconId` (varuint32).
- `DisplayResolution minResolution` / `maxResolution` (in ppi; 0 means "no minimum").
- `ImageRect textBoundingRect` — text rectangle inside the icon image; constant `INVALID_NUM_PIXEL = -1` for "no valid value".
- `ColorRgba textColor`.
- `NumPixels pixWidth` / `pixHeight`.
- `IconFormat` ∈ {`PNG`, `PNG_9_PATCH`, `SVG`, `GLTF_V20`, `WEBP`}.
- `ImageAnchorPos imageAnchorPos` (anchor x/y inside the icon image; defaults to icon center if invalid).
- `IconHeading iconHeading` — uint8 in steps of ~1.4°, 0 = north, increases clockwise (e.g. a right-arrow icon has heading 90).
- `ImageRect imageBoundingRect` — content-bounding rect excluding shadows.
- `extern image` — the binary image data.

`IconSet` groups icons (e.g. one POI category), keyed by `IconSetId` and tagged with a default `ScaleRangeId`. Icon-set references can be **local** (id 0–65535, in the same smart layer container as the feature) or **global** (id > 65535, separate container). Icon usage types include `STACKED`, `HIGHLIGHTED`, `NOT_HIGHLIGHTED`, `NOT_STACKED`, controlling which template variant a renderer picks.

#### `core.speech` — TTS pronunciation

`PhoneticTranscriptionFormat` enumerates the supported phonetic encodings (IPA, X-SAMPA, NUANCE, etc.). `GrammaticalCase` for declined-name forms (nominative / genitive / dative / accusative / etc.). `PhoneticPrefixUsageType` — when a pre-recorded phrase prefix should attach to a name. `SpeechType` distinguishes between prerecorded clips, TTS strings, and phonetic strings.

#### `core.color` — color primitives

`ColorRgba` (RGBA quad), `ColorPalette` (indexable palette), `ColorRgb`. Used by icon text color, marking color, traffic-light lens color, and display feature classification.

#### `core.language` — language tagging

Wraps `LanguageCode` (ISO 639) + region (`Iso3166Codes`) + script tag for use in name attributes; allows multiple language variants per feature.

#### `core.grid` — generic grid layer

`GridLayer<GRID_ID, GRID_TYPE, CELL_VALUE_TYPE>` for square-cell grids ordered SW→NE; cell size in NDS coordinate units; used by occupancy grids and similar.

#### `core.packaging` — binary packaging

Compression, signing, and chunking metadata for binary delivery (used by `SmartLayerFileStore` and module-level packaging). Uses a signature-on-hash envelope:

![Core signature on hash](_sources/nds/core/packaging_files/Core_signature-on-hash%281%29.png)

Core icon stacking — base icon (drawing layer 0), background template (drawing layer −1), and overlay (drawing layer +1, e.g. for stacked-POI count):

![POI icon templates with drawing layers](_sources/nds/core/icons_files/icon_templates_POI%281%29.png)

Composed POI icon — stacked / highlighted variants combine the base icon with template + overlay layers at render time:

![Composed POI icon variants](_sources/nds/core/icons_files/icon_POI_combined%281%29.png)

Connection-point template — the icon's anchor point (used for "tip of the pin" placement on the map):

![Icon connection-point template](_sources/nds/core/icons_files/template_connection_point%281%29.png)

Grid cell ordering — index 0 in the SW corner, increasing east along a row, then jumping to the next row up:

![Grid cell ordering](_sources/nds/core/grid_files/grid_ordering%281%29.png)

## System and registry

### `system.types` — cross-system identifiers and module metadata

- `NdsSystemToken` — unique identifier for an NDS.Live map / system instance. A registry can serve multiple system tokens.
- `NodeId` — unique identifier for a network node (registry / service / topic-server endpoint).
- `ModuleName` — module short name (e.g. `"ROAD"`, `"LANE"`, `"ADAS"`).
- `ModuleVersion` — semver-like quarterly version string (e.g. `"2026.03"`).
- `ModuleExtern` — string token used to identify a layer / metadata schema / service externally; format is `<module>.<package>.<TypeName>`.
- `ModuleService` — string token for a service identifier.
- `LayerType` — content-type classification: `FEATURE`, `ATTRIBUTE`, `GEOMETRY`, `RELATION`, `RASTER`, plus a few special types.
- `LegalText` — copyright / attribution metadata for a node or service.
- Generic content-type and config-pair structures for capability negotiation.

### Registry module

`registry.node` and `registry.services` define service-endpoint discovery.

- `NodeType` ∈ {`REGISTRY`, `SERVICE`, `TOPIC_SERVER`}.
- `ProtocolType` (subtype) — registered protocol; the standard ships predefined constants `REST`, `GRPC`, `MQTT`, `REST_OPENAPI30`, `SOME_IP`, `REST_UNSECURE`, `REST_OPENAPI30_UNSECURE`, `FILE_SQLITE3`.
- `ServicePriority`, `ConnectionCosts` — used for client-side prioritization of registered endpoints.
- `NodeInformation` — full description of a registered node (URL, protocol, supported services, geographic coverage).
- `ServiceInformation` — per-service registration data: `serviceMetadata` (`ModuleExtern` referencing the service-specific metadata schema), connection / priority info.
- `NodeList`, `NodeTokenList`, `NodeSearchFilter`, `ServiceInformationFilter` — registry query / response shapes.
- `NdsRegistry` service — the registry RPC interface (one global `REGISTRY_SERVICE` constant).
- `registry.filestore` — SQLite-based offline registry file store.

The figure shows a fixed registry endpoint serving two NDS maps. Map 1 hosts smart layer nodes plus an MQTT broker directly. Map 2 hosts a secondary registry that fronts further smart layer nodes:

![Registry topology with cloud nodes](_sources/nds/registry/_root_files/cloud%283%29.png)

## Smart module (containers and services)

Every NDS.Live data layer is delivered through a **smart layer container**. Four container types exist:

| Container | Identification | Use |
|---|---|---|
| **Smart layer tile** | `TileId` (NDS tile coordinate at a given level) | spatial tiles |
| **Smart layer object** | type-unique ID | object-bound data (e.g. a single venue, a single sign group) |
| **Smart layer path** | path geometry | data along a path / e-horizon |
| **Smart layer mesh** | pre-packaged set of smart layer tiles | bulk delivery |

A smart layer tile binds a tile ID to a set of data layers from one or more modules — each layer slot has its own ID and a content classification:

![Smart layer tile example](_sources/nds/smart/_root_files/smart-smart-layer-example%289%29.png)

The smart layer definition published by a service describes the layers it can serve, indexed by layer ID and tagged with the producing module + version:

![Smart layer definition example](_sources/nds/smart/_root_files/smart-smart-layer-definition-example%289%29.png)

End-to-end client / service interaction — `getLayerDefinition` and `getLayerByTileId` exchange shown for a tile-service endpoint:

![Smart layer service example interaction](_sources/nds/smart/_root_files/smart-smart-layer-service-example%289%29.png)

A `SmartLayerDefinition` published by a service lists `DataLayerDefinition`s. Each `DataLayer` has:

- `layer` — the `ModuleExtern` identifier of the layer (e.g. `road.layer.RoadLayer`, `lane.layer.LaneLayer`).
- `layerMetadata` — `ModuleExtern` of the metadata schema for that layer.
- `content` — content classification (feature / attribute / geometry / relation / raster).

Smart layer rules:

- One smart layer can hold multiple instances of the *same* attribute layer (e.g. multiple road-rules layers from different sources).
- One smart layer can hold a single instance of any feature layer.
- All feature references must resolve within the same smart layer.

### `smart.types` core enums

- `SmartLayerType` ∈ {`SMART_LAYER_TILE`, `SMART_LAYER_OBJECT`, `SMART_LAYER_PATH`, `SMART_LAYER_MESH`, `SMART_LAYER_PATH_HORIZON`}.
- `DataLayerLifetimeType` ∈ {`STATIC` (only changes on full map updates), `DYNAMIC` (changes more frequently than a map version, e.g. real-time traffic), `LIVE` (continuously updated, e.g. PubSub topic).
- `DataLayerContentType` (subtype) — feature / attribute / geometry / relation / raster.
- `DataLayerId` — varuint identifier inside a smart layer; `DataLayerName`; `CustomExtensionIdentifier`.
- `DataLayer` — `{id, name, layer (ModuleExtern), lifetimeInfo, content}` actually carrying the per-layer payload.
- `DataLayerDefinition` — published by the service ahead of time describing one available layer slot.
- `DataLayerLifetime` + `DataLayerLifetimeInfo` choice on `DataLayerLifetimeType` + `DynamicDataLifetimeInfo` (refresh rate, valid-from / valid-until).
- `SmartLayerHeader` — common header that every smart-layer container starts with (smart-layer-type + version metadata).
- Certification: `CertificationFingerprint` + `CertificationData` for signed map content.

### Smart layer services (`smart.services`)

All smart layer services share two metadata methods:

- `getServiceModuleDefinition()` — returns the smart-layer service's *own* module definition (not the served layers' modules).
- `getServiceMetadata()` — returns metadata also stored in the registry (geographic coverage, certification, etc.).

Per-service-type RPCs:

| Service | Module extern | Key methods |
|---|---|---|
| `SmartLayerTileService` | (`smart.services.SmartLayerTileService`) | `getLayerByTileId(TileId)`, `getLayerDefinition()`, plus version / metadata getters. Containers reference tiles by `PackedTileId`. |
| `SmartLayerObjectService` | (`smart.services.SmartLayerObjectService`) | Get by type + type-unique ID; container is *not* spatially bounded (a venue, a sign group, a globally-shared icon set). |
| `SmartLayerPathService` | (`smart.services.SmartLayerPathService`) | Get layered data covering a path geometry — used for path-based horizons. |
| `SmartLayerPathHorizonService` | (`smart.services.SmartLayerPathHorizonService`) | Horizon variant — used by `vehicle.services.VehicleHorizonService` to pull layered data along an MPP. |
| `SmartLayerMeshService` | (`smart.services.SmartLayerMeshService`) | Bulk delivery of pre-packaged tile sets (a "mesh" of tiles). |
| `SmartRasterTileService` | (`smart.services.SmartRasterTileService`) | Raw raster tiles, no smart-layer wrapping. Methods include `getTileImage`, `getImageVersioned` (paired with `getTileMetadata`). |

`smart.stats` defines PubSub topics for network statistics on smart-layer RPCs (latency, success rate, byte counts).

### Smart raster tile types (`smart.types`)

- `RasterTileImageRequest` / `RasterTileImageVersionRequest` — request shapes.
- `RasterTileInfo` — descriptor with image format, dimensions, pixel encoding.
- `RasterImage` (subtype) and `RasterImageData` — payload holders.
- `RasterImageConfigBase64` and `RasterImageConfigExtern` — configuration variants for inlined vs externally-referenced image data.
- `RasterImageLifetime`.

### Smart layer file store (`smart.filestore`)

Packages smart-layer containers (tiles / objects / raster) into a single SQLite database file for offline use. The schema and indexes are defined as part of the standard so an offline client can mount the file and resolve layers identically to a live server.

### Smart layer mesh (`smart.mesh`)

A `SmartLayerMesh` bundles many `SmartLayerTile`s into a single packaged unit for bulk delivery — used when a client needs many tiles at once and wants to amortize per-tile overhead.

## Road module

The Road module models **SD-style road topology** independently of the Lane module: there are *no direct references between the road model and the lane model*. The same attribute can be assigned to a road or to a lane.

### Roads and intersections (`road.road`)

| Structure | Fields | Notes |
|---|---|---|
| `Road` | `RoadId id`, `RoadLength length` (cm, > 0) | tile-independent; split at tile borders. Geometry stored in a separate layer (see `RoadGeometryLayer`). |
| `Intersection(CoordShift)` | `IntersectionId id`, `bool isArtificial`, `IntersectionZLevel zLevel`, `uint8 numRoads` (1 if artificial, 1–180 otherwise), `Position2D(shift) position`, `IntersectionRoadReference connectedRoads[numRoads]` | Roads sorted ascending by clockwise angle from north. A road cannot have the same start and end intersection (teardrop loops require a bivalent intermediate intersection). |
| `RoadList` | `packed Road roads[]` | stored in `RoadLayer` |
| `IntersectionList(shift)` | `packed Intersection(shift) intersections[]` | stored in `RoadLayer` |
| `MatchedRoadSegment` | `packed DirectedRoadReference matchedRoads[]` | a connected sequence; stored in `MatchedRoadPathLayer` |

Road geometries live in a separate `RoadGeometryLayer` (a `GeometryLayer` instantiation for `LINE_2D`). The geometry of a road runs from start intersection to end intersection (inclusive). Geometries can be updated independently of intersection positions.

Each road carries directed references to its start (positive direction) and end (negative direction) intersection:

![Road start / end intersections with directed references](_sources/nds/road/road_files/road_start_end_intersection%283%29.png)

Geometry positions and intersection positions can drift independently across map versions — only the geometry needs to remain continuous:

![Geometry vs intersection positions across versions](_sources/nds/road/road_files/road_geometry_and_intersection%282%29.png)

### Tile-border handling

- Roads are split at tile borders by introducing artificial intersections. Artificial intersections live on the tile border; matched by 2D position + `zLevel` (the latter used to distinguish overlaying-but-not-connected roads, e.g. an overpass crossing a tile boundary).
- An intersection on a tile border is stored in *both* adjacent tiles (or all four, if on a corner). If a real intersection has no road in the adjacent tile, an artificial intersection with no connected roads is stored anyway, so applications handle border vs. non-border uniformly.
- A road running *along* a tile border with both endpoints on the same border is stored in only one tile (southwest rule).

Three border-handling cases on a tile boundary — real intersection on the border (with roads in both tiles), real intersection on the border (roads only in one tile), and an artificial intersection where a road crosses the border:

![Intersections on tile border — three cases](_sources/nds/road/road_files/intersections_on_tile_border%283%29.png)

When two roads cross the same tile-border position at different elevations, the artificial intersections are distinguished by `zLevel`:

![Artificial intersections distinguished by z-level](_sources/nds/road/road_files/artificial_intersection_zlevel%283%29.png)

### Multi-level routing aggregation

Road tiles can carry routing information at multiple **levels** with different aggregation. Lower levels = more detail. Intersections on different levels share positions iff they correspond to the same real intersection, allowing routing algorithms to switch between levels (virtual upward / downward references). Constraints: same `coordShift` across levels; identical angles for `connectedRoads`. Two roads on the same level may be aggregated into one road on a higher level only if they share `FunctionalRoadClass`, no third road of the same FRC connects to the removed intersection, and no loop is formed.

Aggregation across three levels — the network on level 13 has the most detail; on levels 12 and 11, sequences of lower-level roads collapse into one aggregated road, while the start and end intersections retain their positions to enable virtual upward/downward references:

![Multi-level routing aggregation across three levels](_sources/nds/road/road_files/aggregation_intersections_3levels%283%29.png)

### Road-module layers

| Layer extern | Content |
|---|---|
| `road.layer.RoadLayer` | RoadList + IntersectionList (topology) |
| `road.layer.RoadGeometryLayer` | 2D lines for each road |
| `road.layer.MatchedRoadPathLayer` | Matched road references — used together with a RoadLayer |

### `road.reference.types`

Defines how attribute modules reference roads:

- `RoadId` (Var4ByteId), `IntersectionId`, `IntersectionZLevel`.
- `DirectedRoadReference` — Var4ByteDirectedReference (positive / negative bit).
- `TransitionReferenceType` — kinds of road transitions: simple transition, transition path, transition geo path.
- `TransitionNumber`, `OptionsInTransition`.
- `RoadValidityType` enum: `COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `LENGTH`. Validity choice types: `RoadValidityPosition`, `RoadValidityRange`, `RoadGeometryPosition`, `RoadGeometryRange`, `RoadPercentagePosition`, `RoadPercentageRange`, `RoadLengthExtent`.

`RoadReferenceIndirect` exists for cross-tile references.

A transition path is a sequence of `DirectedRoadReference`s describing how a vehicle passes through one or more intersections (here: from road 12+ via 17- through to 23+):

![Road transition path](_sources/nds/road_reference/types_files/road_transition_path.png)

When the transition path leaves the current tile, a `road_transition_geo_path` is used: roads in the current tile plus a path geometry that represents the portion of the trajectory in the adjacent tile (e.g. for a U-turn that lands in a different tile):

![Transition geo path with cross-tile U-turn](_sources/nds/road_reference/types_files/road_transition_geo_path_u-turn_example.png)

Generic transition geo path schematic:

![Road transition geo path](_sources/nds/road_reference/types_files/road_transition_geo_path.png)

Transition number — the sequential index of a maneuver inside an intersection, used for unambiguous addressing of paths through complex junctions:

![Transition number](_sources/nds/road_reference/types_files/types-transition-number%281%29.png)

Intersection sectors — angular brackets used to identify which incoming/outgoing road is meant when several roads share an intersection — are computed by `α` / `β` measured from north along the 15-m range from the intersection:

![Intersection sector / angle](_sources/nds/road_reference/types_files/types-intersection-sector%281%29.png)

## Lane module

The Lane module models **HD lane topology** independently of the Road module. Same as for roads, attributes assignable to roads can also be assigned to lanes / lane groups.

### Lane groups (`lane.lanegroups`)

A **lane group** is the container for adjacent lanes that can be physically traversed without crossing a physical divider. Both directions of travel are included in the same lane group when there is no physical divider (a multi-digitized road has one lane group per direction). Six lane group types (`LaneGroupType`):

| Type | Purpose |
|---|---|
| `ROAD` | Regular road lane group, one connector at start, one at end, lanes ordered right→left in digitization direction. Cut whenever the lane layout changes (split / merge always happens *between* road lane groups, never inside one). |
| `INTERSECTION` | Covers a complete intersection. Lanes are unordered and may split / merge / cross. Crossings stored via `LaneRelation` rather than ordering. |
| `BORDER` | Topology connector across tile borders so connected lane groups have the same lane layout. Contains only zero-length lanes; no attributes. |
| `FORK` | Topology connector for bifurcations / motorway entries / exits where lanes split / merge and need a clear adjacency order, but no full intersection lane group is needed. Contains only zero-length lanes; no attributes. |
| `ARTIFICIAL_ROAD` | Derived lane group for areas without detailed source data — keeps the lane network connected. Same shape as `ROAD`. |
| `ARTIFICIAL_INTERSECTION` | Same as `INTERSECTION` but derived. May mix lanes with / without geometry. |

A lane group structure: `LaneGroup { LaneGroupId id; LaneGroupType type; bool hasBoundaryGeometry; LaneGroupChoice(type, hasBoundaryGeometry) laneGroup; }` where `LaneGroupChoice` selects one of `RoadLaneGroup`, `IntersectionLaneGroup`, `BorderLaneGroup`, `ForkLaneGroup`, `ArtificialRoadLaneGroup`, `ArtificialIntersectionLaneGroup`.

Two road lane groups (RLG 1 / RLG 2) — note RLG 2 is cut just where the bottom-most lane begins to split out, and lanes within an RLG are indexed right→left in the lane group's digitization direction:

![Two adjacent road lane groups](_sources/nds/lane/lanegroups_files/road_lane_groups%288%29.png)

Intersection lane groups — left, a simple urban intersection (one ILG with multiple incoming RLGs); right, a more complex intersection where lanes split / merge / cross inside the ILG:

![Intersection lane groups](_sources/nds/lane/lanegroups_files/intersection_lane_group%288%29.png)

Two RLGs cut on either side of a tile border with the lane layout staying the same — no BLG required, the connectors match by position:

![Road lane groups at a tile border](_sources/nds/lane/lanegroups_files/road_lane_groups_at_tile_border%288%29.png)

Cutting an RLG near a tile-corner intersection — placement is chosen to avoid creating very short lane groups:

![Road lane group cut near a tile-border corner](_sources/nds/lane/lanegroups_files/road_lane_group_cut_border_corner%288%29.png)

Intersection lane group with staggered stop lines — the ILG is extended to encompass all approaching stop lines so they share one lane-group container:

![Intersection lane group with staggered stop lines](_sources/nds/lane/lanegroups_files/intersection_staggered_stop_lines%288%29.png)

Border lane groups (BLG) appear when the lane layout differs across a tile border. Here a 2-lane RLG in tile A meets a 3-lane RLG in tile B (a lane split happens at the border). The BLG carries two zero-length lanes that map [0]→{45} and [1]→{46,47}:

![Border lane group at a lane split](_sources/nds/lane/lanegroups_files/border_lane_group%288%29.png)

More BLG examples — multiple variations of how border lane groups connect mismatched lane layouts:

![Border lane group examples](_sources/nds/lane/lanegroups_files/border_lane_group_examples%288%29.png)

Border lane group at an intersection that straddles a tile border — the ILG plus a BLG extend across the border so the adjacent RLG can connect:

![Border lane group at intersection on tile border](_sources/nds/lane/lanegroups_files/border_lane_group_intersection%288%29.png)

Corner case — BLG when an RLG's lane terminates exactly on the tile border:

![Border lane group corner case — terminating lane](_sources/nds/lane/lanegroups_files/border_lane_group_corner_case%288%29.png)

Border lane group with terminator-flagged zero-length lanes (lanes ending in the BLG itself):

![Border lane group — no terminate](_sources/nds/lane/lanegroups_files/border_lane_group_no_terminate%286%29.png)

Index-by-index match between BLG zero-length lanes and the connected lane group on the other side of the border:

![Border lane group match by index](_sources/nds/lane/lanegroups_files/border_lane_group_match_index%285%29.png)

Border + fork lane group combination — when a split happens directly at a tile border, both a fork LG and a border LG are introduced:

![Combined border + fork lane group](_sources/nds/lane/lanegroups_files/border_and_fork_lane_group%287%29.png)

Fork lane groups (FLG) connect lane groups when no real intersection exists — e.g. motorway entries / exits / bifurcations where the lane order can still be preserved:

![Fork lane group](_sources/nds/lane/lanegroups_files/fork_lane_group%288%29.png)

FLG variants — different shapes of fork lane group depending on the upstream / downstream lane-group types being joined:

![Fork lane group examples](_sources/nds/lane/lanegroups_files/fork_lane_group_examples%288%29.png)

Artificial intersection lane groups (ALG) — used when fine-grained intersection geometry is unavailable; the figure shows straight-through lanes with derived center-lines plus right-turn lanes modeled as zero-length-style logical lanes inside the ALG:

![Artificial intersection lane group](_sources/nds/lane/lanegroups_files/artificial_intersection_lane_group%285%29.png)

ALG with explicit left-turn maneuvers — the ALG also models left-turn paths derived from the SD network:

![Artificial intersection lane group — left-turn maneuvers](_sources/nds/lane/lanegroups_files/artificial_intersection_lane_group_left_turns%285%29.png)

Aggregating lane groups across three multi-level routing levels — analogous to the road-network aggregation but at lane granularity:

![Lane-group aggregation across three levels](_sources/nds/lane/lanegroups_files/aggregation_lane_groups_3levels%287%29.png)

`LaneGroupConnector(bool onBorder)` lives at the start / end of a lane group:

- `Position3D(0, 0)` (full resolution; `z` differentiates z-levels at the same x/y, e.g. overlapping bridges).
- If not on border: `LaneGroupId connectedLaneGroupId`. Two lane groups in the same tile match by ID; positions of both connectors must coincide.
- If on border: `TileBorderIndicator borderIndicator` (`NORTH`, `NORTH_EAST`, `EAST`, `SOUTH_EAST`, `SOUTH`, `SOUTH_WEST`, `WEST`, `NORTH_WEST`); pairs match by position + opposite indicator.
- `LaneGroupId.id = 0` is a reserved terminator (lane group ends, no successor).

Lane group connectors share a position with the matching connector of the next lane group. Connectors near a tile border can be optimized by placing them directly on the border:

![Lane group connectors](_sources/nds/lane/lanegroups_files/lane_group_connectors%288%29.png)

### Lanes (`lane.lanes`)

A `Lane(LaneLayoutType layout, bool hasBoundaryGeometry)`:

- **In ordered lane groups** (road / artificial-road): `DirectedLaneId directedLaneId` (carries digitization-direction sign relative to lane group).
- **In unordered lane groups** (intersection / artificial-intersection): plain `LaneId laneId`.
- `LaneConnector previousLanes[]`, `nextLanes[]` (≥1 each).
- `LaneLength length` (cm).
- `LaneCenterLineGeometryId centerLineGeometryRef` (or `NO_CENTER_LINE_GEOMETRY = 0` only allowed in artificial intersection lane groups).
- `LaneRelation laneRelations[]` — only in unordered lane groups.
- `LaneTraversability openToLeft`, `openToRight` — ranges on the center-line where it is *legal* to cross to the adjacent lane (everything else is implicitly closed).
- `BoundarySet(hasBoundaryGeometry) boundariesLeft[]`, `boundariesRight[]` — sequentially ordered along the lane.

A `ZeroLengthLane(bool onBorder)` carries only `LaneId`, `previousLanes`, and (if not on border) `nextLanes`. Used in border / fork lane groups for topology only. No attributes assignable.

### Lane connectivity

`LaneConnector` carries `LaneConnectionType` ∈ {`BY_IDENTIFIER` (normal), `UNKNOWN` (likely connected, unobserved), `TERMINATES` (real-world end), `CONNECTED_OTHER_TILE` (matched across tile border by position)} plus `LaneSplitMergePriority` ∈ {`MAJOR`, `EQUAL`, `MINOR`} and a `DirectedLaneReference` to the connected lane (positive = connect to end of other lane, negative = connect to start). One-to-one connections always set `MAJOR`. The "main" lane in a 1→2 split holds two connectors, both marked `MAJOR` from the perspective of the split lane — the priority is read from the side with more connectors. `EQUAL` is used when no priority can be assigned (e.g. symmetric merge).

Connected lanes use directed references — a positive reference from lane 100 to its `Next +101` connects to the *start* of lane 101 (which is digitized end-to-start here, hence `Next −101`):

![Connected lanes with directed references](_sources/nds/lane/lanes_files/connected_lanes%288%29.png)

Split / merge priority — lane 100 has two `Next` connectors (`+101 MAJOR`, `−102 MINOR`). The split is detected on the side with multiple connectors:

![Lane connector with split / merge priority](_sources/nds/lane/lanes_files/connected_lanes_priority%288%29.png)

### Lane relations (`LaneRelationType`)

Only stored on unordered lanes inside intersection lane groups. Relations are symmetric (both endpoints must record the same type):

| Type | Meaning |
|---|---|
| `CROSSING` | Center lines cross |
| `ADJACENT_LEFT` / `ADJACENT_RIGHT` | Lane is physically next to current lane on left / right |
| `SPLIT_MERGE_LEFT` / `SPLIT_MERGE_RIGHT` | Lane is forming or ending while remaining adjacent on left / right |
| `FORK_LEFT` / `FORK_RIGHT` | Lane forks off without prior adjacency |
| `OVERLAP` (removed) | Replaced by `ADJACENT_*` + attribute `LANE_WIDTH_STATE` |

A `LaneRelation` carries: relation type + range on current lane + other-lane id + range on other lane + `otherLaneSameDigitizationDirection` flag (omitted for `CROSSING`).

Examples of all relation types — adjacency, split/merge, fork, and crossing:

![Lane relation types](_sources/nds/lane/lanes_files/lane-relations-types%288%29.png)

A typical urban intersection — lanes are stored unordered inside one intersection lane group, with `CROSSING`, `ADJACENT_*`, and `FORK_*` relations between them:

![Lane relations on a typical urban intersection](_sources/nds/lane/lanes_files/lane-relations-urban-intersection%288%29.png)

Forking lanes:

![Lane relations — fork](_sources/nds/lane/lanes_files/lane-relations-fork%288%29.png)

Combined fork + split/merge scenario — note the difference between forking (no prior adjacency) and split/merge (continuing adjacency):

![Lane relations — fork and split/merge combined](_sources/nds/lane/lanes_files/lane-relations-fork-split-merge%288%29.png)

Ranges of lane relations — multiple relations (with overlapping ranges) can apply to the same pair of lanes when relation types differ:

![Lane relation ranges](_sources/nds/lane/lanes_files/lane-relations-ranges%288%29.png)

Boundary-assignment rule — boundaries are assigned to a single lane (left or right), with one documented exception in split / merge situations:

![Lane boundary assignment rule](_sources/nds/lane/lanes_files/lanes_boundary_assignment_rule%288%29.png)

### Lane boundaries (`lane.boundaries`)

Each lane stores directed references to **boundaries** on its left and right side. Parallel painted lines (e.g. a double-solid line) are stored as **separate** `Boundary` objects, even if a meaning is implied by their combination. Each `Boundary` carries `BoundaryId id`, `BoundaryGeometryReference geometryReference` (separate boundary geometry, ideally one per boundary; sharing one geometry between two parallel boundaries is allowed but loses width info), and `BoundaryElementRange boundaryElementRanges[]`.

A lane with two boundaries — one on each side, each its own ID and boundary geometry:

![Lane with two boundaries](_sources/nds/lane/boundaries_files/boundaries_introduction%287%29.png)

A boundary's geometry is divided into ranges, each pointing at a `BoundaryElement` (here a solid stretch followed by a dashed stretch):

![Boundary elements mapped to a boundary geometry](_sources/nds/lane/boundaries_files/boundary_elements%288%29.png)

Dashed-marking elements use `BoundaryMarkingDashDetails` to encode whether the dashed range starts / ends with paint or a gap:

![Dashed boundary start / end markers](_sources/nds/lane/boundaries_files/boundary_dashed_start_end%288%29.png)

One geometry per boundary — the recommended representation: each parallel painted line is its own `Boundary` with its own `BoundaryGeometry`:

![One geometry per boundary](_sources/nds/lane/boundaries_files/boundaries_geometry-per-boundary%287%29.png)

Sharing one geometry between two parallel boundaries — allowed but loses inter-line distance information:

![Single geometry shared by parallel boundaries](_sources/nds/lane/boundaries_files/boundaries_one-geometry-for-all-boundaries%287%29.png)

Boundary sets — when a boundary geometry is unavailable, boundary elements map directly to the lane center-line via `BoundarySet`:

![Boundary sets](_sources/nds/lane/boundaries_files/boundary_sets%288%29.png)

Boundary sets without geometries — degenerate variant where only the per-range boundary-element classification is known:

![Boundary sets without geometries](_sources/nds/lane/boundaries_files/boundary_sets_no_geometries%288%29.png)

Worked example for determining the end of a boundary set:

![Boundary sets — determine end example](_sources/nds/lane/examples_files/boundary_sets_determine_end_example%288%29.png)

A `BoundaryElement` is reused via `BoundaryElementId` and selected by `BoundaryElementType`:

| Element type | Details |
|---|---|
| `LOGICAL` | `LogicalBoundaryElement { LogicalBoundaryType type; }` |
| `MARKING` | `MarkingBoundaryElement { MarkingBoundaryType type; MarkingMaterial material; MarkingColor color; BoundaryWidth width; BoundaryMarkingDashDetails dashDetails (if DASHED_LINE/DASHED_BLOCKS); }` |
| `PHYSICAL_DIVIDER` | `PhysicalDividerBoundaryElement { PhysicalDividerBoundaryType type; PhysicalBoundaryMaterial material; BoundaryWidth width; }` |
| `PHYSICAL_MARKING` | `PhysicalMarkingBoundaryElement { PhysicalMarkingBoundaryType type; PhysicalBoundaryMaterial material; BoundaryWidth width; }` |

`MarkingBoundaryType` ∈ {`DASHED_LINE`, `SOLID_LINE`, `SHADED_AREA_BORDER`, `DASHED_BLOCKS`, `CROSSING_ALERT` (zigzag), `UNKNOWN`}.

`PhysicalDividerBoundaryType` ∈ {`CURB`, `WALL_FLAT`, `WALL_TUNNEL`, `BARRIER_JERSEY`, `BARRIER_SOUND`, `BARRIER_CABLE`, `GUARDRAIL`, `FENCE`, `DITCH`, `SNOWBANK`, `UNKNOWN`}. Dividers are not intended to be crossed.

Real-world photos for each physical divider type are bundled in `_sources/nds/lane/types_files/`:

| Type | Photo |
|---|---|
| `CURB` | [boundarytype_curb(8).jpg](_sources/nds/lane/types_files/boundarytype_curb%288%29.jpg) |
| `WALL_FLAT` | [boundarytype_wall_flat(8).jpg](_sources/nds/lane/types_files/boundarytype_wall_flat%288%29.jpg) |
| `WALL_TUNNEL` | [boundarytype_wall_tunnel(8).jpg](_sources/nds/lane/types_files/boundarytype_wall_tunnel%288%29.jpg) |
| `BARRIER_JERSEY` | [boundarytype_barrier_jersey(8).jpg](_sources/nds/lane/types_files/boundarytype_barrier_jersey%288%29.jpg) |
| `BARRIER_SOUND` | [boundarytype_barrier_sound(8).jpg](_sources/nds/lane/types_files/boundarytype_barrier_sound%288%29.jpg) |
| `BARRIER_CABLE` | [boundarytype_barrier_cable(8).jpg](_sources/nds/lane/types_files/boundarytype_barrier_cable%288%29.jpg) |
| `GUARDRAIL` | [boundarytype_guardrail(8).jpg](_sources/nds/lane/types_files/boundarytype_guardrail%288%29.jpg) |
| `FENCE` | [boundarytype_fence(8).jpg](_sources/nds/lane/types_files/boundarytype_fence%288%29.jpg) |
| `DITCH` | [boundarytype_ditch(8).jpg](_sources/nds/lane/types_files/boundarytype_ditch%288%29.jpg) |
| `SNOWBANK` | [boundarytype_snowbank(5).jpg](_sources/nds/lane/types_files/boundarytype_snowbank%285%29.jpg) |

`PhysicalMarkingBoundaryType` ∈ {`CURB_TRAVERSABLE`, `PYLONS`, `DELINEATOR_POSTS`, `UNKNOWN`}. Physical markings have no physical protection but signal that crossing is illegal.

`LogicalBoundaryType` ∈ {`PURE_VIRTUAL`, `GORE`, `WALKING_AREA`, `SHADED_AREA`, `CLIFF`, `END_OF_ROAD_SURFACE`, `PARKING_AREA`, `DRIVEWAY`, `PUBLIC_TRANSPORT_WAITING_AREA`, `CONSTRUCTION_AREA`, `BICYCLE_AREA`}.

`PhysicalBoundaryMaterial` ∈ {`UNKNOWN`, `METAL`, `CONCRETE`, `STONE`, `WOOD`, `PLASTIC`, `TRANSPARENT_MATERIAL`}. `MarkingMaterial` ∈ {`UNKNOWN`, `VIBRATION_MARKINGS`, `PAINTED_VIBRATION_DIVIDER`, `PAINTED`}. `MarkingColor` is in `lane.reference.types`: `UNKNOWN`, `WHITE`, `LIGHT_GRAY`, `GRAY`, `DARK_GRAY`, `BLACK`, `RED`, `YELLOW`, `GREEN`, `CYAN`, `BLUE`, `ORANGE`, `PURPLE` — each with a fixed RGB triple.

`BoundaryMarkingDashDetails` carries `BoundaryMarkingDashLength`, `BoundaryMarkingDashSpacing`, `bool spaceAtStart`, `bool spaceAtEnd` (the latter two only if `dashSpacing != UNKNOWN_MARKING_DASH_SPACING`), so an application can tell whether a dashed segment starts with a paint or a gap.

### Road surfaces (`lane.roadsurface`)

Road surfaces are **polygonal or 3D-line geometries** that classify regions of the drivable / adjacent surface. They can overlap; they may carry direct relations to lane groups / lanes (loaded only within a lane group's proximity) or be standalone.

Polygon road surfaces (`RoadSurfacePolygonType`) combine a physical type, a logical type, and (if logical type is `MARKING_POLYGON`) a marking detail.

`RoadSurfacePolygonPhysicalType` ∈ {`UNKNOWN`, `PAVED`, `UNPAVED`, `GRAVEL`, `MANHOLE`, `POTHOLE`, `DITCH`}.

`RoadSurfacePolygonLogicalType` ∈ {`UNKNOWN`, `CROSSWALK`, `BICYCLE_CROSSING`, `INTERSECTION`, `MARKING_POLYGON`, `GORE`, `WALKING_AREA`, `DRIVEWAY`, `ROUNDABOUT`, `PEDESTRIAN_WAITING_AREA`, `BICYCLE_WAITING_AREA`, `PARKING`, `CONSTRUCTION_AREA`, `BUS_STOP`, `TRAM_STOP`, `TRAM_CROSSING`, `TRAM_TRACK`, `NO_STOP_ZONE`, `DRIVABLE`, `NON_DRIVABLE`, `UNDESIRABLE`}.

`RoadSurfacePolygonMarkingType` (when logical type = `MARKING_POLYGON`): `UNKNOWN`, `DASH`, `TEXT`, `ARROW_STRAIGHT`, `ARROW_LEFT`, `ARROW_RIGHT`, `ARROW_STRAIGHT_AND_LEFT`, `ARROW_STRAIGHT_AND_RIGHT`, `ARROW_LEFT_AND_RIGHT`, `ARROW_SLIGHT_LEFT`, `ARROW_SLIGHT_RIGHT`, `ARROW_U_TURN`, `ARROW_STRAIGHT_AND_U_TURN`, `ARROW_LEFT_AND_U_TURN`, `ARROW_RIGHT_AND_U_TURN`, `SIGN` (sign painted on the road, type unspecified), `YIELD_INDICATION` (line of triangles), `VISUAL_SPEED_BUMP`, `SHADED_AREA`. The marking carries `MarkingColor` + `MarkingMaterial`.

Line road surfaces (`RoadSurfaceLineType`) work similarly. `RoadSurfaceLinePhysicalType` ∈ {`UNKNOWN`, `PAVED`, `RAIL`, `CURB`}. `RoadSurfaceLineLogicalType` ∈ {`UNKNOWN`, `MARKING_LINE`, `CURB_TRAVERSABLE`}. `RoadSurfaceLineMarkingType` (when logical type = `MARKING_LINE`): `UNKNOWN`, `LINE`, `SOLID_LINE`, `DASHED_LINE`, `STOP_LINE`, `WAITING_LINE`. Line markings additionally carry a `MarkingWidth`.

A `RoadSurfaceLaneGroupRelation` ties one lane group + an optional list of lanes inside it to a list of `RoadSurfaceId`s. Relations are mandatory same-container (same tile / object / path).

### Lane-module layers

| Layer extern | Content |
|---|---|
| `lane.layer.LaneLayer` | LaneGroups + Lanes (topology, boundaries, relations) |
| `lane.layer.LaneGeometryLayer` | Center-line geometries + boundary geometries |
| `lane.layer.RoadSurfaceLayer` | Road-surface polygons / lines (`RoadSurfaceId` keyed) |
| `lane.layer.LaneRoadSurfaceRelationLayer` | Attribute-map of relations from road surfaces to lane groups / lanes |
| `lane.layer.MatchedLaneGroupPathLayer` | Matched lane group references — used together with a LaneLayer |

### Lane road-surface relations (`lane.relations`)

`RoadSurfaceRelationAttributeType` ∈ {`ROAD_SURFACE_VISIBILITY`, `CORE`} — when set to `CORE`, the value is one of the Core attribute properties; `ROAD_SURFACE_VISIBILITY` carries a per-surface visibility flag for night / fog scenarios.

### Lane PubSub topics (`lane.topics`)

Used by horizon-style services that stream lane data along a path:

| Topic | Wire path | Payload |
|---|---|---|
| `LaneGroupsOnPathTopic` | `nds/vehicle/+/path/+/lane/connectivity` | Lane groups and their connectivity along the path |
| `LaneGeometryOnPathTopic` | `nds/vehicle/+/path/+/lane/geometry` | Lane center-line geometries along the path |
| `LaneBoundaryGeometryOnPathTopic` | `nds/vehicle/+/path/+/lane/geometry/boundary` | Lane boundary geometries along the path |

Aggregated as `pubsub LaneTopicCollection`.

### Lane reference (`lane.reference.types`)

- Identifiers: `LaneId` (Var4ByteId), `LaneGroupId`, `RoadSurfaceId`, `BoundaryId`, `BoundaryGeometryId`.
- `DirectedLaneReference` (signed bit).
- `LaneGroupRange`, `LaneGroupRangeValidity` (`completeGroup` + `LaneRange ranges[]`), `LaneGroupPositionValidity`. Lane validity types: `COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `LENGTH`.
- Length / offset variants: `LaneLengthPosition`, `LaneLengthRange`, `LaneGeometryPosition`, `LaneGeometryRange`, `BoundaryGeometryRange`, `LanePercentagePosition`, `LanePercentageRange`.
- `LanesInMask`, `LanesInGroup`, `LanesInOption`, `OptionsInTransition` describe how attribute validities apply across lanes / lane groups.
- `LaneGroupTransitionReference` (and `LaneGroupTransition`, `LaneGroupTransitionPath`, `LaneGroupTransitionGeoPath`, `LaneGroupTransitionOption`, `LaneGroupTransitionGeometry`) — describes a path from one lane group to another, possibly with multiple options (for ambiguous turns).

`LaneGroupRangeValidity` carries `completeGroup` + a per-lane / per-range descriptor. Left example: `AVERAGE_SPEED = 50` with `completeGroup: true, range.type: COMPLETE` covers all lanes of RLG 1. Right example: `PEDESTRIAN_CROSSING` uses `completeGroup: true` + `range.type: POSITION` with `referenceLaneIdx: 2` to mark a specific position on a specific lane:

![Lane group range validity examples](_sources/nds/lane_reference/types_files/lane-ref-range-validity.png)

A `LaneGroupTransitionPath` describes a path through multiple lane groups (here: RLG 1 → ILG 1 → RLG 3, with options inside the ILG):

![Lane group transition path](_sources/nds/lane_reference/types_files/lane_group_transition_path%281%29.png)

Partial validity on a lane group — the validity range covers only some lanes (others are `LaneValidityType.NONE`):

![Lane reference — partial validity](_sources/nds/lane_reference/types_files/lane-ref-partial-validity.png)

Lane group transition geo path — when the transition leaves the current tile, a path geometry replaces direct lane-group references for the missing portion:

![Lane group transition geo path](_sources/nds/lane_reference/types_files/lane_group_transition_geo_path%281%29.png)

Artificial-lane-group variant of a transition geo path:

![Artificial lane-group transition geo path](_sources/nds/lane_reference/types_files/artificial_lane_group_transition_geo_path%281%29.png)

Lane-group location segments — sequence of lane-group references describing a path:

![Lane-group location segments](_sources/nds/lane_reference/types_files/reference-lane-group-location-segments%281%29.png)

## Reference modules — validity model

All attribute modules reference features through one of the reference modules. The key concept is **validity**: where on the feature the attribute applies.

| Reference module | Feature it points to | Validity types |
|---|---|---|
| `road.reference.types` | `RoadId` / `IntersectionId` (transitions) | `COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `LENGTH` |
| `lane.reference.types` | `LaneId` / `LaneGroupId` / `RoadSurfaceId` | `COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `LENGTH` (per-group: `completeGroup` + per-lane direction + range), and lane-group-transition options |
| `display.reference.types` | display feature IDs (area / line / point) | `COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `CURVED_LABEL_POSITIONING_HINT`, `LABEL_POSITIONING_HINT` |
| `poi.reference.types` | `PoiId` | `COMPLETE` (POIs are point-like) |
| `vehicle.reference.types` | vehicle horizon paths | path-based |
| `venue.reference.types` | parking facility hierarchy IDs | hierarchical |

`RoadLocationReference` carries an `RoadLocationId` plus a direction qualifier (`IN_POSITIVE_DIRECTION`, `IN_NEGATIVE_DIRECTION`, `IN_BOTH_DIRECTIONS`) and is used to apply attributes to a road location instead of a per-tile road / lane.

## Characteristics module

The Characteristics module supplies attributes that classify roads / lanes by physical or typological criteria — durable properties that change rarely (in contrast to Traffic, which is real-time). Attributes are split by attachment level:

### `CharacsRoadPositionAttributeType` (point on a road)

`STOP_LINE`, `WAITING_LINE`, `STATION` (toll / checkpoint / porter — see below), `SLOW_ROAD_USER_CROSSING`.

### `CharacsRoadRangeAttributeType` (range on a road)

`COMPLETE_CARPOOL_ROAD`, `PARTIAL_CARPOOL_ROAD`, `PHYSICAL_WIDTH_METRIC` (cm), `TYPE_OF_PAVEMENT`, `FERRY_TYPE`, `DIVIDER_TYPE`, `GRADE_TYPE`, `STUBBLE`, `RAILWAY_CROSSING`, `PEDESTRIAN_CROSSING`, `TRAFFIC_CALMING`, `MOVABLE_BRIDGE`, `SUPERELEVATION`, `ROAD_MEDIAN`, `HAS_SIDEWALK`, `FRICTION`, `STATION_PLAZA_TYPE`, `MIDDLE_DIVIDER_TYPE`, `AVERAGE_SPEED`, `FUNCTIONAL_ROAD_CLASS` (0–7), `PRIORITY_ROAD_CLASS` (0–15), `ROAD_TYPE`, `MULTI_DIGITIZED_ROAD_REFERENCE`, `NUM_LANES`, `COMPLEX_INTERSECTION_TYPE`, `START_OR_DESTINATION_ROAD_ONLY`, `ROAD_LOCATION_ID`, `HAS_STREET_LIGHTS`, `SHARED_ROAD_SURFACE_WITH_PEDESTRIANS`, `IN_BUSINESS_DISTRICT`, `GLOBAL_SOURCE_ID`, `FEATURE_CONFIDENCE` (0–100%), `GNSS_RELIABILITY`, `PARTIAL_CARPOOL_AND_TOLL_ROAD`, `MOBILE_NETWORK_COVERAGE`, `SURFACE_ANOMALY`, `SURFACE_WAVINESS`, `SURFACE_ROUGHNESS_CLASS`, `ROAD_Z_LEVEL`.

### `CharacsTransitionAttributeType` (intersections / transitions)

`INTERSECTION_TYPE`.

### `CharacsLanePositionAttributeType` (point on a lane)

`STOP_LINE`, `WAITING_LINE`, `SLOW_ROAD_USER_CROSSING`, `STATION`.

### `CharacsLaneRangeAttributeType` (range on a lane)

`LANE_TYPE`, `PHYSICAL_WIDTH_METRIC`, `TYPE_OF_PAVEMENT`, `GRADE_TYPE`, `RAILWAY_CROSSING`, `PEDESTRIAN_CROSSING`, `DIVIDER_TYPE`, `SUPERELEVATION`, `AVERAGE_SPEED`, `FUNCTIONAL_ROAD_CLASS`, `PRIORITY_ROAD_CLASS`, `STATION_PLAZA_TYPE`, `TRAFFIC_CALMING`, `MOVABLE_BRIDGE`, `ROAD_MEDIAN`, `HAS_SIDEWALK`, `FRICTION`, `LANE_WIDTH_STATE`, `COMPLEX_INTERSECTION_TYPE`, `START_OR_DESTINATION_ROAD_ONLY`, `ROAD_LOCATION_ID`, `HAS_STREET_LIGHTS`, `SHARED_ROAD_SURFACE_WITH_PEDESTRIANS`, `IN_BUSINESS_DISTRICT`, `FERRY_TYPE`, `STUBBLE`, `MIDDLE_DIVIDER_TYPE`, `MULTI_DIGITIZED_LANE_GROUP_REFERENCE`, `GLOBAL_SOURCE_ID`, `FEATURE_CONFIDENCE`, `GNSS_RELIABILITY`, `MOBILE_NETWORK_COVERAGE`, `COMPLETE_CARPOOL_ROAD`, `PARTIAL_CARPOOL_ROAD`, `PARTIAL_CARPOOL_AND_TOLL_ROAD`, `SURFACE_ANOMALY`, `SURFACE_WAVINESS`, `SURFACE_ROUGHNESS_CLASS`, `ROAD_Z_LEVEL`.

### `CharacsDisplayLineRangeAttributeType` / `CharacsDisplayLinePositionAttributeType`

A subset of road / lane characteristics applicable to display lines (when display features represent a road).

### Characteristics types

- `SuperElevationClass` — average superelevation over all lanes in the same direction (FLAT / `MORE_THAN_4_TOWARDS_CURB` / `MORE_THAN_6_TOWARDS_CURB` / `MORE_THAN_8_TOWARDS_CURB` / `MORE_THAN_4_TOWARDS_MIDDLE` / etc.). Single-lane superelevation is calculated from boundary geometries instead of stored.
- `RoadMedian` — `width` (decimeters), `RoadMedianShape` ∈ {`FLAT`, `BERM`, `DITCH`}, `RoadMedianSurface` ∈ {`PAVED`, `UNPAVED`}.
- `MultiDigitizedRoadReference` / `MultiDigitizedLaneGroupReference` — points to the counterpart of a multi-digitized road / lane group (direct same-tile reference or indirect cross-tile via road location).
- `ComplexIntersectionType` ∈ {`STANDARD_INTERSECTION`, `CONTROLLED_ACCESS_INTERSECTION`, `COMBINED_INTERSECTION`}.
- `IntersectionType` (for the `INTERSECTION_TYPE` transition attribute) — generic intersection classification.
- `RoadLocationAssignment` — assigns a `RoadLocationId` to a road / lane / lane-group with `sameDirectionAsSource`, `completeLocation`, `startOnLocation`, `endOnLocation` (centimeters).
- `DividerType` ∈ {`HAS_DIVIDER`, `UNKNOWN_DIVIDER_TYPE`, `LEGAL_DIVIDER`}.
- `LaneWidthState` ∈ {`NOT_FULLY_FORMED`, `OVERLAP_RIGHT`, `OVERLAP_LEFT`, `OVERLAP_BOTH`}. Used in intersections where lanes do not have their normal width or overlap with another lane.
- `FeatureConfidence` (uint8, 0–100). `LaneGroupConfidenceDetails` bitmask: `BOUNDARY_TYPES`, `BOUNDARY_GEOMETRIES`, `CENTER_LINE_GEOMETRIES`, `LANE_LENGTHS`, `LANE_RELATIONS`, `LANE_CONNECTIVITY`, `LANE_TRAVERSABILITY`, `LANE_SPLIT_MERGE_PRIORITIES`. The bitmask refines a `FEATURE_CONFIDENCE` value to specific aspects.
- `SurfaceAnomalyType` ∈ {`PROTRUSION`, `DEPRESSION`, `STEP_UP`, `STEP_DOWN`, `GROUND_CONTACT_RISK`, `IMPULSE`}. `SurfaceAnomalyHeight` (cm), `SurfaceAnomalyLength` (cm). `AffectedVehicleSide` ∈ {`LEFT`, `RIGHT`, `BOTH_SIDES`}. `SurfaceAnomalyIntensity` and `SurfaceAnomalyCrossingProbability` are uint8 0–100. `SurfaceWaviness` ∈ {`LOW`, `NORMAL`, `HIGH`}. `SurfaceRoughnessClass` ∈ {`VERY_GOOD`, `GOOD`, `AVERAGE`, `POOR`, `VERY_POOR`} (ISO 8608:1995(E)).
- `PavementType` ∈ {`UNKNOWN`, `SANDY`, `GRAVEL`, `COBBLESTONE`, `CONCRETE`, `ASPHALT`, `PAVED`, `UNPAVED`, `POOR_CONDITION`, `OTHER`}.
- `FerryType` ∈ {`SHIP_OR_HOVERCRAFT`, `TRAIN`, `SKY_CABLE_RAIL`}.
- `GradeType` ∈ {`UP`, `LEVEL`, `DOWN`}.
- `RailwayCrossing` ∈ {`RAILROAD_CROSSING_WITH_GATES`, `RAILROAD_CROSSING_WITHOUT_GATES`, `RAILROAD_CROSSING_UNKNOWN`}.
- `TrafficCalming` ∈ {`OTHER`, `SPEED_BUMP`, `SPEED_HUMP`, `SPEED_CUSHION`, `SPEED_TABLE`}.
- `GnssReliability` ∈ {`VERY_BAD`, `BAD`, `MEDIUM`, `GOOD`, `VERY_GOOD`}.
- `MobileNetworkCoverage` ∈ {`NONE`, `VERY_BAD`, `BAD`, `MEDIUM`, `GOOD`, `VERY_GOOD`, `EXCELLENT`}; `MobileCarrier` (MCC + MNC + name); `MobileCommunicationStandards` bitmask ∈ {`GSM_2G`, `UMTS_3G`, `LTE_4G`, `NR_5G`}.
- `MetricRoadWidth`, `MetricLaneWidth` (cm). `NARROW_ROAD = 0` as a constant for "narrow but unknown width".

Overlapping `ROAD_TYPE` ranges across a bridge — illustrates how multiple road characters (e.g. `BRIDGE` + `URBAN`) coexist on the same road segment:

![Overlapping ROAD_TYPE ranges — bridge](_sources/nds/characteristics/attributes_files/characteristics-overlap-road-types-bridge%289%29.png)

Overlapping `ROAD_TYPE` ranges at a city limit — `INSIDE_CITY_LIMITS` toggles at the boundary while other characters remain valid:

![Overlapping ROAD_TYPE ranges — city limit](_sources/nds/characteristics/attributes_files/characteristics-overlap-road-types-city-limit%289%29.png)

A multi-digitized road network — each direction is digitized separately, and `MULTI_DIGITIZED_ROAD_REFERENCE` (orange arrows) cross-links incoming roads at intersections to their counterparts so guidance can avoid emitting U-turn instructions:

![Multi-digitized roads](_sources/nds/characteristics/types_files/multi-digitized-roads%289%29.png)

`STANDARD_INTERSECTION` complex intersection — left, an intersection of multi-digitized roads; right, a roundabout. The blue marked roads are part of the same complex intersection cluster:

![Standard complex intersection examples](_sources/nds/characteristics/types_files/characteristics-standard-complex-intersection%289%29.png)

`CONTROLLED_ACCESS_INTERSECTION` — interchange between motorways using grade separation. The marked roads form one controlled-access cluster:

![Controlled-access intersection](_sources/nds/characteristics/types_files/characteristics-controlled-access-intersection%289%29.png)

`COMBINED_INTERSECTION` — both a standard complex intersection and a controlled-access intersection at the same location, allowing both detailed and overview-level guidance:

![Combined complex intersection](_sources/nds/characteristics/types_files/characteristics-combined-intersection%289%29.png)

Multi-digitized roads represented as lane groups — the lane-level analog of the multi-digitized-road reference:

![Multi-digitized lane groups](_sources/nds/characteristics/types_files/multi-digitized-lane-groups%288%29.png)

Stop-line attribute on a lane:

![Stop line](_sources/nds/characteristics/types_files/characteristics_stop_line%288%29.jpg)

Yield lines at an intersection:

![Intersection yield lines](_sources/nds/characteristics/types_files/intersection_yield_lines%288%29.png)

`DIVIDER_TYPE` applied to individual lanes inside a lane group:

![Divider type — lane-group individual](_sources/nds/characteristics/types_files/characteristics_divider_type_lane_group_individual%283%29.png)

`LANE_WIDTH_STATE.NOT_FULLY_FORMED` — lane forming or merging, narrower than full lane width:

![Lane width state — forming](_sources/nds/characteristics/types_files/characteristics_lane_width_state_forming%287%29.png)

Road location assigned to a complete road:

![Road location assignment to a road](_sources/nds/characteristics/types_files/characteristics_road-location-assignment-road%283%29.png)

Road location assigned to a complete lane group:

![Road location assigned to a lane group](_sources/nds/characteristics/types_files/characteristics_road-location-lane-group%283%29.png)

Road location assigned to individual lanes (with mixed digitization directions):

![Road location assigned to individual lanes](_sources/nds/characteristics/types_files/characteristics_road-location-lanes%283%29.png)

Road location spanning multiple features — one location ID applied to a chain of features:

![Road location spanning multiple features](_sources/nds/characteristics/types_files/characteristics_road-location-multiple-features%283%29.png)

Surface anomaly — `DEPRESSION` (pothole / dip):

![Surface anomaly — depression](_sources/nds/characteristics/types_files/surface_anomaly_depression%281%29.png)

Surface anomaly — `STEP_UP` / `STEP_DOWN` (level change in road surface):

![Surface anomaly — step up / down](_sources/nds/characteristics/types_files/surface_anomaly_step_up_down%281%29.png)

Toll roads — `ROAD_TYPE = TOLL_ROAD` ranges combined with `STATION` position attributes:

![Toll roads](_sources/nds/characteristics/types_files/characteristics-toll-roads%281%29.png)

Toll station modeled at lane level — per-booth `STATION` attributes inside each lane:

![Toll station — lane-based modeling](_sources/nds/characteristics/types_files/characteristics-toll-station-lane-based%281%29.png)

`LANE_WIDTH_STATE` overlap example — a normal lane partially overlaps with a narrower bicycle lane below it (`OVERLAP_RIGHT` on the normal lane, `OVERLAP_LEFT` on the bicycle lane):

![Lane width state — overlap](_sources/nds/characteristics/types_files/characteristics_lane_width_state_overlap%287%29.png)

Surface anomalies (`SurfaceAnomalyType.PROTRUSION`) — speed bump on the left, speed cushions on the right (illustrated photos):

![Surface anomaly: protrusion examples](_sources/nds/characteristics/types_files/surface_anomaly_protrusion%281%29.png)

### Toll modeling

Toll information is split across the Characteristics, Core, and Rules modules.

- A range attribute `ROAD_TYPE = TOLL_ROAD` indicates the road requires toll. Combined with `PROHIBITED_PASSAGE` (Rules) + condition `AUTHORIZATION = FEE_PAID, isInclusive=false`, it expresses the legal restriction.
- `STATION` (Characteristics, position attribute) marks a toll booth / checkpoint / gantry. `StationaryObjectType` ∈ {`CHECKPOINT`, `TOLL_STATION`, `PORTER`}. Properties: `STATION_TOLL_BOOTHS` (booth count), `STATION_STOP_TYPE` ∈ {`NO_STOP`, `SLOW_DOWN`, `STOP`}, `STATION_TOLL_TICKET_HANDLING` ∈ {`OBTAIN_TICKET`, `PAY_TICKET`, `VALIDATE_TICKET`}, `STATION_TOLL_DETAILS` { `TollSystemType` ∈ {`FIXED_FEE`, `DISTANCE_BASED`}, `TollGateType` ∈ {`TOLL_PLAZA`, `OVERHEAD_ETC_ONLY`, `GPS_BASED`, `VIRTUAL_GATE`} }.
- `STATION_PLAZA_TYPE` ∈ {`ENTRY_AND_EXIT`, `ENTRY`, `EXIT`, `PROCESSING`} marks the widened areas around a toll plaza vs. the toll-collection area itself.
- `TollCostTable` (separate `characteristics.layer.TollCostLayer`) holds entries `{ fromTollStation, toTollStation, optional viaTollStations[], TollCostDetails { cost, conditions, paymentMethod } }`. Toll station IDs are global source IDs, so they cross tile boundaries.

A toll station modeled at road level — `ROAD_TYPE` range attributes mark `STATION_PLAZA` (widened entry / exit) and `TOLL_ROAD` ranges, the `STATION = TOLL_STATION` position attribute marks the booth itself, and `TOLL_PAYMENT` / `STATION_TOLL_BOOTHS` properties give the booth-level details:

![Toll station modeled at road level](_sources/nds/characteristics/types_files/characteristics-toll-station-road-based%281%29.png)

## ADAS module

The ADAS module supplies precision attributes for advanced-driver-assistance and autonomous-driving consumers. It introduces the concept of an **ADAS geometry**: a geometry independent of the road / lane geometry, with its own positions chosen for ADAS attribute precision. ADAS attribute maps reference either the feature geometry (`adasRoadGeometryAttributeMaps`) or a separate ADAS geometry (`adasRoadAttributeMaps`). At lane level, ADAS geometries can be assigned to complete lane groups (`AdasLaneGroupGeometryList`), to sets of lanes within a lane group (`AdasLaneGeometryList` keyed by `AdasGeometryLaneSetList`), or to road locations (`AdasRoadLocationGeometryList`).

ADAS geometry vs. road geometry — top: a 7-point ADAS geometry chosen for curvature / slope precision is denser than the 3-point road geometry below it. Curvature / slope points are sampled on the ADAS geometry:

![ADAS geometry vs road geometry](_sources/nds/adas/types_files/types-adas-geometry%281%29.png)

ADAS geometries crossing tile borders share endpoints (duplicate points on both tiles) so AG1 / AG2 / AG3 can be stitched seamlessly:

![ADAS geometry continuity across tile borders](_sources/nds/adas/types_files/adas_attributes_tiles%281%29.png)

### Attribute types

`AdasRoadAttributeType` ∈ {`CURVATURE`, `SLOPE_ARRAY`, `CLOTHOID`, `GRADIENT`, `ENHANCED_GEOMETRY`, `COMFORTABLE_SPEED_PATH`, `ELEVATION_ARRAY`} (with `CURVATURE_PATH` and `COMFORTABLE_SPEED_CURVE` retired in favor of transition-level variants).

`AdasTransitionAttributeType` ∈ {`TURN_GEOMETRY_CURVATURE`, `CURVATURE_PATH`, `COMFORTABLE_SPEED_PATH`}.

`AdasLaneAttributeType` ∈ {`CURVATURE`, `SLOPE_ARRAY`, `COMFORTABLE_SPEED_CURVE`, `CLOTHOID`, `GRADIENT`, `ENHANCED_GEOMETRY`, `ELEVATION_ARRAY`, …}.

`AdasLaneTransitionAttributeType` ∈ {`COMFORTABLE_SPEED_PATH`, `CURVATURE_PATH`}.

### Specialized payloads

- **Comfortable speed**: `ComfortableSpeedPath` (start road + sequence of `ComfortableSpeedRoad`s, each with `DirectedRoadReference + ComfortableSpeedPointList`); `ComfortableSpeedTransitionPath` for road transitions; `ComfortableSpeedLaneGroupTransitionPath` for lane-group transitions, with per-option lane-level breakdown via `ComfortableSpeedLaneGroupOption`.
- **Slope**: `SlopeArray` { `SlopePoint` list of `(AdasGeometryPosition, Slope)` }; `Slope` is a signed permille of grade.
- **Curvature**: `CurvaturePath`, `CurvatureTransitionPath`, `CurvatureLaneGroupTransitionPath`, etc. `CurvaturePoint = (AdasGeometryPosition, Curvature)`. `Curvature` is encoded so that the value applies in positive digitization direction; in negative direction the application inverts the sign. Coding/decoding is documented to match the existing CurvaturePath encoding format.
- **Clothoid**: a parametric curve description. `Clothoid` references a `ClothoidData` segment list; `ClothoidData` carries start point, length, start curvature, end curvature, plus the clothoid parameter (rate of change of curvature). `ClothoidDataDescription` describes how clothoid data was derived; `TangentArc` and `ClothoidCurvature` are sub-types. `RelativeCurvatureDeviation` records the residual fitting error.
- **Gradient**: `Gradient` references a `GradientData` segment list. Each segment: relative grade-line elevation (int8 cm) plus an optional radius value (uint8 encoded as `radius = 15 + n*(n+1)/2` for `n = value+4`, decoded radius range 25 m–33685 m; relative error ~20% at low radii decreasing to <5% above 35).
- **Elevation**: `ElevationArray { numValues; AdasGeometryPosition point[]; Elevation elevation[]; }`. `Elevation` is a signed varint cm.
- **Enhanced geometry**: a flag indicating whether enhanced (cm-precision) geometry is available.

Curvature at a lane split — the value differs along path A→B vs A→C, which is why curvature is stored per-lane (or per-transition) and not on the upstream lane:

![Curvature on a lane split](_sources/nds/adas/types_files/adas_curvature_lane_split.png)

ADAS attribute interpolation — discrete (zero-order step), linear (first-order), and polynomial (n-th order) profiles between sample points:

![ADAS interpolation modes](_sources/nds/adas/attributes_files/adas_interpolation%281%29.png)

Curvature on connected lanes — the curvature attribute is mapped onto the lane center-line continuously across lane connections:

![Curvature on connected lanes](_sources/nds/adas/examples_files/adas_curvature_connected_lanes.png)

Curvature inside an intersection — example 1 (straight maneuver through a four-way):

![ADAS curvature in intersection example 1](_sources/nds/adas/examples_files/adas_curvature_intersections_ex1%281%29.png)

Example 2 — turning maneuver:

![ADAS curvature in intersection example 2](_sources/nds/adas/examples_files/adas_curvature_intersections_ex2%281%29.png)

Example 3 — multi-lane intersection:

![ADAS curvature in intersection example 3](_sources/nds/adas/examples_files/adas_curvature_intersections_ex3%281%29.png)

Curvature profile of a road segment A → B (continuous decoded value vs along-track distance):

![ADAS curvature profile A→B](_sources/nds/adas/examples_files/adas_curvature_profile_AB_ex1%281%29.png)

### ADAS attribute properties (`adas.properties`)

`AdasPropertyType` ∈ {`ADAS_ACCURACY`, `CLOTHOID_META_DATA`, `GRADIENT_META_DATA`, `CORE`} where `CORE` defers to the Core property set. `AdasAccuracy` ∈ {`UNKNOWN`, `LOW` (DGPS-class), `MIDDLE`, `HIGH` (IMU-class)}. `ClothoidMetaData` and `GradientMetaData` carry `DegreeOfFreedom` (number of points minus 1 used for fitting) and `StandardDeviation` (uint8 in 4-cm units; 0–1020 cm). The two cannot be combined with a separate `AdasAccuracy` property — they already include accuracy info.

## Rules module

The Rules module models legal driving rules at four levels: region, transition, range (on a road / lane / display line), and position (on a road / lane / display line).

### `RulesRegionAttributeType` (region-wide rules)

`BLOOD_ALCOHOL_CONTENT_LIMIT`, `WARNING_TRIANGLE_REQUIRED`, `FIRST_AID_KIT_REQUIRED`, `SAFETY_VESTS_REQUIRED`, `BREATHALIZER_REQUIRED`, `FIRE_EXTINGUISHER_REQUIRED`, `TOW_ROPE_REQUIRED`, `WINTER_TIRES_REQUIRED`, `WINTER_SEASON`, `TURN_ON_RED_ALLOWED`, `DAYTIME_RUNNING_LIGHT`, `LIGHT_CONDITIONS`, `ADMIN_SPEED_LIMIT_METRIC`, `ADMIN_SPEED_LIMIT_IMPERIAL`, `ADMIN_MINIMUM_SPEED_METRIC`, `ADMIN_MINIMUM_SPEED_IMPERIAL`, `ADMIN_ADVISORY_SPEED_LIMIT_METRIC`, `ADMIN_ADVISORY_SPEED_LIMIT_IMPERIAL`, `MAX_CRUISE_CONTROL_SPEED_METRIC`, `MAX_CRUISE_CONTROL_SPEED_IMPERIAL`, `TOLL_VIGNETTE_INFO`, `REGION_CURRENCIES`, `REGION_DRIVING_RULES`, `REQUIRES_TOLL_REGISTRATION`, `ISO_DETAILS`, `RIGHT_HAND_TRAFFIC`, `SYSTEM_OF_MEASUREMENT`, `PROHIBITED_PASSAGE`, `TIME_ZONE`, `OFFICIAL_LANGUAGES`.

`RegionDrivingRules` aggregates rules with `DrivingRulesContent` bitmask flagging which fields are present: emergency rules, solid-line crossing rules, road-side parking rules, lane-merge rules, regular lane markings (`RegularMarkingType`), traffic light defaults, etc.

### `RulesTransitionAttributeType` (intersections / transitions)

`RIGHT_OF_WAY_REGULATION`, `TURN_ON_RED_ALLOWED`, `PROHIBITED_TRANSITION`, `PREFERRED_U_TURN`, `DRIVING_AUTOMATION_CLEARANCE`.

`RulesLaneTransitionAttributeType` ∈ {`TURN_ON_RED_ALLOWED`, `PROHIBITED_TRANSITION`, `PREFERRED_U_TURN`, `DRIVING_AUTOMATION_CLEARANCE`}.

`RightOfWayType` is the enumeration for `RIGHT_OF_WAY_REGULATION`. `LaneRightOfWayRegulation` and `LaneTrafficPriority` describe lane-level priority inside intersection lane groups, with `LaneTrafficPriorityReason` as supporting detail.

### `RulesRoadRangeAttributeType` (range on a road)

`PROHIBITED_PASSAGE`, `OVERTAKING_PROHIBITION`, `SPEED_LIMIT_METRIC`, `SPEED_LIMIT_IMPERIAL`, `MINIMUM_SPEED_METRIC`, `MINIMUM_SPEED_IMPERIAL`, `ADVISORY_SPEED_LIMIT_METRIC`, `ADVISORY_SPEED_LIMIT_IMPERIAL`, `TRAFFIC_ENFORCEMENT_ZONE`, `NON_DEFAULT_DRIVING_SIDE`, `TRAFFIC_ZONE`, `ADR_TUNNEL_CATEGORY`, `LICENSE_PLATE_RESTRICTION`, `SEASONAL_CLOSED`, `PROHIBITED_PARKING`, `PROHIBITED_STOPPING`, `DONT_STOP_ZONE`, `ROADWORKS`, `PROHIBITED_U_TURN`, `TRAFFIC_MANAGED`, `DRIVING_AUTOMATION_CLEARANCE`.

### `RulesLaneRangeAttributeType` (range on a lane)

Same as road range, plus `LANE_RIGHT_OF_WAY_REGULATION`, `LANE_TRAFFIC_PRIORITY`. Speed-limit attributes split metric/imperial.

### `RulesRoadPositionAttributeType` / `RulesLanePositionAttributeType`

`TRAFFIC_LIGHTS`, `TRAFFIC_ENFORCEMENT_CAMERA`, `WARNING_SIGN`, `MOVABLE_WARNING_SIGN` (lane-position adds `RIGHT_OF_WAY_REGULATION`).

`RulesDisplayLineRangeAttributeType` and `RulesDisplayLinePositionAttributeType` mirror the road variants for display lines.

### Rule-related types

- Speed limits: `SpeedLimitKmh`, `SpeedLimitMph`, `MinimumSpeedKmh/Mph`, `AdvisorySpeedLimitKmh/Mph`, `MaxCruiseControlSpeedKmh/Mph`. Region-level admin variants (`AdminSpeedLimitKmh/Mph`, `AdminSpeedLimitHardLimit`, `AdminSpeedLimitHardLimitOverride`) carry the country-default. Evaluation order is documented as: range attribute > region admin > region admin hard-limit override > region admin hard limit.
- `RegularMarkingType` ∈ {`DASHED_LINE`, `SOLID_LINE`} — used by `RegularLaneMarking` inside region driving rules.
- `DrivingRulesContent` (bitmask) — flags for which sub-rules are present in a `RegionDrivingRules` value: `EmergencyRules`, `SolidLineCrossingRules`, `RoadSideParkingRules`, `LaneMergeRules`.
- `RightOfWayType` ∈ {`NO_SIGN`, `RIGHT_OF_WAY`, `GIVE_WAY`, `STOP_GIVE_WAY`, `ALL_WAY_STOP`}.
- `LaneRightOfWayRegulation` and `LaneTrafficPriority` describe lane-level priority inside intersection lane groups.
- `LaneTrafficPriorityReason` ∈ {`UNPROTECTED_GREEN`, `TRAFFIC_RULE`, `OPPOSING_LEFT_TURN`}.
- `TrafficZone` ∈ {`OTHER`, `ENVIRONMENT_ZONE`, `TOLL_ZONE`, `LIVING_STREET`, `SPEED_LIMIT_ZONE`, `SCHOOL_ZONE`, `LOW_EMISSION_ZONE`, `CONGESTION_ZONE`, `AUTONOMOUS_DRIVING_ZONE`, `NON_AUTONOMOUS_DRIVING_ZONE`, `RESIDENTIAL_AREA`, `GATED_AREA`, `CYCLIST_ROAD`, `RESTRICTED_PARKING_ZONE`, `NO_STOPPING_ZONE`, `NO_BOUNDARY_MARKINGS_ZONE`, `PORT_AREA`, `AIRPORT_AREA`, `INDUSTRIAL_ZONE`, `FREIGHT_DISTRIBUTION_CENTER`, `GEOFENCED_AREA`, `SHARED_SPACE`}. `TrafficZoneGeofencedAreaDetails` carries operator-specific details for `GEOFENCED_AREA`.
- `TrafficEnforcementZone` carries the enforcement-camera zone type plus details.
- `AdrTunnelCategory` ∈ {`A`, `B`, `C`, `D`, `E`} — ADR (Accord Dangereux Routier) hazardous-goods tunnel categories.
- `LicensePlateRestrictionType` ∈ {`AREA`, `ROAD`}. `LicensePlateDigitRuleType` ∈ {`ODD_NUMBER`, `EVEN_NUMBER`, `SPECIAL_DIGIT`}. `LicensePlateRestrictionRule` carries the actual digit/letter pattern.
- `RoadworksType` ∈ {`LONG_TERM_ROADWORKS`, `CONSTRUCTION_WORK`, `BRIDGE_MAINTENANCE_WORK`, `RESURFACING_WORK`, `MAJOR_ROADWORKS`, `MAINTENANCE_ROADWORKS`, `ROADWORKS_SINGLE_LINE_TRAFFIC_ALTERNATE_DIRECTIONS`, …}.
- `SignalPosition` (bitmask) ∈ {`LEFT`, `RIGHT`, `OVERHEAD`, `ROAD_SURFACE`} — describes where a traffic light or sign is positioned relative to the road.
- `SystemOfMeasurement` ∈ {`METRIC`, `IMPERIAL`} (region attribute).
- `TurnOnRedAllowed` — uint flag.
- `PreferredUTurn`, `ProhibitedUTurn`, `ProhibitedTransition`, `OvertakingProhibition`, `ProhibitedParking`, `ProhibitedStopping`, `DontStopZone`, `SeasonalClosed`, `TrafficManaged`, `NonDefaultDrivingSide`, `RequiresTollRegistration`, `RightHandTraffic` (region flag), `WinterSeason`, `WinterTiresRequired`, `FireExtinguisherRequired`, `TowRopeRequired`, `WarningTriangleRequired`, `FirstAidKitRequired`, `SafetyVestsRequired`, `BreathalizerRequired`, `DaytimeRunningLight`, `BloodAlcoholContentLimit`, `TollVignetteInfo`, `RegionCurrencies`.
- `RegionValidityType` ∈ {`NUM_LANES`, `MIN_LANES`, `PAVED`, `TRAFFIC_ZONE`, `PRIORITY_ROAD_CLASS`, `BEGINNER`, `NO_MARKINGS`, `ROAD_MINIMUM_WIDTH`, `ROAD_MAXIMUM_WIDTH`, `HAS_STREET_LIGHTS`, `SHARED_ROAD_SURFACE_WITH_PEDESTRIANS`, `IN_BUSINESS_DISTRICT`, `MAX_LANES`, `SINGLE_LANE_BOTH_DIRECTIONS`, `NO_PEDESTRIAN_CROSSINGS`, `IS_PRIORITY_ROAD`} — refines a region rule to apply only to features matching the validity predicate (e.g. "this rule applies only to roads with ≥ 2 lanes").
- `RegionValidity`, `RegionValidityAttribute`, `RegionValidityValue` choice — assignment of region rules to a polygon / country / sub-country region.
- `IsoDetails` — ISO 3166 administrative metadata (country + sub-country + revision).
- `TimeZone`, `TimeZoneName`, `TimeZoneConfiguration`, `DayLightSavingTime` — time-zone metadata for region rules.
- `VehicleLightConditions` — required headlight configuration for a region.
- `OfficialLanguages` — region-level list of official languages (drives default name selection).
- `EmergencyRules`, `SolidLineCrossingRules`, `RoadSideParkingRules`, `LaneMergeRules` — packed sub-rules embedded in `RegionDrivingRules`.
- `SupplementaryWarningSignText` — free-form text for a supplementary warning sign plate.
- `MovableWarningSign` — flag for non-permanent (movable) warning signs.
- `TrafficLightsLongterm` — flag distinguishing permanent traffic lights from temporary ones.

`DrivingAutomationClearance` ∈ {`PROHIBITED`, `ALLOWED`} — the simple binary value of an ODD-management attribute. Detail is provided through paired properties: `DrivingAutomationSystem` (the function being cleared), `DrivingAutomationReason` (why), `DrivingAutomationTraceabilityId` (audit trail), `DrivingAutomationSystemConstraints` (per-clearance speed / vehicle / weather limits).

`AutomatedDrivingClearance` (deprecated, predecessor to `DrivingAutomationClearance`).

### Traffic lights (in Rules module)

Traffic lights are modeled as **position attributes** on roads / lanes via `TRAFFIC_LIGHTS`. The value points to a `TrafficLightFaceList`, where each `TrafficLightFace` carries a `TrafficLightLayout` (lens-group geometry on the face), `TrafficLightLensGroup`s, and per-lens `TrafficLightLens` + `TrafficLightLensDetails`. Lens enums:

- `TrafficLightLensColor` — colors of an individual lens.
- `TrafficLightInlayType` — symbol type painted inside a lens (arrow, pedestrian, bike, …).
- `TrafficLightLensType` — geometric lens shape.
- `TrafficLightConstructionType` — overall construction type.

Other traffic-light properties: `TrafficLightUsageType`, `TrafficLightTargetGroup` bitmask, `TrafficLightCycle` + `TrafficLightPhase` + `TrafficLightPhaseMeaning` (red, yellow, green, flashing, off, ...), `SignalPosition` bitmask. `TrafficLightsLongterm` is a separate flag for permanent installations.

Traffic-light layout examples — left: a vertical 3-lens face (red / amber / green) on a single column. Right: a vertical doghouse construction with a shared red lens and two columns:

![Traffic light layouts and faces](_sources/nds/rules/types_files/traffic_light_layouts_and_faces%283%29.png)

`TrafficLightInlayType` — full catalog of 37 painted-inlay symbols on traffic-light lenses (arrows, pedestrian / bicycle / hand, tram / bus, countdown, bars, geometric and text symbols):

![Traffic light inlay types catalog](_sources/nds/rules/types_files/traffic_light_inlays%283%29.png)

Traffic-light usage types — reference photos:

- Intersection: ![](_sources/nds/rules/types_files/TrafficLight-Intersection%283%29.jpg)
- Lane-control: ![](_sources/nds/rules/types_files/TrafficLight-LaneControl%283%29.jpg)
- Recommended-speed sign: ![](_sources/nds/rules/types_files/TrafficLight-RecommendedSpeedSign%283%29.jpg)

Center marking on a road — `RegularLaneMarking` reference photo:

![Road center marking](_sources/nds/rules/types_files/road-center-marking%281%29.jpg)

Road median with physical divider — reference photo:

![Road median with physical divider](_sources/nds/rules/types_files/road-median-physical-divider%281%29.jpeg)

### Driving automation clearance (ODD management)

ODD-management workflow — server-side ingredients (supported automation systems, rules, manual edits, dynamic / live data, administrative data) are combined into driving-automation-clearance attributes that travel inside a Rules layer. The in-vehicle evaluation reads the clearance, then performs a separate "safe to use?" check against sensor data and position before enabling the automation system:

![ODD management — server-side and in-vehicle flow](_sources/nds/rules/types_files/odd_management%281%29.png)

`DrivingAutomationClearance` and supporting structures express whether a specific automated-driving system is allowed on a feature. Predefined `DrivingAutomationSystem` constants include `LANE_KEEPING_ASSIST`, `LANE_CENTERING`, `LANE_CHANGE_ASSIST`, `AUTOMATED_LANE_CHANGE`, `LANE_DEPARTURE_WARNING`, `EMERGENCY_LANE_KEEPING`, `ADAPTIVE_CRUISE_CONTROL`, `HIGHWAY_DRIVING_ASSIST`, `TRUCK_PLATOONING`, `MOTORWAY_CHAUFFEUR`, `AUTOMATED_MOTORWAY_CHAUFFEUR`, `LOW_SPEED_AUTOMATED_DRIVING`, `REMOTE_DRIVER`, `AUTOMATIC_EMERGENCY_BRAKING`, `MINIMAL_RISK_MANEUVER_L3`, `MINIMAL_RISK_MANEUVER_L4`, `ODD_AWARENESS_AND_BOUNDARY_DETECTION_L3/L4`, `CURVE_SPEED_WARNING`, `INTELLIGENT_SPEED_ASSISTANCE`, `LOCAL_HAZARD_WARNING`, `TRAFFIC_SIGN_RECOGNITION`, `VULNERABLE_ROAD_USER_DETECTION`, `ASSISTED_PARKING`, `AUTOMATED_PARKING_ASSIST`, `AUTOMATED_VALET_PARKING`, `AUTOMATED_VALET_DRIVING`. Predefined `DrivingAutomationReason` constants include `ODD_REASON_NOT_DEFINED`, `ODD_REASON_LEGAL_RESTRICTION`, `ODD_REASON_MANAGEMENT_SYSTEM_LIMITATION`, `ODD_REASON_REVERSIBLE_LANE`, `ODD_REASON_ROADWORKS`, `ODD_REASON_SOURCE_DATA_RELIABILITY`, `ODD_REASON_NO_PHYSICAL_SEPARATION`, `ODD_REASON_TEMPORARY_RESTRICTION`. `DrivingAutomationSystemConstraints` carries optional speed / vehicle / weather limits. `DrivingAutomationTraceabilityId` ties an attribute to an upstream regulatory source for audit.

## Traffic module

Traffic information is real-time / dynamic (in contrast to characteristics, which is durable).

### Attribute types

`TrafficTransitionAttributeType` ∈ {`CURRENT_ROAD_CONDITION`}.

`TrafficRoadRangeAttributeType` / `TrafficLaneRangeAttributeType` / `TrafficDisplayLineRangeAttributeType` ∈ {`TRAFFIC_EVENT`, `CURRENT_ROAD_CONDITION`, `PARKING_AVAILABILITY`}.

### Types

- `TrafficEvent` — `TrafficEventReason`, expected duration in seconds, plus `TrafficEventAdvice` and globally-unique `TrafficEventId` / `TrafficEventUuid` / `TrafficEventIdString` properties.
- `TrafficEventReason` is a large enum covering causes such as `TRAFFIC_CONGESTION`, `ACCIDENT`, `ROADWORKS`, `NARROW_LANES`, `IMPASSIBILITY`, `SLIPPERY_ROAD`, `AQUAPLANING`, `FIRE`, `HAZARDOUS_DRIVING_CONDITIONS`, `OBJECTS_ON_THE_ROAD`, `ANIMALS_ON_ROADWAY`, `PEOPLE_ON_ROADWAY`, `BROKEN_DOWN_VEHICLES`, `VEHICLE_ON_WRONG_CARRIAGE_WAY_GHOSTDRIVER`, `RESCUE_RECOVERY_IN_PROGRESS`, `REGULATORY_MEASURE`, `EXTREME_WEATHER_CONDITIONS`, `VISIBILITY_REDUCED`, `PRECIPITATION`, `RECKLESS_PERSONS`, `OVERHEIGHT_WARNING_SYSTEM_TRIGGERED`, `TRAFFIC_REGULATIONS_CHANGED`, `MAJOR_EVENT`, `SERVICE_NOT_OPERATING`, `SERVICE_NOT_USABLE`, `SLOW_MOVING_VEHICLES`, `DANGEROUS_END_OF_QUEUE`, `RISK_OF_FIRE`, `TIME_DELAY`, `POLICE_CHECKPOINT`, `MALFUNCTIONING_ROADSIDE_EQUIPMENT`, `SERIOUS_ACCIDENT`, `EARLIER_ACCIDENT`, `ACCIDENT_REPORTED`, `ACCIDENT_INVESTIGATION_WORK`, `MULTI_VEHICLE_ACCIDENT`, `ACCIDENT_INVOLVING_LORRY`, `LONG_TERM_ROADWORKS`, `CONSTRUCTION_WORK`, `BRIDGE_MAINTENANCE_WORK`, `RESURFACING_WORK`, `MAJOR_ROADWORKS`, `ROADWORKS_DURING_NIGHT`, `ROADWORKS_SINGLE_LINE_TRAFFIC_ALTERNATE_DIRECTIONS`, `FLOODING`, `SNOW_ON_ROAD`, `ICE_ON_ROAD`, `BLACK_ICE_ON_ROAD`, `GRASS_FIRE`, `FOREST_FIRE`, `OVERTURNED_VEHICLE`, `BROKEN_DOWN_LORRY`, `VEHICLE_SPUN_AROUND`, `VEHICLE_ON_FIRE`, `GUSTY_WINDS`, `STRONG_WINDS`, `THUNDERSTORM`, `VISIBILITY_REDUCED_BY_FOG`, `VISIBILITY_REDUCED_BY_LOW_SUN_GLARE`, `SNOW`, `RAIN`, `HAIL`, `SPORTS_EVENT`, `TRAFFIC_CONTROL_SIGNALS_NOT_WORKING`, `TRAFFIC_CONTROL_SIGNALS_WORKING_INCORRECTLY`, `CLOSURE`, `UNKNOWN`.
- `TrafficEventAdvice` ∈ {`GIVE_WAY_TO_VEHICLE_FROM_BEHIND` (vehicles requested to form an emergency corridor), …}.
- `TrafficFlow` (deprecated) ∈ {`JAM`, `QUEUEING_TRAFFIC`, `SLOW_TRAFFIC`, `TRAFFIC_LIGHTER_THAN_NORMAL`, `FREE_FLOW`, `HEAVY_TRAFFIC`, `TRAFFIC_HEAVIER_THAN_NORMAL`, `TRAFFIC_BUILDING_UP`}.
- `TrafficFlow2` (current) ∈ {`UNKNOWN`, `FREE_TRAFFIC`, `HEAVY_TRAFFIC`, `SLOW_TRAFFIC`, `QUEUING_TRAFFIC`, `STATIONARY_TRAFFIC`, `NO_TRAFFIC_FLOW`}.
- `TrafficFlowTendency` ∈ {`UNKNOWN`, `CONSTANT`, `RAPIDLY_INCREASING`, `RAPIDLY_DECREASING`, `MODERATELY_INCREASING`, `MODERATELY_DECREASING`, `SLIGHTLY_INCREASING`, `SLIGHTLY_DECREASING`} — direction-of-change indicator paired with a `TrafficFlow2` value.
- `CurrentRoadCondition` (subtype `Flag`) — flag carrying *that* a current road condition exists; the actual condition (weather / surface / visibility) is provided through the attribute's condition list using `WeatherCondition`.
- `ParkingAvailability` (subtype `bool`) — `true` if on-street parking is available on the road / lane side, `false` if all spots are occupied.
- `TrafficEventId` (`varuint32`), `TrafficEventUuid` (RFC 4122), `TrafficEventIdString` — three identifier shapes for cross-tile / cross-feed event correlation.

## Routing and Routing-Data modules

The Routing module describes **calculated routes** and the guidance instructions delivered along them. The Routing-Data module supplies **routing-relevant attributes** that decorate roads / lanes prior to route calculation.

### Routing module — main structures (`routing.route`)

- `Route` — `length` (cm), `travelTime` (s including delays), `routePath: RoadLocationPath`, per-route-point `RoutePoint routePointTypes[]`, `numRouteSegments`, `RouteSegment segments[]`, optional `RouteSegmentConsumption vehicleConsumption[]`, optional `GuidanceInstructions guidance`, optional `RouteGeometry geometries[]` (multi-scale display geometries).
- `RoutePoint` — `RoutePointType` plus optional `WaypointType` if the point also is a waypoint. `RoutePointType` enumerates decision-point classifications.
- `Waypoint` — selected by the driver; carries arrival / departure time.
- `RouteOptions` (and `RouteOptionType` enum) — preferences for route calculation (avoid tolls, prefer scenic, etc.).
- `RouteSegment` / `RouteSegmentDetails` choice / `RouteSegmentType` / `RouteSegmentConsumption` (with `Pollution`).
- `RouteType` — overall type classification.
- `DriverProfile` — preferences captured for the routing service.
- `DelayInformation` + `DelayReasonType` (analogous to traffic events but in route output).
- `GuidanceCode` + `ExtGuidanceCode` + a long list of `Constant`s for extended guidance codes (e.g. `LEFT_END`, `RIGHT_END`, `LEFT_SLIP`, `RIGHT_SLIP`, `KEEP_LEFT_ENTER_MOTORWAY`, `KEEP_RIGHT_ENTER_MOTORWAY`, `LEFT_ENTER_MOTORWAY`, `RIGHT_ENTER_MOTORWAY`, `SLIGHT_LEFT_ENTER_MOTORWAY`, `SLIGHT_RIGHT_ENTER_MOTORWAY`, `SHARP_LEFT_ENTER_MOTORWAY`, `SHARP_RIGHT_ENTER_MOTORWAY`, `UTURN_LEFT_EXPLICIT`, `UTURN_RIGHT_EXPLICIT`, `HOOK_TURN_RIGHT`, `TURN_LEFT_SERVICE_ROAD_RIGHT`, `TURN_LEFT_SERVICE_ROAD_LEFT`, `TURN_RIGHT_SERVICE_ROAD_LEFT`, `TURN_RIGHT_SERVICE_ROAD_RIGHT`, `SERVICE_ROAD_ENTER_LEFT/RIGHT`, `SERVICE_ROAD_LEAVE_LEFT/RIGHT`, `SERVICE_ROAD_BEGIN_LEFT/RIGHT`, `SERVICE_ROAD_END_LEFT/RIGHT`, `UNDERPASS_LEFT/RIGHT`, `OVERPASS_LEFT/RIGHT`, `ROUNDABOUT_EXIT_LEFT/RIGHT`, `ROUNDABOUT_STRAIGHT`, `ROUNDABOUT_REVERSED_*`, `ENTER_TUNNEL`, `LEAVE_TUNNEL`, `STRAIGHT_ONTO_MOTORWAY`, `STRAIGHT_END_MOTORWAY`, `PASS_TOLL_STATION`, `LANE_MERGE_LEFT/RIGHT/LEFT_RIGHT`, `ARRIVE_LEFT/RIGHT`, `ARRIVE_WAYPOINT(_LEFT/_RIGHT)`, `GENERAL_INFORMATION`, `TRIFURCATION_LEFT/MIDDLE/RIGHT(_UP/_DOWN)`).
- `RangeProjectionType` bitmask — for projecting attribute ranges to a route.
- `PluralJunction` enum ∈ {`INTERSECTION_INTERNAL`, `MANEUVER`, `INDESCRIBABLE`} — describes complex interconnected junctions.
- `SpecialTransitionCode` ∈ {`BEAR`, `BEAR_AT_EXIT`, `BEAR_STRAIGHT`, `ALONG_MAIN_ROAD`, …} — special maneuver codes assigned at transitions.

A route point is a decision point on the route path; each point optionally carries a waypoint type to mark `Origin` / `Via` / `Destination`:

![Route points and waypoint types](_sources/nds/routing/types_files/route_point_types%281%29.png)

A route segment can carry detailed attributes (delay, traffic enforcement camera, tunnel, automated-driving level) by specifying a range on the route path with offsets at the segment endpoints:

![Route segments along the route path](_sources/nds/routing/route_files/route_segments_example%281%29.png)

### Routing-data attributes

`RoutingRoadRangeAttributeType` ∈ {`PLURAL_JUNCTION`, `CONSUMPTION_UP_EXCESS_SLOPE`, `CONSUMPTION_DOWN_EXCESS_SLOPE`, `CONSUMPTION_SPEED_VARIATION`, `CONSUMPTION_SPEED_DEPENDENCY`, `CONSUMPTION_AVERAGE_SLOPE`, `TOURIST_ROUTE_TYPE`, `NUM_TOLL_GATES`, `NUM_TRAFFIC_LIGHTS`, `NUM_GIVE_RIGHT_OF_WAY`, `NUM_SPEED_CAMERAS`, `NUM_SPEED_ZONES`, `NUM_RAILWAY_CROSSINGS`, `NUM_STATIONS`, `SPEED_PROFILES_WEEK`, `SPEED_PROFILES_DAYS`, `NUM_NORMAL_LANES`, `NUM_ENTRY_EXIT_LANES`}.

`RoutingRoadTransitionAttributeType` ∈ {`SPECIAL_TRANSITION_CODE`, `CONSUMPTION_SPEED_VARIATION`, `TRANSITION_DURATION`}.

`RoutingLaneRangeAttributeType` mirrors road range minus lane-counts.

`RoutingLaneTransitionAttributeType` ∈ {`SPECIAL_TRANSITION_CODE`, `CONSUMPTION_SPEED_VARIATION`, `TRANSITION_DURATION`, `TRANSITION_ANGLE`}. Transition angles describe the angle between the start of the first lane and the end of the last lane of an intersection lane group; only stored for those transitions where it differs from the default.

`TouristRouteType` ∈ {`SCENIC`, `NATIONAL`, `REGIONAL`, `NATURAL`, `CULTURAL_HISTORIC`} — used for the `TOURIST_ROUTE_TYPE` attribute.

`PluralJunction` (in `routingdata.types`) ∈ {`INTERSECTION_INTERNAL`, `MANEUVER`, `INDESCRIBABLE`, `MAGIC_ROUNDABOUT`}.

`SpecialTransitionCode` ∈ {`BEAR`, `BEAR_AT_EXIT`, `BEAR_STRAIGHT`, `ALONG_MAIN_ROAD`, `NO_ADVICE`}.

**Eco routing**: rules require eco attributes to depend on infrastructure only (not vehicle-specific). Consumption Speed Curve (CSC) is one of the eco-routing primitives the module documents.

**Speed profiles**: `SPEED_PROFILES_WEEK` / `SPEED_PROFILES_DAYS` carry time-of-day-dependent driving speeds for use by route calculation. Per-week and per-day variants.

`PluralJunction` example — a complex interchange. The small blue road inside the diamond is `INTERSECTION_INTERNAL` (an internal road of the junction that should not generate a maneuver instruction), while the connecting orange ramps are `MANEUVER` roads (meaningful guidance points):

![Plural junction — INTERSECTION_INTERNAL vs MANEUVER](_sources/nds/routingdata/types_files/intersection_internal_and_maneuver%281%29.png)

Magic-roundabout topology — a ring of small roundabouts connected by `MAGIC_ROUNDABOUT`-classified roads, with `INTERSECTION_INTERNAL` markers inside each small roundabout:

![Magic roundabout — plural junction](_sources/nds/routingdata/types_files/magic_roundabout%281%29.png)

`SpecialTransitionCode.BEAR` example — a slight-bear maneuver that should not be announced as a turn:

![Special transition code example](_sources/nds/routingdata/types_files/special_transition_code_example%281%29.png)

## Drive-Path module

Drive paths are distinct from roads / lanes: they describe **planned vehicle paths** (typically derived from fleet data) that an autonomous-driving function may follow. A drive path has its own ID space and geometry, and can be related to ranges on roads or lanes via attribute maps.

A two-lane bidirectional road carries two separate drive paths (one per direction of travel) — the road's center-line geometry is unrelated to the drive-path geometries:

![Drive paths on a curved road](_sources/nds/drivepath/_root_files/drive_path_curvature.png)

`DrivePathRangeAttributeType` ∈ {`AVERAGE_SPEED`, `GLOBAL_SOURCE_ID`, `CONDITIONAL_USAGE`, `CONFIDENCE`, `DRIVING_SPEED`, `DRIVING_SPEED_PATH`, `DRIVE_PATH_CURVATURE`}.

A `CONFIDENCE` attribute (drive-path-specific 0–100%) cannot be combined with the Core `ATTRIBUTE_CONFIDENCE` property and must be assigned to the complete drive path.

Relations: `DrivePathRoadRangeRelationType.DRIVE_PATH` and `DrivePathLaneRangeRelationType.DRIVE_PATH` link a drive-path ID to a range on a road / lane. `DrivePathValidityType` ∈ {`COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`}.

#### Drive-path geometry / validity references

- `DrivePathId` (Var4ByteId) — tile-unique drive-path identifier.
- `DrivePathRangeValidity` + `DrivePathRangeChoice`, `DrivePathPositionValidity` + `DrivePathPositionChoice` — validity wrappers that mirror the road-reference / lane-reference pattern.
- Position / range subtypes: `DrivePathGeometryPosition`, `DrivePathGeometryRange`, `DrivePathGeometryOffsetPosition`, `DrivePathGeometryOffsetRange`, `DrivePathPercentagePosition`, `DrivePathPercentageRange`, `PercentageIndication`.

#### Drive-path payload structures

- **Driving speed** (used for the `DRIVING_SPEED` and `DRIVING_SPEED_PATH` attributes) — `DrivingSpeedPath`, `DrivingSpeedDrivePath`, `DrivingSpeedPointList { DrivingSpeedPoint points[]; }`. A `DrivingSpeedPoint` pairs a position on the drive path with a target driving speed.
- **Curvature** (`DRIVE_PATH_CURVATURE`, ADASIS v2 compatible) — `DrivePathCurvaturePoint`, `DrivePathCurvaturePointList`, `DrivePathCurvature` subtype encoded the same way as the `Curvature` subtype in `adas.types`.
- **Other subtypes** — `StoppingLocation` (flag for "vehicles stop here"), `ConditionalUsage` (flag for "use only under conditions in attribute conditions list"), `DrivePathConfidence` (uint8 0–100).

## POI module

A POI is a point feature attached to the road network. POIs are organized into categories and have relations to other POIs (parent / child) and to map features (entry / exit / arrival).

### Core POI structure (`poi.poi`)

`Poi` — `PoiId poiId`, `Position2D(0) position` (full resolution), `PoiCategoryId categoryIdList[]` (one POI can belong to multiple categories), optional `PoiIconSetReference`, optional `BrandIconSetReference`, optional `PoiRelation relatedChildren[]`, optional `PoiRelation relatedParents[]`.

POI **names** are not stored on the POI itself — they live in the `name.layer.PoiNameLayer` of the Name module. POI **attributes** (opening hours, fuel type, …) live in the `poi.layer.PoiAttributeLayer`.

### POI relations to features

Subtypes of `PoiReference`: `PoiEntranceReference`, `PoiExitReference`, `PoiEntranceAndExitReference`. These let a road / lane / display feature carry a "this is the entrance/exit/both of POI X" relation.

Relation type enums: `PoiRoadPositionRelationType`, `PoiLanePositionRelationType` ∈ {`ENTRY`, `EXIT`, `ENTRY_AND_EXIT`}; `PoiDisplayAreaRelationType`, `PoiDisplayMesh3DRelationType` ∈ {`COMPLETE` (the area / mesh *is* the POI), `ENTRY`, `EXIT`, `ENTRY_AND_EXIT`}.

### POI types and categories (`poi.types`)

- `PoiCategoryId` and `NameStringCollection` for category names; `NameStringRelationType` & `NameStringUsageType` for spelled / phonetic / alternate variants.
- **Access points** — sub-features of a POI describing how to enter it. `AccessPointType` (e.g. main entrance, side, drive-through), `AccessPointDetails`, `AccessPointMethod` (walking, driving, both), `AccessPointLevel` (floor for multi-level POIs). `LogicalAccessPointType` covers software-defined entry points (e.g. drop-off zones).

Logical access points — virtual access points placed away from the parent POI to anchor "approach this exit" guidance. LAP 1 below the highway off-ramp serves both a parking area and a fuel station; LAP 2 anchors a restaurant nearby:

![Logical access points serving multiple POIs](_sources/nds/poi/types_files/poi_logical_access_points%281%29.png)
- **Activation points** — positions along a road where the navigation should announce a POI.
- **Guidance points** — positions where guidance instructions reference a POI as a landmark.
- **Icon types**: `PoiIconSetReference`, `CategoryIconSetReference`, `BrandIconSetReference`, `PoiAttributeIconSetReference`.
- **Price / payment**: `AcceptedPaymentMethods`, `PaymentMethod`, `ServiceFee`, `PriceRange` (price-level enum).
- **Transport**: `AirportEntranceType`, `AirportServiceAvailability` bitmask, `DepartureArrivalService`, `TransitType`.
- **Vehicle services**: `AdBlueAvailability` bitmask, `HydrogenPressureAvailability` enum, `CarDealerType`.
- **EV charging** — `EvChargingStationDetails`, `EvConnectorConfiguration`, `EvTerminal`, `EvTerminalCapabilities` bitmask, `EvCharger`, `EvChargingAvailability`, `EvChargingStatus`, `EvCommunicationStandard`, `EvConnectorType`, `EvChargingStationId`, `EvseId`/`EvseIdFormat`, `EvChargePointOperator`, `EvSupportedEmSp`, `EvChargingWhenClosed`, `EvEnergyMix`, `EvEnergySource`, `EvEnergySourceType`. `EvFreeCharging` and `EvFreeParking` are flag subtypes.

EV charging-station component model — an EV charging station POI contains terminals (parking-spot-sized units), each terminal has chargers, and connectors are physical plug interfaces between chargers and vehicles:

![EV charging station components](_sources/nds/poi/types_files/ev_charging_station_components.png)
- **Gastronomy / accommodation** — `RestAreaServiceAvailability` bitmask, `Facilities` bitmask, `AvailableSportiveActivities`, `FloorNumber`, `NumberOfRoomsEnSuite`, `FoodType`, `DietAvailability` bitmask, `Cuisine` enum.
- **Other**: `StarRating`, `ParkingFacilitiesSizeClass`, `ParkingFacilitiesSize`, `NumFreeParkingSpots`, `AccessibilityAids` bitmask, `PlaceOfWorshipType`, `AvailabilityUrl`, `MultimediaResourceReference`, `Open24Hrs`, `OpeningHrs`, `InVicinity`, `PrivateAccess`, `NationalImportance`, `MajorImportance`, `RestaurantFacilitiesAvailable`, `ImportanceLevel`, `AirportMilitary`, `ParkAndRideFacility`, `RelevanceRadius`.

#### POI enum bodies

- `PoiRelationType` ∈ {`PART` (this POI is a part of the related POI), `ACCESS` (related POI is the access point), `ACTIVATION` (related POI is the activation point), `LOGICAL_ACCESS`, `GUIDANCE_POINT`, `CONNECTED`, `PREFERRED`}.
- `AccessPointType` ∈ {`ENTRY`, `EXIT`, `BOTH`}.
- `AccessPointMethod` ∈ {`STAIRS`, `ESCALATOR`, `ELEVATOR`}.
- `AccessPointLevel` ∈ {`ABOVE_STREET_LEVEL`, `BELOW_STREET_LEVEL`, `AT_STREET_LEVEL`}.
- `LogicalAccessPointType` ∈ {`SERVICE`, `CONTROLLED_ACCESS_EXIT`, `SERVICE_AREA`, `PARKING_AREA`, `SMART_IC`}.
- `NameStringUsageType` ∈ {`DEFAULT_OFFICIAL_NAME`, `OFFICIAL_NAME`, `PREFERRED_ALTERNATE_NAME`, `ALTERNATE_NAME`} — used for category names. `NameStringRelationType` covers `SYNONYM`, `TRANSLITERATION`, `EXONYM`, `ALTERNATE_SPELLING`, `ABBREVIATION`, `BASE_NAME`, `FIRST_LETTER_INPUT`.
- `PriceRange` ∈ {`MODERATE`, `REGULAR`, `EXPENSIVE`}.
- `AirportEntranceType` ∈ {`MAIN`, `TERMINAL`, `BOTH`}.
- `AirportServiceAvailability` (bitmask) ∈ {`COMMERCIAL`, `GENERAL_AVIATION`, `DOMESTIC_FLIGHTS`, `INTERNATIONAL_FLIGHTS`}.
- `DepartureArrivalService` ∈ {`DEPARTURE`, `ARRIVAL`}.
- `TransitType` ∈ {`BUS`, `RAIL`, `BOTH`}.
- `AdBlueAvailability` (bitmask) ∈ {`VIA_CAN`, `VIA_PUMP`}.
- `HydrogenPressureAvailability` (multi-value enum covering 350 bar / 700 bar / `BOTH`).
- `CarDealerType` ∈ {`SALES_FACILITY`, `REPAIR_FACILITY`, `BOTH`}.
- `StarRating` ∈ {`RATING_1_STAR`, `RATING_2_STAR`, `RATING_3_STAR`, `RATING_4_STAR`, `RATING_5_STAR`, …}.
- `ParkingFacilitiesSizeClass` ∈ {`NONE`, `UNKNOWN`, plus tiered size classes}.
- `AccessibilityAids` (bitmask) ∈ {`AIDS_FOR_DISABLED`, `AIDS_FOR_WHEELCHAIR`, `AIDS_FOR_HEARING`, `AIDS_FOR_VISION`, `AIDS_FOR_WALK`, `AIDS_FOR_NON_SWIMMER`}.
- `PlaceOfWorshipType` ∈ {`OTHER`, `SYNAGOGUE`, `CHURCH`, `MOSQUE`, `TEMPLE`, `MONASTERY`}.
- `RestAreaServiceAvailability` (bitmask, deprecated — superseded by `Facilities`) ∈ {`REST_ROOM`, `PARKING`, `MOTORWAY_SERVICE`, `OTHER_SERVICE`}.
- `Facilities` (bitmask) ∈ {`ATM`, `CAMPING_AREA`, `CARAVAN_PARK`, `CAR_WASH`, `CHEMICAL_TOILET_DISPOSAL`, `DRINKING_WATER`, `DUMP_STATION`, `EMERGENCY_PHONE`, `EV_CHARGING_STATION`, `FIRE_PIT`, `FIRST_AID`, `HAZMAT_ALLOWED`, `HOTEL_OR_MOTEL`, `KIOSK`, `LAUNDRY`, `PARKING`, `PETROL_STATION`, `PICNIC_AREA`, `PLACE_OF_WORSHIP`, `PLAYGROUND`, `PUBLIC_PHONE`, `REFRESHMENTS`, `REFRIGERATED_VEHICLE_POWER_SUPPLY`, `REPAIR_FACILITY`, `RESERVABLE_TRUCK_STOP`, `RESTAURANT`, `SECURED_TRUCK_STOP`, `SHOWERS`, `TRUCK_WASH`, `PUBLIC_RESTROOM`, `WHEELCHAIR_ACCESS`, `ACCESSIBLE_PUBLIC_RESTROOM`, `WASTE_DISPOSAL`, `WIFI`}.
- `DietAvailability` (bitmask) ∈ {`PESCETARIAN`, `VEGETARIAN`, `LACTO_VEGETARIAN`, `OVO_VEGETARIAN`, `VEGAN`, `FRUITARIAN`, `RAW`, `GLUTEN_FREE`, `DAIRY_FREE`, `LACTOSE_FREE`, `DIABETES`, `HALAL`, `KOSHER`}.
- `Cuisine` — large enum (~80 members) including `OTHER`, `CUSTOM`, `AFGHAN`, `AFRICAN`, `AMERICAN`, `ARAB`, `ARGENTINIAN`, `ASIAN`, `AUSTRALIAN`, `BAIANA`, `BALKAN`, `BASQUE`, `BELARUSIAN`, `BOLIVIAN`, `BRAZILIAN`, `CANTONESE`, `CARIBBEAN`, `CHINESE`, `CROATIAN`, `CZECH`, `DANISH`, `FILIPINO`, `FRENCH`, `GAUCHO`, `GEORGIAN`, `GERMAN`, `GREEK`, `HAWAIIAN`, `HUNGARIAN`, `INDIAN`, `INDONESIAN`, `INTERNATIONAL`, `IRANIAN`, `ITALIAN`, `JAPANESE`, `JEWISH`, `KOREAN`, `LATIN_AMERICAN`, `LEBANESE`, `MALAYSIAN`, `MEDITERRANEAN`, `MEXICAN`, `MIDDLE_EASTERN`, `PERUVIAN`, `POLISH`, `PORTUGUESE`, `RUSSIAN`, `SCANDINAVIAN`, `SOUTH_AMERICAN`, `SPANISH`, `THAI`, `TURKISH`, `VEGAN`, `VIETNAMESE`, etc.

#### EV charging station — full enums

- `EvChargingStatus` ∈ {`AVAILABLE`, `OCCUPIED`, `RESERVED`, `OUT_OF_SERVICE`, `PLUGGED_IN`, `CHARGING`, `SUSPENDED_EV`, `SUSPENDED_EVSE`, `FINISHING`, `REMOVED`, `PLANNED`, `BLOCKED`}.
- `EvCommunicationStandard` covers GB/T-27930 (China) variants and the OCPP / ISO 15118 family used in Europe / North America.
- `EvConnectorType` ∈ {`SMALL_PADDLE_INDUCTIVE`, `LARGE_PADDLE_INDUCTIVE`, `AVCON`, `TESLA`, `TEPCO`, `HOUSEHOLD`, `BETTER_PLACE`, `MARECHAL`, `DC_CHADEMO`, `DC_COMBO`, `AC_SLOW`, `DOMESTIC_D` … `DOMESTIC_M` (national variants D/E/F/EF/G/H/I_ASNZ/I_CPCS/I_IRAM/K/K_TH/L/M/IEC), `TESLA_HIGH`, `TESLA_UNI`, `TESLA_SPARE`, `UNSPECIFIED`}.
- `EvTerminalCapabilities` (bitmask) ∈ {`CHIP_CARD_SUPPORT`, `CONTACTLESS_CARD_SUPPORT`, `CREDIT_CARD_PAYABLE`, `DEBIT_CARD_PAYABLE`, `REMOTE_START_STOP`, `RFID_READER_SUPPORT`, `RESERVABLE`, `UNLOCK_CAPABILITY`}.
- `EvseIdFormat` ∈ {`CHADEMO`, `CUSTOM`, plus IEC / DIN variants}.
- `EvEnergySourceType` ∈ {`NUCLEAR`, `GENERAL_FOSSIL`, `COAL`, `OIL`, `GAS`, `GENERAL_RENEWABLE`, `SOLAR`, `WIND`, `HYDROELECTRIC`}.
- `EvChargingStationDetails`, `EvConnectorConfiguration`, `EvTerminal`, `EvCharger`, `EvChargingAvailability`, `EvseId`, `EvSupportedEmSp`, `EvEnergyMix`, `EvEnergySource` are the carrier structures composing a charging-station POI's full description.

### POI attributes (`poi.attributes`)

`PoiAttributeType` (varuint16) — descriptive attributes for a POI:

`OPEN_24_HRS`, `ACCEPTED_PAYMENT_METHODS`, `ACCESS_POINT_TYPE`, `AIRPORT_CODE`, `BRAND_NAME`, `EV_CHARGING_DETAILS`, `EV_CHARGING_PAYMENT_METHODS`, `EV_ENERGY_PROVIDER`, `EV_FREE_CHARGING`, `EV_FREE_PARKING`, `EV_CHARGING_AVAILABILITY`, `OPENING_HRS`, `EMAIL`, `PHONE_NUMBER`, `STAR_RATING`, `FUEL_TYPE`, `LOGICAL_ACCESS_POINT_TYPE`, `WEBSITE`, `IN_VICINITY`, `AIRPORT_ENTRANCE_TYPE`, `FOOD_TYPE`, `MULTIMEDIA`, `PRIVATE_ACCESS`, `NATIONAL_IMPORTANCE`, `PARKING_FACILITIES_SIZE_CLASS`, `PARKING_FACILITIES_SIZE`, `NUM_FREE_PARKING_SPOTS`, `ACCESSIBILITY_AIDS`, `RESTAURANT_FACILITIES_AVAILABLE`, `DEPARTURE_ARRIVAL_SERVICE`, `PRICE_RANGE`, `SHORT_DESCRIPTION`, `LONG_DESCRIPTION`, `FLOOR_NUMBER`, `NUMBER_OF_ROOMS_EN_SUITE`, `PLACE_OF_WORSHIP_TYPE`, `AVAILABLE_SPORTIVE_ACTIVITIES`, `SERVICE_FEE`, `CAR_DEALER_TYPE`, `MAJOR_IMPORTANCE`, `AIRPORT_SERVICE_AVAILABILITY`, `AIRPORT_MILITARY`, `TRANSIT_TYPE`, `ACCESS_POINT_DETAILS`, `PARK_AND_RIDE_FACILITY`, `ADBLUE_AVAILABILITY`, `HYDROGEN_PRESSURE_AVAILABILITY`, `AVAILABILITY_URL`, `RELEVANCE_RADIUS`, `GLOBAL_SOURCE_ID`, `ISO_DETAILS`, `FACILITIES`, `EV_CHARGE_POINT_OPERATOR`, `EV_SUPPORTED_EMSP`, `EV_CHARGING_WHEN_CLOSED`, `IMPORTANCE_LEVEL`, `EV_ENERGY_MIX`.

POI attribute properties (`poi.properties`) include core properties plus POI-specific properties such as alternate-name relations.

## Search module

The Search module defines **RPC interfaces** for text-based geographic search and geocoding. It does not define new feature types. Two service constants:

- `SEARCH_SERVICE = "search.services.SearchService"`.
- `GEOCODING_SERVICE = "search.services.GeocodingService"`.

A search request supports the following degrees of freedom:

- Search string (textual input).
- Centroid + radius for location-bounded search.
- Maximum response count (top-K hits).
- Result order: server-defined / distance-based / lexical match / travel-distance.

A search response can return:

- Completion suggestions (postfix strings, possibly fuzzy-matched).
- Next-valid-character list (characters that may continue the search input given the server's database).
- Ranked matches: an ordered list of result objects with a position and an external component specific to the result type (POI, Name, Road, …).

A client may invoke a "supported search configuration" request beforehand to discover which DOFs the server implements.

### `search.types`

- `SearchResult` — a ranked match: `{ position, SearchResultType type, external content reference, optional matched text ranges }`.
- `SearchResultType` ∈ {`ADDRESS`, `ADDRESS_COUNTRY`, `ADDRESS_PLACE`, `ADDRESS_ROAD`, `ADDRESS_INTERSECTION`, `POI`}.
- `TextRange { CharacterIndex begin; CharacterIndex end; }` — used to highlight which characters in a result string matched the input query.
- `CharacterIndex` (subtype) — UTF-16 code-unit index into a search string.
- `Suggestions` — list of completion strings.
- `NextValidCharacterList` — set of next valid characters that the server can support given the current input prefix.
- `ResultOrder` (bitmask) ∈ {`GENERAL` (server default), `DISTANCE` (Euclidean), `TRAVEL_DISTANCE` (network), `TERM_RELEVANCE` (lexical match)} — the client requests one or more, the server commits to one.

## Signs module

Provides a sign-code catalog used by other modules (especially Rules, via the `WARNING_SIGN` and `MOVABLE_WARNING_SIGN` attributes). The module declares no feature / attribute primitives of its own.

### `WarningSign` enum (~234 members)

The `WarningSign` enum is a flat catalog. Members are grouped here by topic for readability — there are no sub-enums in the schema:

**Generic hazards / road-works / weather**

`GENERAL_HAZARD`, `PASS_LEFT_OR_RIGHT_OF_OBSTACLE`, `PASS_LEFT_OF_OBSTACLE`, `PASS_RIGHT_OF_OBSTACLE`, `ROAD_WORKS`, `FOG_AREA`, `ICY_ROAD`, `WIND`, `ROAD_FLOODS`, `SLIPPERY_ROAD`, `UNEVEN_ROAD`, `BUMP`, `DIP`, `SOFT_SHOULDER`, `GRAVEL`, `FALLING_ROCKS`, `FALLING_ROCKS_ON_THE_LEFT`, `FALLING_ROCKS_ON_THE_RIGHT`, `STEEP_DROP_ON_LEFT`, `STEEP_DROP_ON_RIGHT`, `EMBANKMENT`, `EMBANKMENT_ON_THE_RIGHT`, `EMBANKMENT_ON_THE_LEFT`, `HILL`, `STEEP_INCLINE`, `STEEP_DECLINE`, `TRUCK_ROLLOVER`, `RISK_OF_GROUNDING`, `HUMPBACK_BRIDGE`, `NARROW_BRIDGE`, `OVERPASS_AHEAD`, `TUNNEL`, `TUNNEL_END`, `MOVABLE_BRIDGE`, `WATERCOURSE`, `FERRY_TERMINAL`.

**Curves**

`CURVE_RIGHT`, `CURVE_LEFT`, `CURVE_RIGHT_THEN_LEFT`, `CURVE_LEFT_THEN_RIGHT`, `CURVY_ROAD`, `CURVY_ROAD_LEFT`, `CURVY_ROAD_RIGHT`, `REVERSE_BENDS`, `HAIRPIN_LEFT`, `HAIRPIN_RIGHT`, `DOUBLE_HAIRPIN_CURVE`, `TRIPLE_HAIRPIN_CURVE`, `CHEVRON_LEFT`, `CHEVRON_RIGHT`.

**Intersection geometry**

`INTERSECTION`, `DANGEROUS_INTERSECTION`, `INTERSECTION_T_RIGHT`, `INTERSECTION_T_LEFT`, `INTERSECTION_T_LEFT_RIGHT`, `INTERSECTION_Y`, `CROSSING_WITH_PRIORITY_OVER_MINOR_ROAD`, `CROSSING_WITH_PRIORITY_TO_THE_RIGHT`, `CROSSING_WITH_PRIORITY_TO_THE_LEFT`, `BRANCH_TO_THE_RIGHT`, `BRANCH_TO_THE_LEFT`, `INTERSECTION_SPLIT_RIGHT`, `INTERSECTION_SPLIT_LEFT`, `MERGE_AHEAD_FROM_LEFT`, `MERGE_AHEAD_FROM_RIGHT`, `MERGE_AHEAD_ONTO_PRIORITY`, `ROUNDABOUT_AHEAD`, `ROUNDABOUT`.

**Lane structure**

`CARRIAGEWAY_NARROWS`, `CARRIAGEWAY_NARROWS_RIGHT`, `CARRIAGEWAY_NARROWS_LEFT`, `LANE_MERGE_FROM_RIGHT`, `LANE_MERGE_FROM_LEFT`, `LANE_MERGE_CENTER`, `LANE_SPLIT_TO_LEFT`, `LANE_SPLIT_TO_RIGHT`, `LANE_ADDITIONAL_FROM_LEFT`, `LANE_ADDITIONAL_FROM_RIGHT`, `LANE_ADDITIONAL_TO_LEFT`, `LANE_ADDITIONAL_TO_RIGHT`, `SHOULDER_MERGE`, `LANE_USED_IN_BOTH_DIRECTIONS`, `TWO_WAY_TRAFFIC`, `ONEWAY`.

**Vulnerable road users / animals**

`PEDESTRIANS`, `PEDESTRIAN_CROSSING`, `CHILDREN`, `SCHOOL_ZONE`, `SCHOOL_ZONE_END`, `CYCLISTS`, `BICYCLE_PATH`, `BICYCLE_PATH_END`, `BICYCLE_ZONE`, `BICYCLE_ZONE_END`, `BICYCLE_STREET`, `BICYCLE_STREET_END`, `CATTLE`, `ANIMALS`, `AIR_TRAFFIC`.

**Crossings (rail / tram)**

`RAILROAD_CROSSING`, `RAILROAD_CROSSING_WITH_GATES`, `RAILROAD_CROSSING_WITHOUT_GATES`, `TRAMWAY_CROSSING`, `TRAM_LANE`, `TRAM_LANE_END`.

**Right-of-way / priority**

`YIELD`, `STOP`, `PRIORITY_ROAD`, `PRIORITY_ROAD_END`, `PROTECTED_PASSING`, `PROTECTED_PASSING_LEFT`, `PROTECTED_PASSING_RIGHT`, `PROTECTED_PASSING_END`, `NO_OVERTAKING`, `NO_OVERTAKING_END`, `NO_OVERTAKING_FOR_TRUCKS`, `NO_OVERTAKING_FOR_TRUCKS_END`, `PRIORITY_OVER_ONCOMING`, `YIELD_TO_ONCOMING`, `UNPROTECTED_LEFT_TURN`, `UNPROTECTED_RIGHT_TURN`.

**Speed limits**

`SPEED_LIMIT`, `SPEED_LIMIT_END`, `SPEED_LIMIT_NIGHT`, `MINIMUM_SPEED`, `MINIMUM_SPEED_END`, `ADVISORY_SPEED_LIMIT`, `ADVISORY_SPEED_LIMIT_END`, `VARIABLE_SPEED_LIMIT`, `VARIABLE`, `TRUCK_SPEED_LIMIT`, `TRUCK_SPEED_LIMIT_END`, `SPEED_LIMIT_ZONE`, `SPEED_LIMIT_ZONE_END`, `NATIONAL_SPEED_LIMITS`.

**Turns**

`NO_TURN_ON_RED`, `TURN_ON_RED_ALLOWED`, `NO_LEFT_TURN`, `NO_RIGHT_TURN`, `NO_STRAIGHT_THROUGH`, `NO_LEFT_OR_RIGHT_TURN`, `NO_STRAIGHT_THROUGH_OR_LEFT_TURN`, `NO_STRAIGHT_THROUGH_OR_RIGHT_TURN`, `STRAIGHT_THROUGH_ONLY`, `LEFT_TURN_ONLY`, `RIGHT_TURN_ONLY`, `STRAIGHT_THROUGH_OR_LEFT_TURN_ONLY`, `STRAIGHT_THROUGH_OR_RIGHT_TURN_ONLY`, `LEFT_OR_RIGHT_TURN_ONLY`, `NO_U_TURN`, `U_TURN_ONLY`, `U_TURN_ALLOWED`.

**Restrictions on dimensions / vehicle classes**

`HEIGHT_RESTRICTION`, `LENGTH_RESTRICTION`, `WIDTH_RESTRICTION`, `WEIGHT_RESTRICTION`, `PASSING_RESTRICTION`, `TURN_RESTRICTION`, `CARS_PROHIBITED`, `VEHICLES_PROHIBITED`, `MOTORIZED_VEHICLES_PROHIBITED`, `PEDESTRIANS_PROHIBITED`, `SLOW_MOVING_VEHICLES_PROHIBITED`, `HEAVY_VEHICLES_PROHIBITED`, `BUSES_PROHIBITED`, `MOTORCYCLES_PROHIBITED`, `TRACTORS_PROHIBITED`, `TRUCKS_PROHIBITED`, `TRAILERS_PROHIBITED`, `SCOOTERS_PROHIBITED`, `MOTORIZED_RICKSHAWS_PROHIBITED`, `MOPEDS_PROHIBITED`, `BICYCLES_PROHIBITED`, `HORSE_DRIVEN_CARRIAGES_PROHIBITED`, `RIDERS_PROHIBITED`, `PEDESTRIANS_WITH_HANDCART_PROHIBITED`, `HAZARDOUS_MATERIALS_PROHIBITED`, `DO_NOT_ENTER`.

**Zones / road type entry / exit**

`MOTORWAY`, `MOTORWAY_END`, `MOTOR_VEHICLE_ROAD`, `MOTOR_VEHICLE_ROAD_END`, `PEDESTRIAN_PATH`, `PEDESTRIAN_PATH_END`, `PEDESTRIAN_ZONE`, `PEDESTRIAN_ZONE_END`, `LIVING_STREET_ENTRY`, `LIVING_STREET_EXIT`, `CITY_ENTRY`, `CITY_EXIT`, `VILLAGE_AHEAD`, `HAMLET_ENTRY`, `HAMLET_EXIT`, `BUS_LANE`, `BUS_LANE_END`, `TAXI_LANE`, `TAXI_LANE_END`, `LOW_EMISSION_ZONE`, `LOW_EMISSION_ZONE_END`, `QUIET_ZONE`, `QUIET_ZONE_END`.

**Behavior / advisory**

`AUDIBLE_WARNING`, `END_OF_ALL_RESTRICTIONS`, `SLOW_DOWN`, `USE_LOW_GEAR`, `USE_LOW_GEAR_END`, `NO_COMPRESSION_BRAKING`, `NO_COMPRESSION_BRAKING_END`, `WAITING_LINE`, `DONT_STOP_ZONE`, `HONKING_PROHIBITED`, `FASTEN_SEAT_BELT`, `NO_IDLING`, `TIRE_CHAINS_MANDATORY`, `SWITCH_ON_HEADLIGHT`, `SAFE_DISTANCE_FRONT`, `SAFE_DISTANCE_SIDES`.

**Enforcement / safety**

`SPEED_CAMERA`, `TRAFFIC_ENFORCEMENT_CAMERA`, `LIGHT_SIGNALS`, `HIGH_ACCIDENT_AREA`, `TRAFFIC_CONGESTION`, `HIJACKING_HOTSPOT`, `DEAD_END`, `COMPLEX_DIRECTION_ADVICE`, `APPROACH_MARKER`, `EXIT`, `EMERGENCY_BAY`, `REST_AREA`, `PARKING_ALLOWED`, `NO_PARKING`, `TOLL`, `CUSTOMS`, `GOOD_LUCK`.

### `SupplementaryWarningSign` (~14 members)

Plates that mount *under* a primary sign to qualify it: `LEFT_TURN`, `RIGHT_TURN`, `RIGHT`, `LEFT`, `FOR_DISTANCE`, `IN_DISTANCE`, `TIME_RANGE`, `ATTENTION`, `ALL_WAY_STOP`, `LEFT_AND_RIGHT_ARROW`, `UP_AND_DOWN_ARROW`, `WEATHER`, `VEHICLE_TYPE`, `PRIORITY_ROAD_BENDS`.

### `VariableWarningSignProperties` (~2 members)

`MECHANIC_ELEMENTS` (sign uses moving / flipping mechanical elements to change content), `LIGHT_ELEMENTS` (sign uses LED / dot-matrix / fiber-optic light elements).

### `ClassicAdasisWarningSign`

A 1:1 compatibility mapping with the same member set as `WarningSign` — used when interoperating with NDS.Classic / ADASIS v2 sources whose sign codes need to round-trip.

### Pictographic catalog (`signs/warning_files/`)

The full pictographic catalog (263 images) lives under [`_sources/nds/signs/warning_files/`](_sources/nds/signs/warning_files/), grouped by file-name prefix:

- **`sign_warning_*`** (63 images) — yellow / red triangular warning signs covering animals, cyclists, children, falling rocks, ice, level crossings, lane narrowing, slippery roads, etc.
- **`sign_regulatory_*`** (153 images) — blue / red circular regulatory signs covering speed limits, prohibitions (per vehicle class: bicycles, buses, trucks, motorcycles, mopeds, hazardous-material vehicles, …), parking / stopping prohibitions, mandatory directions, priority signs, pedestrian zones, etc.
- **`sign_informational_*`** (30 images) — square blue informational signs covering exit numbers, hamlet entry / exit, lane merge / split announcements, dead-end indicators, parking, rest area, speed cameras, etc.
- **`sign_suppl*`** (17 images) — supplementary plates that mount beneath a primary sign (distance qualifiers, time-of-day windows, vehicle-type qualifiers).

Country variants (`_de`, `_us`, `_china`, `_fi`, `_gr`, `_nl`, `_esp`, `_uk`, `_japan`, etc.) capture pictogram differences by jurisdiction.

#### Warning signs — gallery

Animals & vulnerable road users:

![](_sources/nds/signs/warning_files/sign_warning_animals_de.png) ![](_sources/nds/signs/warning_files/sign_warning_animals_australia.png) ![](_sources/nds/signs/warning_files/sign_warning_cattle_de.png) ![](_sources/nds/signs/warning_files/sign_warning_cattle_china.png) ![](_sources/nds/signs/warning_files/sign_warning_pedestrians_de.png) ![](_sources/nds/signs/warning_files/sign_warning_pedestrians_us.png) ![](_sources/nds/signs/warning_files/sign_warning_pedestrianscrossing_de.png) ![](_sources/nds/signs/warning_files/sign_warning_children_de.png) ![](_sources/nds/signs/warning_files/sign_warning_cyclists.png)

Road geometry / hazards:

![](_sources/nds/signs/warning_files/sign_warning_falling_rocks.png) ![](_sources/nds/signs/warning_files/sign_warning_fallingrocks_de.png) ![](_sources/nds/signs/warning_files/sign_warning_fallingrocks_left_de.png) ![](_sources/nds/signs/warning_files/sign_warning_steepdecline_de.png) ![](_sources/nds/signs/warning_files/sign_warning_steepincline_china.png) ![](_sources/nds/signs/warning_files/sign_warning_hill.png) ![](_sources/nds/signs/warning_files/sign_warning_humpbackbridge_china.png) ![](_sources/nds/signs/warning_files/sign_warning_narrowbridge_us.png) ![](_sources/nds/signs/warning_files/sign_warning_narrowbridge_india.png) ![](_sources/nds/signs/warning_files/sign_warning_movablebridge.png) ![](_sources/nds/signs/warning_files/sign_warning_unevenroad_de.png) ![](_sources/nds/signs/warning_files/sign_warning_bumps_us.png) ![](_sources/nds/signs/warning_files/sign_warning_dip_us.png) ![](_sources/nds/signs/warning_files/sign_warning_embankment.png) ![](_sources/nds/signs/warning_files/sign_warning_embankmentleft_china.png) ![](_sources/nds/signs/warning_files/sign_warning_embankmentright.png) ![](_sources/nds/signs/warning_files/sign_warning_steepdropleft_china.png) ![](_sources/nds/signs/warning_files/sign_warning_steepdropright_china.png) ![](_sources/nds/signs/warning_files/sign_warning_riskofgrounding.png) ![](_sources/nds/signs/warning_files/sign_warning_risk_of_grounding_uk.png)

Weather / surface conditions:

![](_sources/nds/signs/warning_files/sign_warning_slipperyroad_de.png) ![](_sources/nds/signs/warning_files/sign_warning_slipperyroad_us.png) ![](_sources/nds/signs/warning_files/sign_warning_icyroad_de.png) ![](_sources/nds/signs/warning_files/sign_warning_fogarea_us.png) ![](_sources/nds/signs/warning_files/sign_warning_wind_de.png) ![](_sources/nds/signs/warning_files/sign_warning_standingwater_china.png) ![](_sources/nds/signs/warning_files/sign_warning_gravel.png) ![](_sources/nds/signs/warning_files/sign_warning_soft_shoulder.png)

Crossings / signals:

![](_sources/nds/signs/warning_files/sign_warning_railroadcrossing.png) ![](_sources/nds/signs/warning_files/sign_warning_railroadgates_de.png) ![](_sources/nds/signs/warning_files/sign_warning_railroadunguarded_de.png) ![](_sources/nds/signs/warning_files/sign_warning_railroadunguarded_sv.png) ![](_sources/nds/signs/warning_files/sign_warning_tramcrossing_fi.png) ![](_sources/nds/signs/warning_files/sign_warning_lightsignal_de.png) ![](_sources/nds/signs/warning_files/sign_warning_lightsignals_japan.png) ![](_sources/nds/signs/warning_files/sign_warning_air_traffic.png)

Other warnings:

![](_sources/nds/signs/warning_files/sign_warning_roadworks_de.png) ![](_sources/nds/signs/warning_files/sign_warning_roadworks_canada.png) ![](_sources/nds/signs/warning_files/sign_warning_trafficcongestion_de.png) ![](_sources/nds/signs/warning_files/sign_warning_highaccidentarea_de.png) ![](_sources/nds/signs/warning_files/sign_warning_highaccidentarea_china.png) ![](_sources/nds/signs/warning_files/sign_warning_hi-jack_za.png) ![](_sources/nds/signs/warning_files/sign_warning_villageahead_chn.png) ![](_sources/nds/signs/warning_files/sign_warning_ferry_china.png) ![](_sources/nds/signs/warning_files/sign_warning_slowdown.png) ![](_sources/nds/signs/warning_files/sign_warning_slow_down_uk.png) ![](_sources/nds/signs/warning_files/sign_warning_uselowgear_uk.png) ![](_sources/nds/signs/warning_files/sign_warning_uselowgear_nz.png) ![](_sources/nds/signs/warning_files/sign_warning_uselowgear_end.png) ![](_sources/nds/signs/warning_files/sign_warning_variable_trafficjam_de.png) ![](_sources/nds/signs/warning_files/sign_warning_variable_prohovertake2.8t_de.png)

#### Regulatory signs — gallery

Right-of-way / priority:

![](_sources/nds/signs/warning_files/sign_regulatory_yield.png) ![](_sources/nds/signs/warning_files/sign_regulatory_stop.png) ![](_sources/nds/signs/warning_files/sign_regulatory_priorityroad.png) ![](_sources/nds/signs/warning_files/sign_regulatory_priorityroadend_gr.png) ![](_sources/nds/signs/warning_files/sign_regulatory_priorityroadend_nl.png) ![](_sources/nds/signs/warning_files/sign_regulatory_priorityoveroncoming_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_yieldtooncoming.png) ![](_sources/nds/signs/warning_files/sign_regulatory_protectedpassing_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_protectedpassing_end_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_protectedpassing_left.png) ![](_sources/nds/signs/warning_files/sign_regulatory_protectedpassing_right.png) ![](_sources/nds/signs/warning_files/sign_regulatory_unprotectedleftturn_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_unprotected_right_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_roundabout.png)

Speed limits:

![](_sources/nds/signs/warning_files/sign_regulatory_speedlimit_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_speedlimitend_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_speedlimitnight_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_speedlimittruck_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_speed_limit_zone.png) ![](_sources/nds/signs/warning_files/sign_regulatory_speed_limit_zone_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_truckspeedlimit.png) ![](_sources/nds/signs/warning_files/sign_regulatory_truckspeedlimit_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_minimumspeed_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_minimumspeed_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_minimumspeed_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_variablespeedlimit_us.png)

Vehicle-class prohibitions:

![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_all_vehicles.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_motorized_vehicles.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_heavy_vehicles.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_trucks.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_buses.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_motorcycles.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_mopeds.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_scooters.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_bicycles.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_motorized_rickshaws.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_horse_driven_carriages.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_riders.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_pedestrian_handcart.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_slow_vehicles.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_tractors.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_trailers.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_hazardous_material1.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_hazardous_material2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_carsprohibited.png) ![](_sources/nds/signs/warning_files/sign_regulatory_pedestriansprohibited.png) ![](_sources/nds/signs/warning_files/sign_regulatory_pedestriansprohibited_crossedout.png) ![](_sources/nds/signs/warning_files/sign_regulatory_donotenter.png)

Parking / stopping:

![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_parking.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_parking_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_parking_stopping.png) ![](_sources/nds/signs/warning_files/sign_regulatory_dontstopzone.png)

Turn restrictions:

![](_sources/nds/signs/warning_files/sign_regulatory_no_left_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_right_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_left_or_right_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_straight_through.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_straight_through_or_left_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_straight_through_or_right_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_left_turn_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_left_turn_only2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_right_turn_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_right_turn_only2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_left_or_right_turn_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_straight_through_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_straight_through_only2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_straight_through_or_left_turn_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_straight_through_or_left_turn_only2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_straight_through_or_right_turn_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_straight_through_or_right_turn_only2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_u_turn.png) ![](_sources/nds/signs/warning_files/sign_regulatory_u_turn_only.png) ![](_sources/nds/signs/warning_files/sign_regulatory_u_turn_only2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_u_turn_allowed.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_turn_on_red.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_turn_on_red2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_turn_on_red_allowed.png) ![](_sources/nds/signs/warning_files/sign_regulatory_turn_on_red_allowed2.png)

Overtaking / passing:

![](_sources/nds/signs/warning_files/sign_regulatory_noovertaking_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_noovertakingend_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_noovertakingtrucks.png) ![](_sources/nds/signs/warning_files/sign_regulatory_noovertakingtrucksend.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passleftright.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passleftright_highway.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passleft.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passright.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passleft_china.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passright_china.png)

Dimensional restrictions:

![](_sources/nds/signs/warning_files/sign_regulatory_heightrestriction_red.png) ![](_sources/nds/signs/warning_files/sign_regulatory_heightrestriction_yellow.png) ![](_sources/nds/signs/warning_files/sign_regulatory_widthrestriction.png) ![](_sources/nds/signs/warning_files/sign_regulatory_lengthrestriction.png) ![](_sources/nds/signs/warning_files/sign_regulatory_weightrestriction_10t.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_safe_distance_front.png) ![](_sources/nds/signs/warning_files/sign_regulatory_prohibition_safe_distance_sides.png)

Zones / road type entry-exit:

![](_sources/nds/signs/warning_files/sign_regulatory_motorway.png) ![](_sources/nds/signs/warning_files/sign_regulatory_motorway_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_motorvehicleroad.png) ![](_sources/nds/signs/warning_files/sign_regulatory_motorvehicleroadend_2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_pedestrianpath.png) ![](_sources/nds/signs/warning_files/sign_regulatory_pedestrianpath_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_pedestrianzone.png) ![](_sources/nds/signs/warning_files/sign_regulatory_pedestrianzone_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicyclepath.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicyclepath_end_2.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicycle_zone.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicycle_zone_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicycle_street_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicylce_street_end_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bicycle_street_bel.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bus_lane.png) ![](_sources/nds/signs/warning_files/sign_regulatory_bus_lane_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_taxi_lane.png) ![](_sources/nds/signs/warning_files/sign_regulatory_taxi_lane_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tram_lane.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tram_lane_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_low_emission_zone.png) ![](_sources/nds/signs/warning_files/sign_regulatory_low_emission_zone_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_quiet_zone.png) ![](_sources/nds/signs/warning_files/sign_regulatory_quiet_zone_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_cityentry_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_cityexit_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_residentalentry_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_residentalexit_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_school_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_school_end_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_school_india.png) ![](_sources/nds/signs/warning_files/sign_regulatory_school_end_sk.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tunnel.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tunnel_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tunnel_sw.png)

Behavior / equipment:

![](_sources/nds/signs/warning_files/sign_regulatory_headlights_on.png) ![](_sources/nds/signs/warning_files/sign_regulatory_fastenseatbelt_phl.png) ![](_sources/nds/signs/warning_files/sign_regulatory_audiablewarning_india.png) ![](_sources/nds/signs/warning_files/sign_regulatory_honkingprohibited_ury.png) ![](_sources/nds/signs/warning_files/sign_regulatory_noidling_de.png) ![](_sources/nds/signs/warning_files/sign_regulatory_noidling_us.png) ![](_sources/nds/signs/warning_files/sign_regulatory_no_compression_brake.png) ![](_sources/nds/signs/warning_files/sign_regulatory_nocompressionbraking_end.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tirechainsmandatory_ch.png) ![](_sources/nds/signs/warning_files/sign_regulatory_tirechainsmandatory_chile.png) ![](_sources/nds/signs/warning_files/sign_regulatory_waiting_line_de.png)

Direction / branch / merge / misc:

![](_sources/nds/signs/warning_files/sign_regulatory_branchleft.png) ![](_sources/nds/signs/warning_files/sign_regulatory_branchright.png) ![](_sources/nds/signs/warning_files/sign_regulatory_oneway_black.png) ![](_sources/nds/signs/warning_files/sign_regulatory_shoulder_merge.png) ![](_sources/nds/signs/warning_files/sign_regulatory_complex_direction_advice.png) ![](_sources/nds/signs/warning_files/sign_regulatory_endofallrestrictions.png) ![](_sources/nds/signs/warning_files/sign_regulatory_passingrestriction_blue.png) ![](_sources/nds/signs/warning_files/sign_regulatory_turnrestriction_bent.png) ![](_sources/nds/signs/warning_files/sign_regulatory_turnrestriction_bentdouble.png) ![](_sources/nds/signs/warning_files/sign_regulatory_toll.png) ![](_sources/nds/signs/warning_files/sign_regulatory_customs.png)

#### Informational signs — gallery

![](_sources/nds/signs/warning_files/sign_informational_exit1.png) ![](_sources/nds/signs/warning_files/sign_informational_exit2.png) ![](_sources/nds/signs/warning_files/sign_informational_hamletentry.png) ![](_sources/nds/signs/warning_files/sign_informational_hamletexit.png) ![](_sources/nds/signs/warning_files/sign_informational_deadend_de.png) ![](_sources/nds/signs/warning_files/sign_informational_deadend_us.png) ![](_sources/nds/signs/warning_files/sign_informational_emergency_bay1.png) ![](_sources/nds/signs/warning_files/sign_informational_emergency_bay2.png) ![](_sources/nds/signs/warning_files/sign_informational_rest_area1.png) ![](_sources/nds/signs/warning_files/sign_informational_rest_area2.png) ![](_sources/nds/signs/warning_files/sign_informational_parking_allowed.png) ![](_sources/nds/signs/warning_files/sign_informational_speedcamera_uk.png) ![](_sources/nds/signs/warning_files/sign_informational_trafficenforcementcamera.png) ![](_sources/nds/signs/warning_files/sign_informational_advisoryspeedlimit_esp.png) ![](_sources/nds/signs/warning_files/sign_informational_advisoryspeedlimit_end.png) ![](_sources/nds/signs/warning_files/sign_informational_national_speed_limits.png) ![](_sources/nds/signs/warning_files/sign_informational_watercourse.png) ![](_sources/nds/signs/warning_files/sign_informational_good_luck.png) ![](_sources/nds/signs/warning_files/sign_informational_approaching_marker1.png) ![](_sources/nds/signs/warning_files/sign_informational_approaching_marker2.png)

Lane merge / split / addition announcements:

![](_sources/nds/signs/warning_files/sign_informational_lanemergecenter.png) ![](_sources/nds/signs/warning_files/sign_informational_lanemergeleft_de.png) ![](_sources/nds/signs/warning_files/sign_informational_lanemergeright_de.png) ![](_sources/nds/signs/warning_files/sign_informational_lanemergeright_us.png) ![](_sources/nds/signs/warning_files/sign_informational_lane_split_to_left.png) ![](_sources/nds/signs/warning_files/sign_informational_lane_split_to_right.png) ![](_sources/nds/signs/warning_files/sign_informational_lane_additional_from_left.png) ![](_sources/nds/signs/warning_files/sign_informational_lane_additional_from_right.png) ![](_sources/nds/signs/warning_files/sign_informational_lane_additional_to_left.png) ![](_sources/nds/signs/warning_files/sign_informational_lane_additional_to_right.png)

#### Supplementary plates — gallery

![](_sources/nds/signs/warning_files/sign_suppl_left.png) ![](_sources/nds/signs/warning_files/sign_suppl_right.png) ![](_sources/nds/signs/warning_files/sign_suppl_left_turn.png) ![](_sources/nds/signs/warning_files/sign_suppl_right_turn.png) ![](_sources/nds/signs/warning_files/sign_suppl_double_arrow_left_right.png) ![](_sources/nds/signs/warning_files/sign_suppl_double_arrow_up_down.png) ![](_sources/nds/signs/warning_files/sign_suppl_for_distance.png) ![](_sources/nds/signs/warning_files/sign_suppl_in_distance.png) ![](_sources/nds/signs/warning_files/sign_suppl_in_distance_nz.png) ![](_sources/nds/signs/warning_files/sign_suppl_time_range.png) ![](_sources/nds/signs/warning_files/sign_suppl_vehicle_type1.png) ![](_sources/nds/signs/warning_files/sign_suppl_vehicle_type2.png) ![](_sources/nds/signs/warning_files/sign_suppl_weather1.png) ![](_sources/nds/signs/warning_files/sign_suppl_weather2.png) ![](_sources/nds/signs/warning_files/sign_suppl_road_bend1.png) ![](_sources/nds/signs/warning_files/sign_suppl_road_bend2.png) ![](_sources/nds/signs/warning_files/sign_suppl_all_way_stop.png)

## Instructions module

Generates guidance instructions from map content. Four categories of instructions:

- **Signpost instructions** — visual + textual signpost reconstruction (background color, exit name, towards-information, simplified graphical representations). Used to render a stylized signpost view.
- **Signpost images** — actual photographs / renderings of real-world signposts.
- **Junction views** — realistic visual representations of intersections plus the maneuver guidance. Multiple `JunctionViewImageSetReference`s along a transition; each set selectable by activation point.
- **Lane instructions** — sets of lane-guidance instructions assignable to transitions; multiple scenes selected by activation points.

Attribute types:

- `InstructionsTransitionAttributeType` ∈ {`SIGNPOST_IMAGE`, `SIGNPOST_INSTRUCTION`, `LANE_INSTRUCTION`, `JUNCTION_VIEW`}.
- `InstructionsLaneTransitionAttributeType` — same set, applied to lane-group transitions.

Supporting types:

- `SignpostIntersectionType` ∈ {`STANDARD`, `INTERCHANGE`, `EXIT`, `INTERCHANGE_AND_EXIT`} — classifies the kind of intersection a signpost annotates.
- `SignpostInstructionElementType` ∈ {`EXIT_NAME`, `EXIT_NUMBER`, `TOWARDS_NAME`, `TOWARDS_NUMBER`, `DIRECTION_NAME`, `DIRECTION_NUMBER`, `DISTANCE_TO_EXIT`, `TOWARDS_ROAD_NAME`, `PHONETIC_TRANSCRIPTION`, `ICON`, `TEXT_COLOR`, `PRIORITY_ROAD_CLASS`, `ROAD_NUMBER_PREFIX`, `ROAD_NUMBER_SUFFIX`, `AMBIGUOUS`} — the kinds of elements a renderable signpost is composed of.
- Signpost graphics: `SignpostGraphicsBackgroundColor`, `SignpostGraphicsBackgroundIcon`, `SignpostGraphicsElementIcon`, `SignpostGraphicsTextColor`. `SignPostImageReference` + `SignpostImageId` reference image-layer payloads.
- `JunctionViewImageSetReference`, `JunctionViewImageSetId`.
- `JunctionViewImageFormat` ∈ {`PNG`, `SVG`, `WEBP`, `DAY`, `NIGHT`, `SUNSHINE`, `RAIN`, `SNOW`} — the format / lighting variant of a junction-view image.
- `JunctionViewAbstractionLevel` ∈ {`MIXED`, `LOW`, `MEDIUM`, `HIGH`} — controls the realism vs schematic-ness of a junction view (low = photorealistic, high = simplified diagram).

Images are delivered through a separate **instructions image layer**.

A signpost instruction reconstruction — left, the rendered signpost (background color, exit number, towards-name, exit-only banner). Right, the structural breakdown of the same signpost into named components (exit number rectangle, towards-road-name rectangles, towards-name rectangles):

![Signpost instruction — rendered and structural decomposition](_sources/nds/instructions/types_files/signpost_instruction%283%29.png)

Junction-view image-set components — an intersection view (the actual maneuver scene), a background image, and a signboard image; the application composes these for the final junction display:

![Junction view image-set components](_sources/nds/instructions/types_files/junction_view_components%281%29.png)

Junction-view image-set placement along a transition path — multiple sets selected by activation point:

![Junction view transition path](_sources/nds/instructions/types_files/junction_view_transition_path%281%29.png)

Signpost simple-graphic rendering — the schematic / abstract version of a signpost (vs the full signpost-instruction breakdown shown above):

![Signpost simple graphic](_sources/nds/instructions/types_files/signpost_simple_graphic%283%29.png)

## Name module

Provides name attributes for roads, lanes, display features, and POIs, plus structures for house numbers and administrative hierarchies.

### Attribute types

`NameTransitionAttributeType` ∈ {`INTERSECTION_NAME`}.

`NameRoadRangeAttributeType` / `NameLaneRangeAttributeType` ∈ {`ROAD_NAME`, `BRIDGE_NAME`, `TUNNEL_NAME`, `ROUTE_NAME`, `ROAD_NUMBER`, `ADMINISTRATIVE_HIERARCHY`, `HOUSE_NUMBER_RANGE`, `SERVICE_AREA_NAME`, `INTERSECTION_NAME`, `EXIT_NAME`, `EXIT_NUMBER`}.

`NameRoadPositionAttributeType` / `NameLanePositionAttributeType` ∈ {`HOUSE_NUMBER`, `TOLL_STATION_NAME`}.

`NameDisplayLineRangeAttributeType` adds `LINE_LABEL_NAME`, `WATER_NAME`, `PUBLIC_TRANSPORT_NAME`, `BORDER_NAME`.

`NameDisplayAreaAttributeType` ∈ {`ROAD_NAME`, `BRIDGE_NAME`, `TUNNEL_NAME`, `AREA_LABEL_NAME`, `BUILDING_NAME`, `NATURE_AREA_NAME`, `WATER_NAME`, `ADMINISTRATIVE_AREA_NAME`, `ADMINISTRATIVE_HIERARCHY`, `SERVICE_AREA_NAME`, `INTERSECTION_NAME`}.

`NameDisplayPointAttributeType` covers point-feature labels (city / town / settlement names, POIs).

### Name types and properties

Name values support multiple language variants, transliteration / phonetic forms, official-vs-alternate flags. Attribute properties for names allow expressing whether a name is the *official* name, an *alternate* name, a transliteration, etc.

- `NameDetailType` ∈ {`SYNONYM`, `TRANSLITERATION`, `EXONYM` (foreign-language exonym), `ALTERNATE_SPELLING`, `ABBREVIATION`, `BASE_NAME`, `FIRST_LETTER_INPUT` (e.g. for street-name input completion)}.
- `NameUsageType` ∈ {`DEFAULT_OFFICIAL_NAME`, `OFFICIAL_NAME`, `PREFERRED_ALTERNATE_NAME`, `ALTERNATE_NAME`}.
- `AdminHierarchyElementType` ∈ {`COUNTRY`, `SUB_COUNTRY`, `SUB_COUNTRY_SET`, `COUNTY`, `MUNICIPALITY`, `MUNICIPALITY_SUBDIVISION`, `HAMLET`, `LICENSE_PLATE_ZONE`, `ZONE`, `COUNTRY_SET`, `NEIGHBORHOOD`, `NAMED_AREA`, `CITY_BLOCK`, `POSTAL_CODE`}.
- `AddressFormatElementType` ∈ {`ROAD`, `HOUSE`, `ADMINISTRATIVE_HIERARCHY_ELEMENT`, `ROAD_NUMBER`, `ROUTE_NAME`} — used to define the order of components when rendering an address for a region.
- `HouseNumberType` ∈ {`RANGE_EVEN_ODD`, `RANGE_EVEN_ODD_PATTERN`, `RANGE_CONTINUOUS`, `RANGE_CONTINUOUS_PATTERN`, `LIST_NUMERIC`, `LIST_STRING`} — encoding scheme for `HOUSE_NUMBER_RANGE`. `HouseNumberIncrement` describes the step pattern (1, 2, etc.).
- `AddressPointType` ∈ {`POSTAL_POSITION`, `ACCESS_POSITION`} — distinguishes mailbox / building-front position from drive-up access position.

`ADMINISTRATIVE_HIERARCHY` describes a 4-level address (`MUNICIPALITY` / `POSTAL_CODE` / `SUB_COUNTRY` / `COUNTRY`) overlaid on a road; combined with `HOUSE_NUMBER_RANGE` and `ROAD_NAME` ranges plus a positioned `HOUSE_NUMBER`, this generates a full address (`HOUSE` `ROAD` `MUNICIPALITY` `SUB_COUNTRY` `POSTAL_CODE` `COUNTRY`):

![Administrative hierarchy and address generation](_sources/nds/name/types_files/name_administrative_hierarchy%281%29.png)

House numbers tied to address points — postal vs access-position variants:

![House numbers and address point](_sources/nds/name/types_files/name_house_numbers_address_point%281%29.png)

Two address formats — different countries arrange `ROAD` / `HOUSE` / `MUNICIPALITY` / etc. in different orders, controlled by `AddressFormatElementType`:

![Two address formats](_sources/nds/name/types_files/name_two_address_formats%281%29.png)

Border labels on display lines — `BORDER_NAME` attribute placed on a long display line representing an administrative boundary:

![Border labels on display lines](_sources/nds/name/attributes_files/name_border_labels.png)

`NameLayer` exists per feature: `RoadNameLayer`, `LaneNameLayer`, `PoiNameLayer`, plus display-feature variants.

## Display module (and Display Details / Display Reference)

Provides graphical representations of geographic information for map display.

### Display features

- **2D display features** — classified into display **areas**, **lines**, and **points**. Each has its own ID type (`DisplayAreaId`, `DisplayLineId`, `DisplayPointId`) and lives in dedicated geometry layers (`AreaDisplayGeometryLayer` instantiated for `POLYGON_2D`, `LINE_2D`, `POSITION_2D`, plus simple-polygon / simple-polygon-set variants).
- **3D display features**:
  - `Mesh3dDisplayGeometryLayer` (instantiated `MESH_3D`) for polygon meshes.
  - `Display3DLayer` for 3D feature classification.
  - **glTF files** (binary `.glb`) referenced through a layer that points at external data.
  - **Terrain models** — heightmaps (grids) or BDAM (Batched Dynamic Adaptive Mesh, i.e. triangulated irregular networks organized in BDAM patches).
- **Icons** — every feature, position attribute, or enum value can be mapped to an icon; icons live in their own `IconLayer`.

A 2D map cutout decomposed into the three feature kinds — display areas (water, parks, urban), display lines (roads, railways), and display points (labels, traffic lights):

![2D display features decomposed into areas / lines / points](_sources/nds/display/metadata_files/display_drawing_order%283%29.png)

### Display feature classes

`DisplayAreaType`, `DisplayLineType`, `DisplayPointType` are the type tags used by the geometry-layer template instantiations `AreaDisplayGeometryLayer`, `LineDisplayGeometryLayer`, `PointDisplayGeometryLayer`. The enum bodies of these three types are defined in `display.types` (the `types.zs` page of the Display module). They are **not the same enum** as `Additional3dFeatureClass`, but the value namespaces overlap heavily — a small set of values is illustrated in the Display module's metadata page ("Default Drawing Order"): `DisplayAreaType.AREA_URBAN`, `AREA_WATER`, `AREA_PARK`; `DisplayLineType.LINE_ROAD`, `LINE_RAILWAY`; `DisplayPointType.POINT_TRAFFIC_LIGHT`, `POINT_MUNICIPALITY_SUBDIVISION_CENTER`. Hierarchy relations between feature types are expressed via `DisplayAreaTypeHierarchyRelation`, `DisplayLineTypeHierarchyRelation`, `DisplayPointTypeHierarchyRelation`.

**`Additional3dFeatureClass`** (Display Details module, `display_details.types`) is an additional feature-class enum used specifically for 3D polygon meshes — it lets a 3D feature carry a more specific classification than the base `DisplayAreaType`. Its 199-value enumeration covers urban / building / land-use / agricultural / forest / water / administrative classes:

- **Buildings** — `AREA_BUILDING`, `AREA_PRIVATE_HOME_RESIDENTIAL`, `AREA_COMMERCIAL_BUILDING`, `AREA_CONVENTION_EXHIBITION_CENTER`, `AREA_RETAIL_BUILDING`, `AREA_SHOPPING_CENTER`, `AREA_PETROL_STATION`, `AREA_RESTAURANT`, `AREA_HOTEL_OR_MOTEL`, `AREA_DAM`, `AREA_LIGHT_HOUSE`, `AREA_NO_WALLS`, `AREA_MULTI_STOREY`, `AREA_OTHER_FACILITY`, `AREA_TOWER`, `AREA_INDUSTRIAL_BUILDING`, `AREA_TRANSPORTATION_BUILDING`, `AREA_PUBLIC_BUILDING`, `AREA_POLICE_OFFICE`, `AREA_FIRE_DEPARTMENT`, `AREA_POST_OFFICE`, `AREA_THEATER`, `AREA_MUSEUM`, `AREA_LIBRARY`, `AREA_INSTITUTION`, `AREA_RELIGIOUS_BUILDING` (with sub-types `AREA_CHURCH`, `AREA_SYNAGOGUE`, `AREA_MOSQUE`, `AREA_TEMPLE`, `AREA_SHRINE`, `AREA_ABBEY`, `AREA_MONASTERY`), `AREA_GOVERNMENT_BUILDING`, `AREA_CITY_HALL`, `AREA_COURTHOUSE`, `AREA_PRISON`, `AREA_SUBWAY_PLATFORM`, `AREA_SUBWAY_STATION`, `AREA_SCHEMATIC_BUILDING`, `AREA_EDUCATION_BUILDING`, `AREA_SCHOOL`, `AREA_UNIVERSITY_OR_COLLEGE`, `AREA_MEDICAL_BUILDING`, `AREA_HOSPITAL`, `AREA_EMERGENCY_SERVICE`, `AREA_CULTURE_BUILDING`, `AREA_HISTORICAL_BUILDING`, `AREA_TOURIST_BUILDING`, `AREA_CASTLE`, `AREA_FORTRESS`, `AREA_MONUMENT`, `AREA_VIEW`, `AREA_WATERMILL`, `AREA_WINDMILL`, `AREA_LEISURE_BUILDING`, `AREA_SPORT_BUILDING`.
- **Building grounds** — `AREA_BUILDING_GROUND`, `AREA_PAVED`, `AREA_SAND`, `AREA_MEMORIAL_GROUND`, `AREA_MUSEUM_GROUND`, `AREA_HOSPITAL_GROUND`, `AREA_LIBRARY_GROUND`, `AREA_SCHOOL_GROUND`, `AREA_STADIUM_GROUND`.
- **Urban infrastructure** — `AREA_URBAN_BRIDGE`, `AREA_URBAN_CARRIAGEWAY_DIVIDER`, `AREA_URBAN_RAILWAY_BRIDGE`, `AREA_URBAN_RAILWAY_CROSSING`, `AREA_URBAN_TUNNEL`, `AREA_URBAN_WALKWAY`, `AREA_ARTIFICIAL`, `AREA_URBAN`, `AREA_CONTINUOUS_URBAN`, `AREA_DISCONTINUOUS_URBAN`, `AREA_INDUSTRIAL_COMMERCIAL_TRANSPORT`, `AREA_INDUSTRIAL_COMMERCIAL_UNITS`, `AREA_MILITARY_BASE`.
- **Traffic surfaces** — `AREA_TRAFFIC`, `AREA_TRAFFIC_PEDESTRIAN`, `AREA_TRAFFIC_ROAD`, `AREA_TRAFFIC_RAILWAY`, `AREA_TRAFFIC_PARKING`, `AREA_TRAFFIC_PARKING_GARAGE`, `AREA_TRAFFIC_PARKING_LOT`, `AREA_TRAFFIC_PARKING_ROW`, `AREA_TRAFFIC_PARKING_SPOT`, `AREA_CAR_RACETRACK`, `AREA_UNDERPASS`, `AREA_GARDEN_PATH`.
- **Map display divisions** — `AREA_CENTER`, `AREA_CITY_MAP_COVERAGE`, `AREA_PERIPHERY`, `AREA_POSTAL_DISTRICT`, `AREA_TUNNEL_ICON`.
- **Transportation hubs** — `AREA_PORT_FACILITIES`, `AREA_AIRPORT`, `AREA_AIRPORT_RUNWAY`, `AREA_RAILWAY_STATION`, `AREA_FERRY_TERMINAL`, `AREA_BUS_STATION`, `AREA_MARINA`.
- **Industry / extraction** — `AREA_MINE_DUMP`, `AREA_MINERAL_EXTRACTION_SITE`, `AREA_DUMP`, `AREA_CONSTRUCTION`.
- **Vegetated** — `AREA_VEGETATED`, `AREA_GREEN_URBAN`, `AREA_PARK`, `AREA_CEMETERY`, `AREA_SPORT_LEISURE`, `AREA_SPORTS_COMPLEX`, `AREA_AMUSEMENT_PARK`, `AREA_ARTS_CENTER`, `AREA_CAMPING_SITE`, `AREA_GOLF_COURSE`, `AREA_HIPPODROME`, `AREA_HOLIDAY`, `AREA_RECREATIONAL`, `AREA_REST_AREA`, `AREA_SPORTS_HALL`, `AREA_STADIUM`, `AREA_WALKING_TERRAIN`, `AREA_ZOO`, `AREA_SKI`, `AREA_SWIMMING_POOL`.
- **Agricultural** — `AREA_AGRICULTURAL`, `AREA_ARABLE`, `AREA_NON_IRRIGATED`, `AREA_PERMANENTLY_IRRIGATED`, `AREA_RICE_FIELD`, `AREA_PERMANENT_CROP`, `AREA_TREE_BERRY_PLANTATION`, `AREA_VINEYARD`, `AREA_OLIVE_GROVES`, `AREA_HETEROGENEOUS`, `AREA_COMPLEX_CULTIVATION`, `AREA_ANNUAL_PERMANENT`, `AREA_AGRO_FORESTRY`, `AREA_AGRICULTURAL_AND_NATURAL`, `AREA_PASTURE_RANGELAND`, `AREA_PASTURE`, `AREA_RANGELAND`.
- **Forest / natural** — `AREA_FOREST_SEMI_NATURAL`, `AREA_FOREST`, `AREA_LEAVED_FOREST`, `AREA_CONIFEROUS`, `AREA_MIXED_FOREST`, `AREA_SCRUB`, `AREA_GRASSLAND`, `AREA_MOOR_HEATH`, `AREA_SCLEROPHYLLOUS`, `AREA_WOODLAND`, `AREA_OPEN_SPACE`, `AREA_ROCK`, `AREA_GLACIER`, `AREA_BURNT`, `AREA_SPARSELY_VEGETATED`, `AREA_BEACH_DUNE`.
- **Wetland / coastal** — `AREA_WETLAND`, `AREA_INLAND_WETLAND`, `AREA_INLAND_MARSH`, `AREA_PEATBOG`, `AREA_FORESTED_WETLAND`, `AREA_COASTAL_WETLAND`, `AREA_SALT_MARSH`, `AREA_SALINE`, `AREA_INTERTIDAL_FLAT`, `AREA_ISLAND`.
- **Water** — `AREA_WATER`, `AREA_INLAND_WATER`, `AREA_RIVER`, `AREA_CANAL`, `AREA_LAKE`, `AREA_RESERVOIR`, `AREA_BASIN`, `AREA_MARINE_WATER`, `AREA_SEA_OCEAN`, `AREA_COASTAL_LAGOON`, `AREA_ESTUARY`.
- **Administrative** — `AREA_ADMIN`, `AREA_COUNTRY`, `AREA_SUB_COUNTRY_SET`, `AREA_SUB_COUNTRY`, `AREA_COUNTY`, `AREA_MUNICIPALITY`, `AREA_MUNICIPALITY_SUBDIVISION`, `AREA_NEIGHBORHOOD`, `AREA_CITY_BLOCK`, `AREA_ADMIN_AUTONOMOUS`, `AREA_NATIVE_TRIBE_RESERVATION`, `AREA_CONTOUR`, `AREA_NATIONAL_PARK`, `AREA_ENVIRONMENTAL_ZONE`, `AREA_TOLL_ZONE`.
- Sentinel value (`Additional3dFeatureClass`): `ENHANCED_CITY_MODEL` — denotes 3D city-model enrichment. The first member, `FEATURE_3D`, is the generic 3D feature class.

`DisplayAreaTypeHierarchyRelation`, `DisplayLineTypeHierarchyRelation`, `DisplayPointTypeHierarchyRelation` (in the Display module's metadata) express subtype/supertype relations between display feature classes (e.g. AREA_PARK ⊂ AREA_VEGETATED-style hierarchies). These relations apply to `DisplayAreaType` / `DisplayLineType` / `DisplayPointType`, not to `Additional3dFeatureClass`.

### Display Details — attribute types

`DisplayAreaAttributeType` ∈ {`DRAWING_ORDER`, `BUILDING_FLOOR_COUNT`, `BUILDING_HEIGHT`, `GROUND_HEIGHT`, `ROOF_COLOR`, `WALL_COLOR`, `ELEVATION_DELTA`, `ELEVATION_LEVEL`, `GLOBAL_SOURCE_ID`}.

`DisplayLineAttributeType` ∈ {`DRAWING_ORDER`, `Z_LEVEL`, `DETACHED_FROM_TERRAIN`, `ELEVATION_DELTA`, `ELEVATION_LEVEL`}.

`DisplayPointAttributeType` ∈ {`POPULATION`, `DRAWING_ORDER`, `ELEVATION_DELTA`, `ELEVATION_LEVEL`}.

`Display3dMeshAttributeType` ∈ {`ORIGINAL_POINT_HEIGHTS`}.

Supporting types:

- `Population` ∈ {`POPULATION_SMALL` (<5 000), `POPULATION_5K` (5 000–10 000), `POPULATION_10K` (10 000–50 000), `POPULATION_50K`, `POPULATION_100K`, `POPULATION_500K`, `POPULATION_1M`, `POPULATION_5M`, `POPULATION_10M`, `POPULATION_15M`, `POPULATION_20M`, `POPULATION_25M`, `POPULATION_30M`, `POPULATION_35M`, `POPULATION_40M`}.
- `Additional3dFeatureClass` — see "Display feature classes" above for the full 199-value enumeration.
- `DrawingOrder` — structure with the per-feature drawing-order override.
- `ElevationLevel` (signed integer) and `BaseElevation` (cm) — for elevated / depressed display features.
- `ZLevel` — relative vertical-ordering integer (negative = below, positive = above).
- `DetachedFromTerrain` — flag indicating the feature should *not* snap to the terrain mesh (used for raised viaducts, suspended walkways, etc.).
- `BuildingFloorCount`, `BuildingHeight` (cm), `GroundHeight` (cm) — building extrusion attributes.
- `RoofColor`, `WallColor` — `ColorRgba` subtypes used by 3D building rendering.
- `Has3dRepresentation` — flag indicating a parallel 3D mesh is available for this 2D feature.
- `OriginalPointHeights` — structure carrying the original (pre-clamping) z-values of polygon-mesh vertices, used as ground truth when the renderer simplifies meshes.

`DRAWING_ORDER` lets a display area override the default-drawing-order value — here the `Building` features must draw on top of the `Island` area, which itself draws on top of `Lake`:

![Individual drawing order — buildings on island on lake](_sources/nds/display_details/types_files/display_individual_drawing_order%281%29.png)

Drawing-order override — alternative scenario showing how `DRAWING_ORDER` overrides resolve at render time:

![Individual drawing order v2](_sources/nds/display_details/types_files/display_individual_drawing_order_v2%281%29.png)

`Z_LEVEL` distinguishes vertical ordering of overlapping roads — z-level −1 (underpass), 0 (ground), +1 (overpass) — for 2.5D map rendering:

![Z-level used to order roads at an underpass](_sources/nds/display_details/types_files/display_z_level_underpass%281%29.png)

### Display Reference

`DisplayLineValidityType` ∈ {`COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `CURVED_LABEL_POSITIONING_HINT`}.

`DisplayAreaValidityType` ∈ {`COMPLETE`, `LABEL_POSITIONING_HINT`}.

These let attributes target a sub-range or a label-placement hint on a display feature.

`LABEL_POSITIONING_HINT` examples for a complex water-area display feature (Lake Bodensee) — the application chooses one of several pre-computed labeling positions (rendered as circles whose radius scales with the available label area) depending on the visible map extent:

![Display area label positioning hints](_sources/nds/display_reference/types_files/display_area_labeling_positions%281%29.png)

## Venue and Venue Details modules

A **venue** is a map feature attached to the road network providing further information about driver-relevant locations. Currently only **parking facilities** are modeled.

### Parking facility hierarchy (`venue.parking`)

A `ParkingFacility` is the root of a five-level hierarchy:

| Level | Structure | Notes |
|---|---|---|
| Facility | `ParkingFacility { ParkingFacilityId id; ParkingLevel levels[]; }` | Top-level container |
| Level | `ParkingLevel { ParkingLevelId id; ParkingSection sections[]; optional ParkingLevelConnector connectedLevels[]; }` | Physical floor / deck. `ParkingLevelConnector` carries the connected level's ID + an optional `BoundingPolygon3D` describing the transitional ramp area. |
| Section | `ParkingSection { ParkingSectionId id; ParkingRow rows[]; optional ParkingSectionConnector connectedSections[]; }` | Logical area of a level. Connector carries optional `BoundingPolygon2D` for the transition between sections. |
| Row | `ParkingRow { ParkingRowId id; ParkingSpot spots[]; }` | A row of spots. |
| Spot | `ParkingSpot { ParkingSpotId id; }` | An individual parking spot. |

A minimal facility has at least one of each level — no level may be skipped. Connections between levels and between sections are stored in *both* connected elements.

Parking facility hierarchy with connectors at the level (ramp) and section (between sections of one level) layers:

![Parking facility hierarchical structure](_sources/nds/venue/parking_files/parking_facility%281%29.png)

Parking rows and spots are physically represented by **road-surface polygons** (typically `RoadSurfacePolygonPhysicalType.PAVED`, `RoadSurfacePolygonLogicalType.PARKING`). Markings between spots are `MarkingBoundaryType` lines on the road surface. The geometries live in the Lane module's road-surface layer.

### Parking facility relations

Three relation choices express how parking-facility elements link to the lane network and to POIs:

- `ParkingRangeRelationType` ∈ {`PART_OF_SECTION`, `ACCESS_PARKING_ROW`} — used in lane-range maps.
- `ParkingPositionRelationType` ∈ {`PART_OF_SECTION`, `ACCESS_PARKING_SPOT`, `ROAD_NETWORK_ACCESS_ROAD_REFERENCE`, `ROAD_NETWORK_ACCESS_LANE_REFERENCE`, `ROAD_NETWORK_ACCESS`} — used in lane-position maps. The `ROAD_NETWORK_ACCESS_*` cases relate a position inside the parking facility to a road / lane group of the *outside* network. `ROAD_NETWORK_ACCESS` marks a position as the entry / exit of the facility itself.
- `ParkingRelationType` ∈ {`PART_OF_SECTION`, `PART_OF_ROW`, `PART_OF_SPOT`, `IS_SECTION`, `IS_ROW`, `IS_SPOT`} — used for road-surface and POI relations. `IS_*` means the related feature distinctly *is* a parking element; `PART_OF_*` means the feature is a part of (e.g. a walkway road surface inside a section).
- `RoadNetworkAccessType` is used to select which kind of network access reference applies.

The relation layer ties parking-row spots to **positions** along the lane group (numbered position validities 1–7) for `ACCESS_PARKING_SPOT`, and the row across the bottom is bound by a **range** validity (purple bar):

![Parking facility relations to lane group](_sources/nds/venue/layer_files/parking_facility_relations%281%29.png)

### Venue layers

| Layer | Content |
|---|---|
| `venue.layer.ParkingFacilityLayer` | Logical parking-facility hierarchy |
| `venue.layer.ParkingFacilityRelationLayer` | Relations from parking elements to lanes / road surfaces / POIs |
| `venue_details.layer.ParkingFacilityAttributeLayer` | Per-element attributes |

A parking facility's complete information is spread across many layers (from Venue, Lane, Localization, POI, Characteristics, Rules, Display modules).

### Venue Details — per-element attributes

- `ParkingFacilityAttributeType` ∈ {`PARKING_FACILITY_SIZE`, `PROHIBITED_ACCESS`}.
- `ParkingLevelAttributeType` ∈ {`PARKING_LEVEL_NAME`, `PROHIBITED_ACCESS`, `PARKING_LEVEL_SLOPE`}.
- `ParkingSectionAttributeType` ∈ {`PARKING_SECTION_TYPE`, `PROHIBITED_ACCESS`}.
- `ParkingRowAttributeType` ∈ {`PARKING_ROW_NAME`, `PARKING_ROW_LAYOUT`, `PARKING_RESTRICTIONS`}.
- `ParkingSpotAttributeType` ∈ {`PARKING_SPOT_NUMBER`, `PARKING_SPOT_AVAILABLE`, `PARKING_RESTRICTIONS`, `PARKING_SPOT_PRIVATE_PARKING_DETAILS`}.

#### Venue Details — value enums

- `ProhibitedAccess` (subtype) — flag indicating no public access.
- `ParkingSectionType` ∈ {`SELF`, `CUSTOMER`, `RENTAL`, `HOTEL`, `PRIVATE`, `VALET`, `AUTOMATED_VALET`, `AVP_DROP_OFF`, `AVP_PICK_UP`, `AVP_DROP_OFF_PICK_UP`}.
- `ParkingRestrictions` (bitmask) ∈ {`CONDITIONAL_ONLY` (0 — no special restriction; conditions need to be checked), `ACCESSIBLE` (impaired-mobility), `ELECTRIC_VEHICLE`, `FAMILY`, `WOMEN`, `PRIVATE`, `VISITOR`}.
- `ParkingOrientation` ∈ {`PARALLEL`, `DEGREE_45`, `DEGREE_60`, `DEGREE_75`, `PERPENDICULAR`} — orientation of parking spots within a parking row.
- `ParkingRowLayout` — structure carrying the row's `ParkingOrientation` plus other geometric properties.
- `PrivateParkingDetails` — structure for private-parking sub-details (owner / contract / reservation requirements).
- `ParkingFacilitySize` (subtype, integer count of spots).
- `ParkingLevelName` / `ParkingRowName` / `ParkingSpotNumber` — `string` subtypes with the human-readable identifiers (e.g. "P2", "Row C", "12A").
- `Available` — uint8 0–100 % availability indicator (occupancy as a free-spots percentage).
- `ParkingLevelSlope` — slope subtype on the level's vertical incline (used for AVP path planning).

### Venue Reference

Carries the IDs (`ParkingFacilityId`, `ParkingLevelId`, `ParkingSectionId`, `ParkingRowId`, `ParkingSpotId`) and reference structures used by attribute modules to point at venue elements.

## Localization module

Localization objects are real-world objects that vehicle sensors detect to determine vehicle position. Four kinds:

### Landmarks

A landmark is a classified geometric object with optional detail. Three geometry variants:

- **Line geometries** (`LandmarkLine`) — typed with `LandmarkLineType` ∈ {`GUARDRAIL_POST`, `LIGHT_POLE`, `DELINEATOR_POST`, `REFLECTOR_POST`, `GANTRY_POLE`, `SIGNPOST_POLE`, `POLE_UNKNOWN`, `CURB`, `WALL_FLAT`, `WALL_TUNNEL`, `BARRIER_JERSEY`, `BARRIER_SOUND`, `BARRIER_CABLE`, `GUARDRAIL`, `FENCE`, `CLIFF`, `DITCH`, `LINE_PILLAR`}.
- **Planar polygon geometries (2D)** (`LandmarkPolygon`) — typed with `LandmarkPolygonType` ∈ {`SIGN_BOUNDING_BOX`, `SIGN`, `PERPENDICULAR_WALL`, `OVERHEAD_STRUCTURE`, `SPEED_BUMP`, `BUILDING_DOOR`, `BUILDING_WINDOW`, `BUILDING_ROOF`, `BUILDING_BRACE`, `FIDUCIAL_MARKER`}.
  - For signs there is `LandmarkSignType` ∈ {`DETAILED_SHAPE`, `TRIANGLE_TIP_UP`, `TRIANGLE_TIP_DOWN`, `RECTANGLE`, `ROUND`, `OCTAGON`, `DIAMOND`, `CROSSBUCK`, `ELLIPSE`, `UNKNOWN`}.
  - `LandmarkSignDetails` carries a `LandmarkSignDetailsType` bitmask ∈ {`MEANING`, `DIAMETER`, `TEXT`, `NUMBER`} (which detail fields are populated), an optional `LandmarkColor`, and other sign-face properties.
  - **Fiducial markers** — `FiducialMarkerSystemType` ∈ {`AR_TOOLKIT`, `AR_TAG`, `AR_UCO`}; `FiducialMarkerDetails` carries the marker ID and system info.
- **Polygon mesh geometries (3D)** (`LandmarkMesh`) — typed with `LandmarkMeshType` ∈ {`TRAFFIC_LIGHT_BOX`, `BOX`, `PILLAR`, `STREET_LIGHTS`, `WALL`, `ACCESS_BOOTH`, `TICKET_MACHINE`, `BUILDING_CEILING_BEAM`, `BUILDING_COLUMN`, `BUILDING_CONNECTING_RAMP`, `BUILDING_STAIRS`}.

Each landmark has `LandmarkId` (Var4ByteId) and `LandmarkConfidence` (uint8 0–100).

A compound vertical sign — left: 2-pole road-side sign, line-landmarks for poles + planar-polygon landmark for the sign panel. Right: 3-pole gantry sign without explicit pole diameter:

![Compound vertical sign landmarks](_sources/nds/localization/types_files/landmarks_compound_vertical%281%29.png)

`LandmarkSignType.DETAILED_SHAPE` — used when the planar sign-bounding-box is not a regular shape but follows the actual sign outline (e.g. multi-panel motorway signs):

![Sign with detailed shape](_sources/nds/localization/types_files/landmark_signs_detailed_shape%285%29.png)

`LandmarkSignType.SIGN_BOUNDING_BOX` — sign represented by a generic bounding box rather than a precise outline:

![Sign with bounding box](_sources/nds/localization/types_files/landmark_signs_bounding_box%285%29.png)

Compound horizontal sign — multiple poles holding a single sign panel:

![Compound horizontal sign](_sources/nds/localization/types_files/landmark_compound_sign%284%29.png)

Horizontal landmark lines — used for elements oriented along the ground (e.g. road-edge curbs):

![Horizontal landmark lines](_sources/nds/localization/types_files/landmark_lines_horizontal%281%29.png)

`LandmarkPolygonType.PERPENDICULAR_WALL` — wall planar-polygon perpendicular to the road surface:

![Perpendicular wall — vertical](_sources/nds/localization/types_files/landmark_perpendicular_wall_and_overhead_structure%285%29.png)

Tilted variant — perpendicular-wall landmark on a sloped surface:

![Perpendicular wall — tilted](_sources/nds/localization/types_files/landmark_perpendicular_wall_tilted%285%29.png)

### Obstacles

`ObstacleType` ∈ {`HORIZONTAL`, `VERTICAL`} (one bit). Obstacles are 3D-line geometries either horizontal or vertical to the road surface, with no IDs and no classification beyond the orientation bit.

Examples — a horizontal obstacle running along the top of a barrier (left), a vertical pole, and a row of obstacles along a guardrail (right):

![Obstacles — horizontal and vertical line geometries](_sources/nds/localization/types_files/obstacles%285%29.png)

### Occupancy grids

Use the Core `GridLayer` template. An `OccupancyGridId` keys a grid; each cell carries `OccupancyProbability` (0–100% probability that the cell is occupied).

Visualization — bright cells indicate "occupied" probability, dark cells indicate "free space" (drivable). The road surface itself stands out as the dark corridor:

![Occupancy grid visualization](_sources/nds/localization/types_files/occupancy_visualization%285%29.jpg)

Overlapping occupancy grids — multiple grids of the same `GRID_TYPE` cannot overlap, but grids of different types can be stacked at the same location:

![Overlapping occupancy grids](_sources/nds/localization/types_files/occupancy_overlapping_grids%285%29.png)

Vertical compression — for indoor / multi-story scenarios, occupancy grids can be compressed vertically by collapsing repeated cells:

![Occupancy vertical compression](_sources/nds/localization/types_files/occupancy_vertical_compression%285%29.png)

### Point cloud objects

Unclassified clusters of points in 3D space matchable to vehicle-sensor pointclouds. Each has a unique `PointCloudObjectId`. `PointCloudObject` carries the compressed point data (Google **Draco** 3D compression) and a `PointCloudObjectOrientation`.

### Localization layers

| Layer extern | Content |
|---|---|
| `localization.layer.LandmarkLayer` | All landmarks with geometries |
| `localization.layer.ObstacleLayer` | Obstacles |
| `localization.layer.OccupancyGridLayer` | Grid layer instantiated for occupancy probabilities |
| `localization.layer.PointCloudLayer` | Point cloud objects |
| `localization.layer.RoadLandmarkLayer` | Relations: road ↔ landmark |
| `localization.layer.LaneLandmarkLayer` | Relations: lane group ↔ landmark |
| `localization.layer.RoadSurfaceLandmarkLayer` | Relations: road surface ↔ landmark |

### Localization attributes

Attribute types model relations between localization objects and roads / lanes / road surfaces, plus per-object metadata. The relation layers above use these attribute maps.

## Vehicle module

Models **service-based e-horizons** for autonomous-driving and ADAS use cases. The horizon service computes most-probable-path (MPP) candidates given a list of vehicle poses and a horizon length in meters, then returns a network of horizon paths each carrying its own geometry plus a list of road-location segments for attribute attachment.

### Constants

- `VEHICLE_HORIZON_SERVICE = "vehicle.services.VehicleHorizonService"` — the service identifier.
- `VEHICLE_SERVICE_METADATA = "vehicle.metadata.VehicleRegistryMetadata"` — the registry-metadata extern.

### Horizon structures (`vehicle.types`)

- `Horizon { numPaths; HorizonPath horizon[numPaths]; HorizonPathId mostProbablePath[]; }` — a network of paths with one or more designated MPPs.
- `HorizonPath { HorizonPathId pathId; HorizonPathId parentPathId; varsize parentSegmentIndex; RoadLocationPath path; }` — a path is anchored to a parent path at a specific segment index, allowing the network to branch.
- `PoseRoadPathMatched { HorizonPathId id; HorizonPathOffset offset; optional altitude; optional Heading heading; … }` — an in-vehicle pose that has been map-matched onto a horizon-path coordinate system.
- `HorizonPathId`, `HorizonPathOffset` — identifier and along-path offset subtypes.

### Vehicle PubSub topics (`vehicle.topics`)

| Topic | Wire path | Payload |
|---|---|---|
| `PoseRawTopic` | `nds/vehicle/+/pose/raw` | Raw vehicle pose (lat/lon/heading) |
| `PoseGeoMatchedTopic` | `nds/vehicle/+/pose/geomatched` | Pose snapped to a geographic position |
| `GeoRoadNetworkTopic` | `nds/vehicle/+/path/network` | Probable road network ahead (a `Horizon`) |
| `MppTopic` | `nds/vehicle/+/path/mpp` | The current MPP path-id sequence with timestamp |
| `MatchedGeoRoadNetworkTopic` | `nds/vehicle/+/path/network/matched` | The road network with the vehicle pose pre-matched |

The `+` placeholder is replaced with the vehicle's `NodeId` so each vehicle has its own topic namespace.

### Vehicle service (`vehicle.services`)

`VehicleHorizonService` exposes the horizon RPC. The request includes the current vehicle poses and a desired horizon length in meters; the response is a `Horizon` plus an MPP list.

### Vehicle Reference module (`vehicle_reference`)

Defines the validity model used by attribute modules that decorate horizon paths (per-`HorizonPathId` ranges, mirroring `road_reference` validities but keyed to horizon-path identifiers).

## Cross-module conventions

### Validity / direction model

Every attribute attached to a road / lane / road-location has:

- A **reference** — directed (positive / negative direction) or undirected (`IN_BOTH_DIRECTIONS`).
- A **validity** — `COMPLETE`, `POSITION`, `GEOMETRY`, `GEOMETRY_OFFSET`, `PERCENTAGE`, `LENGTH` (or feature-specific extensions). Validities can be ranges (start + end) or points.
- Optional **conditions** (Core conditions list, AND-combined).
- Optional **properties** — type-specific metadata for the attribute (icon reference, source / age / confidence, attribute reason, toll payment list, disputed entity, ...).

For lane-group level attributes, `LaneGroupRangeValidity` distinguishes:

- `completeGroup = true` — applies to all lanes.
- `completeGroup = false` — `ranges[]` of `LaneRange { LaneValidityType (NONE / COMPLETE / POSITION / RANGE / PERCENTAGE / LENGTH); LaneValidityDirection (POSITIVE / NEGATIVE / BOTH); inner choice }`. Order of `LaneRange` entries matches the lane order (right-to-left in digitization direction).

`LaneGroupRangeValidity` is also used for transition-level attributes via `LaneGroupTransitionReference`, with optional `LanesInOption` to select lane subsets within the transition.

### Tile borders

- Roads, lane groups, and any feature geometry crossing a tile border are split, with **artificial intersections** / **border lane groups** introduced to keep each tile self-contained.
- Connecting features across tiles is done by matching positions on the shared border (`onBorder = true`) and using `TileBorderIndicator` (`NORTH`, `NORTH_EAST`, `EAST`, …) to identify the adjacent tile.
- Intersections, lane-group connectors, ADAS-geometry endpoints, and road-geometry endpoints on tile borders are stored in **both** adjacent tiles (or all four at corners) — a deliberate exception to the southwest rule.
- Feature aggregation on upper tile levels (used for routing scale changes) keeps connector positions stable so virtual upward / downward references can be resolved by position-matching.

### Identifiers

- `Var4ByteId` is the standard 4-byte tile-unique ID type used for `RoadId`, `LaneId`, `LaneGroupId`, `BoundaryId`, etc. ID `0` is reserved as a terminator value (e.g. `LaneGroupId.id = 0` for "no successor").
- `Var4ByteDirectedReference` is `Var4ByteId` plus a sign bit indicating direction relative to the digitization direction of the source feature.
- `GlobalSourceId` is a cross-tile feature identifier for stable references across map updates and tile splits. Used by `GLOBAL_SOURCE_ID` attributes and by `TollStationId`.
- `RoadLocationId` is a 16-byte globally-unique location ID + 1-byte branch ID, used by indirect cross-tile references and by `ROAD_LOCATION_ID` attributes.

### Layer extern strings

Every published layer has a string extern identifier of the form `<module>.layer.<LayerName>`, matched at runtime against `smart.types.DataLayer.layer`. Examples: `road.layer.RoadLayer`, `lane.layer.LaneLayer`, `lane.layer.RoadSurfaceLayer`, `adas.layer.AdasRoadLayer`, `characteristics.layer.RoadCharacteristicsLayer`, `rules.layer.LaneRulesLayer`, `traffic.layer.RoadTrafficLayer`, `localization.layer.LandmarkLayer`, `display.layer.Display2DLayer`, `display.layer.Display3DLayer`, `display.layer.IconLayer`, `venue.layer.ParkingFacilityLayer`, `routing.services.RoutingService`, `routingdata.layer.RoadRoutingLayer`, `instructions.layer.RoadInstructionsLayer`, `name.layer.RoadNameLayer`, `poi.layer.PoiLayer`, `drivepath.layer.DrivePathLayer`. Layer metadata externs follow the same pattern with `.metadata.<LayerName>Metadata`.

### Relation layers

Relations between features in different modules (roads ↔ landmarks, lane groups ↔ road surfaces, POIs ↔ display areas, parking elements ↔ lanes, drive paths ↔ roads / lanes) are expressed via dedicated **relation layers** that use the same attribute-map / attribute-set machinery as ordinary attribute layers. The relation type plays the role of `ATTR_T`, the relation value is the foreign feature reference. This keeps all cross-module linkage uniform.

### Versioning

Every module declares `NAME` (e.g. `"LANE"`), `VERSION` (e.g. `"2026.04"`), and `MIN_VERSION`. NDS.Live publishes versions on a quarterly cadence; modules can be served at different versions within the same smart layer endpoint provided each layer's metadata declares its specific module version.

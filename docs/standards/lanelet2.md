# Lanelet2 (incl. Autoware extensions) — exhaustive standard reference

Objective survey of the Lanelet2 HD-map data model. This document is a faithful description of the standard as published by FZI Forschungszentrum Informatik (the Lanelet2 core authors at the [Karlsruhe Institute of Technology](https://www.mrt.kit.edu/)), supplemented by the Autoware Foundation's [`autoware_lanelet2_extension`](https://github.com/autowarefoundation/autoware_lanelet2_extension) package and the [Autoware vector-map requirements documentation](https://github.com/autowarefoundation/autoware-documentation). Autoware-specific extensions are flagged inline with **(Autoware)** so the stock-vs-extension distinction stays unambiguous.

This is a reference, not a tutorial. It reproduces every controlled-vocabulary table, every primitive's structural contract, every regulatory-element subtype, every validator, and every IO/projection variant published in the source repos. Diagrams are reproduced from the canonical sources.

## Table of contents

1. [Architecture & data model](#1--architecture--data-model)
2. [Tag vocabulary — LineString, Lanelet, Area](#2--tag-vocabulary)
3. [Stock regulatory elements](#3--stock-regulatory-elements)
4. [Autoware regulatory elements](#4--autoware-regulatory-elements)
5. [Geometry algorithms](#5--geometry-algorithms)
6. [IO formats — OSM XML extension and binary](#6--io-formats)
7. [Coordinate frames and projections](#7--coordinate-frames-and-projections)
8. [Routing graph and traffic rules](#8--routing-graph-and-traffic-rules)
9. [Validation rules](#9--validation-rules)
10. [Lanelet1 → Lanelet2 migration](#10--lanelet1--lanelet2-migration)
11. [Autoware vector-map requirements (per-category specs)](#11--autoware-vector-map-requirements)
12. [Sources & references](#12--sources--references)

## Bibliographic citation

Poggenhans, F., Pauls, J.-H., Janosovits, J., Orf, S., Naumann, M., Kuhnt, F., & Mayr, M. (2018). *Lanelet2: A High-Definition Map Framework for the Future of Automated Driving.* In Proc. IEEE Intelligent Transportation Systems Conference (ITSC), Hawaii, USA. [PDF](_sources/lanelet2/papers/Poggenhans2018Lanelet2.pdf)

License: BSD 3-Clause (FZI core); Apache-2.0 (Autoware extension).

---

# 1 — Architecture & data model

> Source files cited in this section: [`README.md`](_sources/lanelet2/README.md) · [`Architecture.md`](_sources/lanelet2/core_doc/Architecture.md) · [`LaneletPrimitives.md`](_sources/lanelet2/core_doc/LaneletPrimitives.md) · [`Forward.h`](_sources/lanelet2/fzi_include/Forward.h) · [`Attribute.h`](_sources/lanelet2/fzi_include/Attribute.h) · [`Primitive.h`](_sources/lanelet2/fzi_include/core_primitives/Primitive.h) · [`LaneletMap.h`](_sources/lanelet2/fzi_include/LaneletMap.h)

## 1.1 — Overview

Lanelet2 is a C++ library (with Python bindings) for representing and manipulating high-definition map data for automated driving. Its design pillars are:

- **2D and 3D support** — every primitive carries 3D coordinates internally; `Point2d` / `LineString2d` views drop the z component for geometry that is naturally planar.
- **Consistent modification** — primitives are *views* over shared data; modifying one observed copy immediately propagates to every other view of the same data.
- **Lane-change support** — lane-change permissibility is encoded directly in LineString tags so the routing graph can treat lateral transitions as first-class edges.
- **Per-participant routing** — separate routing graphs are built per participant type (vehicle, pedestrian, bicycle, …); traffic rules differ per participant.
- **Customization points** — new traffic rules, routing costs, parsers and regulatory-element types can be plugged in without modifying the core.
- **Accurate WGS84 ↔ metric projection** — multiple projection variants (UTM, Mercator, Local Cartesian, Geocentric) cover both global and local-frame use cases.
- **OSM-XML IO** — Lanelet2's primary on-disk format extends OpenStreetMap XML with an `<id>`-based reference scheme; a binary format ships alongside.
- **Boost.Geometry integration** — every primitive is registered with `boost::geometry`, so distance / intersection / area computations work directly on Lanelet2 types.

![Lanelet2 example image](_sources/lanelet2/core_doc_images/lanelet2_example_image.png)

## 1.2 — Architectural principles

### 1.2.1 — Data sharing (pointer-backed primitives)

Every Lanelet2 primitive that has a unique ID is unique across the whole map. Because multiple primitives may reference the same element (e.g. two adjacent Lanelets sharing a LineString as their inner boundary), Lanelet2 forbids deep copying of the underlying data — duplication would put the map into an inconsistent state if a later modification updated only one of the copies.

The library solves this by separating *primitives* from their *data*:

- A `Lanelet`, `LineString3d`, `Point3d`, etc. is itself a thin handle that holds a `std::shared_ptr<DataT>` to the actual underlying record.
- All primitives are cheap to copy (copy of the shared pointer, not the data).
- Modifications applied through any one handle are observed by every other handle of the same data.

This enables a uniform 2D / 3D / inverted view model:

| View | Returned by | Notes |
|---|---|---|
| `Point3d` ↔ `Point2d` | `LineString3d::operator[]` vs `LineString2d::operator[]` | The 2D variant drops `z`. Conversion `Point2d → Point3d` is free (same underlying data). |
| `LineString3d` ↔ `LineString2d` | direct cast | same as above, applied to a LineString of `Point3d` vs `Point2d` |
| Inverted LineString | `linestring.invert()` | Returns the same underlying data with reversed iteration; identical type, costs only a pointer flip |
| `ConstX` views | implicit conversion from `X` | Disables write access through the entire downstream hierarchy (see § 1.2.3) |

#### Cache invalidation — two known exceptions

Two derived data structures are cached for performance and **do not auto-invalidate** when underlying data changes:

1. **Lanelet centerline** — derived from left + right bounds at first call. If the left or right LineString is modified after the centerline is computed, the cached centerline becomes stale. Reset manually via `Lanelet::resetCache()`.
2. **`LaneletMap` spatial trees** — for nearest-point and bounding-box queries. If a Point used inside the map is modified, the tree still references the old coordinate.

The general rule: when modifying a map, know which queries are about to run.

### 1.2.2 — Composability (compound primitives)

Lanelet2 promotes composition over duplication. The same handle pattern that powers single primitives also powers compound primitives:

| Compound type | Wraps | Behaves like |
|---|---|---|
| `CompoundLineString3d` | `vector<LineString3d>` | Single LineString, with `size()` returning the sum of points and `[]` indexing across boundaries |
| `CompoundPolygon3d` | `vector<LineString3d>` (outer ring) | Single Polygon |
| `LaneletSequence` | `vector<Lanelet>` | Single Lanelet, with the bounds being concatenations of the constituents' bounds |
| `LineStringOrPolygon` | one of `LineString3d` / `Polygon3d` | Sum-type for regulatory-element references that admit either shape |
| `LaneletOrArea` | one of `Lanelet` / `Area` | Sum-type for situations where either is an acceptable parent |

A compound is itself a thin handle (it holds a vector of pointers). Modification of one constituent is visible through the compound; the inverse is not.

### 1.2.3 — Const correctness

Lanelet2 takes immutability seriously. If a function accepts `const X` or `ConstX`, the contract is that the underlying data **and every derived view** are read-only:

- `LineString3d` ↔ writable. Indexing yields `Point3d`.
- `ConstLineString3d` ↔ read-only. Indexing yields `ConstPoint3d`. There is no path back from `ConstPoint3d` to `Point3d` — the type system enforces it.

This means a function signature like `void f(ConstLanelet)` is a hard guarantee that the caller's map will not be mutated. Const correctness propagates through:

- LineString views derived from a Lanelet
- Regulatory-element references on a Lanelet
- Compound types built from const sources

### 1.2.4 — Modularity

Roads vary across countries, road participants, and use cases. Lanelet2 is built around **plug-in extension points** so the core stays small while regional and project-specific behavior live in plug-ins:

| Extension point | What you plug in | Example |
|---|---|---|
| Tags on primitives | Arbitrary `key=value` pairs | New per-country sign codes, project-specific debug tags |
| `RegulatoryElement` subclasses | Custom rule types | Autoware adds 10+ subtypes (see § 4) |
| `TrafficRules` | Per-locale interpretation of a map | German rules, US rules, Autoware traffic rules |
| `RoutingCost` | Cost function for graph edges | Distance, time, lane-change penalty |
| `IoHandler` | Map serialization formats | OSM XML, binary, custom |
| `Projector` | Coordinate-system conversion | Mercator, UTM, LocalCartesian, Geocentric, MGRS (Autoware) |

All extension points are registered through factories. Built-ins ship in the core packages; user extensions are loaded as additional libraries that register at startup.

### 1.2.5 — Geometry calculations (Boost.Geometry registration)

Every Lanelet2 primitive is registered as a Boost.Geometry shape. Standard operations work directly:

```cpp
double d = boost::geometry::distance(point1, point2);     // 3D if both are Point3d, else 2D
double a = boost::geometry::area(area.outerBoundPolygon());
auto box = boost::geometry::return_envelope<BoundingBox3d>(lanelet);
```

There is one wart: const-correctness and Boost.Geometry's template meta-programming do not always interact cleanly. When mixing `Const` and non-const inputs in a single Boost.Geometry call, the compiler can produce hundreds of lines of error output. Lanelet2's [`GeometryPrimer.md`](_sources/lanelet2/core_doc/GeometryPrimer.md) documents the pattern that works around this — see § 5 below.

## 1.3 — Primitives

Lanelet2 divides the world into **six primitive types**, organized in a containment hierarchy.

| Primitive | Fundamental shape | Built from | Referenced by | Purpose |
|---|---|---|---|---|
| **Point** | (x, y, z) | — (atomic) | LineString, Polygon | Coordinate carrier; rarely meaningful alone |
| **LineString** | ordered sequence of Points, linearly interpolated | Points | Lanelet, Area, RegulatoryElement (`refers`, `ref_line`, …) | Physically observable map features (lane lines, curbs, walls, …) |
| **Polygon** | ordered sequence of Points (first ↔ last implicitly closed) | Points | RegulatoryElement | Closed shapes that aren't lanelets/areas (e.g. sign footprints) |
| **Lanelet** | drivable strip = (left LineString, right LineString) — same direction | LineStrings | RegulatoryElement | Atomic, traffic-rule-uniform section of a single lane |
| **Area** | clockwise outer ring of LineStrings + optional CCW hole rings | LineStrings | RegulatoryElement | Undirected-traffic surface (square, parking lot, emergency lane) |
| **RegulatoryElement** | rule-tag + role-tagged references to other primitives | refs to any of the above | Lanelet, Area | Traffic rule (light, sign, right-of-way, speed limit, …) |

Common attributes inherited by every primitive:

| Field | Required | Notes |
|---|---|---|
| `id` | yes | Globally unique 64-bit integer within a map; user-assigned, library-assignable in fresh maps |
| `attributes` | yes (map of `string → AttributeValue`) | Free-form key/value pairs; tag values can be parsed back to string, int, double, bool, or velocity (see § 1.4) |
| `type` (tag) | conditional | Required on Lanelets / LineStrings / RegulatoryElements; selects which controlled-vocabulary table applies |
| `subtype` (tag) | conditional | Required for several types (regulatory_element, traffic_sign, line_thin, etc.) |
| `no_issue` (tag) | optional | When `yes`, suppresses warnings on this primitive from `lanelet2_validation` |

### 1.3.1 — Point

A Point is the atomic coordinate carrier: an ID + 3D coordinate + attributes.

**Coordinate system:** Lanelet2 assumes maps lie in the x-y plane with z representing height. Height is metric and measured against the WGS84 ellipsoid. A "2.5D" approach is common — height generally 0, deviating only to disambiguate bridges/tunnels — but routing must be configured carefully so a height delta of 1 (meaning a different layer) isn't misread as a 1-meter conflict.

**Use cases for individual Points:**

- Endpoints of a dashed line segment (the *only* situation in which an individual Point's tags are semantically meaningful — see § 2 dashed-line endpoint tags `type=begin` / `type=end`).
- Light-bulb positions inside an Autoware `light_bulbs` LineString (per-bulb `color` + `arrow` tags — see § 4).
- Standalone points for AprilTag / reflector landmarks (Autoware `pose_marker` LineStrings — see § 4).

### 1.3.2 — LineString

![LineString — primary data carrier](_sources/lanelet2/core_doc_images/linestring.png)

LineStrings are the building block of every physically-observable feature: lane markings, curbs, walls, road borders, traffic-sign footprints, traffic-light footprints. They are ordered sequences of Points with linear interpolation between consecutive Points.

**Validity constraints:**

- ≥ 1 Point
- No self-intersection
- No consecutive duplicate Points (`p1 → p2 → p2 → p3` is invalid)
- A `type` tag is required so the LineString's purpose can be determined (validated by `MandatoryTags` validator — see § 9)

**Key operations:**

- `invert()` — returns a view with reversed point order; the same underlying data
- `front()` / `back()` — first / last Point
- `size()` — number of Points
- iteration, indexing, slicing — all support both 2D and 3D Point views

For controlled-vocabulary `type=` and `subtype=` values, see § 2.

### 1.3.3 — Polygon

A Polygon is structurally similar to a LineString — an ordered sequence of Points — but with the first and last Points implicitly connected to close the shape. Polygons are rarely used to carry mapping information directly; their typical role is to attach customized region-of-interest information that doesn't fit the Lanelet/Area model (e.g. the footprint of a traffic sign, an explicit detection-area polygon for an Autoware regulatory element, a building outline as ad-hoc metadata).

### 1.3.4 — Lanelet

![Lanelet — atomic lane segment](_sources/lanelet2/core_doc_images/lanelet.png)

A Lanelet represents an **atomic** section of a lane — atomic in the sense that traffic rules (including lane-change permissibility) do not change along its length.

**Structure:**

- Exactly one **left** LineString and one **right** LineString.
- Both LineStrings must point in the same direction. For two adjacent opposing-direction Lanelets, one of them holds an inverted LineString as its border. The OSM IO handler does the alignment automatically when loading.
- An optional **centerline** LineString. If supplied, it must lie inside the bounded area and not touch the boundaries. If omitted, Lanelet2 computes one on first request (and caches it — see § 1.2.1 cache invalidation note).

**Connectivity rules:**

- Adjacent Lanelets share endpoints — Lanelet2 detects adjacency by comparing endpoint Point IDs. Same-direction adjacency (drive-through-and-out) shares the back of one with the front of another. Lateral adjacency (lane-change-able) shares an entire boundary LineString.
- The type / subtype of the shared boundary LineString determines whether a lane change is permitted (e.g. `line_thin / dashed` → permitted; `line_thin / solid` → not permitted).
- Lanelets may **diverge**: one Lanelet can have multiple successors at a fork; multiple Lanelets can share one successor at a merge.

**Required determinable properties:**

1. **Speed limit** — must be derivable, either via:
   - A `SpeedLimit` regulatory element referenced by the Lanelet, or
   - The Lanelet's `location` tag (e.g. German urban → 50 km/h default — see [`GermanTrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/GermanTrafficRules.h))
2. **Participants** — every Lanelet must declare which participant types may use it (vehicle, pedestrian, bicycle, …). Done via `participant:*` tags or `subtype` defaults.
3. **One-way vs bidirectional** — defaults to one-way; tag `one_way=no` to mark bidirectional.

A Lanelet may reference any number of regulatory elements; the same regulatory element can be referenced by multiple Lanelets.

### 1.3.5 — Area

![Area — undirected traffic surface](_sources/lanelet2/core_doc_images/area.png)

An Area represents a surface within which traffic flows in **undirected** fashion — squares, parking lots, emergency lanes, plazas. Multiple entry/exit points are allowed; traffic rules must not change within the Area.

**Structure:**

- An ordered list of LineStrings forming the outer boundary in **clockwise** orientation.
- Adjacent Areas must share exactly one LineString to be considered adjacent.
- Lanelets connected to an Area share either an entire LineString (parallel) or share the Lanelet's endpoints with one of the Area's LineString endpoints (lead-in).
- The shared boundary's type determines pass-through permissibility.

**Validity constraints:**

- Non-zero area value
- No self-intersection
- Holes (counter-clockwise LineString lists) are allowed but no Lanelet or Area may exist inside a hole — instead, split the outer Area along the hole's boundary into two pieces.

Area tagging mirrors Lanelet tagging where the concepts overlap (see § 2).

### 1.3.6 — Regulatory Element

![Regulatory element — generic rule expression](_sources/lanelet2/core_doc_images/regulatory_element.png)

Regulatory elements express traffic rules generically. They are *referenced* by Lanelets / Areas to which the rule applies; the regulatory element itself contains:

- A `type=regulatory_element` tag.
- A `subtype=…` tag selecting the rule's category (`traffic_light`, `right_of_way`, `traffic_sign`, `speed_limit`, `all_way_stop`, plus Autoware additions — see § 3, § 4).
- One or more **role-tagged references** — other primitives that play a specific part in the rule (e.g. `refers` = the traffic-light LineString itself; `ref_line` = the stop line).

Regulatory elements are **extensible**. The library ships with the five stock subtypes above; Autoware adds ten more. Project-specific subtypes are added by subclassing `RegulatoryElement` in C++ (see [`BasicRegulatoryElements.h`](_sources/lanelet2/fzi_include/core_primitives/BasicRegulatoryElements.h) for the stock examples) or by using the generic `RegulatoryElement` base directly with the appropriate tags.

## 1.4 — Attribute system

Every primitive carries `attributes: map<string, AttributeValue>`. The library distinguishes:

- **Common tags** — pre-allocated for fast access (e.g. `type`, `subtype`). Stored in a dedicated record.
- **Custom tags** — anything else. Stored in a generic key/value map.

`AttributeValue` is a thin wrapper that lazily parses the string value on demand into:

| Output type | Method | Examples |
|---|---|---|
| `string` | `value()` | `"line_thin"`, `"de206"` |
| `bool` | `asBool()` | `"yes"` → `true`, `"no"` → `false` |
| `int` | `asInt()` | `"50"` → `50` |
| `double` | `asDouble()` | `"3.5"` → `3.5` |
| `Velocity` (with units) | `asVelocity()` | `"50 km/h"` → `Velocity{50, KMH}` |

Tags are conventionally **lowercase + underscored**. Some values have semantic meaning (e.g. `yes` / `no` for booleans) but tag *keys* are open — any new key is allowed and silently round-trips through the IO. Lanelet2 ships well-known keys (the controlled-vocabulary tables in § 2) and recognizes a few more with semantic meaning (e.g. `participant:vehicle`).

## 1.5 — `LaneletMap` — top-level container

A `LaneletMap` is the storage container for an entire HD map. It is structured as a set of layers, one per primitive type:

| Layer | Type stored | Access key | Common queries |
|---|---|---|---|
| `pointLayer` | `Point3d` | ID, nearest, bbox | Find points within radius, find closest point to a query coord |
| `lineStringLayer` | `LineString3d` | ID, nearest, bbox | Find all line markings near a position |
| `polygonLayer` | `Polygon3d` | ID, nearest, bbox | Find polygons containing a position |
| `laneletLayer` | `Lanelet` | ID, nearest, bbox | Find lanelet containing a position; nearest lanelet to a query |
| `areaLayer` | `Area` | ID, nearest, bbox | Find area containing a position |
| `regulatoryElementLayer` | `RegulatoryElementPtr` | ID | Iterate all regulatory elements; find by ID |

Each non-regulatory layer maintains an R-tree spatial index for fast bounding-box and nearest-neighbor queries. The R-tree is built lazily and **does not auto-update** if a Point used inside the indexed primitive is modified — see § 1.2.1.

`LaneletMap` does **not** provide routing — that lives in `lanelet2_routing::RoutingGraph` (see § 8).

## 1.6 — Object hierarchy summary

The full type hierarchy ([`Forward.h`](_sources/lanelet2/fzi_include/Forward.h) is the canonical declaration):

```
Primitive
├── Point2d / Point3d / ConstPoint2d / ConstPoint3d
├── LineString3d / LineString2d / ConstLineString3d / ConstLineString2d
│   ├── CompoundLineString3d / CompoundLineString2d (+ Const variants)
│   └── Hybrid views with auto-conversion to inverted/2d
├── Polygon3d / Polygon2d (+ Const variants)
│   └── CompoundPolygon3d / CompoundPolygon2d (+ Const variants)
├── Lanelet / ConstLanelet
│   └── LaneletSequence / ConstLaneletSequence
├── Area / ConstArea
└── RegulatoryElement (abstract base)
    ├── TrafficLight             — § 3.1
    ├── RightOfWay               — § 3.2
    ├── TrafficSign              — § 3.3
    ├── AllWayStop               — § 3.4
    ├── SpeedLimit (alias of TrafficSign with sign_type=…)  — § 3.5
    └── (Autoware) AutowareTrafficLight / DetectionArea / RoadMarking /
        SpeedBump / Crosswalk / NoStoppingArea / NoParkingArea /
        BusStopArea / VirtualTrafficLight / Roundabout — § 4
```

Sum types (`LaneletOrArea`, `LineStringOrPolygon`) appear in regulatory-element role signatures where multiple shapes are admissible.

---

# 2 — Tag vocabulary

> Source files cited in this section: [`LinestringTagging.md`](_sources/lanelet2/core_doc/LinestringTagging.md) · [`LaneletAndAreaTagging.md`](_sources/lanelet2/core_doc/LaneletAndAreaTagging.md) · [`lanelet2_format_extension.md`](_sources/lanelet2/autoware_docs/lanelet2_format_extension.md) · [`extra_lanelet_subtypes.md`](_sources/lanelet2/autoware_docs/extra_lanelet_subtypes.md)

Tag values are **always lowercase + underscored**. Some values have semantic meaning (`yes`/`no` for booleans; numeric values may be parsed as int / double / velocity). Tag *keys* are open: any new key is allowed and silently round-trips through the IO layer. The library reserves a controlled vocabulary documented below; user-defined keys / values that fall outside it are accepted but cannot be interpreted by the stock `TrafficRules` / `RoutingGraph` / validators.

LineStrings appear in three contexts: as **lane / area boundary**, as **symbols on the road surface**, or as **traffic sign / light footprints**. The `type` tag distinguishes them.

## 2.1 — LineString tags (lane boundary)

| `type=` | `subtype=` | description | lane change? |
|---|---|---|---|
| `line_thin` | `solid` | a solid lane marking | no |
| `line_thin` | `solid_solid` | a double solid lane marking | no |
| `line_thin` | `dashed` | a dashed lane marking | yes |
| `line_thin` | `dashed_solid` | dashed on the left, solid on the right | left → right: yes |
| `line_thin` | `solid_dashed` | the other way around | right → left: yes |
| `line_thick` | (same subtypes as `line_thin`) | thicker version | varies (mirrors `line_thin`) |
| `curbstone` | `high` | a curbstone too high for a vehicle to drive over | no |
| `curbstone` | `low` | a curb that is low and can be driven over by a vehicle | no |
| `virtual` | — | a non-physical lane boundary, intended mainly for intersections | no |
| `road_border` | — | the end of the road (e.g. start of vegetation) | no |
| `guard_rail` | — | physical guard rail | no |
| `wall` | — | physical wall | no |
| `fence` | — | physical fence | no |
| `zebra_marking` | — | zebra markings on a pedestrian crossing (the painted stripes; the lanelet for pedestrians is its own primitive) | no |
| `pedestrian_marking` | — | other pedestrian-related markings | no |
| `bike_marking` | — | dashed line for bikes | no |
| `keepout` | — | non-drivable region marker | no |
| `jersey_barrier` | — | concrete jersey barrier | no |
| `gate` | — | gate (crossable when open) | no |
| `door` | — | door | no |
| `rail` | — | rail tracks | no |

**Distinction** (per [LinestringTagging.md](_sources/lanelet2/core_doc/LinestringTagging.md)): `road_border` indicates the end of potentially passable area (e.g. vegetation begins beyond it); `curbstone` means there is passable space (e.g. a sidewalk) on the other side of the curb.

The list is open — users can invent new types if needed, but downstream libraries (e.g. participant-aware traffic rules) will fail to interpret tags they don't know.

### 2.1.1 — Lane-change override

If the inferred lane-change permissibility from the boundary type is wrong for a particular case, override with explicit tags:

- `lane_change=yes` — both directions allowed
- `lane_change:left=<yes/no>` and `lane_change:right=<yes/no>` — both must be set when this form is used; partial specification is invalid

### 2.1.2 — Optional LineString tags

| Tag | Type | Notes |
|---|---|---|
| `width` | float (m) | Line width. The LineString is then interpreted as the *centerline* of a wider object. |
| `height` | float (m) | Object height. The LineString is then interpreted as the *lower outline / lowest edge* of the object. |
| `temporary` | yes/no | Construction-zone markings. |
| `color` | string | Line color. White is the default. Other values (`yellow`, `red`, etc.) are accepted. |

### 2.1.3 — Per-Point tags inside a LineString

Dashed lines are stored as a single connecting LineString (not as individual dash segments) so the per-dash position information is preserved by tagging individual Points within the LineString.

| `type=` (on a Point) | meaning |
|---|---|
| `begin` | start of a dash (in the orientation of the LineString) |
| `end` | end of a dash |
| `pole` | position of an individual pole on a guardrail or fence |
| `dot` | position of a dot in a dot-style line marking |

## 2.2 — LineString tags (symbols on the road surface)

Symbols can be relevant for traffic rules. Symbols are represented either by their **outline** (more than two Points) or by their **centerline** (exactly two Points — the constraint on point count is what distinguishes outline from centerline).

| `type=` | `subtype=` | description |
|---|---|---|
| `arrow` | `left` | turn-left arrow |
| `arrow` | `right` | turn-right arrow |
| `arrow` | `straight` | straight arrow |
| `arrow` | `straight_left` | straight + left combo |
| `arrow` | `straight_right` | straight + right combo |
| `arrow` | `left_right` | left + right combo (no straight) |
| `stop_line` | — | stop line painted on the road |
| `yield_line` | — | yield line |
| `zig-zag` | — | zig-zag warning marking |
| `lift_gate` | — | lift-gate marking |
| `bump` | — | speed-bump marking on the road surface |
| `30` / `50` / `70` | — | speed-limit numerals painted on the road |

The list is intentionally incomplete — the spec invites new symbol types as needed.

## 2.3 — LineString tags (traffic sign + light footprints)

Traffic signs use `type=traffic_sign`. They can be represented either by an outline (Polygon) or by a LineString where:

- The first Point is the **left edge** of the sign
- The last Point is the **right edge**
- The LineString marks the sign's **lower edge** (its z-coordinate gives the sign's height above the ground)
- The optional `height` tag encodes the sign's vertical extent

The `subtype` tag carries the actual sign code, encoded as **ISO-3166 country code + sign number**:

| Example `subtype=` | Country | Reference |
|---|---|---|
| `de206` | Germany — stop sign | [German sign codes](https://de.wikipedia.org/wiki/Bildtafel_der_Verkehrszeichen_in_der_Bundesrepublik_Deutschland_seit_2017) |
| `de274-50` | Germany — 50 km/h speed limit | (same; subtype suffix denotes value) |
| `usR1-1` | US — stop sign | [US sign codes](https://en.wikipedia.org/wiki/Road_signs_in_the_United_States) |

Traffic lights use `type=traffic_light`. They can be represented either by a polygon or a LineString. The `subtype` tag carries the bulb-state arrangement:

- `red_yellow_green`
- `red_yellow`
- `red`
- ... (other combinations as needed)

**(Autoware) traffic-light extra mandatory tags** (per [`lanelet2_format_extension.md`](_sources/lanelet2/autoware_docs/lanelet2_format_extension.md)):

- LineString form is **required** (Polygon not allowed). First Point = bottom-left edge, last Point = bottom-right edge.
- `subtype=red_yellow_green` is **required**.
- `height` tag is **required** to encode the light fixture's vertical size.

![Autoware traffic-light LineString convention](_sources/lanelet2/autoware_docs_images/traffic_light.png)

```xml
<way id='13' visible='true' version='1'>
  <nd ref='6' />
  <nd ref='5' />
  <tag k='type' v='traffic_light' />
  <tag k='subtype' v='red_yellow_green' />
  <tag k='height' v='0.5'/> <!-- mandatory in Autoware -->
</way>
```

## 2.4 — Lanelet tags

A Lanelet is a `relation` with `type=lanelet` (the tag is added automatically when writing to OSM if absent). Three pieces of information must be derivable from a Lanelet's tags alone:

1. The **driving direction** (default: one-directional)
2. The **road participants** allowed to use it (default: vehicles only)
3. The **speed limit** (default: country-specific urban limit)

No tag is strictly mandatory, but the map cannot be interpreted reasonably without these three.

### 2.4.1 — Subtype + location → inferred participants + speed

The `subtype` and `location` tags drive the default participant list and speed limit. If `subtype` is omitted, `lane` is assumed. If `location` is omitted, `urban` is assumed.

| `subtype` | `location` | description | inferred participants | speed limit |
|---|---|---|---|---|
| `road` | `urban` | A part of a road in urban region | All vehicles + bikes | City speed limit |
| `road` | `nonurban` | A part of a road in nonurban region | All vehicles + bikes | Nonurban speed limit |
| `highway` | `urban` | A part of a highway in urban region | All vehicles | Urban highway limit |
| `highway` | `nonurban` | A part of a highway in nonurban region | All vehicles | Nonurban highway limit |
| `play_street` | — | A part of a play street | Vehicles + bikes + pedestrians | Play-street speed limit |
| `emergency_lane` | — | Lane for emergency vehicles | Emergency vehicles | Average emergency speed |
| `bus_lane` | `urban` | Lane for buses | Bus + Emergency + Taxi | City speed limit |
| `bus_lane` | `nonurban` | Lane for buses | Bus + Emergency + Taxi | Nonurban speed limit |
| `bicycle_lane` | — | Bike-only lane | Bikes | Average bike speed |
| `exit` | `urban` | Exit area of a house or garage that crosses the crosswalk | Vehicles + bikes + pedestrians | Urban speed limit |
| `walkway` | — | Pedestrian path | Pedestrians | Average pedestrian walking speed |
| `shared_walkway` | — | Path shared by bikes + pedestrians | Bikes + Pedestrians | Average bike/pedestrian speed |
| `crosswalk` | — | Crosswalk lanelet | Pedestrians | Average pedestrian walking speed |
| `stairs` | — | Stairs | Pedestrians | Average pedestrian walking speed |

**Speed-limit semantics:** speed limits are either **mandatory** (a regulation) or **non-mandatory** (a recommendation). The actual value used by `TrafficRules` is `min(actual_limit, average_speed_for_participant)`. If the result came from `average_speed`, it is automatically marked non-mandatory.

The actual interpretation of subtype/location depends on the chosen `TrafficRules` object — the table above lists library defaults; per-country `TrafficRules` may override.

### 2.4.2 — (Autoware) Extra Lanelet subtypes

Autoware adds three Lanelet subtypes for roadside lanes that the stock vocabulary doesn't cover:

| `subtype` | description | Notes |
|---|---|---|
| `road_shoulder` | Roadside lane *with* a passable area outside it (sidewalk, bike lane). Vehicles may use the **entire lane** for temporary parking. | Distinguishes from `pedestrian_lane`, which has stricter clearance rules. |
| `pedestrian_lane` | Roadside lane with **no** passable area outside it. Vehicles parking adjacent must leave **≥75 cm** clearance for pedestrian flow. | Stricter than `walkway`. |
| `bicycle_lane` (format_version ≥ 2) | Bike-only lane. Stock Lanelet2 already has `bicycle_lane`; Autoware tightens adjacency rules: must share a boundary LineString with an adjacent `road` lanelet, and may only connect to other `bicycle_lane`s. In LHT/RHT regions it is on the left/right side of the `road` lanelet respectively. | Vehicles parking on `bicycle_lane` is normally illegal. |

![Road shoulder](_sources/lanelet2/autoware_docs_images/road_shoulder.svg)

![Pedestrian lane](_sources/lanelet2/autoware_docs_images/pedestrian_lane.svg)

![Bicycle lane (Autoware extension)](_sources/lanelet2/autoware_docs_images/bicycle_lane.drawio.svg)

```xml
<!-- road_shoulder example -->
<relation id="120700">
  <member type="way" role="left" ref="34577"/>
  <member type="way" role="right" ref="120694"/>
  <tag k="type" v="lanelet"/>
  <tag k="subtype" v="road_shoulder"/>
  <tag k="speed_limit" v="10"/>
  <tag k="location" v="urban"/>
  <tag k="one_way" v="yes"/>
</relation>
```

### 2.4.3 — Direction (`one_way`)

By default, Lanelets are one-directional; the direction is determined by the order in which the left and right boundary LineStrings are set. The `one_way` tag overrides:

- `one_way=no` — bidirectional Lanelet.
- `one_way:<participant>=<yes|no>` — participant-specific direction (e.g. `one_way:bicycle=no` makes the Lanelet one-way for vehicles but bidirectional for bicycles).
- `one_way` and `one_way:xxx` cannot be combined on the same Lanelet.

**Pedestrians always use Lanelets bidirectionally**, regardless of `one_way` (unless explicitly overridden via `one_way:pedestrian=yes`).

### 2.4.4 — Participant overrides

Inferred participants (from `subtype` / `location`) can be overridden with explicit `participant:*` tags. Once **any** explicit `participant:*` tag is set, all participants must be listed individually — the implicit defaults from `subtype`/`location` are discarded.

| Participant | Sub-categories |
|---|---|
| `vehicle` (all motorized) | — |
| ↳ `vehicle:car` | — |
| ↳ ↳ `vehicle:car:electric` | — |
| ↳ ↳ `vehicle:car:combustion` | — |
| ↳ `vehicle:bus` | — |
| ↳ `vehicle:truck` | — |
| ↳ `vehicle:motorcycle` | — |
| ↳ `vehicle:taxi` | — |
| ↳ `vehicle:emergency` | — |
| `pedestrian` | — |
| `bicycle` | — |

To override, prefix with `participant:`, e.g. `participant:vehicle:car=yes`. The general `vehicle` tag cannot be combined with any `vehicle:xxx` sub-category tag — it is one or the other.

### 2.4.5 — Speed-limit overrides

`speed_limit` overrides the default speed for a Lanelet:

| Tag | Type | Notes |
|---|---|---|
| `speed_limit` | velocity (e.g. `5 km/h`, `30 mph`) | If no unit specified, `km/h` is assumed. |
| `speed_limit_mandatory` | yes/no (default: yes) | Marks the limit as a regulation vs a recommendation. |
| `speed_limit:<participant>` | velocity | Per-participant override. Falls back to `speed_limit` if no participant-specific value matches. If neither is set, 0 km/h. |
| `speed_limit_mandatory:<participant>` | yes/no | Per-participant mandatory flag. |

The spec explicitly recommends **avoiding the override mechanism where possible** — instead, prefer creating a new `TrafficRules` class to cover unmodeled road types, or use `RegulatoryElements` for situational limits.

### 2.4.6 — Other optional Lanelet tags

| Tag | Notes |
|---|---|
| `road_name` | Free-form road name. |
| `road_surface` | Surface material — `dirt`, `asphalt`, `concrete`, etc. |
| `region` | ISO-3166-2 country code; `TrafficRules` may consult this to confirm the right rule set is being applied. |

### 2.4.7 — (Autoware) Mandatory tag: `turn_direction` on intersection lanelets

Autoware adds a `turn_direction` tag that is **mandatory** on lanelets located inside an intersection. It drives the planner's turn-signal intent. Values:

- `left`
- `right`
- `straight`

Lanelets outside intersections do not need (and should not have) this tag.

![Turn direction tagging](_sources/lanelet2/autoware_docs_images/turn_direction.png)

```xml
<relation id='1' visible='true' version='1'>
  <member type='way' ref='2' role='left' />
  <member type='way' ref='3' role='right' />
  <member type='relation' ref='4' role='regulatory_element' />
  <tag k='location' v='urban' />
  <tag k='one_way' v='yes' />
  <tag k='subtype' v='road' />
  <tag k='type' v='lanelet' />
  <tag k='turn_direction' v='left' /> <!-- mandatory at intersections -->
</relation>
```

### 2.4.8 — (Autoware) Optional tag: `direction_change` for direction-change maneuvers

Lanelets that participate in a 3-point-turn or other direction-change maneuver carry `direction_change=yes`. The actual maneuver is encoded as an Area (`type=multipolygon`, `direction_change=yes`) connecting the participating lanelets at their tips.

![Direction-change layout](_sources/lanelet2/autoware_docs_images/direction_change.svg)

Constraints (per [`lanelet2_format_extension.md`](_sources/lanelet2/autoware_docs/lanelet2_format_extension.md)):

- **Separate lanelets per direction.** Forward direction(s) and reverse direction(s) get their own lanelets.
- **Node continuity.** The end nodes of a predecessor lanelet must match the start nodes of its successor along the intended path.
- **Lanelet path length at the cusp.** The path must provide enough length at the direction-change cusp so the vehicle can complete the maneuver without dry-steering.
- **Area outer boundary.** Built from outer LineStrings forming a closed ring (consecutive segments share end nodes).
- **Coincident edges reuse nodes.** Where the Area boundary coincides with a lanelet tip, it must reuse the **same ordered nodes** as that lanelet's left or right boundary LineString — not a duplicated, copied, or offset polyline.
- **Cross-lane planning edge.** The Area boundary segment shared between the two connecting lanelets (formed by nodes belonging to both) must be tagged `subtype=dashed` to enable planning traversal through the Area.
- **No holes.** Inner rings are not allowed; the entire enclosed region is treated as drivable.
- **Shape:** outer ring must be **convex** (no pinched / strongly non-convex outlines). Length ≈ 1.5–2× design vehicle length for tip clearance. Width matches connecting lanes; oversize when uncertain.

### 2.4.9 — (Autoware) Optional tag: `no_drivable_lane`

A lanelet that is outside the operational design domain (ODD) and where the vehicle **must not** drive autonomously is tagged `no_drivable_lane=yes`.

```xml
<relation id="2621">
    <member type="way" role="left" ref="2593"/>
    <member type="way" role="right" ref="2620"/>
    <tag k="type" v="lanelet"/>
    <tag k="subtype" v="road"/>
    <tag k="speed_limit" v="30.00"/>
    <tag k="location" v="urban"/>
    <tag k="one_way" v="yes"/>
    <tag k="participant:vehicle" v="yes"/>
    <tag k="no_drivable_lane" v="yes"/>
</relation>
```

### 2.4.10 — (Autoware) Centerline-handling tags

Default Lanelet2 may compute a centerline implicitly, or use an explicit one if supplied. Autoware adds two opt-in tags to choose centerline-handling semantics:

| Tag | Behavior |
|---|---|
| `overwriteLaneletsCenterlineWithWaypoints` | Convert the explicit centerline to a `waypoints` tag that applies **only** to the ego's path planning (avoids contaminating object-prediction modules). |
| `overwriteLaneletsCenterline` | Use the explicit centerline as-is for both ego planning and downstream modules. Easier to understand but mixes concerns. |

## 2.5 — Area tags

Areas have `type=multipolygon` (the OSM-XML compatibility convention; `type=area` also accepted in input but rewritten to `multipolygon` on output). All Lanelet tags from § 2.4 apply to Areas where the concept makes sense (e.g. `participant:*`, `speed_limit`, `region`, `road_name`).

### 2.5.1 — Area subtypes

| `subtype` | Notes |
|---|---|
| `parking` | Parking lot / shoulder. |
| `freespace` | Drivable open area, no lane structure. |
| `vegetation` | Grass / planted area. |
| `keepout` | Non-drivable, non-physical (e.g. painted hatch). |
| `building` | Building footprint. |
| `traffic_island` | Traffic island / median. |

Special `TrafficRules` objects can interpret these subtypes to determine drivable space (e.g. for parking maneuvers or emergency situations).

### 2.5.2 — (Autoware) Mandatory `area=yes` on regulatory-role polygons

Any Polygon used as a regulatory-element role parameter must carry `area=yes` per Autoware convention. This is a JOSM-compatibility consideration: without `area=yes`, the polygon may not render as a closed shape.

### 2.5.3 — (Autoware) Optional Area tags

| Tag | Behavior |
|---|---|
| `no_obstacle_segmentation_area` | Strip obstacle pointcloud points from inside this polygon. |
| `no_obstacle_segmentation_area_for_run_out` | Variant that affects only the run-out planning module. |
| `obstacle_removal_area` | Strip both pointcloud AND tracked-object detections from inside this polygon. Used by tier4's `obstacle_removal_area_filter`. |
| `hatched_road_markings` | Designated chevron-style avoidance area. Vehicles may enter for obstacle avoidance when needed (legality varies by country). |

## 2.6 — RegulatoryElement tags (generic)

Every RegulatoryElement is a `relation` with `type=regulatory_element` (the tag is auto-added on save if absent). The `subtype` tag selects the specific rule subtype — see § 3 (stock) and § 4 (Autoware extensions).

### 2.6.1 — Common optional tags

| Tag | Default | Notes |
|---|---|---|
| `dynamic` | `no` | Indicates the element's meaning may change based on a condition (e.g. weekend road closure, wet-road speed limit). Default `TrafficRules` ignore dynamic elements; specialized rule classes can resolve them with external context. |
| `fallback` | `no` | Indicates a lower-priority rule, applied only if higher-priority rules are missing or invalid (e.g. right-of-way that takes effect when the intersection's traffic lights fail). |

### 2.6.2 — Roles (`refers`, `cancels`, `ref_line`, `cancel_line`, …)

A regulatory element references other primitives (Points, LineStrings, Polygons, Lanelets, Areas) through **role-tagged relation members**. Every member's `role` attribute names what part it plays in the rule. Multiple members can share the same role if they don't contradict.

Most-common roles:

| Role | Meaning |
|---|---|
| `refers` | The primitive(s) that are the origin of the restriction (the traffic light, the sign, …). Most regulatory elements need this. |
| `cancels` | The primitive(s) that mark the end of the restriction (e.g. end of no-overtaking sign). |
| `ref_line` | The LineString from which the restriction becomes valid. If absent, the whole referencing lanelet/area is affected (with exceptions — for traffic lights, the stop line is at the *end* of the lanelet). |
| `cancel_line` | The LineString from which the restriction is no longer in place. |

Subtype-specific roles (e.g. `yield`, `right_of_way`, `light_bulbs`, `crosswalk_polygon`) are listed under each subtype's section.

## 2.7 — (Autoware) Map-level metadata: MetaInfo + ele

### 2.7.1 — MetaInfo element

Autoware optionally adds a `MetaInfo` element to the OSM file (sibling to `<node>` / `<way>` / `<relation>` — placement matters for JOSM compatibility):

```xml
<?xml version='1.0' encoding='UTF-8'?>
<osm version='0.6' generator='JOSM'>
  <MetaInfo format_version='1.0' map_version='1.0'/>
  <node>...</node>
  <way>...</way>
  <relation>...</relation>
</osm>
```

This information does not influence vehicle behavior but is published as a ROS message so developers can identify which map version produced a given ROS bag.

### 2.7.2 — Mandatory `ele` on every Node

Stock Lanelet2 makes elevation optional on Points. Autoware **mandates** `ele` on every node:

```xml
<node id='1' visible='true' version='1' lat='49.00501435943' lon='8.41687458512'>
  <tag k='ele' v='3.0'/> <!-- mandatory in Autoware -->
</node>
```

### 2.7.3 — (Autoware) Local-coordinate tags

Maps that aren't georeferenced can use `local_x` / `local_y` instead of latitude / longitude. The `lanelet2_map_projector_type=Local` setting tells the Autoware map loader to use these tags. The `lat`/`lon` attributes still need to be present for parser compatibility but may carry any value. `ele` continues to be used for z.

```xml
<!-- lat/lon are required for parser compatibility but the values can be anything -->
<node id='40648' visible='true' version='1' lat='0' lon='0'>
  <tag k='local_x' v='2.54'/>
  <tag k='local_y' v='4.38'/>
  <tag k='ele' v='3.0'/>
</node>
```

## 2.8 — (Autoware) `light_bulbs` LineString — per-bulb structure inside a traffic light

Stock Lanelet2 traffic-light LineStrings encode only the light fixture's bounding box (start + end + height). Autoware's `region_tlr` recognizer needs the **per-bulb** position + color to detect light state. The convention adds a child `light_bulbs` LineString that describes individual bulbs.

The `light_bulbs` LineString:

- `type=light_bulbs`
- `traffic_light_id=<parent traffic-light way id>` — back-reference to the parent
- Each Node within carries:
  - `color` — `red`, `yellow`, or `green`
  - `arrow` (optional) — `up`, `right`, `left`, `up_right`, `up_left`

![Light bulbs structure inside a traffic light](_sources/lanelet2/autoware_docs_images/light_bulbs.png)

```xml
<node id=1 version='1' lat='49.00541994701' lon='8.41565013855'>
  <tag k='ele' v='5'/>
  <tag k='color' v='red'/>
</node>
<node id=2 version='1' lat='49.00542091657' lon='8.4156469497'>
  <tag k='ele' v='5'/>
  <tag k='color' v='yellow'/>
</node>
<node id=3 version='1' lat='49.00542180052' lon='8.41564400223'>
  <tag k='ele' v='5'/>
  <tag k='color' v='green'/>
</node>
<node id=4 version='1' lat='49.00542180052' lon='8.41564400223'>
  <tag k='ele' v='4.6'/>
  <tag k='color' v='green'/>
  <tag k='arrow' v='right'/>
</node>
<way id=11 version='1'>
  <nd ref=1 />
  <nd ref=2 />
  <nd ref=3 />
  <nd ref=4 />
  <tag k='traffic_light_id' v='10'/> <!-- id of the parent traffic_light LineString -->
  <tag k='type' v='light_bulbs' />
</way>
```

The parent `traffic_light` regulatory element references the `light_bulbs` LineString via the `light_bulbs` role:

![Traffic-light regulatory element + light_bulbs registration](_sources/lanelet2/autoware_docs_images/traffic_light_regulatory_element.png)

```xml
<relation id='8' visible='true' version='1'>
  <tag k='type' v='regulatory_element' />
  <tag k='subtype' v='traffic_light' />
  <member type='way' ref='9' role='ref_line' />
  <member type='way' ref='10' role='refers' />     <!-- the traffic_light LineString -->
  <member type='way' ref='11' role='light_bulbs'/> <!-- the light_bulbs LineString -->
</relation>
```

## 2.9 — (Autoware) Localization landmarks

Landmarks (AR-Tags / reflectors) can be defined into the lanelet map to aid localization. They are flat polygons with exactly four vertices.

| Field | Required value |
|---|---|
| Vertex order | Counter-clockwise |
| Coordinate system | x-axis parallel to vector from vertex 1 → vertex 2; y-axis parallel to vertex 2 → vertex 3 |
| `type` | `pose_marker` |
| `subtype` | `apriltag_16h5` (AprilTag) or `reflector` (LiDAR-detectable retroreflector) |
| `marker_id` | Arbitrary string ID; must match across markers of the same physical object |
| `area` | `yes` |

For AprilTag 16h5, valid IDs run 0–29. Multiple instances of the same physical tag must share the same marker_id.

![Localization landmark layout](_sources/lanelet2/autoware_docs_images/localization_landmark.drawio.svg)

```xml
<node id="1" lat="35.8xxxxx" lon="139.6xxxxx">
  <tag k="mgrs_code" v="99XXX000000"/>
  <tag k="local_x" v="22.2356"/>
  <tag k="local_y" v="87.4506"/>
  <tag k="ele" v="2.1725"/>
</node>
<!-- Three more nodes laid out per the coordinate-system rule above -->

<way id="5">
  <nd ref="1"/>
  <nd ref="2"/>
  <nd ref="3"/>
  <nd ref="4"/>
  <tag k="type" v="pose_marker"/>
  <tag k="subtype" v="apriltag_16h5"/>
  <tag k="area" v="yes"/>
  <tag k="marker_id" v="0"/>
</way>
```

---

# 3 — Stock regulatory elements

> Source files cited in this section: [`RegulatoryElementTagging.md`](_sources/lanelet2/core_doc/RegulatoryElementTagging.md) · [`BasicRegulatoryElements.h`](_sources/lanelet2/fzi_include/core_primitives/BasicRegulatoryElements.h) · [`02_regulatory_elements.cpp`](_sources/lanelet2/examples_src/02_regulatory_elements.cpp)

The stock library ships five regulatory-element subtypes. Each is implemented as a C++ subclass of `RegulatoryElement` declared in [`BasicRegulatoryElements.h`](_sources/lanelet2/fzi_include/core_primitives/BasicRegulatoryElements.h). All carry `type=regulatory_element` plus the subtype-specific `subtype=...` tag.

## 3.1 — `subtype=traffic_light` (`TrafficLight` class)

A traffic-light restriction. Multiple traffic-light primitives may be referenced if they all show the same signal.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | LineString or Polygon, with `type=traffic_light` | The light primitive(s) — at least one required. Multiple lights are allowed but they must show the same signal (e.g. a multi-bulb fixture viewed from different angles). |
| `ref_line` | optional | LineString | The stop line. If absent, the stop point is implicitly the **end** of the referencing lanelet/area. |

**Tags** on the regulatory-element relation:

- `type=regulatory_element` (required)
- `subtype=traffic_light` (required)
- `dynamic` (optional, default `no`)
- `fallback` (optional, default `no`)

**(Autoware) extra role**: `light_bulbs` — references a `light_bulbs` LineString carrying per-bulb color/arrow Nodes (see § 2.8).

**OSM-XML example**:

```xml
<relation id='1'>
  <tag k='type' v='regulatory_element' />
  <tag k='subtype' v='traffic_light' />
  <member type='way' ref='2' role='ref_line' />  <!-- stop line -->
  <member type='way' ref='3' role='refers' />     <!-- traffic light -->
</relation>
```

**C++ class signature** (selected methods):

```cpp
class TrafficLight : public RegulatoryElement {
  static constexpr char RuleName[] = "traffic_light";
  static Ptr make(Id, const AttributeMap&,
                  const LineStringsOrPolygons3d& trafficLights,
                  const Optional<LineString3d>& stopLine = {});

  Optional<ConstLineString3d> stopLine() const;        // the ref_line
  ConstLineStringsOrPolygons3d trafficLights() const;  // the refers list

  void addTrafficLight(const LineStringOrPolygon3d&);
  bool removeTrafficLight(const LineStringOrPolygon3d&);
  void setStopLine(const LineString3d&);
  void removeStopLine();
};
```

## 3.2 — `subtype=right_of_way` (`RightOfWay` class)

By default, lanelets that intersect (without explicit right-of-way) are interpreted as "first come, first served". The `RightOfWay` regulatory element overrides this for an intersection.

| Role | Required | Type | Notes |
|---|---|---|---|
| `right_of_way` | yes | Lanelets | Lanelets with priority over the yielding ones. |
| `yield` | yes | Lanelets | Lanelets that must yield. |
| `ref_line` | optional | LineStrings | Stop lines for the yielding lanelets. If absent, the stop point is the **end of the yield lanelet**. |

**Self-reference rule:** Every lanelet referenced (either as `right_of_way` or `yield`) must itself reference back to this regulatory element. The `RoutingGraph` consults this back-reference at graph-build time.

**Chain rule:** Only one lanelet of a chain that belongs to the same lane needs to be referenced — typically the last lanelet that can be unambiguously assigned to one specific arm of the intersection (i.e. the last lanelet before the intersection begins).

**Tags**:

- `type=regulatory_element` (required)
- `subtype=right_of_way` (required)
- `dynamic`, `fallback` (optional)

**C++ class signature** (selected):

```cpp
enum class ManeuverType { Yield, RightOfWay, Unknown };

class RightOfWay : public RegulatoryElement {
  static constexpr char RuleName[] = "right_of_way";
  static Ptr make(Id, const AttributeMap&,
                  const Lanelets& rightOfWay, const Lanelets& yield,
                  const Optional<LineString3d>& stopLine = {});

  ManeuverType getManeuver(const ConstLanelet&) const;  // Yield/RightOfWay/Unknown
  ConstLanelets rightOfWayLanelets() const;
  ConstLanelets yieldLanelets() const;
  Optional<ConstLineString3d> stopLine() const;
  void addRightOfWayLanelet(const Lanelet&);
  void addYieldLanelet(const Lanelet&);
  // + corresponding remove methods
};
```

![Autoware right-of-way regulatory element](_sources/lanelet2/autoware_docs_images/right_of_way.drawio.svg)

## 3.3 — `subtype=traffic_sign` (`TrafficSign` class)

A generic restriction expressed by a traffic sign. The `refers` part references the sign(s) that constitute the rule; `cancels` references signs that mark the rule's end (e.g. an "end of no-overtaking" sign).

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | LineString or Polygon, with `type=traffic_sign` (and `subtype=<country><code>`) | Sign(s) that establish the rule. Multiple may be listed but must show the same symbol. |
| `cancels` | optional | LineString or Polygon | Sign(s) that mark the end of the rule. May have a different `type/subtype` than the establishing sign. |
| `ref_line` | optional | LineString | Line from which the rule becomes valid. If absent, rule applies to the entire referencing lanelet/area. The line need not intersect the referencing lanelet — if it does, the rule starts at the intersection point. |
| `cancel_line` | optional | LineString | Line from which the rule is no longer in place. |

**Sign-code format** (per [`LinestringTagging.md` § Traffic Signs](_sources/lanelet2/core_doc/LinestringTagging.md)):

The sign's `subtype` is **ISO-3166 country code + sign number**, e.g. `de206` (Germany stop), `usR1-1` (US stop), `de274-50` (Germany 50 km/h speed limit).

**Tags** on the regulatory-element relation:

- `type=regulatory_element` (required)
- `subtype=traffic_sign` (required)
- `dynamic`, `fallback` (optional)

**C++ class signature** (selected):

```cpp
struct TrafficSignsWithType {
  LineStringsOrPolygons3d trafficSigns;  // the sign primitives
  std::string type{""};                   // country-code + ID, e.g. de205
                                          // (or read from sign attributes if empty)
};

class TrafficSign : public RegulatoryElement {
  static constexpr char RuleName[] = "traffic_sign";
  static Ptr make(Id, const AttributeMap&,
                  const TrafficSignsWithType& trafficSigns,
                  const TrafficSignsWithType& cancellingTrafficSigns = {},
                  const LineStrings3d& refLines = {},
                  const LineStrings3d& cancelLines = {});

  std::string type() const;                              // country-code + ID
  ConstLineStringsOrPolygons3d trafficSigns() const;
  ConstLineStrings3d refLines() const;
  ConstLineStringsOrPolygons3d cancellingTrafficSigns() const;
  std::vector<std::string> cancelTypes() const;
  ConstLineStrings3d cancelLines() const;
  // + add/remove methods for each role
};
```

## 3.4 — `subtype=all_way_stop` (`AllWayStop` class)

[All-way stop](https://en.wikipedia.org/wiki/All-way_stop) intersection — every entering lanelet must yield, with the actual right-of-way decision based on order of arrival and route through the intersection. The intersection entry is defined either by:

- A `ref_line` per lanelet (a stop line), or
- The end of each lanelet (when no stop lines are provided)

**Validity constraint:** an `AllWayStop` is only valid if **either no lanelet has a stop line or all lanelets have exactly one** — partial coverage is rejected. The `addLanelet` method throws `InvalidInputError` if you violate this.

| Role | Required | Type | Notes |
|---|---|---|---|
| `yield` | yes | Lanelets | All lanelets entering the intersection (potentially yielding, depending on arrival order). |
| `refers` | yes | LineStrings or Polygons, with `type=traffic_sign` | The stop sign(s) constituting the rule (typically one per arm). |
| `ref_line` | conditional | LineStrings | Stop lines. Either empty or **same order and size as `yield`**. |

**Tags**:

- `type=regulatory_element` (required)
- `subtype=all_way_stop` (required)

**OSM-XML example** (4-way stop intersection):

```xml
<relation id='1'>
  <tag k='type' v='regulatory_element' />
  <tag k='subtype' v='all_way_stop' />
  <!-- Lanelets participating in the 4-way stop -->
  <member type='relation' ref='2' role='yield' />
  <member type='relation' ref='3' role='yield' />
  <member type='relation' ref='4' role='yield' />
  <member type='relation' ref='5' role='yield' />
  <!-- Stop signs -->
  <member type='way' ref='6' role='refers' />
  <member type='way' ref='7' role='refers' />
  <member type='way' ref='8' role='refers' />
  <member type='way' ref='9' role='refers' />
  <!-- Stop lines (same order as lanelets) -->
  <member type='way' ref='10' role='ref_line' />
  <member type='way' ref='11' role='ref_line' />
  <member type='way' ref='12' role='ref_line' />
  <member type='way' ref='13' role='ref_line' />
</relation>
```

**C++ class signature** (selected):

```cpp
struct LaneletWithStopLine {
  Lanelet lanelet;
  Optional<LineString3d> stopLine;
};

class AllWayStop : public RegulatoryElement {
  static constexpr char RuleName[] = "all_way_stop";
  static Ptr make(Id, const AttributeMap&,
                  const LaneletsWithStopLines& lltsWithStop,
                  const LineStringsOrPolygons3d& signs = {});

  ConstLanelets lanelets() const;
  ConstLineStrings3d stopLines() const;
  Optional<ConstLineString3d> getStopLine(const ConstLanelet&) const;
  ConstLineStringsOrPolygons3d trafficSigns() const;
  void addLanelet(const LaneletWithStopLine&);  // throws if stop-line consistency is violated
  bool removeLanelet(const Lanelet&);
  void addTrafficSign(const LineStringOrPolygon3d&);
  bool removeTrafficSign(const LineStringOrPolygon3d&);
};
```

## 3.5 — `subtype=speed_limit` (`SpeedLimit` class — subclass of `TrafficSign`)

Speed limits work like traffic-sign restrictions — a speed limit established by a posted sign references that sign through `refers`. The `TrafficRules` class then interprets the sign's `subtype` (e.g. `de274-50` → 50 km/h) to compute the actual limit.

If no posted sign exists (e.g. an explicit map-authored limit not tied to physical signage), the regulatory-element's own `sign_type` tag carries the value:

- `sign_type` (string) — e.g. `"50 km/h"`, `"30 mph"`, `"15 m/s"`. If no unit is given, `km/h` is assumed.

**Tags**:

- `type=regulatory_element` (required)
- `subtype=speed_limit` (required)
- `sign_type=<value>` (required if no `refers`)
- `dynamic`, `fallback` (optional)

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | optional | LineString or Polygon | The traffic sign that originated the limit. |
| `ref_line` | optional | LineString | Line from which the limit becomes valid. |
| `cancels` | optional | LineString or Polygon | Sign that ends the limit. |
| `cancel_line` | optional | LineString | Line from which the limit ends. |

**OSM-XML example**:

```xml
<relation id='1'>
  <tag k='type' v='regulatory_element' />
  <tag k='subtype' v='speed_limit' />
  <member type='way' ref='2' role='refers' /> <!-- the traffic sign -->
</relation>
```

**C++ class** — `SpeedLimit` subclasses `TrafficSign` and adds an alternative factory that takes a sign-type string instead of a sign primitive:

```cpp
class SpeedLimit : public TrafficSign {
  static constexpr char RuleName[] = "speed_limit";

  // Sign-driven (preferred)
  static Ptr make(Id, const AttributeMap&,
                  const TrafficSignsWithType& trafficSigns,
                  const TrafficSignsWithType& cancellingTrafficSigns = {},
                  const LineStrings3d& refLines = {},
                  const LineStrings3d& cancelLines = {});

  // sign_type-driven (when there's no posted sign)
  static Ptr make(Id, AttributeMap, const std::string& signType,
                  const LineStrings3d& refLines = {},
                  const LineStrings3d& cancelLines = {});
};
```

The class docstring notes a preference: "**use the sign-driven form when possible**, because the alternative makes it harder to track where the speed limit originates."

## 3.6 — Adding a new regulatory-element type

The library is open to user-defined regulatory-element subtypes. The pattern is:

1. Subclass `RegulatoryElement`.
2. Define `static constexpr char RuleName[] = "<your_subtype>"`.
3. Provide a `make()` factory and any role-typed accessors.
4. Register at startup via `RegisterRegulatoryElement<YourClass>` (a static-initializer pattern that adds your subtype to the IO factory).

The Autoware extension uses exactly this pattern to add the ten subtypes documented in § 4.

---

# 4 — Autoware regulatory elements

> Source files cited in this section: [`extra_regulatory_elements.md`](_sources/lanelet2/autoware_docs/extra_regulatory_elements.md) plus the per-class C++ headers under [`_sources/lanelet2/autoware_include/regulatory_elements/`](_sources/lanelet2/autoware_include/regulatory_elements/).

The `autoware_lanelet2_extension` package adds **ten** regulatory-element subtypes (and one subclass that extends a stock subtype). All are declared in the `lanelet::autoware::format_v2` namespace and registered through the same `RegisterRegulatoryElement<…>` mechanism the stock library uses. Each subclass declares its `RuleName` constant, which becomes the `subtype=…` tag in OSM XML.

## 4.1 — `subtype=traffic_light` (`AutowareTrafficLight` — extends stock `TrafficLight`)

A subclass of stock [`TrafficLight`](#31--subtypetraffic_light-trafficlight-class) that adds a `light_bulbs` role for per-bulb metadata. Reuses `subtype=traffic_light` (no new subtype).

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | LineString or Polygon, `type=traffic_light` | Same as stock |
| `ref_line` | optional | LineString | Same as stock — stop line |
| `light_bulbs` | optional **(Autoware)** | LineString, `type=light_bulbs` | Per-bulb structure (color + arrow per Node) — see [§ 2.8](#28--autoware-light_bulbs-linestring--per-bulb-structure-inside-a-traffic-light) |

**C++ class signature**:

```cpp
class AutowareTrafficLight : public lanelet::TrafficLight {
  static constexpr char RuleName[] = "traffic_light";
  static Ptr make(Id, const AttributeMap&,
                  const LineStringsOrPolygons3d& trafficLights,
                  const Optional<LineString3d>& stopLine = {},
                  const LineStrings3d& lightBulbs = {});
  ConstLineStrings3d lightBulbs() const;
  void addLightBulbs(const LineStringOrPolygon3d&);
  bool removeLightBulbs(const LineStringOrPolygon3d&);
};
```

## 4.2 — `subtype=detection_area`

Specifies a region of interest the vehicle must monitor whenever driving along the associated lanelet. If any obstacle is detected within the detection-area polygon, the vehicle stops at the specified `ref_line`.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes (≥1) | Polygon (`area=yes`, `type=detection_area`) | The detection-area polygon(s). Multiple may be registered to a single regulatory element. |
| `ref_line` | yes | LineString (`type=stop_line`) | Stop line where the vehicle holds if any obstacle is in the detection area. |

**Tags**: `type=regulatory_element`, `subtype=detection_area`.

![Detection area](_sources/lanelet2/autoware_docs_images/detection_area.png)

**OSM-XML example**:

```xml
<way id=11 version='1'>
  <nd ref=1 /><nd ref=2 /><nd ref=3 /><nd ref=4 /><nd ref=1 />
  <tag k='type' v='detection_area' />
  <tag k='area' v='yes' />
</way>
<way id=12 version="1">
  <nd ref=5 /><nd ref=6 />
  <tag k='type' v='stop_line' />
</way>
<relation id="13">
  <tag k="type" v="regulatory_element"/>
  <tag k="subtype" v="detection_area"/>
  <member type="way" ref="11" role="refers"/>
  <member type="way" ref="12" role="ref_line"/>
</relation>
```

**C++ class signature**:

```cpp
class DetectionArea : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "detection_area";
  static Ptr make(Id, const AttributeMap&,
                  const Polygons3d& detectionAreas,
                  const LineString3d& stopLine);

  ConstPolygons3d detectionAreas() const;
  ConstLineString3d stopLine() const;
  void addDetectionArea(const Polygon3d&);
  bool removeDetectionArea(const Polygon3d&);
  void setStopLine(const LineString3d&);
  void removeStopLine();
};
```

## 4.3 — `subtype=road_marking`

Associates a painted road marking (e.g. a stopline that's referenced by another regulatory element, an arrow) with a lanelet. Note: stop lines used by stock `TrafficSign` / `TrafficLight` regulatory elements should use those mechanisms; `road_marking` is for *additional* markings.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes (exactly 1) | LineString | The marking primitive. Its own `type` tag explains the kind (e.g. `stop_line`, `arrow`). |

![Road marking](_sources/lanelet2/autoware_docs_images/road_mark.png)

**Tags**: `type=regulatory_element`, `subtype=road_marking`.

**C++ class signature**:

```cpp
class RoadMarking : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "road_marking";
  static Ptr make(Id, const AttributeMap&,
                  const LineString3d& road_marking);

  ConstLineString3d roadMarking() const;
  void setRoadMarking(const LineString3d&);
  void removeRoadMarking();
};
```

## 4.4 — `subtype=speed_bump`

A physical speed bump on the road.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes (exactly 1) | Polygon (`area=yes`, `type=speed_bump`, `height=<m>`) | The speed-bump polygon. **Exactly one** speed-bump polygon per regulatory element. |

**Tags on the speed-bump polygon**:

- `type=speed_bump`
- `area=yes`
- `height` (m) — height of the bump
- `slow_down_speed` (kph, **optional**) — overrides the planning module's default speed calculation, which derives speed from height. If specified, must be in **km/h**.

**Tags on the regulatory-element relation**: `type=regulatory_element`, `subtype=speed_bump`.

![Speed bump](_sources/lanelet2/autoware_docs_images/speed_bump.png)

**OSM-XML example** (with optional `slow_down_speed`):

```xml
<way id='5'>
  <nd ref='1' /><nd ref='2' /><nd ref='3' /><nd ref='4' />
  <tag k='area' v='yes' />
  <tag k='height' v='0.15' />
  <tag k='slow_down_speed' v='7.0' />     <!-- optional override (km/h) -->
  <tag k='type' v='speed_bump' />
</way>
<relation id='6'>
  <member type='way' ref='5' role='refers' />
  <tag k='subtype' v='speed_bump' />
  <tag k='type' v='regulatory_element' />
</relation>
<!-- The lanelet that contains the speed bump references this regelem -->
<relation id='7'>
  <member type='relation' ref='6' role='regulatory_element' />
  <member type='way' ref='10' role='left' />
  <member type='way' ref='11' role='right' />
  <tag k='subtype' v='road' />
  <tag k='type' v='lanelet' />
  <tag k='speed_limit' v='30.00' />
</relation>
```

**C++ class signature**:

```cpp
class SpeedBump : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "speed_bump";
  static Ptr make(Id, const AttributeMap&, const Polygon3d& speed_bump);

  ConstPolygon3d speedBump() const;
  void addSpeedBump(const Polygon3d&);
  bool removeSpeedBump(const Polygon3d&);
};
```

## 4.5 — `subtype=crosswalk`

Stock Lanelet2 represents a crosswalk via a Lanelet with `subtype=crosswalk`. Autoware adds a regulatory element on top to (a) explicitly tie the crosswalk to relevant driving lanes in 3D, (b) define stop lines, and (c) carry an accurate polygon footprint when the Lanelet's left/right LineStrings are too coarse. Background discussion: [autowarefoundation discussion #3036](https://github.com/orgs/autowarefoundation/discussions/3036).

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | Lanelet (`subtype=crosswalk`) | The crosswalk lanelet itself. Indicates direction of pedestrian flow. |
| `crosswalk_polygon` **(custom role)** | optional | Polygon | Accurate crosswalk footprint (more precise than the Lanelet's left/right). |
| `ref_line` | optional | LineString | Stop line for the crosswalk. |

**Tags on the regulatory-element relation**: `type=regulatory_element`, `subtype=crosswalk`.

![Crosswalk regulatory element](_sources/lanelet2/autoware_docs_images/crosswalk_regulatory_element.svg)

**OSM-XML example**:

```xml
<relation id="10751">
  <member type="way" role="ref_line" ref="8123"/>
  <member type="way" role="crosswalk_polygon" ref="4047"/>
  <member type="relation" role="refers" ref="2206"/>
  <tag k="type" v="regulatory_element"/>
  <tag k="subtype" v="crosswalk"/>
</relation>
```

**Optional crosswalk-lanelet tags** (live on the crosswalk Lanelet itself, not on this regelem):

| Tag | Unit | Purpose |
|---|---|---|
| `safety_slow_down_speed` | m/s | Speed the ego should drive at while passing over the crosswalk, even with no detected pedestrians |
| `safety_slow_down_distance` | m | Distance from the front bumper to the closest crosswalk point at which the slow-down begins |

```xml
<relation id='34378' visible='true' version='1'>
  <member type='way' ref='34374' role='left' />
  <member type='way' ref='34377' role='right' />
  <tag k='subtype' v='crosswalk' />
  <tag k='safety_slow_down_speed' v='3.0' />
  <tag k='safety_slow_down_distance' v='2.0' />
  <tag k='type' v='lanelet' />
</relation>
```

**Crosswalk + traffic-light combination**: a pedestrian-facing traffic-light regulatory element references the pedestrian-facing `traffic_light` LineStrings. The crosswalk Lanelet then references this regelem via `regulatory_element` role.

![Crosswalk traffic light](_sources/lanelet2/autoware_docs_images/crosswalk_traffic_light.svg)

```xml
<relation id="179750">
  <member type="way" role="refers" ref="179745"/>
  <member type="way" role="refers" ref="179756"/>
  <tag k="type" v="regulatory_element"/>
  <tag k="subtype" v="traffic_light"/>
</relation>
<relation id="1556">
  <member type="way" role="left" ref="1449"/>
  <member type="way" role="right" ref="1450"/>
  <member type="relation" role="regulatory_element" ref="179750"/>
  <tag k="type" v="lanelet"/>
  <tag k="subtype" v="crosswalk"/>
  <tag k="participant:pedestrian" v="yes"/>
</relation>
```

**C++ class signature**:

```cpp
class Crosswalk : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "crosswalk";
  struct AutowareRoleNameString {
    static constexpr const char CrosswalkPolygon[] = "crosswalk_polygon";
  };
  static Ptr make(Id, const AttributeMap&,
                  const Lanelet& crosswalk_lanelet,
                  const Polygon3d& crosswalk_area,
                  const LineStrings3d& stop_line);

  ConstPolygons3d crosswalkAreas() const;
  ConstLineStrings3d stopLines() const;
  ConstLanelet crosswalkLanelet() const;
  void addCrosswalkArea(const Polygon3d&);
  bool removeCrosswalkArea(const Polygon3d&);
};
```

## 4.6 — `subtype=no_stopping_area`

A polygon area in which **even brief stopping is prohibited** — applies during traffic jams or while waiting at traffic lights. The vehicle should avoid stopping inside the polygon; if it cannot pass through, it stops at `ref_line`.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | Polygon (`area=yes`, `type=no_stopping_area`) | The prohibited area. |
| `ref_line` | optional | LineString | Stop line where the vehicle holds if it cannot pass through the area. |

**Tags**: `type=regulatory_element`, `subtype=no_stopping_area`.

```xml
<way id='9853' visible='true' version='1'>
  <nd ref='9849' /><nd ref='9850' /><nd ref='9851' /><nd ref='9852' />
  <tag k='area' v='yes' />
  <tag k='type' v='no_stopping_area' />
</way>
<relation id='9854' visible='true' version='1'>
  <member type='way' ref='9853' role='refers' />
  <member type='way' ref='9848' role='ref_line' />
  <tag k='subtype' v='no_stopping_area' />
  <tag k='type' v='regulatory_element' />
</relation>
```

**C++ class signature**:

```cpp
class NoStoppingArea : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "no_stopping_area";
  static Ptr make(Id, const AttributeMap&,
                  const Polygons3d& no_stopping_areas,
                  const Optional<LineString3d>& stopLine = {});

  ConstPolygons3d noStoppingAreas() const;
  Optional<ConstLineString3d> stopLine() const;
  void addNoStoppingArea(const Polygon3d&);
  bool removeNoStoppingArea(const Polygon3d&);
  void setStopLine(const LineString3d&);
  void removeStopLine();
};
```

## 4.7 — `subtype=no_parking_area`

A polygon area where **parking is prohibited**, but brief stopping (e.g. for passenger pickup) is allowed. Looser than `no_stopping_area`; no `ref_line` is supported because there's no stop-and-wait behavior.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | Polygon (`area=yes`, `type=no_parking_area`) | The prohibited area. |

**Tags**: `type=regulatory_element`, `subtype=no_parking_area`.

```xml
<way id='9853' visible='true' version='1'>
  <nd ref='9849' /><nd ref='9850' /><nd ref='9851' /><nd ref='9852' />
  <tag k='area' v='yes' />
  <tag k='type' v='no_parking_area' />
</way>
<relation id='9854' visible='true' version='1'>
  <member type='way' ref='9853' role='refers' />
  <tag k='subtype' v='no_parking_area' />
  <tag k='type' v='regulatory_element' />
</relation>
```

**C++ class signature**:

```cpp
class NoParkingArea : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "no_parking_area";
  static Ptr make(Id, const AttributeMap&, const Polygons3d& no_parking_areas);

  ConstPolygons3d noParkingAreas() const;
  void addNoParkingArea(const Polygon3d&);
  bool removeNoParkingArea(const Polygon3d&);
};
```

## 4.8 — `subtype=bus_stop_area`

A polygon area defining the available space for a bus to stop at a bus stop. Referenced by `road` or `road_shoulder`-subtype lanelets that overlap with the polygon.

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | Polygon (`area=yes`, `type=bus_stop_area`) | The bus-stop pull-in area. |

**Tags**: `type=regulatory_element`, `subtype=bus_stop_area`.

![Bus stop area tagging](_sources/lanelet2/autoware_docs_images/bus_stop_area.drawio.svg)

```xml
<way id="18508">
  <nd ref="18502"/><nd ref="18503"/><nd ref="18505"/><nd ref="18506"/><nd ref="18507"/>
  <tag k="type" v="bus_stop_area"/>
  <tag k="area" v="yes"/>
</way>
<relation id="18500">
  <member type="way" role="left" ref="18491"/>
  <member type="way" role="right" ref="18490"/>
  <member type="relation" role="regulatory_element" ref="18512"/>
  <tag k="type" v="lanelet"/>
  <tag k="subtype" v="road_shoulder"/>
  <tag k="speed_limit" v="20"/>
  <tag k="location" v="urban"/>
  <tag k="one_way" v="yes"/>
</relation>
<relation id="18512">
  <member type="way" role="refers" ref="18508"/>
  <tag k="type" v="regulatory_element"/>
  <tag k="subtype" v="bus_stop_area"/>
</relation>
```

**C++ class signature**:

```cpp
class BusStopArea : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "bus_stop_area";
  static SharedPtr make(Id, const AttributeMap&, const Polygons3d& bus_stop_areas);

  ConstPolygons3d busStopAreas() const;
  void addBusStopArea(const Polygon3d&);
  bool removeBusStopArea(const Polygon3d&);
};
```

## 4.9 — `subtype=virtual_traffic_light`

A non-physical traffic-light regulatory element used for V2X / off-board signal sources, intersections without physical lights, or scenarios where signal state is provided by an external system. Distinguished from physical traffic lights by introducing two extra roles: `start_line` (where the rule begins) and `end_line` (where it ends).

| Role | Required | Type | Notes |
|---|---|---|---|
| `refers` | yes | LineString | Carries the virtual-traffic-light identifier (e.g. an intersection ID for V2X signaling). |
| `ref_line` | optional | LineString | Stop line. |
| `start_line` | yes (custom role) | LineString | Where the rule's domain begins. |
| `end_line` | yes (≥1, custom role) | LineString | Where the rule's domain ends. Multiple end lines for multi-exit intersections. |

**Tags**: `type=regulatory_element`, `subtype=virtual_traffic_light`.

**C++ class signature**:

```cpp
class VirtualTrafficLight : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "virtual_traffic_light";

  ConstLineString3d getVirtualTrafficLight() const;     // refers
  Optional<ConstLineString3d> getStopLine() const;       // ref_line
  ConstLineString3d getStartLine() const;                // start_line
  ConstLineStrings3d getEndLines() const;                // end_line (multiple)

  static Ptr make(Id, const AttributeMap&,
                  const LineString3d& virtual_traffic_light);
};
```

## 4.10 — `subtype=roundabout`

A roundabout intersection. Lanelets are classified into three roles by their topological position in the roundabout: `entry` (lanes leading into the roundabout), `exit` (lanes leaving), or `internal` (lanes inside the roundabout itself).

| Role | Required | Type | Notes |
|---|---|---|---|
| `entry` | yes (≥1) | Lanelets | Approach / entry lanes. |
| `exit` | yes (≥1) | Lanelets | Departure / exit lanes. |
| `internal` | yes (≥1) | Lanelets | Lanes inside the roundabout circle. |

**Tags**: `type=regulatory_element`, `subtype=roundabout`.

**C++ class signature**:

```cpp
class Roundabout : public lanelet::RegulatoryElement {
  static constexpr char RuleName[] = "roundabout";
  struct AutowareRoleNameString {
    static constexpr const char Entry[]    = "entry";
    static constexpr const char Exit[]     = "exit";
    static constexpr const char Internal[] = "internal";
  };
  static Ptr make(Id, const AttributeMap&,
                  const Lanelets& entry,
                  const Lanelets& exit,
                  const Lanelets& internal);

  ConstLanelets roundaboutLanelets() const;            // all three categories combined
  ConstLanelets roundaboutEntryLanelets() const;
  ConstLanelets roundaboutExitLanelets() const;
  ConstLanelets roundaboutInternalLanelets() const;

  bool isEntryLanelet(const Id&)    const;
  bool isExitLanelet(const Id&)     const;
  bool isInternalLanelet(const Id&) const;
  bool isRoundaboutLanelet(const Id&) const;  // true if the lanelet is in any of the three
};
```

The class internally caches lanelet-id sets for fast `isXxxLanelet()` membership lookup.

## 4.11 — Autoware right-of-way for intersection lanelets

Autoware mandates `RightOfWay` regulatory-element registration on every intersection lanelet (i.e. every lanelet that carries a `turn_direction` tag — see [§ 2.4.7](#247--autoware-mandatory-tag-turn_direction-on-intersection-lanelets)).

The classes that benefit:

- **Left/right turning lanes** — register conflicting straight-through lanes (whose traffic lights are red when this lane's is green) as `yield`. The planner then ignores those conflicting lanes for object detection.
- **Straight-through priority lanes** (when the intersection has a priority sign + no traffic lights) — register conflicting non-priority lanes as `yield`.

**Right-of-way tagging not required** for: straight-through lanes at signalized intersections (the green light implies highest priority).

![Right-of-way tagging at intersections](_sources/lanelet2/autoware_docs_images/right_of_way.drawio.svg)

This is a usage convention layered on top of the stock `RightOfWay` regulatory element (see [§ 3.2](#32--subtyperight_of_way-rightofway-class)) — no new C++ class is added.

## 4.12 — Summary table

| Subtype | C++ class | Required `refers` shape | Stop line? | Notes |
|---|---|---|---|---|
| `traffic_light` | `AutowareTrafficLight` (extends stock) | LineString or Polygon | optional via `ref_line` | adds `light_bulbs` role |
| `detection_area` | `DetectionArea` | Polygon (≥1) | required via `ref_line` | per-area with single shared stop line |
| `road_marking` | `RoadMarking` | LineString (1) | n/a | associates a marking primitive with a lanelet |
| `speed_bump` | `SpeedBump` | Polygon (exactly 1) | n/a | optional `slow_down_speed` (kph) overrides height-derived speed |
| `crosswalk` | `Crosswalk` | Lanelet (`subtype=crosswalk`) | optional via `ref_line` | adds `crosswalk_polygon` role for accurate footprint |
| `no_stopping_area` | `NoStoppingArea` | Polygon (≥1) | optional via `ref_line` | even brief stops prohibited |
| `no_parking_area` | `NoParkingArea` | Polygon (≥1) | n/a | parking prohibited; brief stops allowed |
| `bus_stop_area` | `BusStopArea` | Polygon (≥1) | n/a | referenced by `road`/`road_shoulder` lanelets |
| `virtual_traffic_light` | `VirtualTrafficLight` | LineString (1) | optional via `ref_line` | adds `start_line` + `end_line` roles |
| `roundabout` | `Roundabout` | n/a | n/a | roles: `entry`, `exit`, `internal` (Lanelets) |

---

# 5 — Geometry algorithms

> Source files cited in this section: [`GeometryPrimer.md`](_sources/lanelet2/core_doc/GeometryPrimer.md) plus the per-shape geometry headers under [`_sources/lanelet2/fzi_include/core_geometry/`](_sources/lanelet2/fzi_include/core_geometry/) (`Point.h`, `LineString.h`, `Polygon.h`, `Lanelet.h`, `Area.h`, `LaneletMap.h`, `BoundingBox.h`, `RegulatoryElement.h`, `GeometryHelper.h`).

Lanelet2 primitives interface with [Boost.Geometry](https://github.com/boostorg/geometry); standard distance / intersection / area / containment algorithms work directly on Lanelet2 types. The library also provides a layer of Lanelet2-specific algorithms on top of Boost (e.g. `boundingBox2d`, `findWithin2d`, lanelet-vs-area adjacency) that don't require deeper Boost knowledge.

To avoid compile-time bloat in callers that don't need geometry, **the geometry headers are not pulled in by default** — include `lanelet2_core/geometry/<Shape>.h` explicitly when you need geometry calculations on that shape.

## 5.1 — Three primitive flavors for Boost.Geometry

Each Lanelet2 primitive comes in **three variants**, in both 2D and 3D. The variant choice matters because Boost.Geometry has rough edges around const-correctness and template instantiation:

| Variant | Example | Behavior with Boost.Geometry |
|---|---|---|
| **Mutable** | `LineString2d` | Mutable; returned points are mutable when the LineString is non-const, immutable when it's const. **Use only for mutating algorithms** like `correct()`, and even then with care — Boost's compatibility with Lanelet2's pointer-shared semantics has version-dependent quirks. |
| **Const** | `ConstLineString2d` | Immutable; returned points are immutable. Some Boost algorithms still try to instantiate templates that require mutability and emit pages of compiler errors. **Avoid for Boost.Geometry.** |
| **Hybrid** | `ConstHybridLineString2d` | Immutable; returned members are non-Lanelet objects (`BasicPoint2d` / `BasicPoint3d`). Fully Boost-compatible. **Recommended default for any Boost.Geometry call** (except mutating algorithms, which it doesn't support — hybrid types are immutable). |

Cheat sheet:

| Type | Use for Boost.Geometry |
|---|---|
| Mutable (`LineString2d`) | Only for mutating algorithms; with care |
| Const (`ConstLineString2d`) | No |
| Hybrid (`ConstHybridLineString2d`) | Yes — safe and idiomatic |

## 5.2 — Boost.Geometry algorithms that work out of the box

Once a Lanelet2 primitive is in its hybrid form (or in a Boost-compatible flavor), every Boost.Geometry algorithm is a one-liner. Examples directly from the source:

```cpp
double d   = boost::geometry::distance(point1, point2);
double a   = boost::geometry::area(polygon);
auto box   = boost::geometry::return_envelope<BoundingBox3d>(lanelet);
bool covered = boost::geometry::covered_by(point, polygon);
bool inter = boost::geometry::intersects(polygon1, polygon2);
```

If both inputs are 3D, the result is 3D. If both are 2D, 2D. Mixing 2D and 3D on operations that need consistent dimensions raises an `Eigen::assert_dimension_equal` error (see [§ 5.4](#54--understanding-boost-error-messages)).

## 5.3 — Lanelet2-specific algorithms

These live under `namespace lanelet::geometry` and are imported via the corresponding header in `lanelet2_core/geometry/`. Highlights:

### 5.3.1 — Bounding boxes

- `boundingBox2d(<any primitive>)` — returns `BoundingBox2d` (`(BasicPoint2d min, BasicPoint2d max)` axis-aligned)
- `boundingBox3d(<any primitive>)` — returns `BoundingBox3d`
- Specialized overloads for Points, LineStrings, Polygons, Lanelets, Areas, RegulatoryElements

### 5.3.2 — Distances + nearest queries

- `distance2d(a, b)` / `distance3d(a, b)` — distance between any two primitives
- `boost::geometry::distance(...)` works directly on hybrids; the Lanelet2 wrappers add overloads for primitives + `RegulatoryElement` shapes that wrap the underlying member primitives

### 5.3.3 — Containment

- `inside(area, point)` — point-in-area (2D test)
- `boost::geometry::covered_by(point, polygon)` — same idea via Boost
- `inside(lanelet, point)` — point-in-lanelet

### 5.3.4 — Lanelet ↔ Lanelet / Lanelet ↔ Area adjacency

Defined in [`Lanelet.h`](_sources/lanelet2/fzi_include/core_geometry/Lanelet.h) and [`Area.h`](_sources/lanelet2/fzi_include/core_geometry/Area.h):

| Function | Returns | Meaning |
|---|---|---|
| `intersects2d(a, b)` | `bool` | Geometric intersection in 2D (does not require shared edges) |
| `overlaps2d(a, b)` | `bool` | Significant 2D overlap (more strict than `intersects2d`) |
| `overlaps3d(a, b, heightTolerance)` | `bool` | Significant 3D overlap allowing for vertical separation up to `heightTolerance` |
| `leftOf(rightLanelet, leftArea)` | `bool` | Lanelet is to the right of the Area, sharing a side |
| `rightOf(leftLanelet, rightArea)` | `bool` | Mirror of `leftOf` |
| `follows(prev, next)` | `bool` | One is a same-direction successor of the other |
| `adjacent(area1, area2)` | `bool` | Areas share exactly one LineString |
| `determineCommonLine*` | `Optional<ConstLineString3d>` | Returns the shared boundary LineString between two adjacent primitives, or `nullopt` if they're not adjacent. Variants: `Preceding`, `Following`, `Left`, `Right`, `Sideways`, plain `determineCommonLine` |

These functions answer "which boundary do these two share?" without forcing the caller to compare LineString IDs by hand.

### 5.3.5 — Spatial layer queries via `findWithin2d` / `findWithin3d`

Defined in [`LaneletMap.h`](_sources/lanelet2/fzi_include/core_geometry/LaneletMap.h):

```cpp
template <typename LayerT, typename GeometryT>
auto findWithin2d(LayerT& layer, const GeometryT& geometry, double maxDist = 0.)
    -> std::vector<std::pair<double, ElementT>>;
```

Returns every primitive in `layer` whose 2D distance to `geometry` is ≤ `maxDist`, paired with the actual distance. Examples:

```cpp
// All lanelets within 5m of an ego pose
auto hits = lanelet::geometry::findWithin2d(map.laneletLayer, egoPose, 5.0);

// All points within 0m (i.e. exactly intersecting) of a line marking
auto hits = lanelet::geometry::findWithin2d(map.pointLayer, lineMarking);
```

Implementation is backed by the layer's R-tree spatial index (built lazily, **not auto-invalidated** if a Point inside the layer is later modified).

## 5.4 — Understanding Boost error messages

Boost.Geometry's template machinery is famously verbose when something goes wrong. The [`GeometryPrimer.md`](_sources/lanelet2/core_doc/GeometryPrimer.md) documents the common error families:

| Error fragment | Cause | Fix |
|---|---|---|
| *no member named `set` in `boost::geometry::traits::access`* | A const primitive was passed where Boost expected mutable (or a mutable primitive was implicitly converted to const). | Use the **hybrid** version of the primitive. |
| *`NOT_IMPLEMENTED_FOR_THIS_POINT_TYPE`* + *no matching function for call to assertion failed* | Generic — could mean the geometry header isn't included, the algorithm isn't implemented for this primitive, or it isn't implemented for this dimension (3D operations are often missing in Boost). | Include the relevant `lanelet2_core/geometry/<Shape>.h`; check Boost docs for the algorithm's supported types. |
| *You mixed matrices of different sizes* (Eigen) | Passed `BasicPoint3d` where `BasicPoint2d` was expected (or vice versa). | Match dimensions — convert via `traits::to2D` / `traits::to3D`. |
| *no matching member function for call to `_init1`* (Eigen) | Passed a wrong type where a `BasicPoint2d` / `BasicPoint3d` was expected. | Use the right hybrid Point type. |
| *`boost::assert_dimension_equal`* | 2D primitive passed to a function expecting 3D, or vice versa. | Convert dimensions before the call. |

## 5.5 — Algorithm catalog by primitive

The full algorithm list per primitive header (illustrative; see Boost docs + the per-header doxygen for exhaustive lists):

| Primitive | Header | Common algorithms |
|---|---|---|
| `Point` | [`core_geometry/Point.h`](_sources/lanelet2/fzi_include/core_geometry/Point.h) | distance, equals |
| `LineString` | [`core_geometry/LineString.h`](_sources/lanelet2/fzi_include/core_geometry/LineString.h) | length, distance, intersection, project (closest point), interpolate at distance, parameterize, simplify (Douglas-Peucker), to-/from-3D conversion |
| `Polygon` | [`core_geometry/Polygon.h`](_sources/lanelet2/fzi_include/core_geometry/Polygon.h) | area, perimeter, contains, intersection, union, simplify, correct |
| `Lanelet` | [`core_geometry/Lanelet.h`](_sources/lanelet2/fzi_include/core_geometry/Lanelet.h) | bounding-box, leftOf/rightOf/follows/adjacent (vs other Lanelet/Area), determineCommonLine variants, intersects2d, overlaps2d/3d |
| `Area` | [`core_geometry/Area.h`](_sources/lanelet2/fzi_include/core_geometry/Area.h) | adjacency tests (vs Area, vs Lanelet), inside, boundingBox |
| `LaneletMap` | [`core_geometry/LaneletMap.h`](_sources/lanelet2/fzi_include/core_geometry/LaneletMap.h) | `findWithin2d/3d` over layers |
| `BoundingBox` | [`core_geometry/BoundingBox.h`](_sources/lanelet2/fzi_include/core_geometry/BoundingBox.h) | construction from any primitive, intersection, contains |
| `RegulatoryElement` | [`core_geometry/RegulatoryElement.h`](_sources/lanelet2/fzi_include/core_geometry/RegulatoryElement.h) | bounding-box, distance — wraps the underlying member primitives |

---

# 6 — IO formats

> Source files cited in this section: [`lanelet2_io/README.md`](_sources/lanelet2/io/README.md) · [`lanelet2_maps/README.md`](_sources/lanelet2/maps/README.md) · [`Io.h`](_sources/lanelet2/fzi_include/Io_io.h) · [`io_handlers/OsmHandler.h`](_sources/lanelet2/fzi_include/io_handlers/OsmHandler.h) · [`io_handlers/OsmFile.h`](_sources/lanelet2/fzi_include/io_handlers/OsmFile.h) · [`io_handlers/BinHandler.h`](_sources/lanelet2/fzi_include/io_handlers/BinHandler.h) · [`io_handlers/Parser.h`](_sources/lanelet2/fzi_include/io_handlers/Parser.h) · [`io_handlers/Writer.h`](_sources/lanelet2/fzi_include/io_handlers/Writer.h) · [`autoware_osm_parser.hpp`](_sources/lanelet2/autoware_include/io/autoware_osm_parser.hpp)

`lanelet2_io` provides a unified `load` / `write` API that dispatches to format-specific handlers based on the filename extension. Two formats ship in the core library:

| Format | Extension | Human-readable | Notes |
|---|---|---|---|
| **OSM XML** | `.osm` | yes | Lanelet2's primary editing-friendly format. Compatible with [JOSM](https://josm.openstreetmap.de/), the OpenStreetMap editor, with style + preset files. Requires lat/lon ↔ local-metric projection. |
| **Binary** | `.bin` | no | Internal binary format. Very fast read/write but not human-readable; primarily for caching parsed maps. |

Plug-in handlers for additional formats can be registered through the `RegisterParser<…>` / `RegisterWriter<…>` mechanism — same pattern as regulatory-element extension.

## 6.1 — Public IO API

The whole IO layer collapses to two polymorphic functions defined in [`Io.h`](_sources/lanelet2/fzi_include/Io_io.h):

```cpp
// Load: extension drives the format choice
std::unique_ptr<LaneletMap> load(
    const std::string& filename,
    const Origin& origin = Origin::defaultOrigin(),
    ErrorMessages* errors = nullptr,
    const io::Configuration& params = io::Configuration());

// Write: same idea
void write(
    const std::string& filename,
    const LaneletMap& map,
    const Origin& origin = Origin::defaultOrigin(),
    ErrorMessages* errors = nullptr,
    const io::Configuration& params = io::Configuration());

// Discoverable
std::vector<std::string> supportedParsers();
std::vector<std::string> supportedParserExtensions();
std::vector<std::string> supportedWriters();
std::vector<std::string> supportedWriterExtensions();
```

Both `load` and `write` come in four overloads:

1. With an `Origin` (a single lat/lon anchor — the library picks a default projector).
2. With a `Projector` (caller specifies the projection — see [§ 7](#7--coordinate-frames-and-projections)).
3. As (1) but with an explicit `parserName` / `writerName` (overrides extension-based dispatch).
4. As (2) but with an explicit `parserName` / `writerName`.

**Error handling**: if `errors` is `nullptr`, parser/writer errors throw `lanelet2::IOError`. If `errors` is a valid pointer, the IO layer attempts to recover and only throws on unrecoverable errors (e.g. file not found); recovered errors are reported via the `ErrorMessages` vector and the loaded map may be **incomplete**.

**Origin caveat** (emphasized verbatim in the docstring): "*It cannot be stressed enough that it is important to provide a valid origin to write/load maps with georeferenced (lat/lon) data. If no origin is specified, the loaded map will most likely be not correctly located and deformed.*"

## 6.2 — Round-trip example

The canonical OSM ↔ binary round-trip from [`io/README.md`](_sources/lanelet2/io/README.md):

```cpp
#include <lanelet2_io/io.h>

std::string filenameIn = "mymap.osm";
lanelet::Origin origin(49.0, 8.4);
lanelet::LaneletMapPtr laneletMap = lanelet::load(filenameIn, origin);

std::string filenameOut = "mymap.bin";
lanelet::write(filenameOut, *laneletMap);
```

## 6.3 — OSM XML format extension

Lanelet2's `.osm` files use the standard [OSM XML](https://wiki.openstreetmap.org/wiki/OSM_XML) format with a Lanelet2-specific mapping of primitives onto OSM elements. Every Lanelet2 primitive's `id` becomes the OSM primitive's id; every Lanelet2 attribute becomes an OSM tag.

> Convention: positive IDs are recommended. Some OSM editors (notably JOSM) treat **negative IDs** as in-progress / mutable and will renumber them on save — using positive IDs avoids surprise ID drift.

### 6.3.1 — Primitive mapping

| Lanelet2 primitive | OSM element | Notes |
|---|---|---|
| Point | `<node>` | `ele` tag carries z (distance to WGS84 ellipsoid in meters) |
| LineString | `<way>` | Standard OSM way; `<nd ref=…>` children point at Nodes |
| Polygon | `<way>` with `area=yes` | Distinguishes from LineStrings; first-point ↔ last-point not required |
| Lanelet | `<relation>` with `type=lanelet` | Members described below |
| Area | `<relation>` with `type=multipolygon` | Multipolygon representation; outer + inner ring members |
| RegulatoryElement | `<relation>` with `type=regulatory_element` | Members are role-tagged primitives |

### 6.3.2 — Lanelet relation members

A Lanelet relation has exactly these member roles (extras cause an error during load):

| Member type | Role | Meaning |
|---|---|---|
| `way` | `left` | Left boundary LineString |
| `way` | `right` | Right boundary LineString |
| `way` | `centerline` | Optional centerline LineString |
| `relation` | `regulatory_element` | A regulatory element applying to this lanelet |

If extra members are present beyond these, the parser raises an error. Multiple `regulatory_element` members are allowed (one Lanelet may reference many regulatory elements).

### 6.3.3 — Area relation members

Areas use the multipolygon representation:

| Member type | Role | Meaning |
|---|---|---|
| `way` | `outer` | Outer-bound LineString (one ordered ring) |
| `way` | `inner` | Inner-bound LineString (zero or more rings; new hole starts whenever the last point of one inner LineString matches the first of the next) |

Inner rings are parsed in the order they appear; the parser tracks ring closure by point-matching first/last.

### 6.3.4 — RegulatoryElement relation members

Each role-typed member becomes a parameter of the regulatory element. Roles are subtype-specific (see [§ 3](#3--stock-regulatory-elements) and [§ 4](#4--autoware-regulatory-elements)).

### 6.3.5 — Ignored relations

Any `<relation>` without `type=…` set to one of the recognized values (`lanelet`, `multipolygon`, `regulatory_element`) is **silently ignored** by the parser. This allows OSM data files mixed with non-Lanelet2 OSM relations (e.g. external annotations) to load without erroring out.

## 6.4 — JOSM editing support

Lanelet2 ships JOSM stylesheets and presets in [`lanelet2_maps/`](_sources/lanelet2/maps/README.md) for visual editing:

- **Map paint styles** (`Preferences → Map Settings → Map Paint styles → add`):
  - `lines.mapcss` — physical-layer rendering (markings, borders, signs)
  - `lanelets.mapcss` — semantic-layer rendering (lanelets, areas)
- **Tagging preset** (`Preferences → Map Settings → Tagging Presets → add`):
  - `laneletpresets.xml` — Lanelet2-aware tag picker accessible from `Presets → lanelet2`
- **Sign-style images**: zip file `style_images.zip` contains traffic-sign symbols; unzip into the JOSM data directory.

The toolbar can be customized to expose the Lanelet2 presets directly (`Preferences → Toolbar customization`).

## 6.5 — Binary `.bin` format

[`io_handlers/BinHandler.h`](_sources/lanelet2/fzi_include/io_handlers/BinHandler.h) implements a Boost serialization-based binary format:

- **Use case**: caching parsed maps to skip OSM XML parsing on subsequent loads. OSM parsing is the slowest part of map loading; `.bin` round-trips are an order of magnitude faster.
- **Trade-off**: not human-readable, not portable across Boost serialization versions, no schema versioning beyond what Boost provides.
- **Origin requirement**: none — the binary format stores the already-projected metric coordinates verbatim. No projection is applied at load time.

## 6.6 — `(Autoware) AutowareOsmParser`

The Autoware extension supplies its own OSM parser (declared in [`autoware_osm_parser.hpp`](_sources/lanelet2/autoware_include/io/autoware_osm_parser.hpp)) that:

- Reads the `MetaInfo` element (see [§ 2.7.1](#271--metainfo-element)) and exposes its `format_version` and `map_version` to downstream consumers.
- Recognizes the Autoware-specific regulatory-element subtypes registered through `RegisterRegulatoryElement<Autoware…>`.
- Validates Autoware's mandatory tags (e.g. mandatory `ele` on every Node — see [§ 2.7.2](#272--mandatory-ele-on-every-node)).

It is dispatched the same way as the stock OSM parser — via the file extension — and registered through `RegisterParser<AutowareOsmParser>`.

## 6.7 — Configuration parameters

The optional `io::Configuration` parameter on `load` / `write` carries handler-specific settings. Each handler documents its own keys; common ones:

| Key | Handler | Notes |
|---|---|---|
| `josm_format` | OSM | Emits OSM XML in JOSM-friendly form (e.g. preserves negative IDs as JOSM expects) |
| `parser_strict` | OSM | If `true`, unknown tag values raise errors instead of warnings |

(Extension authors can add their own keys without core changes.)

---

# 7 — Coordinate frames and projections

> Source files cited in this section: [`Map_Projections_Coordinate_Systems.md`](_sources/lanelet2/projection_doc/Map_Projections_Coordinate_Systems.md) · [`projection/README.md`](_sources/lanelet2/projection_doc/README.md) · [`UTM.h`](_sources/lanelet2/fzi_include/projection/UTM.h) · [`Mercator.h`](_sources/lanelet2/fzi_include/projection/Mercator.h) · [`LocalCartesian.h`](_sources/lanelet2/fzi_include/projection/LocalCartesian.h) · [`Geocentric.h`](_sources/lanelet2/fzi_include/projection/Geocentric.h) · [`mgrs_projector.hpp`](_sources/lanelet2/autoware_include/projection/mgrs_projector.hpp) · [`transverse_mercator_projector.hpp`](_sources/lanelet2/autoware_include/projection/transverse_mercator_projector.hpp)

Lanelet2 stores `.osm` data in WGS84 lat/lon and operates internally on metric (planar) coordinates. The projection module bridges the two. The choice of projection is consequential — **a wrong projection can distort a loaded map by 40 % or more, and angle calculations will be wrong**. The library docstrings stress this repeatedly.

## 7.1 — Coordinate-system conventions

Lanelet2's coordinate-system choices have a tectonic-shift wrinkle that's easy to miss:

| Frame | Used for | EPSG | Notes |
|---|---|---|---|
| **WGS84** | GPS measurements, public OpenStreetMap data | EPSG:4326 | Drifts ~2.5 cm/yr relative to fixed continental plates (Europe). |
| **ETRF89** (EPSG:4258) | **Lanelet2's `.osm` storage** | EPSG:4258 | Locked to the European tectonic plate. Lanelet2 fixes maps in this frame so they don't need re-shifting every few years. Difference vs. WGS84: ~50 cm and growing since 1989, but local map deviation < 1 cm. |
| **UTM (ETRF89-locked)** | **Lanelet2's internal metric frame** | EPSG:25832 (default UTM32N) | UTM zone 32 in the ETRF89 frame, not WGS84 — preserves the tectonic-locked semantics. The WGS84 ↔ GRS80 ellipsoid difference is < 0.1 mm and ignored. |

Implications:

- When editing `.osm` files in JOSM, choose **WGS84** or **EPSG:4258** as the projection — the library treats them as interchangeable for editing purposes (JOSM doesn't model the WGS84 ↔ ETRF89 drift, and the difference is < 0.1 mm in the GRS80 ellipsoid).
- When **importing public OpenStreetMap data**, that data is in true WGS84 — Lanelet2 has an option to apply the time-dependent tectonic shift, but most OSM contributors don't care about the 0.5 m offset, so map data may need manual cleanup.
- **GPS data** arrives in WGS84. To use it with Lanelet2, either compensate for both ionospheric distortion and continental drift (e.g. via SAPOS), or correct for drift after ionospheric compensation.

## 7.2 — Why projection origin matters

> "Maps loaded with a wrong origin can easily be distorted by 40 % and more. Angle calculations will be wrong as well." — [`projection/README.md`](_sources/lanelet2/projection_doc/README.md)

Every Lanelet2 projection (except `Geocentric`) takes an **origin** — a single lat/lon anchor. The projection's distortion is minimized at the origin and grows with distance. Recommendations:

- **The origin must be inside the map's footprint** (typically near the map's centroid).
- **Map extent should stay within ~100 km of the origin** for UTM; further out, the map exceeds a single UTM tile and load fails.
- The origin is part of the saved map metadata — re-loading the map requires the same origin.

## 7.3 — Stock projection variants

Four stock projections ship in `lanelet2_projection`:

### 7.3.1 — UTM (`UTM.h`) — the default

UTM (Universal Transverse Mercator) is the recommended default for everything. Properties:

- **Metric** — distances are in meters.
- **Accuracy**: at most 0.04 % too short at the reference meridian (= 40 cm per 1 km within ~180 km of the reference meridian).
- **Conversion precision**: WGS84 ↔ UTM is precise to **several nanometers** when implemented via Karney's GeographicLib `TransverseMercatorExact` — which is what Lanelet2 uses (wraps [GeographicLib](https://geographiclib.sourceforge.io/)).
- **Limitation**: all map points must fit into one UTM tile. A point > 100 km from the origin's UTM tile causes the map to fail to load.
- **Default zone**: UTM32N, but in the ETRF89 frame (EPSG:25832), not pure WGS84-UTM (EPSG:32632).

### 7.3.2 — Mercator (`Mercator.h`) — local Mercator (Lanelet1 compat)

Backward-compatibility projection mirroring [liblanelet (v1)](https://github.com/phbender/liblanelet/blob/master/Commons/mercator.hpp). Uses a custom-selected reference point and approximates the Earth as a sphere (less accurate than UTM but bit-compatible with Lanelet1 maps).

### 7.3.3 — LocalCartesian (`LocalCartesian.h`)

Similar to UTM but **handles elevation correctly** — UTM treats z as a flat number, while LocalCartesian models z as a vertical offset from the origin's local tangent plane. Useful when working with significant terrain elevation. Wraps GeographicLib's `LocalCartesian`.

### 7.3.4 — Geocentric (`Geocentric.h`) — ECEF

WGS84 ↔ Earth-Centered, Earth-Fixed (ECEF) Cartesian coordinates. Coordinates are large (~6 million meters from Earth's center) — not suitable for typical local map work, but useful for global-scale calculations or interfacing with sensors that report ECEF directly. Wraps GeographicLib's `Geocentric`.

### 7.3.5 — Web Mercator — explicitly NOT supported

> "Google Maps, Bing Maps and OSM Tiles are in Web Mercator. This is similar to WGS84, but uses a spherical assumption. **This is not supposed to be used in Lanelet2.**"

Web Mercator's spherical approximation introduces unacceptable distortion for AV use. The library refuses to ship a Web Mercator projector by design.

## 7.4 — `Origin` and `Projector` API

The `Origin` type is a thin wrapper over a (lat, lon) pair plus an elevation:

```cpp
lanelet::Origin origin(49.0, 8.4);          // KIT campus area
lanelet::Origin origin({lat, lon, ele});    // explicit elevation
```

Each projection variant provides a `Projector` subclass (`projection::UtmProjector`, `projection::MercatorProjector`, `projection::LocalCartesianProjector`, `projection::GeocentricProjector`). Either pass an `Origin` to `load()` and let the IO layer pick the default (UTM), or construct a `Projector` manually:

```cpp
lanelet::projection::UtmProjector projector(origin);
auto map = lanelet::load("mymap.osm", projector);
```

Custom projectors subclass `Projector` and override `forward(GPSPoint) -> BasicPoint3d` and `reverse(BasicPoint3d) -> GPSPoint`.

## 7.5 — (Autoware) MGRS projector

Autoware adds a [Military Grid Reference System (MGRS)](https://en.wikipedia.org/wiki/Military_Grid_Reference_System) projector for working with MGRS-coded coordinate input. Declared in [`mgrs_projector.hpp`](_sources/lanelet2/autoware_include/projection/mgrs_projector.hpp).

| Feature | Notes |
|---|---|
| **Forward** (`GPSPoint → BasicPoint3d`) | Projects WGS84 lat/lon into the MGRS 100 km grid square containing the input point. |
| **Forward (with precision)** | `precision` argument controls grid resolution: `0=100km`, `1=10km`, `2=1km`, `3=100m`, `4=10m`, `5=1m`. |
| **Reverse** (`BasicPoint3d → GPSPoint`) | Requires an MGRS grid code (e.g. `"4QFJ"`) — set via `setMGRSCode()` or implicitly cached from the previous `forward()` call. |
| **State** | Caches the most recently projected MGRS grid for use in subsequent reverse calls (`projected_grid_`); the explicitly-set code wins (`mgrs_code_`). |

```cpp
class MGRSProjector : public Projector {
  explicit MGRSProjector(Origin origin = Origin({0.0, 0.0}));

  BasicPoint3d forward(const GPSPoint& gps) const override;
  BasicPoint3d forward(const GPSPoint& gps, int precision) const;

  GPSPoint reverse(const BasicPoint3d& mgrs) const override;
  static GPSPoint reverse(const BasicPoint3d& mgrs, const std::string& mgrs_code);

  void setMGRSCode(const std::string& mgrs_code);
  void setMGRSCode(const GPSPoint& gps, int precision = 0);

  std::string getProjectedMGRSGrid() const;
  bool isMGRSCodeSet() const;
};
```

MGRS support pairs with the optional `mgrs_code` Node tag (see [§ 2.9](#29--autoware-localization-landmarks)) for landmark-style maps anchored to MGRS grids.

## 7.6 — (Autoware) Transverse-Mercator projector

[`transverse_mercator_projector.hpp`](_sources/lanelet2/autoware_include/projection/transverse_mercator_projector.hpp) provides a `TransverseMercatorProjector` that wraps GeographicLib's `TransverseMercator` directly. Distinct from the stock `UtmProjector` in that it is **not zone-locked** — the caller chooses the central meridian via the origin instead of being constrained to a UTM zone. Useful for maps that straddle UTM-zone boundaries (where stock UTM would fail to load).

## 7.7 — Choice cheat sheet

| Use case | Recommended projector |
|---|---|
| Single-region map, fits in one UTM zone | `UtmProjector` (stock default) |
| Map with significant terrain elevation differences | `LocalCartesianProjector` (correct z handling) |
| Map straddling UTM-zone boundary | `TransverseMercatorProjector` (Autoware) |
| Bit-for-bit compatibility with Lanelet1 maps | `MercatorProjector` |
| MGRS-coded input/output (military / OGC interop) | `MGRSProjector` (Autoware) |
| Global / inter-regional coordinate work | `GeocentricProjector` (ECEF) |

---

# 8 — Routing graph and traffic rules

> Source files cited in this section: [`routing_doc/README.md`](_sources/lanelet2/routing_doc/README.md) · [`traffic_rules/README.md`](_sources/lanelet2/traffic_rules/README.md) · [`routing/RoutingGraph.h`](_sources/lanelet2/fzi_include/routing/RoutingGraph.h) · [`routing/Route.h`](_sources/lanelet2/fzi_include/routing/Route.h) · [`routing/LaneletPath.h`](_sources/lanelet2/fzi_include/routing/LaneletPath.h) · [`routing/RoutingCost.h`](_sources/lanelet2/fzi_include/routing/RoutingCost.h) · [`routing/RoutingGraphContainer.h`](_sources/lanelet2/fzi_include/routing/RoutingGraphContainer.h) · [`traffic_rules/TrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/TrafficRules.h) · [`traffic_rules/GenericTrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/GenericTrafficRules.h) · [`traffic_rules/GermanTrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/GermanTrafficRules.h) · [`traffic_rules/TrafficRulesFactory.h`](_sources/lanelet2/fzi_include/traffic_rules/TrafficRulesFactory.h)

## 8.1 — Components

A routing graph is built from three pieces ([components.png](_sources/lanelet2/routing_doc_images/components.png)):

![Routing-graph components](_sources/lanelet2/routing_doc_images/components.png)

| Component | Purpose |
|---|---|
| **`LaneletMap`** | The map itself (Lanelets + Areas + RegulatoryElements + their underlying primitives). |
| **`TrafficRules`** | Per-country, per-participant interpretation of the map. Determines which lanelets/areas are *passable* — influences the **possible** paths. |
| **`RoutingCost`** | Cost function over edges. Influences the **preferred** path. Multiple cost functions can be attached and switched dynamically per query (e.g. distance vs travel time). |

Different participants → different routing graphs. Routing for a bicycle returns lanelets that are inaccessible to motorized vehicles, and vice versa.

## 8.2 — `TrafficRules` — per-country, per-participant interpretation

`TrafficRules` is the abstract interface that interprets the tagging specification. Concrete implementations:

| Class | Header | Purpose |
|---|---|---|
| `TrafficRules` (abstract) | [`TrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/TrafficRules.h) | Interface — `canPass()`, `canChangeLane()`, `speedLimit()`, `isOneWay()`, `hasDynamicRules()`. |
| `GenericTrafficRules` (abstract) | [`GenericTrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/GenericTrafficRules.h) | Generic implementation honoring the [tagging spec](#2--tag-vocabulary). Per-country implementations subclass this. |
| `GermanTrafficRules` | [`GermanTrafficRules.h`](_sources/lanelet2/fzi_include/traffic_rules/GermanTrafficRules.h) | German-specific defaults (StVO speed limits, sign-code interpretation, etc.). |
| `(Autoware) AutowareTrafficRules` | [`autoware_traffic_rules.hpp`](_sources/lanelet2/autoware_include/traffic_rules/autoware_traffic_rules.hpp) | Autoware-flavored interpretation. |

A `TrafficRules` instance is **scoped to one (location, participant) pair**. Picking up a different participant requires a fresh instance. The factory:

```cpp
TrafficRulesPtr rules = TrafficRulesFactory::instance().create(
    Locations::Germany, Participants::Vehicle);
bool passable = rules->canPass(myLanelet);
SpeedLimitInformation speed = rules->speedLimit(myLanelet);
```

The factory is registry-driven — new countries register via `RegisterTrafficRules<MyCountryRules>`.

### 8.2.1 — Hierarchical participant matching

Participants are hierarchical (`vehicle` ⊃ `vehicle:car` ⊃ `vehicle:car:electric`). A `TrafficRules` registered at an upper level handles all specializations beneath it: a `vehicle` instance can be queried for `vehicle:car` and `vehicle:bus`, but a `vehicle:bus` instance cannot generalize back up.

When tags are more specific than the queried participant level, the rule class is required to be **conservative**:

> "If a `TrafficRule` instance for `vehicle` finds `participants:vehicle:car=no` and `participants:vehicle:bus=yes`, the lanelet is **not passable**. However if it was instantiated for `vehicle:bus` instead of just `vehicle`, the lanelet would be reported as passable." — [`traffic_rules/README.md`](_sources/lanelet2/traffic_rules/README.md)

### 8.2.2 — Speed-limit information

`SpeedLimitInformation` carries both the value and a mandatory/non-mandatory flag:

```cpp
struct SpeedLimitInformation {
  Velocity speedLimit;
  bool isMandatory;
};
```

The `TrafficRules` derives the limit from (in priority order): a `SpeedLimit` regulatory element on the lanelet, the lanelet's `speed_limit` tag, or the country/subtype/location defaults baked into the country-specific rule class.

## 8.3 — `RoutingCost` — preferred-path cost function

[`RoutingCost.h`](_sources/lanelet2/fzi_include/routing/RoutingCost.h) declares the abstract `RoutingCost` interface and ships two concrete subclasses:

- **`RoutingCostDistance`** — cost is metric length along the lanelet's centerline. Constructor accepts an extra **lane-change cost** parameter that is added when the routing edge represents a lateral transition rather than a forward succession (`laneChangeCost: double`).
- **`RoutingCostTravelTime`** — cost is travel time, computed as length divided by the lanelet's speed limit. Same lane-change-cost knob.

A `RoutingGraph` can be built with multiple cost objects; the caller selects which to use per query via a `RoutingCostId` index. Custom cost functions plug in by subclassing `RoutingCost`.

## 8.4 — `RoutingGraph` — graph + queries

[`RoutingGraph.h`](_sources/lanelet2/fzi_include/routing/RoutingGraph.h). Built from a `LaneletMap` + `TrafficRules` + (optionally) a list of `RoutingCost` objects:

```cpp
LaneletMapPtr map = load("map.osm", Origin({49, 8}));
TrafficRulesPtr rules = TrafficRulesFactory::create(
    Locations::Germany, Participants::Vehicle);
RoutingCostPtrs costs{
    std::make_shared<RoutingCostDistance>(/*laneChangeCost=*/2.0)
};
RoutingGraph::Configuration cfg;
cfg.emplace(RoutingGraph::ParticipantHeight, Attribute("2."));

RoutingGraphPtr graph = RoutingGraph::build(map, rules, costs, cfg);
```

Configuration knobs (in `RoutingGraph::Configuration`, a `map<string, Attribute>`):

| Key | Type | Notes |
|---|---|---|
| `RoutingGraph::ParticipantHeight` | meters | Height of the participant. Used for 3D conflict detection — if a lanelet passes overhead higher than the participant, it's not a conflict. |

### 8.4.1 — Lanelet relations in the graph

Two adjacent lanelets in the routing graph have one of these relations ([max-hose.png](_sources/lanelet2/routing_doc_images/max-hose.png)):

![Lanelet relations](_sources/lanelet2/routing_doc_images/max-hose.png)

| Relation | Meaning |
|---|---|
| `left` / `right` | Lateral neighbor reachable via a lane change |
| `adjacentLeft` / `adjacentRight` | Lateral neighbor **not** reachable via a lane change (e.g. solid line marking between) |
| `succeeding` | Forward successor lanelet |
| `conflicting` | Lanelets/areas whose footprints intersect (e.g. lanes crossing at an intersection) |
| `area` | Reachable area-to-lanelet/area transition |

### 8.4.2 — Route, Path, Sequence

Three terms appear in the routing API. They are different classes, not just different shapes of `vector<Lanelet>`:

![Path vs Route](_sources/lanelet2/routing_doc_images/shortest_path_and_route.png)

| Concept | Class | Definition |
|---|---|---|
| **Route** | `Route` | All lanelets that can be used to reach the destination without leaving the road. Connected by any sequence of lane changes + successors. |
| **Path** | `LaneletPath` / `LaneletOrAreaPath` | Ordered list of Lanelets (and possibly Areas) leading to the destination. May include lane changes. |
| **Sequence** | `LaneletSequence` | A chain of subsequent lanelets that is **not separated by a lane change** — a single "lane". Ends when a lane change becomes necessary. May not lead to the destination. Special case of a `LaneletPath` with no lane changes. |

Example (from [`routing_doc/README.md`](_sources/lanelet2/routing_doc/README.md)):

> Lanelets A, D, B form a valid **sequence** (and a valid path). Lanelets A, D, E form a valid **path** but not a valid sequence (a lane change between D and E is required).

### 8.4.3 — Common queries

**Shortest path:**

```cpp
Optional<LaneletPath> path = graph->shortestPath(fromLanelet, toLanelet);
Optional<LaneletPath> withVia = graph->shortestPathWithVia(from, {via1, via2}, to);
```

**Route:**

```cpp
Optional<Route> route = graph->getRoute(fromLanelet, toLanelet, routingCostId);
if (route) {
    LaneletSubmapConstPtr submap = route->laneletSubmap();
    write("route.osm", *submap->laneletMap(), origin);
}
```

`LaneletSubmap` vs `LaneletMap`: a Submap contains only the explicitly-added primitives. To write it back via `lanelet2_io`, expand to a full `LaneletMap` first via `submap->laneletMap()` — the resulting map will include not just the route's lanelets but also any RegulatoryElements they reference and any lanelets those RegulatoryElements pull in transitively.

**Reachable set** (every lanelet within a routing-cost budget):

```cpp
double maxRoutingCost = 100.0;
ConstLanelets reachable = graph->reachableSet(lanelet, maxRoutingCost, routingCostId);
```

**Neighbor queries** (single):

```cpp
Optional<ConstLanelet> left = graph->left(lanelet);              // routable left
Optional<ConstLanelet> adjLeft = graph->adjacentLeft(lanelet);    // non-routable left
ConstLanelets following = graph->following(lanelet);
```

Counterparts: `right`, `adjacentRight`, `lefts`, `rights`, `conflicting`.

**Neighbor queries with relation type** (returns `vector<pair<RelationType, ConstLanelet>>`):

```cpp
LaneletRelations leftRelations = graph->leftRelations(lanelet);
// Each entry is (RelationType, ConstLanelet) — RelationType is `left` or `adjacentLeft`
```

### 8.4.4 — Per-route relational queries

Once you have a `Route`, the same neighbor queries are scoped to lanelets that can still reach the destination:

```cpp
Optional<ConstLaneletRelation> left = route->leftRelation(ll);
ConstLanelets conflicting = route->conflictingInRoute(ll);
Optional<LaneletPath> shortestPath = route->shortestPath();
LaneletSequence fullLane = route->fullLane(ll);
LaneletSequence remainingLane = route->remainingLane(ll);
```

### 8.4.5 — Debug / export

The routing graph can be visualized as either a Lanelet2 map (with routing edges as line strings between centerline midpoints) or as a graph file:

![Routing-graph visualization](_sources/lanelet2/routing_doc_images/lanelet_map_routing_graph.png)

```cpp
LaneletMapConstPtr debugMap = graph->getDebugLaneletMap(RoutingCostId(0));
write("routing_graph.osm", *debugMap);

graph->exportGraphViz("graph.gv");
graph->exportGraphML("graph.graphml");
```

The `.osm` debug map opens in JOSM with the `res/routing.mapcss` style; `.gv` / `.graphml` open in Gephi or any GraphViz consumer. Trade-off: `.osm` keeps spatial localization; `.gv`/`.graphml` does not.

![Example route through a roundabout](_sources/lanelet2/routing_doc_images/lanelet_map_route_oststadtkreisel_small.jpg)

![Route export visualization](_sources/lanelet2/routing_doc_images/lanelet_map_route.png)

## 8.5 — `RoutingGraphContainer` — multi-participant routing

[`RoutingGraphContainer.h`](_sources/lanelet2/fzi_include/routing/RoutingGraphContainer.h) holds one `RoutingGraph` per participant and answers cross-participant conflict queries — useful when the AV needs to know about pedestrians or bicycles that may conflict with its planned route.

```cpp
std::vector<RoutingGraphPtr> graphs;
graphs.emplace_back(vehicleGraph);
graphs.emplace_back(pedestrianGraph);
RoutingGraphContainer container(graphs);
```

**Per-lanelet conflict queries** (height clearance optional; if supplied, conflicts are 3D — vertically separated lanelets ≥ heightClearance apart don't conflict):

```cpp
double heightClearance = 4.0;  // meters
ConstLanelets conflicting = container.conflictingInGraph(
    bridgeLanelet, /*routingGraphId=*/0, heightClearance);

ConflictingInGraphs all = container.conflictingInGraphs(bridgeLanelet, heightClearance);
```

**Per-route conflict queries**:

```cpp
ConstLanelets vehicleConflicts =
    container.conflictingOfRouteInGraph(routePtr, routingGraphId);
ConflictingInGraphs allConflicts =
    container.conflictingOfRouteInGraphs(routePtr, heightClearance);
```

---

# 9 — Validation rules

> Source files cited in this section: [`validation/README.md`](_sources/lanelet2/validation/README.md) · [`validation/BasicValidator.h`](_sources/lanelet2/fzi_include/validation/BasicValidator.h) · [`validation/Issue.h`](_sources/lanelet2/fzi_include/validation/Issue.h) · [`validation/Validation.h`](_sources/lanelet2/fzi_include/validation/Validation.h) · [`validation/Cli.h`](_sources/lanelet2/fzi_include/validation/Cli.h) · per-validator headers under [`_sources/lanelet2/fzi_include/validation/`](_sources/lanelet2/fzi_include/validation/)

`lanelet2_validation` ships a `lanelet2_validate` CLI binary plus a registry-driven plug-in system for adding new map-validation checks. Each check is a small class that returns a list of `Issue` records.

## 9.1 — CLI usage

```sh
# Bare check (no projection — only checks that don't require lat/lon)
lanelet2_validate mymap.osm

# With origin (enables checks that need projection)
lanelet2_validate mymap.osm --lat 49.0 --lon 8.4

# Help
lanelet2_validate --help
```

Returns 0 on success, 1 if any issues found.

## 9.2 — Validator categories

Three abstract base classes for validators ([`BasicValidator.h`](_sources/lanelet2/fzi_include/validation/BasicValidator.h)):

| Category | Base class | Inputs | Detects |
|---|---|---|---|
| **MapValidator** | `class MapValidator` | `const LaneletMap&` | Pure mapping issues — bad tags, geometry problems, missing required fields |
| **TrafficRuleValidator** | `class TrafficRuleValidator` | `LaneletSubmap` + `TrafficRules` | Primitives that can't be interpreted by the chosen TrafficRules object (e.g. unsigned speed limits, missing `participants:*` tags). Object persists across multiple `TrafficRules` to dedupe issues. |
| **RoutingGraphValidator** | `class RoutingGraphValidator` | `const RoutingGraph&` + `TrafficRules` | Routing-graph problems — isolated nodes, unreachable lanelets, etc. |

Each validator subclass implements:

- `static constexpr const char* name()` — dotted form `"<category>.<check_name>"` (e.g. `"mapping.duplicated_points"`)
- `Issues operator()(input)` — returns a `vector<Issue>`

Registration is via static initializers:

```cpp
namespace {
validation::RegisterMapValidator<MyCheckClass> register_;
} // namespace
```

## 9.3 — `Issue` records

[`Issue.h`](_sources/lanelet2/fzi_include/validation/Issue.h) defines:

```cpp
enum class Severity { Error, Warning, Info };
enum class Primitive {
    Point, LineString, Polygon, Lanelet, Area, RegulatoryElement, Primitive
};

struct Issue {
    Severity severity;
    Primitive primitive;
    Id id;                  // ID of the offending primitive
    std::string message;
};
using Issues = std::vector<Issue>;
```

The `lanelet2_validate` CLI groups issues by check name and prints by severity.

## 9.4 — Built-in map validators

Every shipped validator's name + role:

| Validator class | Name (`category.check`) | Detects |
|---|---|---|
| `BoolTags` | `mapping.bool_tags` | Tags that should be convertible to `bool` (i.e. one of `yes`/`no`/`true`/`false`/`1`/`0`) but aren't. Example: a `lane_change=maybe` tag. |
| `MandatoryTags` | `mapping.mandatory_tags` | Required tags missing from a primitive. Example: a Lanelet relation without `subtype`, a LineString without `type`. |
| `UnknownTags` | `mapping.unknown_tags` | Tags whose **key** is not part of the Lanelet2 specification. Strict — other keys are not strictly forbidden ("might make sense in some cases") but flagged for review. |
| `UnknownTagValue` | `mapping.unknown_tag_value` | Tags whose key is known but whose **value** isn't in the controlled vocabulary. Example: `subtype=garbage` on a Lanelet. |
| `DuplicatedPointsChecker` | `mapping.duplicated_points` | Consecutive duplicate Points within a LineString or Polygon (e.g. `p1 → p2 → p2 → p3`). Forbidden by the spec ([§ 1.3.2](#132--linestring)) and confuses geometry algorithms. |
| `PointsTooCloseChecker` | `mapping.points_too_close` | Points that are suspiciously close to each other within a LineString — a common JOSM mistake where the user clicks slightly off an existing point and creates a new one instead of selecting the existing one. |
| `CurvatureTooBigChecker` | `mapping.curvature_too_big` | Lanelet boundaries with implausibly tight curvature — usually indicates a malformed point sequence rather than a real road feature. Has a static helper `checkCurvature(Issues&, ConstLineString2d, Id)` for use in custom checks. |

## 9.5 — Built-in routing-graph validators

| Validator class | Name | Detects |
|---|---|---|
| `RoutingGraphIsValid` | `routing.graph_is_valid` | Wraps the `RoutingGraph::checkValidity()` self-check — verifies edge consistency, non-isolated lanelets, etc. |

(No traffic-rule validators ship in the stock library — the category is reserved for project-specific extensions.)

## 9.6 — `ValidationConfig` and programmatic invocation

[`Validation.h`](_sources/lanelet2/fzi_include/validation/Validation.h) exposes the same machinery as a library API:

```cpp
struct ValidationConfig {
    std::string checksFilter;          // regex; only checks matching this run
    std::string location{Locations::Germany};
    Strings participants{Participants::Vehicle};
    GPSPoint origin;
};

struct DetectedIssues {
    std::string checkName;
    Issues issues;
    Issues errors() const;
    Issues warnings() const;
};

std::vector<DetectedIssues> validateMap(const std::string& filename,
                                         const ValidationConfig& cfg);
```

The CLI is a thin `main()` over this:

```cpp
CommandLineConfig cfg = parseCommandLine(argc, argv);
return runFromConfig(cfg);
```

## 9.7 — Authoring conventions

From [`validation/README.md`](_sources/lanelet2/validation/README.md):

- **One thing per validator.** "Better implement too many validators than too few" — separate checks compose better and produce more actionable error messages.
- **Pick the right base.** Mapping issues → `MapValidator`. Traffic-rule-interpretation issues → `TrafficRuleValidator`. Routing-graph issues → `RoutingGraphValidator`.
- **Naming.** `<check_type>.<check_name>` — e.g. `mapping.bool_tags`, `routing.graph_is_valid`. Used by the CLI's `--checks` regex filter.

---

# 10 — Lanelet1 → Lanelet2 migration

> Source files cited in this section: [`Lanelet1Compability.md`](_sources/lanelet2/core_doc/Lanelet1Compability.md).

Lanelet1 was the predecessor library, [`liblanelet`](https://github.com/phbender/liblanelet), developed in 2013. Lanelet2 is a complete redesign without backward compatibility concessions. This section documents the migration path for users coming from Lanelet1.

## 10.1 — On-disk compatibility

Lanelet2 OSM files **can be loaded by Lanelet1** with caveats:

- All lanelets load, but Lanelet1 does not differentiate between lanelet types.
- Areas (a Lanelet2 addition) are **ignored** by Lanelet1.
- Lanelet1 versions before **v1.2** could not load Node IDs larger than 32-bit integer range — fixed in v1.2.

This means Lanelet2 maps can be authored ahead of a migration, with the old library continuing to read them (lossily).

Lanelet2 cannot load Lanelet1 maps with full fidelity for v1.1+ features:

> "Extended features introduced in v1.1 and v1.2 like rudimentary traffic light handling, parking places and event regions are not fully compatible with Lanelet2 map data. In the Lanelet2 map specification these were redesigned from scratch." — [`Lanelet1Compability.md`](_sources/lanelet2/core_doc/Lanelet1Compability.md)

Use the `lanelet2_validate` CLI on existing Lanelet1 maps to flag incompatibilities before migration.

## 10.2 — Projection differences

Lanelet1 had a single projection: **spherical Mercator with a local reference point**. Lanelet2 ships this projection as `SphericalMercatorProjector` in [`Projection.h`](_sources/lanelet2/fzi_include/Projection_io.h). For bit-for-bit Lanelet1 compatibility, use this; for new projects, prefer the more precise UTM / LocalCartesian variants (see [§ 7](#7--coordinate-frames-and-projections)).

## 10.3 — Map-format differences

| Concern | Lanelet1 | Lanelet2 |
|---|---|---|
| Traffic-light handling | Rudimentary | Redesigned — `TrafficLight` regulatory element ([§ 3.1](#31--subtypetraffic_light-trafficlight-class)) |
| Parking places | Stand-alone concept | Modeled as `Area` with `subtype=parking` ([§ 2.5.1](#251--area-subtypes)) |
| Event regions | Stand-alone concept | Replaced — express via custom regulatory elements |
| Lanelet boundaries | Cosmetic | **Semantic** — boundary `type`/`subtype` determines lane-change permissibility ([§ 2.1](#21--linestring-tags-lane-boundary)) |
| Lanelet bounds count | Could have multiple | Exactly **one left + one right** (required for lane-change semantics) |
| Undirected traffic | Implicit | New `Area` primitive ([§ 1.3.5](#135--area)) |
| Map representation vs. interpretation | Conflated | Separated — same map yields different routing per `TrafficRules` participant ([§ 8.2](#82--trafficrules--per-country-per-participant-interpretation)) |

## 10.4 — Implementation differences

| Concern | Lanelet1 | Lanelet2 |
|---|---|---|
| Coordinate handling | Geographic throughout | Geographic on disk; **converted to local metric on load** for higher performance |
| Map mutability | Risky / lossy | Safe to modify, copy, save |
| LineString | Called **LineStrip** | Renamed `LineString` |
| Container | Single monolithic `LaneletMap` | Split: `LaneletMap` (primitives) + `RoutingGraph` (topology) — see [§ 1.5](#15--laneletmap--top-level-container), [§ 8.4](#84--routinggraph--graph--queries) |
| Primitive identity | Per-instance | Shared via pointer — modifying a Point through one LineString modifies all other references to that Point ([§ 1.2.1](#121--data-sharing-pointer-backed-primitives)) |
| Dimensions | 2D | Both 2D and 3D (zero-cost conversion) — [§ 1.2.1](#121--data-sharing-pointer-backed-primitives) |
| Geometry calculations | Manual | Boost.Geometry-registered; native operators — [§ 5](#5--geometry-algorithms) |
| Inversion | Required copying | Free pointer-flip via `linestring.invert()` |
| Const correctness | Limited | Pervasive — `ConstX` cascades through all derived views ([§ 1.2.3](#123--const-correctness)) |
| Stability | Could segfault on `LaneletMap` copy | Thoroughly tested |

## 10.5 — Migration guidance

The Lanelet2 docs explicitly warn that migration is invasive:

> "The implementation has been completely redesigned without respect to backwards compatibility. Expect to have lots of code changes when migrating. *But they are worth it!*"

Practical sequence:

1. **Run `lanelet2_validate`** on existing Lanelet1 OSM maps to surface schema issues. Some will be auto-fixable on save through Lanelet2; others (parking-place / event-region usage) need a manual rewrite.
2. **Pick a projection.** Use `SphericalMercatorProjector` if you need bit-compat; otherwise upgrade to UTM (default) or LocalCartesian per [§ 7](#7--coordinate-frames-and-projections).
3. **Rewrite traffic-light / parking / event-region semantics** to use Lanelet2 regulatory elements + Area subtypes.
4. **Re-tag lanelet boundaries** if your Lanelet1 maps used boundary type cosmetically — Lanelet2 reads the type to infer lane-change permissibility.
5. **Update C++ code** that touched `LineStrip` → `LineString`; primitive copies → shared-data assumptions; bespoke routing → `RoutingGraph`.

---

# 11 — Autoware vector-map requirements (per-category specs)

> Source files cited in this section: [`autoware_doc_site/vector_map_requirements/index.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/index.md) plus the seven category docs in the same folder. Diagrams live under [`autoware_doc_site/vector_map_requirements_assets/`](_sources/lanelet2/autoware_doc_site/vector_map_requirements_assets/).

The Autoware Foundation publishes a separate **Vector Map creation requirement specification** independent of the `lanelet2_extension` package. It documents the per-element rules a Lanelet2 map must satisfy for Autoware to operate safely. The specification has 7 categories and 51 numbered requirements (IDs `vm-XX-YY`). All examples use Japanese road signs and surface markings — the spec explicitly notes these must be substituted with the equivalent in the operator's country. Distance and range values are minimums; operators must comply with their local laws and adjust upward as needed (especially as the vehicle's max speed increases).

## 11.1 — Categories at a glance

| Category | Source | IDs | Coverage |
|---|---|---|---|
| **Lane** | [`category_lane.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_lane.md) | `vm-01-01` … `vm-01-19` | Lanelet basics, lane changes, line position, geometry, speed limits, centerlines, road shoulder, side strip, walkway |
| **Stop Line** | [`category_stop_line.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_stop_line.md) | `vm-02-01` … `vm-02-02` | Stop-line alignment + stop-sign placement |
| **Intersection** | [`category_intersection.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_intersection.md) | `vm-03-01` … `vm-03-15` | Intersection criteria, turn-direction, lanelet creation/division/range, right-of-way (with/without signal), guide lines, road marking, exclusive bicycle lane |
| **Traffic Light** | [`category_traffic_light.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_traffic_light.md) | `vm-04-01` … `vm-04-03` | Traffic-light basics, position+size, lamp registration |
| **Crosswalk** | [`category_crosswalk.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_crosswalk.md) | `vm-05-01` … `vm-05-04` | Crosswalk geometry, pedestrian signals, deceleration zones, fences |
| **Area** | [`category_area.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_area.md) | `vm-06-01` … `vm-06-05` | Buffer zone, no-parking signs, no-stopping signs, no-stopping sections, detection areas |
| **Others** | [`category_others.md`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/category_others.md) | `vm-07-01` … `vm-07-04` | Map creation range, pedestrian-detection range, guardrail/fence handling, ellipsoidal height |

## 11.2 — Lane category (`vm-01-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-01-01` | Lanelet basics | Each Lanelet has exactly one left + one right boundary LineString in the same direction; pointing both bounds in the driving direction is required |
| `vm-01-02` | Allowance for lane changes | Boundary `subtype` (`solid` / `dashed` / `solid_solid` / etc.) must encode physical lane-change permissibility — no manual overrides for routine cases |
| `vm-01-03` | Linestring sharing | Adjacent lanelets share the same boundary LineString *node-for-node* — no duplicated/offset polylines along shared edges |
| `vm-01-04` | Sharing of the centerline of lanes for opposing traffic | When two opposing-direction lanelets share a single white line as their inner boundary, both lanelets reference the same LineString (one in inverted form) |
| `vm-01-05` | Lane geometry | Boundary LineStrings must follow the actual physical lane edge precisely; no ad-hoc smoothing |
| `vm-01-06` | Line position (1) | Boundary lines fall on the road-marking centerline (centerline of the painted stripe), not on the inner or outer edge |
| `vm-01-07` | Line position (2) | When a curb defines the lane edge, the LineString tracks the *top* edge of the curb (i.e. where the wheel would contact if mounted) |
| `vm-01-08` | Line position (3) | When the road has no painted line and no curb, use a `virtual` LineString offset by the standard half-lane-width |
| `vm-01-09` | Speed limits | Every Lanelet must have a derivable speed limit — either via a `SpeedLimit` regulatory element ([§ 3.5](#35--subtypespeed_limit-speedlimit-class--subclass-of-trafficsign)) or via the `subtype`/`location` defaults |
| `vm-01-10` | Centerline | When the lane is wide enough for the planner to need an explicit centerline, supply it as the Lanelet's `centerline` member with `overwriteLaneletsCenterlineWithWaypoints=yes` ([§ 2.4.10](#2410--autoware-centerline-handling-tags)) |
| `vm-01-11` | Centerline connection (1) | Successor lanelets' centerlines must connect at the boundary — endpoint coincidence required |
| `vm-01-12` | Centerline connection (2) | At lane changes (lateral neighbors), centerlines should not connect — they remain independent |
| `vm-01-13` | Roads with no centerline (1) | For narrow streets where vehicles drive opposing traffic on the same single lane, model two opposing `road` lanelets sharing the (single) centerline LineString as their inner bound |
| `vm-01-14` | Roads with no centerline (2) | Special case for one-way narrow streets: a single `road` lanelet with both bounds being road edges; explicit centerline emitted as the Lanelet's `centerline` |
| `vm-01-15` | Road shoulder | Roadside passable strips with a passable area (sidewalk/bike lane) outside use `subtype=road_shoulder` ([§ 2.4.2](#242--autoware-extra-lanelet-subtypes)) |
| `vm-01-16` | Road shoulder Linestring sharing | Boundary between `road` and adjacent `road_shoulder` lanelets is shared (same LineString) |
| `vm-01-17` | Side strip | Painted side strip without an outside passable area — use `subtype=pedestrian_lane` |
| `vm-01-18` | Side strip Linestring sharing | Same node-sharing rule between `road` and adjacent `pedestrian_lane` |
| `vm-01-19` | Walkway | Sidewalks distinct from the road use `subtype=walkway` |

## 11.3 — Stop Line category (`vm-02-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-02-01` | Stop line alignment | Stop-line LineString must be perpendicular to the lane's direction of travel; located at the legal stopping point |
| `vm-02-02` | Stop sign | When a stop sign is present, model it as a `traffic_sign`-typed LineString and tie it to the stop-line via a `TrafficSign` regulatory element |

## 11.4 — Intersection category (`vm-03-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-03-01` | Intersection criteria | Definition of which physical road junctions count as Autoware-modeled intersections |
| `vm-03-02` | Lanelet's turn direction and virtual | Every intersection lanelet must carry `turn_direction=left/right/straight` ([§ 2.4.7](#247--autoware-mandatory-tag-turn_direction-on-intersection-lanelets)); inner intersection boundaries are `type=virtual` |
| `vm-03-03` | Lanelet width in the intersection | Width sized to allow the largest legal vehicle to traverse the planned arc |
| `vm-03-04` | Lanelet creation in the intersection | Each driveable trajectory through the intersection becomes a separate lanelet |
| `vm-03-05` | Lanelet division in the intersection | When two trajectories diverge inside the intersection, split lanelets at the divergence point |
| `vm-03-06` | Guide lines in the intersection | Painted intersection guide lines are added as `road_marking` regulatory elements ([§ 4.3](#43--subtyperoad_marking)) |
| `vm-03-07` | Multiple lanelets in the intersection | When parallel lanes pass through the intersection, model parallel lanelets with shared boundaries |
| `vm-03-08` | Intersection Area range | The polygonal extent of the intersection (used for some planner modules) |
| `vm-03-09` | Range of Lanelet in the intersection | Lanelet endpoints align with intersection entry/exit lines |
| `vm-03-10` | Right of way (with signal) | When traffic lights are present, set `RightOfWay` regelems on turning lanelets to mark conflicting opposing lanes as `yield` (per [§ 4.11](#411--autoware-right-of-way-for-intersection-lanelets)) |
| `vm-03-11` | Right of way (without signal) | When no signal, priority-road lanelets list non-priority conflicting lanes as `yield` |
| `vm-03-12` | Right of way supplements | Complete coverage of every conflicting-pair scenario |
| `vm-03-13` | Merging from private area, sidewalk | Special handling for driveways and parking-lot exits — driveable lanelets connecting back into the public road network |
| `vm-03-14` | Road marking | Painted intersection markings registered as `road_marking` regulatory elements |
| `vm-03-15` | Exclusive bicycle lane | Bicycle-only intersection lanelets use `subtype=bicycle_lane` |

## 11.5 — Traffic Light category (`vm-04-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-04-01` | Traffic light basics | Traffic-light LineStrings start at the bottom-left edge of the housing, end at the bottom-right edge; `type=traffic_light`, `subtype=red_yellow_green`, `height=<m>` mandatory |
| `vm-04-02` | Traffic light position and size | The LineString z-coordinate gives the actual fixture height above the ground; `height` tag gives the fixture's vertical extent |
| `vm-04-03` | Traffic light lamps | Per-bulb `light_bulbs` LineString registered to the traffic-light regulatory element via the `light_bulbs` role ([§ 2.8](#28--autoware-light_bulbs-linestring--per-bulb-structure-inside-a-traffic-light)) |

## 11.6 — Crosswalk category (`vm-05-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-05-01` | Crosswalks across the road | Crosswalk lanelets cross the road perpendicularly; use the `Crosswalk` regulatory element ([§ 4.5](#45--subtypecrosswalk)) with `crosswalk_polygon` for accurate footprint |
| `vm-05-02` | Crosswalks with pedestrian signals | Pedestrian traffic lights tied to the crosswalk via a separate `traffic_light` regelem referenced by the crosswalk lanelet |
| `vm-05-03` | Deceleration for safety at crosswalks | Use `safety_slow_down_speed` + `safety_slow_down_distance` tags on the crosswalk lanelet ([§ 4.5](#45--subtypecrosswalk)) to force pre-crosswalk slowdown |
| `vm-05-04` | Fences | Pedestrian fences along the road that prevent pedestrians from entering modeled as `type=fence` LineStrings |

## 11.7 — Area category (`vm-06-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-06-01` | Buffer Zone | Hatched road-marking areas (`hatched_road_markings=yes` polygons — [§ 2.5.3](#253--autoware-optional-area-tags)) for off-limits regions adjacent to lanes |
| `vm-06-02` | No parking signs | Modeled via `NoParkingArea` regulatory element ([§ 4.7](#47--subtypeno_parking_area)) referencing the prohibited polygon |
| `vm-06-03` | No stopping signs | Modeled via `NoStoppingArea` regulatory element ([§ 4.6](#46--subtypeno_stopping_area)) — stricter than no-parking |
| `vm-06-04` | No stopping sections | Sections of road where stopping is prohibited (e.g. tunnels, bridges) — same `NoStoppingArea` mechanism |
| `vm-06-05` | Detection area | ROI polygon for "must monitor for obstacles" zones (e.g. blind intersections) — `DetectionArea` regulatory element ([§ 4.2](#42--subtypedetection_area)) |

## 11.8 — Others category (`vm-07-XX`)

| ID | Requirement | One-line summary |
|---|---|---|
| `vm-07-01` | Vector Map creation range | The map must extend ≥ a specified margin beyond the operational driving area in every direction |
| `vm-07-02` | Range of detecting pedestrians who enter the road | Spec for how far pedestrian-monitoring zones must extend from the road edge |
| `vm-07-03` | Guardrails, guard pipes, fences | Physical barriers along the road modeled as `type=guard_rail` / `wall` / `fence` LineStrings |
| `vm-07-04` | Ellipsoidal height | All Node `ele` values are heights above the WGS84 ellipsoid (consistent with stock Lanelet2; see [§ 1.3.1](#131--point) and [§ 7.1](#71--coordinate-system-conventions)) |

## 11.9 — Diagram catalog

The `vector_map_requirements_assets/` folder contains 102 SVG diagrams numbered to the requirement IDs (`vm-01-01.svg`, `vm-01-03_1.svg`, etc.) — for each multi-figure requirement, suffixed `_1` / `_2` / `_3` etc. Reference the per-category source markdown for the full per-requirement diagrams; the consolidated table above carries the textual rules but not the inline figures (which would balloon this section).

---

# 12 — Sources & references

All source material referenced in this document is mirrored under [`_sources/lanelet2/`](_sources/lanelet2/). Total: 304 files, 9.7 MB. Version: master branches of both repos as of the survey date.

## 12.1 — Stock Lanelet2 (FZI Forschungszentrum Informatik)

**Repository**: [`fzi-forschungszentrum-informatik/Lanelet2`](https://github.com/fzi-forschungszentrum-informatik/Lanelet2). License: BSD 3-Clause.

### Top-level documentation

| Local mirror | Upstream URL | Notes |
|---|---|---|
| [`README.md`](_sources/lanelet2/README.md) | [README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/README.md) | Project overview, install, package list |
| [`core/README.md`](_sources/lanelet2/core/README.md) | [lanelet2_core/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/README.md) | Core package overview |
| [`io/README.md`](_sources/lanelet2/io/README.md) | [lanelet2_io/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_io/README.md) | IO module overview |
| [`maps/README.md`](_sources/lanelet2/maps/README.md) | [lanelet2_maps/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_maps/README.md) | OSM XML mapping + JOSM editing |
| [`matching/README.md`](_sources/lanelet2/matching/README.md) | [lanelet2_matching/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_matching/README.md) | Map-matching module overview |
| [`projection_doc/README.md`](_sources/lanelet2/projection_doc/README.md) | [lanelet2_projection/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_projection/README.md) | Projection module overview |
| [`python/README.md`](_sources/lanelet2/python/README.md) | [lanelet2_python/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_python/README.md) | Python bindings |
| [`routing_doc/README.md`](_sources/lanelet2/routing_doc/README.md) | [lanelet2_routing/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_routing/README.md) | Routing module overview |
| [`traffic_rules/README.md`](_sources/lanelet2/traffic_rules/README.md) | [lanelet2_traffic_rules/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_traffic_rules/README.md) | Traffic-rules module overview |
| [`validation/README.md`](_sources/lanelet2/validation/README.md) | [lanelet2_validation/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_validation/README.md) | Validation module overview |
| [`examples/README.md`](_sources/lanelet2/examples/README.md) | [lanelet2_examples/README.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_examples/README.md) | Tutorials index |

### Core data-model documentation (`lanelet2_core/doc/`)

| Local mirror | Upstream URL | Used in |
|---|---|---|
| [`core_doc/Architecture.md`](_sources/lanelet2/core_doc/Architecture.md) | [Architecture.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/Architecture.md) | § 1 |
| [`core_doc/LaneletPrimitives.md`](_sources/lanelet2/core_doc/LaneletPrimitives.md) | [LaneletPrimitives.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/LaneletPrimitives.md) | § 1 |
| [`core_doc/LinestringTagging.md`](_sources/lanelet2/core_doc/LinestringTagging.md) | [LinestringTagging.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/LinestringTagging.md) | § 2 |
| [`core_doc/LaneletAndAreaTagging.md`](_sources/lanelet2/core_doc/LaneletAndAreaTagging.md) | [LaneletAndAreaTagging.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/LaneletAndAreaTagging.md) | § 2 |
| [`core_doc/RegulatoryElementTagging.md`](_sources/lanelet2/core_doc/RegulatoryElementTagging.md) | [RegulatoryElementTagging.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/RegulatoryElementTagging.md) | § 2, § 3 |
| [`core_doc/GeometryPrimer.md`](_sources/lanelet2/core_doc/GeometryPrimer.md) | [GeometryPrimer.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/GeometryPrimer.md) | § 5 |
| [`core_doc/Lanelet1Compability.md`](_sources/lanelet2/core_doc/Lanelet1Compability.md) | [Lanelet1Compability.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_core/doc/Lanelet1Compability.md) | § 10 |
| [`projection_doc/Map_Projections_Coordinate_Systems.md`](_sources/lanelet2/projection_doc/Map_Projections_Coordinate_Systems.md) | [Map_Projections_Coordinate_Systems.md](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_projection/doc/Map_Projections_Coordinate_Systems.md) | § 7 |
| [`routing_doc/lanelet2_routing.html`](_sources/lanelet2/routing_doc/lanelet2_routing.html) | [lanelet2_routing.html](https://github.com/fzi-forschungszentrum-informatik/Lanelet2/blob/master/lanelet2_routing/doc/lanelet2_routing.html) | Doxygen routing reference |

### C++ headers (canonical class definitions)

Stored under [`fzi_include/`](_sources/lanelet2/fzi_include/) (97 files total). Sub-organized by module:

- **Core**: `Attribute.h`, `Forward.h`, `Exceptions.h`, `LaneletMap.h`
- **Primitives**: `Area.h`, `BasicRegulatoryElements.h`, `BoundingBox.h`, `CompoundLineString.h`, `CompoundPolygon.h`, `GPSPoint.h`, `Lanelet.h`, `LaneletOrArea.h`, `LaneletSequence.h`, `LineString.h`, `LineStringOrPolygon.h`, `Point.h`, `Polygon.h`, `Primitive.h`, `RegulatoryElement.h`, `Traits.h`
- **Geometry algorithms**: `Area.h`, `BoundingBox.h`, `GeometryHelper.h`, `Lanelet.h`, `LaneletMap.h`, `LineString.h`, `Point.h`, `Polygon.h`, `RegulatoryElement.h`
- **Utility**: `Units.h`
- **IO**: `Configuration_io.h`, `Exceptions_io.h`, `Io_io.h`, `Projection_io.h` + `io_handlers/` (`BinHandler.h`, `Factory.h`, `IoHandler.h`, `OsmFile.h`, `OsmHandler.h`, `Parser.h`, `Serialize.h`, `Writer.h`)
- **Projection**: `Geocentric.h`, `LocalCartesian.h`, `Mercator.h`, `UTM.h`
- **Routing**: `Exceptions.h`, `Forward.h`, `LaneletPath.h`, `Route.h`, `RoutingCost.h`, `RoutingGraph.h`, `RoutingGraphContainer.h`, `Types.h`
- **Matching**: `Exceptions.h`, `LaneletMatching.h`, `Types.h`, `Utilities.h`
- **Traffic Rules**: `Exceptions.h`, `GenericTrafficRules.h`, `GermanTrafficRules.h`, `TrafficRules.h`, `TrafficRulesFactory.h`
- **Validation**: `BasicValidator.h`, `Cli.h`, `Issue.h`, `Validation.h`, `ValidatorFactory.h` + per-validator headers (`BoolTags.h`, `CurvatureTooBig.h`, `DuplicatedPoints.h`, `MandatoryTags.h`, `PointsTooClose.h`, `RoutingGraphIsValid.h`, `UnknownTags.h`, `UnknownTagValue.h`)

### Python bindings

[`fzi_python_bindings/`](_sources/lanelet2/fzi_python_bindings/): `core.cpp`, `geometry.cpp`, `io.cpp`, `matching.cpp`, `projection.cpp`, `routing.cpp`, `traffic_rules.cpp` — Boost.Python `BOOST_PYTHON_MODULE` definitions documenting the canonical exposed API.

### Examples

C++ tutorials at [`examples_src/`](_sources/lanelet2/examples_src/):

| File | Topic |
|---|---|
| `01_dealing_with_lanelet_primitives.cpp` | Construction + manipulation of Points / LineStrings / Lanelets / Areas |
| `02_regulatory_elements.cpp` | Constructing the five stock regulatory-element subtypes |
| `03_lanelet_map.cpp` | `LaneletMap` operations + spatial queries |
| `04_reading_and_writing.cpp` | `load` / `write` API across formats |
| `05_traffic_rules.cpp` | TrafficRulesFactory + per-participant interpretation |
| `06_routing.cpp` | RoutingGraph construction + path/route queries |
| `07_matching.cpp` | Map-matching utilities |
| `ExampleHelpers.h` | Shared helper for the seven examples |

Python tutorial at [`examples_scripts/tutorial.py`](_sources/lanelet2/examples_scripts/tutorial.py).

### Changelogs

[`changelogs/`](_sources/lanelet2/changelogs/) — full per-package evolution history (`lanelet2_*_CHANGELOG.rst`).

### Images (FZI)

- Core: [`core_doc_images/`](_sources/lanelet2/core_doc_images/) — `architecture.png`, `area.png`, `lanelet.png`, `lanelet2_example_image.png`, `linestring.png`, `max_hose_problem_small.png`, `regulatory_element.png`
- Routing: [`routing_doc_images/`](_sources/lanelet2/routing_doc_images/) — `components.{png,svg}`, `lanelet_map_route.{png,svg}`, `lanelet_map_route_oststadtkreisel_small.jpg`, `lanelet_map_routing_graph.{png,svg}`, `max-hose.{png,svg}`, `shortest_path_and_route.{png,svg}`

### Academic paper

[`papers/Poggenhans2018Lanelet2.pdf`](_sources/lanelet2/papers/Poggenhans2018Lanelet2.pdf) — Poggenhans et al. 2018 *Lanelet2: A High-Definition Map Framework for the Future of Automated Driving*. IEEE ITSC 2018.

## 12.2 — Autoware extension (`autoware_lanelet2_extension`)

**Repository**: [`autowarefoundation/autoware_lanelet2_extension`](https://github.com/autowarefoundation/autoware_lanelet2_extension). License: Apache-2.0.

### Documentation

| Local mirror | Upstream URL | Used in |
|---|---|---|
| [`autoware/README.md`](_sources/lanelet2/autoware/README.md) | [README.md](https://github.com/autowarefoundation/autoware_lanelet2_extension/blob/main/autoware_lanelet2_extension/README.md) | overview |
| [`autoware_docs/lanelet2_format_extension.md`](_sources/lanelet2/autoware_docs/lanelet2_format_extension.md) | [lanelet2_format_extension.md](https://github.com/autowarefoundation/autoware_lanelet2_extension/blob/main/autoware_lanelet2_extension/docs/lanelet2_format_extension.md) | § 2 |
| [`autoware_docs/extra_regulatory_elements.md`](_sources/lanelet2/autoware_docs/extra_regulatory_elements.md) | [extra_regulatory_elements.md](https://github.com/autowarefoundation/autoware_lanelet2_extension/blob/main/autoware_lanelet2_extension/docs/extra_regulatory_elements.md) | § 4 |
| [`autoware_docs/extra_lanelet_subtypes.md`](_sources/lanelet2/autoware_docs/extra_lanelet_subtypes.md) | [extra_lanelet_subtypes.md](https://github.com/autowarefoundation/autoware_lanelet2_extension/blob/main/autoware_lanelet2_extension/docs/extra_lanelet_subtypes.md) | § 2 |

### C++ headers (canonical class definitions)

[`autoware_include/`](_sources/lanelet2/autoware_include/) (21 files):

- **Regulatory elements**: `autoware_traffic_light.hpp`, `bus_stop_area.hpp`, `crosswalk.hpp`, `detection_area.hpp`, `Forward.hpp`, `no_parking_area.hpp`, `no_stopping_area.hpp`, `road_marking.hpp`, `roundabout.hpp`, `speed_bump.hpp`, `virtual_traffic_light.hpp`
- **Projection**: `mgrs_projector.hpp`, `transverse_mercator_projector.hpp`
- **Localization**: `landmark.hpp`
- **IO**: `autoware_osm_parser.hpp`
- **Traffic rules**: `autoware_traffic_rules.hpp`
- **Utility**: `query.hpp`, `route_checker.hpp`, `utilities.hpp`
- **Version metadata**: `version.hpp`

### Python bindings

[`autoware_python/`](_sources/lanelet2/autoware_python/): `projection.cpp`, `regulatory_elements.cpp`, `utility.cpp`.

### Changelogs

`changelogs/autoware_lanelet2_extension_CHANGELOG.rst` and `changelogs/autoware_lanelet2_extension_python_CHANGELOG.rst`.

### Images (Autoware extension)

[`autoware_docs_images/`](_sources/lanelet2/autoware_docs_images/) — 16 files including `bicycle_lane.drawio.svg`, `bus_stop_area.drawio.svg`, `crosswalk_regulatory_element.svg`, `crosswalk_traffic_light.svg`, `detection_area.png`, `direction_change.svg`, `light_bulbs.png`, `localization_landmark.drawio.svg`, `pedestrian_lane.svg`, `right_of_way.drawio.svg`, `road_mark.png`, `road_shoulder.svg`, `speed_bump.png`, `traffic_light.png`, `traffic_light_regulatory_element.png`, `turn_direction.png`.

## 12.3 — Autoware Foundation documentation site (vector-map requirements)

**Repository**: [`autowarefoundation/autoware-documentation`](https://github.com/autowarefoundation/autoware-documentation). License: Apache-2.0.

### Vector-map requirement specifications (the `vm-XX-YY` spec)

[`autoware_doc_site/vector_map_requirements/`](_sources/lanelet2/autoware_doc_site/vector_map_requirements/):

- `index.md` — top-level index of all 7 categories + 51 requirements
- `category_lane.md` — Lane category (`vm-01-XX`)
- `category_stop_line.md` — Stop Line (`vm-02-XX`)
- `category_intersection.md` — Intersection (`vm-03-XX`)
- `category_traffic_light.md` — Traffic Light (`vm-04-XX`)
- `category_crosswalk.md` — Crosswalk (`vm-05-XX`)
- `category_area.md` — Area (`vm-06-XX`)
- `category_others.md` — Others (`vm-07-XX`)

### Vector-map tutorials

[`autoware_doc_site/creating_vector_map_tutorials/`](_sources/lanelet2/autoware_doc_site/creating_vector_map_tutorials/) — practical creation guides:

- `index.md`, `lanelet2/index.md`, `crosswalk/index.md`, `detection-area/index.md`, `speed-bump/index.md`, `stop-line/index.md`, `traffic-light/index.md`

### Diagrams

[`autoware_doc_site/vector_map_requirements_assets/`](_sources/lanelet2/autoware_doc_site/vector_map_requirements_assets/) — 102 SVG diagrams (`vm-XX-YY[_N].svg`).

## 12.4 — External references (linked, not mirrored)

- [Lanelet2 GitHub Pages](https://fzi-forschungszentrum-informatik.github.io/Lanelet2) — rendered Doxygen reference
- [Karney's GeographicLib](https://geographiclib.sourceforge.io/) — projection backbone
- [Boost.Geometry](https://github.com/boostorg/geometry) — geometry-algorithm library
- [JOSM](https://josm.openstreetmap.de/) — recommended OSM/Lanelet2 editor
- [OSM XML format](https://wiki.openstreetmap.org/wiki/OSM_XML) — base format Lanelet2 extends
- [Autoware Documentation](https://autowarefoundation.github.io/autoware-documentation/) — rendered version of the autoware-documentation repo


# CityGML 3.0 — exhaustive standard reference

OGC City Geography Markup Language (CityGML) 3.0 — the Conceptual Model Standard (OGC 20-010, approved 2021-06-04, published 2021-09-13). This document is an objective survey of the standard, organized to mirror the analogous Lanelet2 ([lanelet2.md](lanelet2.md)) and OpenDRIVE ([opendrive.md](opendrive.md)) references in this repository: every chapter of the spec is covered, every controlled vocabulary is reproduced, and every figure in the source is referenced from a local mirror (see [`_sources/citygml/`](_sources/citygml/)).

CityGML is a *conceptual model* (a UML object model) — not in itself an encoding. Encoding standards map concept onto a serialization (GML, JSON-FG, CityJSON, RDF). The XSD encoding bundles for the GML / XML serialization are mirrored under [`_sources/citygml/xsd/`](_sources/citygml/xsd/).

## Table of contents

- Bibliographic citation
- 1 — Architecture & modularization (clauses 1, 2, 5, 6.1, 6.2, 6.7)
- 2 — Geometry, topology, point clouds, CRS (clause 6.3)
- 3 — Space concept (clauses 6.4.1 – 6.4.3, 6.4.5 – 6.4.7)
- 4 — Levels of Detail (clause 6.4.4)
- 5 — Appearance, Versioning, Dynamizer (clauses 6.5, 6.6)
- 6 — Core module data dictionary (clauses 7.2, 8.2)
- 7 — Construction + Building / Bridge / Tunnel (clauses 7.15 – 7.18, 8.15 – 8.18)
- 8 — CityFurniture, CityObjectGroup, Generics (clauses 7.4, 7.5, 7.7, 8.4, 8.5, 8.7)
- 9 — LandUse, Relief, Vegetation, WaterBody (clauses 7.8, 7.10, 7.12, 7.14, 8.8, 8.10, 8.12, 8.14)
- 10 — Transportation module (clauses 7.11, 8.11)
- 11 — Conformance, ADE, encodings (clauses 2, 3, 9, Annex A)
- 12 — Sources & references

## Bibliographic citation

> Open Geospatial Consortium. *OGC City Geography Markup Language (CityGML) Part 1: Conceptual Model Standard*. Version 3.0.0. OGC Standard 20-010. Editors: T. H. Kolbe, T. Kutzner, C. S. Smyth, C. Nagel, C. Roensdorf, C. Heazel. Submitted 2021-03-02; approved 2021-06-04; published 2021-09-13. Available at <https://docs.ogc.org/is/20-010/20-010.html>.

Companion documents:

- *OGC City Geography Markup Language (CityGML) 3.0 Conceptual Model Users Guide* — OGC 20-066, [docs.ogc.org/guides/20-066.html](https://docs.ogc.org/guides/20-066.html).
- UML model (XMI) — <https://github.com/opengeospatial/CityGML3-Workspace>.
- GML/XML encoding XSDs — <https://github.com/opengeospatial/CityGML-3.0/tree/master/Encoding> (mirrored locally under [`_sources/citygml/xsd/`](_sources/citygml/xsd/)).

# 1 — Architecture & modularization

## 1.1 — Scope (clause 1)

CityGML 3.0 defines an open UML conceptual model for the storage and exchange of *virtual 3D city and landscape models* including buildings, roads, railways, tunnels, bridges, city furniture, water bodies, vegetation and the terrain. All objects can be represented with respect to **semantics**, **3D geometry**, **3D topology**, **appearances**, and **changes over time**. Different spatial representations can be provided per object (outdoor + indoor) in four predefined Levels of Detail (LOD 0–3) — see Part 4.

The standard names two categories of out-of-scope work in clause 1: encodings (the conceptual model is encoding-agnostic; per clause 2.2 a *separate* OGC encoding standard maps the conceptual model to GML/XML, and additional standards exist for CityJSON, JSON-FG, RDF) and authoritative codelist value sets (the spec defines codelist *names* but the value sets are external registries; see Part 11.4).

Application areas listed in clause 6 include:

- 3D visualization (web, mobile, virtual reality)
- Decision support (urban planning, environmental modelling, market studies)
- Urban / landscape planning
- Urban facility management
- Smart Cities (digital twin, IoT integration)
- Indoor + outdoor navigation
- Building Information Modeling (especially as-built documentation, BIM/GIS integration)
- **Assisted and autonomous driving** (see Beil et al. 2020a + Schwab et al. 2020 — *Spatio-semantic road space modeling for vehicle-pedestrian simulation to test automated driving systems*)
- Simulation in general (Kolbe 2009; Biljecki et al. 2015 catalogues 100+ application classes)

## 1.2 — Conformance (clause 2)

CityGML 3.0 defines **19 conformance classes** (clause 2.3, Annex A): one per thematic module plus one for ADE. Implementations claim conformance per-class. **Conformance to Core is mandatory** for every CityGML implementation — every other class extends Core.

Per clause 2.2 (Implementation Specifications):

> An Implementation Specification (IS) defines a representation of all or some of the constructs of the CityGML conceptual model in a particular implementation environment such as XML, JSON, or RDF. … An Implementation Specification SHALL not change the semantics, structure, or names of the conceptual model classes. … An Implementation Specification MAY define **null mappings** which exclude specific conceptual-model elements from the encoding. Null mappings SHALL be explicitly documented per excluded element.

The recursive corollary: a CityGML 3.0-conformant *encoding* (e.g. the GML 3.2 encoding) defines *its* conformance classes as a refinement of the conceptual-model conformance classes — a software product may legitimately implement "CityGML 3.0 GML encoding, Building module" without ever supporting Versioning, Dynamizer, etc.

The Abstract Test Suite (Annex A) enumerates per-class normative tests. Selected examples:

| Class | Selected tests |
|---|---|
| `req-class-core/data-types` | Every basic type defined in Core SHALL be representable in the IS (Code, Length, Measure, Date, DateTime, URI, …) |
| `req-class-core/cityobject-id` | Every `AbstractCityObject` SHALL have a `featureID`; `identifier` is optional |
| `req-class-core/spaces` | Every space class SHALL be a subclass of exactly one of `AbstractOccupiedSpace`, `AbstractUnoccupiedSpace`, `AbstractLogicalSpace` |
| `req-class-core/lifespan` | Every `AbstractFeatureWithLifespan` SHALL support `creationDate`, `terminationDate`, `validFrom`, `validTo` |
| `req-class-transportation/boundaries` | Per Table 40 — TrafficSpaces SHALL only be bounded by `TrafficArea`, `ClosureSurface`, `GenericThematicSurface`, or ADE-defined surface types |
| `req-class-building/boundaries` | Per Table 33 — Building's per-LOD boundary SHALL only be one of `WallSurface`, `RoofSurface`, `GroundSurface`, `OuterCeilingSurface`, `OuterFloorSurface`, `ClosureSurface`, `Door`, `Window`, `GenericThematicSurface`, ADE-defined |

## 1.3 — UML notation conventions (clause 5.2)

Every UML diagram in the standard uses a fixed colour scheme:

| Colour | Meaning |
|---|---|
| **Yellow** | Class belonging to the Requirements Class which is the subject of the clause discussing the diagram |
| **Blue** | Class belonging to a different Requirements Class (i.e. cross-module reference within CityGML) |
| **Green** | Class defined in **ISO 19107:2003** (Spatial Schema — geometry classes `GM_Point`, `GM_LineString`, `GM_Solid`, etc.) |
| **Grey** | Class defined in **ISO 19109:2015** (`AnyFeature`) — the metaclass-rooted superclass of every `«FeatureType»` |
| **White** | UML notes and **OCL** (`ISO/IEC 19507:2012`) constraints |

Stereotypes (per clause 5.2 and the ISO 19103:2015 UML profile):

| Stereotype | Used on | Meaning |
|---|---|---|
| `«FeatureType»` | Class | A geographic feature class — has identity, lifecycle, attributes, geometry |
| `«TopLevelFeatureType»` | Class | A `«FeatureType»` that may appear directly as a `cityObjectMember` of `CityModel` |
| `«ObjectType»` | Class | A non-feature object (auxiliary structure with identity but without lifecycle) |
| `«DataType»` | Class | A value type (no identity, no lifecycle) — e.g. `Address`, `Occupancy`, `ConstructionEvent` |
| `«Enumeration»` | Class | Closed enumeration — value set fixed in the standard |
| `«CodeList»` | Class | Open enumeration — value set extensible via external register |
| `«ApplicationSchema»` | Package | A CityGML module |
| `«Property»` | Attribute | Default stereotype for any attribute or association role; rarely written explicitly |

![CityGML UML notation legend](_sources/citygml/spec_20_010/_images/figure-001.png)
*Figure 1 — UML notation (see ISO/TS 19103, Geographic information — Conceptual schema language).*

![Notation for class belonging to subject Requirements Class](_sources/citygml/spec_20_010/_images/figure-002.png)
![Notation for class from another Requirements Class](_sources/citygml/spec_20_010/_images/figure-003.png)
![Notation for ISO 19107 / 19111 / 19123 class](_sources/citygml/spec_20_010/_images/figure-004.png)
![Notation for ISO 19109 class](_sources/citygml/spec_20_010/_images/figure-005.png)
![Notation for UML notes / OCL](_sources/citygml/spec_20_010/_images/figure-006.png)
*Figures 2–6 — UML colour-scheme legend used throughout the standard.*

![Example CityGML UML diagram with mixed colours](_sources/citygml/spec_20_010/_images/figure-007.png)
*Figure 7 — Example UML diagram demonstrating the UML notation and colouring scheme used throughout the CityGML Standard.*

## 1.4 — Identifiers (clause 5.1)

### 1.4.1 — Document-level identifier scheme

Every conceptual-model element (class, property, association, code list, enumeration, data type, requirements class) has a unique fully-qualified name. The pattern:

```
http://www.opengis.net/spec/CityGML-1/3.0/req/<requirements-class>
http://www.opengis.net/spec/CityGML-1/3.0/req/req-class-<module>          # e.g. req-class-core, req-class-transportation
http://www.opengis.net/spec/CityGML-1/3.0/req/<module>/<element>          # e.g. /transportation/boundaries
```

Each requirements class also has a textual ID (e.g. *Requirements class 10* for Transportation). Encoding standards then map these conceptual-model identifiers onto encoding-specific names (XML namespaces, JSON property names, etc.). The GML 3.2 encoding uses the namespace prefix mapping:

| Module | XML namespace prefix | XML namespace URI |
|---|---|---|
| Core | `core` | `http://www.opengis.net/citygml/3.0/core` |
| Appearance | `app` | `http://www.opengis.net/citygml/3.0/appearance` |
| Bridge | `brid` | `http://www.opengis.net/citygml/3.0/bridge` |
| Building | `bldg` | `http://www.opengis.net/citygml/3.0/building` |
| CityFurniture | `frn` | `http://www.opengis.net/citygml/3.0/cityfurniture` |
| CityObjectGroup | `grp` | `http://www.opengis.net/citygml/3.0/cityobjectgroup` |
| Construction | `con` | `http://www.opengis.net/citygml/3.0/construction` |
| Dynamizer | `dyn` | `http://www.opengis.net/citygml/3.0/dynamizer` |
| Generics | `gen` | `http://www.opengis.net/citygml/3.0/generics` |
| LandUse | `luse` | `http://www.opengis.net/citygml/3.0/landuse` |
| PointCloud | `pcl` | `http://www.opengis.net/citygml/3.0/pointcloud` |
| Relief | `dem` | `http://www.opengis.net/citygml/3.0/relief` |
| Transportation | `tran` | `http://www.opengis.net/citygml/3.0/transportation` |
| Tunnel | `tun` | `http://www.opengis.net/citygml/3.0/tunnel` |
| Vegetation | `veg` | `http://www.opengis.net/citygml/3.0/vegetation` |
| Versioning | `vers` | `http://www.opengis.net/citygml/3.0/versioning` |
| WaterBody | `wtr` | `http://www.opengis.net/citygml/3.0/waterbody` |
| GML 3.2 | `gml` | `http://www.opengis.net/gml/3.2` |
| XLink | `xlink` | `http://www.w3.org/1999/xlink` |
| xAL | `xal` | `urn:oasis:names:tc:ciq:xal:3` (xAL 3.0 used for `Address.xalAddress`) |

### 1.4.2 — Per-feature identifiers

Per clause 6.2.1, **every CityGML feature instance** carries:

| Property | Multiplicity | Definition |
|---|---|---|
| **`featureID`** (in GML: `gml:id`) | mandatory `[1..1]` | Distinguishes individual feature instances *and* multiple versions of the same real-world object. Unique within a CityGML dataset. OGC recommends globally-unique UUIDs or organization-issued IDs. SHALL be an XML NCName per ISO 19136 |
| **`identifier`** | optional `[0..1]` | Identical for *all* versions of the same real-world object. Lets references survive object revision. OGC recommends globally-unique, lifetime-stable values |
| `name` (`gml:name`) | optional `[0..*]` | Human-readable name(s); a feature may carry multiple names (e.g. an `Intersection` carries one `gml:name` per `Road` it belongs to — see Part 10) |
| `description` (`gml:description`) | optional `[0..1]` | Free-text description |
| `boundedBy` (`gml:boundedBy`) | optional `[0..1]` | The feature's bounding envelope (auto-computed) |

The `featureID` ↔ `identifier` distinction is critical:

- A real-world building has ONE `identifier` for its lifetime (e.g. `urn:building:de:bayern:munich:12345`).
- That building goes through MULTIPLE versions in the dataset — pre-renovation, post-renovation, post-extension. Each version has a different `featureID` (e.g. `bldg-12345-v1`, `bldg-12345-v2`, `bldg-12345-v3`).
- Versioning + Dynamizer modules reference features by `featureID`; ADE-defined ExternalReferences reference real-world objects by `identifier`.

## 1.5 — Modularization (clause 6.1)

CityGML 3.0 is decomposed into a **Core** module plus **eleven thematic** extension modules and **five "horizontal" cross-cutting** modules. The diagram below is the canonical view:

![CityGML 3.0 module overview](_sources/citygml/spec_20_010/_images/figure-008.png)
*Figure 8 — CityGML 3.0 module overview. Vertical boxes are thematic modules; horizontal modules cut across all thematic modules.*

### 1.5.1 — Module catalog

| Type | Module | Conformance class | Status in 3.0 | Role |
|---|---|---|---|---|
| **Foundation** | **Core** *(mandatory)* | A.2 | revised | Foundational types: `AbstractCityObject`, `CityModel`, space concept (`AbstractSpace`, `AbstractSpaceBoundary`), LOD, `CityObjectRelation`, `ImplicitGeometry`, basic types, `Address`, `Occupancy` |
| Thematic | **Construction** | A.15 | **new in 3.0** | Abstract base shared by Building/Bridge/Tunnel: `AbstractConstruction`, `AbstractConstructionSurface` (WallSurface/RoofSurface/GroundSurface/etc.), `AbstractConstructiveElement`, `AbstractInstallation`, `AbstractFurniture`, `AbstractFillingElement` (Door/Window) |
| Thematic | **Building** | A.17 | revised | Buildings, parts, units, storeys, rooms, installations, constructive elements |
| Thematic | **Bridge** | A.16 | minor | Bridges, parts, rooms, installations, constructive elements |
| Thematic | **Tunnel** | A.18 | minor | Tunnels, parts, hollow spaces, installations, constructive elements |
| Thematic | **CityFurniture** | A.4 | minor | Bench, hydrant, bollard, lamp post, advertising column, etc. (single feature class — see Part 8.1) |
| Thematic | **CityObjectGroup** | A.5 | revised | Logical aggregation of arbitrary city objects, with role labels |
| Thematic | **LandUse** | A.8 | unchanged | Polygonal land-use regions (paved/grass/forest/agricultural/etc.) |
| Thematic | **Relief** | A.10 | unchanged | Terrain (TIN, raster, mass-point, breakline) |
| Thematic | **Transportation** | A.11 | **major rewrite** | Road / Section / Intersection / TrafficSpace / TrafficArea / Marking / Hole / Track / Square / Railway / Waterway |
| Thematic | **Vegetation** | A.12 | minor | `SolitaryVegetationObject` (single tree) and `PlantCover` (forest/grass) |
| Thematic | **WaterBody** | A.14 | unchanged | Water bodies + their surfaces (top, ground, closure) |
| Cross | **Appearance** | A.3 | unchanged | Textures, materials, georeferenced textures (per-LOD, per-theme) |
| Cross | **Generics** | A.7 | revised | Escape hatch — `GenericLogicalSpace`, `GenericOccupiedSpace`, `GenericUnoccupiedSpace`, `GenericThematicSurface`, generic typed attributes |
| Cross | **Versioning** | A.13 | **new in 3.0** | `Version`, `VersionTransition`, `Transaction` — multi-version, history, branching |
| Cross | **Dynamizer** | A.6 | **new in 3.0** | Time-series property values; sensor + IoT linkage |
| Cross | **PointCloud** | A.9 | **new in 3.0** | 3D point-cloud as primary or alternative geometry for *every* feature type |
| ADE | (extension framework) | A.19 | revised | Application Domain Extension rules (clause 9) |

### 1.5.2 — Module dependency graph

Per clause 7.1 (Structural overview of requirements classes), every module depends on Core. Additional dependencies:

| Module | Depends on (other than Core) |
|---|---|
| Core | (none — root) |
| Appearance | (none — depends only on Core) |
| Generics | (none — depends only on Core) |
| Dynamizer | (none — depends only on Core) |
| Versioning | (none — depends only on Core) |
| PointCloud | (none — depends only on Core) |
| CityFurniture | (none — depends only on Core) |
| CityObjectGroup | (none — depends only on Core) |
| Construction | (none — depends only on Core) |
| Building | **Construction** + Core |
| Bridge | **Construction** + Core |
| Tunnel | **Construction** + Core |
| LandUse | (none — depends only on Core) |
| Relief | (none — depends only on Core) |
| Transportation | (none — depends only on Core) |
| Vegetation | (none — depends only on Core) |
| WaterBody | (none — depends only on Core) |

The Construction → {Building, Bridge, Tunnel} dependency is the only inter-thematic-module dependency. All other modules are independent of each other and depend only on Core (per the implicit "yellow boxes are mutually independent" rule of clause 7.1).

![CityGML UML packages overview](_sources/citygml/spec_20_010/_images/figure-017.png)
*Figure 17 — CityGML UML Packages.*

![CityGML UML packages — alternate view](_sources/citygml/spec_20_010/_images/figure-070.png)
*Figure 70 — CityGML UML Packages (Annex view).*

### 1.5.3 — Subset support, null mappings

Per clause 6.1, an implementation is **not required to support every module**: it MAY implement an arbitrary subset (subject to the constraint that every supported module's dependencies are also supported — e.g. supporting Building forces supporting Construction).

If a module is supported, all its concepts SHOULD be mapped — but the encoding specification MAY define **null mappings** to exclude specific elements. A null mapping is a positive declaration: "this conceptual-model element has no representation in this encoding." Examples cited in the spec:

- The GML 3.2 encoding null-maps **NURBS surfaces** and **clothoid curves** in geometry (i.e. only piecewise-linear primitives are encoded), preventing curved-surface CAD/BIM imports.
- An ADE may null-map all `class` / `function` / `usage` codes from `Building` if the ADE replaces them with its own typed enumerations.
- A CityJSON encoding may null-map the entire `Versioning` module if the application-domain has no use for branching histories.

## 1.6 — General modeling principles (clause 6.2)

The standard names four principles. Each maps to specific structural rules:

### 1.6.1 — Semantic modeling of real-world objects (clause 6.2.1)

Every CityGML class represents a real-world feature type per ISO 19109. Naming conventions:

| Element | Convention | Examples |
|---|---|---|
| `«FeatureType»` class name | UpperCamelCase, singular noun | `Building`, `TrafficArea`, `SolitaryVegetationObject` |
| Property / attribute name | lowerCamelCase | `roofType`, `storeysAboveGround`, `surfaceMaterial` |
| Code list / enumeration class name | UpperCamelCase + `Value` suffix | `RoadFunctionValue`, `RoofTypeValue` |
| Code list literal value | varies — typically lowerCamelCase string + integer code | `drivingLane`/1000, `asphalt`/1000 |
| Enumeration literal value | lowerCamelCase | `forwards`, `backwards`, `both`, `lane`, `way` |
| Abstract base class name | `Abstract` prefix | `AbstractCityObject`, `AbstractSpace`, `AbstractConstruction`, `AbstractTransportationSpace` |
| Surface boundary class name | `*Surface` suffix | `WallSurface`, `RoofSurface`, `TrafficArea` (note: not `Surface` suffix), `WaterSurface` |
| ADE hook data type name | `ADEOf<ParentClass>` | `ADEOfBuilding`, `ADEOfRoad` |

### 1.6.2 — Class hierarchy and inheritance (clause 6.2.2)

Inheritance propagates **attributes**, **associations**, **constraints**, and **stereotypes** — a subclass receives all of these from every superclass. The full path from any concrete feature class up to the root:

```
<concrete class> → ... → AbstractCityObject → AbstractFeatureWithLifespan → AbstractFeature → AnyFeature
```

`AnyFeature` (ISO 19109:2015) is the root; CityGML's `AbstractFeature` is its only direct CityGML subclass. Every CityGML feature inherits from `AbstractFeature` *via* `AbstractFeatureWithLifespan` (which adds bitemporal time stamps) *via* `AbstractCityObject` (which adds city-object semantics: `relatedTo`, `externalReference`, `generalizesTo`, `pointCloud`).

### 1.6.3 — Relationships (clause 6.2.3)

Three categories of relationship:

| Category | UML pattern | Examples |
|---|---|---|
| **Aggregation** (parts of a complex feature) | composition (filled diamond) | `Road` → `Section`, `Building` → `BuildingPart`, `BuildingRoom` → `BuildingFurniture` |
| **Qualified relations** (typed cross-references with optional sub-typing) | `«Property»` association with role labels | `relatedTo` (any-to-any with `RelationTypeValue`), `CityObjectGroup` membership (with `Role`), `ExternalReference` |
| **Type-specific relations** | named association | `boundary` (Space → SpaceBoundary), `predecessor`/`successor` (TrafficSpace → TrafficSpace), `generalizesTo` (any feature → its higher-LOD generalization) |

`relatedTo` semantic relations (Core) — per `RelationTypeValue` codelist (`8.2.4.8`) the relation can be:

- spatial: `equal`, `disjoint`, `meets`, `overlaps`, `contains`, `within`, `crosses`, `touches`, `parallel`, `orthogonal`
- temporal: `before`, `after`, `during`, `meets`, `overlaps`, `contains`, `equals` (Allen relations)
- thematic: `partOf`, `composedOf`, `derivedFrom`, `aggregates`, `generalisationOf`
- application-defined: `userDefined` (with `OtherRelationTypeValue` subtype URI)

### 1.6.4 — Bitemporal lifespan (clause 6.2.1)

Every feature carrying lifecycle metadata is rooted in `AbstractFeatureWithLifespan`:

| Attribute | Type | Meaning |
|---|---|---|
| `creationDate` | `DateTime` | When this *version* of the object became part of the **dataset** (database/system time) |
| `terminationDate` | `DateTime` | When this *version* ceased to be part of the **dataset** |
| `validFrom` | `DateTime` | When this *version* of the object exists/existed in the **real world** |
| `validTo` | `DateTime` | When this *version* ceased to exist in the **real world** |

The two pairs encode **two orthogonal axes** — when did the data exist (database/transaction time) vs. when did the real-world object exist (valid time) — yielding the standard bitemporal model (ISO 19108). This lets queries answer:

- "What does this dataset say the city looked like in 2025-06-15?" (valid-time query)
- "What did the city look like *as the dataset reported it* on 2025-08-20?" (database-time query)
- "Show me revisions to 2025-06-15 reality reported between 2025-08-20 and 2025-12-15" (combined query)

Each version of a real-world object has a different `featureID`; all versions share the same `identifier`.

## 1.7 — Recursive aggregation + topology by sharing (clause 6.3.1)

The conceptual schema of ISO 19107 allows **recursive aggregation** of geometries — an essential property for CityGML modeling. A building's `CompositeSolid` may aggregate a house's `CompositeSolid` and a garage's `Solid`; the house's geometry decomposes further into roof (`Solid`) + body (`Solid`); etc.

![Recursive aggregation of objects and geometries](_sources/citygml/spec_20_010/_images/figure-009.png)
*Figure 9 — Recursive aggregation of objects and geometries in CityGML (graphic: IGG Uni Bonn).*

### 1.7.1 — Topology by sharing (no separate topology graph)

Topology in CityGML is **expressed by sharing geometries** (not via a separate topology graph): one part of real-world space is represented exactly once and referenced by every feature/geometry that bounds or contains it. Three sharing cases per clause 6.3.1:

| Case | Example |
|---|---|
| **(1)** Two semantic objects share the same geometry | A foot-path that is both a transportation feature and a vegetation feature — the surface polygon is referenced by the `Track` and the `PlantCover` |
| **(2)** A feature and a higher-dimensional geometry share a geometry | A `WallSurface` shares its surface polygon with the `Building.lod2Solid`'s boundary |
| **(3)** Two higher-dimensional geometries share a boundary geometry | A building solid and an adjacent garage solid share the surface where they touch (referenced once, used twice) |

The **sharing mechanism** in the GML encoding is XLinks — a geometry has a unique `gml:id` and other geometries reference it via `xlink:href="#<id>"`. In CityJSON the equivalent is the per-vertex deduplication built into the format.

### 1.7.2 — Constraints on B-Rep solids

B-Rep (boundary representation) is the only volumetric encoding allowed by ISO 19107 in CityGML — solids are bounded by oriented surfaces, not parametric. Two structural constraints (clause 6.3.1):

- **Touching is allowed.** Two solids may share a boundary surface (and the boundary should appear *once* with both solids referencing it).
- **Permeation is forbidden.** No two solids may overlap their *interiors*. The intersection of any two solid interiors MUST be empty. (Touching boundaries are not interior overlap.)

### 1.7.3 — Sealed vs unsealed shells

A solid in CityGML must be **sealed** (its boundary `MultiSurface` must be a closed polyhedron with no holes). When the real-world object has openings (a tunnel portal, a hangar door, a parking-garage entrance), the object is sealed using `ClosureSurface` features (Part 3.4) — virtual surfaces that close the shell while remaining visually suppressible.

## 1.8 — Extending CityGML (clause 6.7)

Three orthogonal extension mechanisms:

| Mechanism | When to use | Schema impact | Recovery via standard tools |
|---|---|---|---|
| **Generic objects + attributes** (Generics module) | Per-instance ad-hoc fields whose names are decided at runtime by the application | None — no schema extension required | Yes — generic names are introspectable |
| **Application Domain Extensions (ADE)** | New feature types or new typed properties for existing types, defined in their own UML schema | Yes — a separate UML/XSD schema with its own namespace; ADE schemas can stack | Yes — ADE schemas are validatable; tools that ignore an ADE see the dataset as Core-only |
| **Code lists** | Extended controlled vocabularies for `class`, `function`, `usage`, etc. | None — code lists are external registries, referenced by URI | Yes — codespace URIs are introspectable |

### 1.8.1 — ADE rule summary (clauses 9.1 – 9.5)

Five MUST rules for any ADE:

1. ADE classes that subclass an existing CityGML feature type SHALL inherit from at most ONE CityGML class (single-inheritance for `«FeatureType»` — multi-inheritance is reserved for ISO 19109 metaclasses).
2. ADE classes SHALL use the same UML colouring convention as CityGML proper.
3. ADE properties SHOULD reuse CityGML basic types (`Code`, `Length`, `Measure`, `Date`, …) when applicable.
4. To attach a new property to an existing CityGML class, an ADE SHALL define a subclass of `ADEOf<ClassName>` (e.g. `ADEOfBuilding` for new Building properties — see [Figure 86](_sources/citygml/spec_20_010/_images/figure-086.png) for the canonical example).
5. ADE schemas SHALL declare null mappings for every CityGML conceptual-model element they don't represent.

### 1.8.2 — Existing ADEs (informative — clause 6.7)

The 2018 survey (Biljecki et al. 2018) catalogues over 40 ADEs. Selected:

| ADE | Authors | Purpose |
|---|---|---|
| **Energy ADE** | Nouvel et al. 2015; Agugiaro et al. 2018 | Heating/cooling demand, thermal-zone modelling, building-energy simulation. Adds `EnergyProperties` to `Building` |
| **Utility Network ADE** | Becker et al. 2011; Kutzner et al. 2018 | 3D modelling of utility networks (water, gas, electricity, sewer) — pipe, joint, manhole, conduit |
| **Noise ADE** | Czerwinski et al. 2007 (early reference) | Façade-level noise emission/immission |
| **IMGeo ADE** | Netherlands national mapping authority | Dutch national feature-type extension on top of CityGML for cadastral mapping |
| **CityGML-FM ADE** | Nguyen, Beetz et al. | Facility-management properties for buildings |
| **TestbedX ADE** | OGC testbed-series outputs | Various — IoT, drone-flight-corridor, indoor 3D routing |

### 1.8.3 — Code list extension

Many CityGML attributes (`class`, `function`, `usage`, surface material, …) are typed `«CodeList»` rather than `«Enumeration»`. A `«CodeList»` value is `(value, codeSpace)` where `codeSpace` is a URI pointing to the register defining the value. Extension rules (clause 4.1.5):

- A new value MAY be added to an open code list at any time by registering it in the codespace registry.
- Two implementations using *different* codespaces for the same conceptual code list are interoperable in form (both valid CityGML) but not in semantics — the consumer must understand the codespace.
- The Special Interest Group 3D (SIG3D) maintains the **canonical recommended codespaces** for many CityGML codelists (Transportation, CityFurniture, Building) at <https://www.sig3d.org/codelists/standard/>. Tools generally assume SIG3D codespace by default unless otherwise specified.

The full SIG3D-recommended codelist values for transportation are reproduced in Part 10; for CityFurniture in Part 8; for Building in Part 7.

# 2 — Geometry, topology, point clouds, CRS (clause 6.3)

CityGML inherits its geometry vocabulary from **ISO 19107:2003** (`GM_*` classes — Spatial Schema) — the `GM_` prefix is dropped in many CityGML diagrams but the underlying class is the ISO one. CRS handling derives from **ISO 19111:2019** (Referencing by coordinates) and grids/coverages from **ISO 19123:2005**.

## 2.1 — ISO 19107 geometry primitive catalog (clause 6.3.1, 8.1)

The full `GM_*` class catalog as used by CityGML:

### 2.1.1 — Position primitives (0-D)

| ISO 19107 class | Definition | Use in CityGML |
|---|---|---|
| `DirectPosition` | A direct coordinate tuple `(x, y[, z])` in some CRS | The atom — every position in any geometry decomposes to a list of `DirectPosition`s. Used directly for `ImplicitGeometry.referencePoint` |
| `GM_Point` | A single 0-dimensional geometric primitive (a point feature has `GM_Point` for its location) | LOD0 placement of `SolitaryVegetationObject`, `CityFurniture`, traffic-sign-as-point |
| `GM_MultiPoint` | An aggregate of `GM_Point`s (no order required) | Point clouds (basis of the `MassPointRelief` and `PointCloud` modules) |

### 2.1.2 — Curve primitives (1-D)

| ISO 19107 class | Definition | Use in CityGML |
|---|---|---|
| `GM_Curve` | Abstract — a 1-D primitive | Base class — never used directly |
| `GM_LineString` | A piecewise-linear curve (only straight segments allowed) | `ReliefFeature.breaklineRelief`, road centerlines, building outlines as polyline |
| `GM_CompositeCurve` | An ordered aggregate of `GM_Curve`s connected end-to-end | Used to assemble curve-based geometries from sub-segments |
| `GM_OrientableCurve` | A curve with explicit start-to-end orientation flag | When direction matters (e.g. directed routing edges) |
| `GM_MultiCurve` | An aggregate of `GM_Curve`s (no connectivity required) | LOD2/3 boundary edges of `Marking`, `LandUse`, lane-centerline representations of `TrafficSpace` |

NURBS, B-Splines and clothoid curves are part of the ISO 19107 abstract model but are **null-mapped in the GML 3.2 encoding** of CityGML — the encoding restricts curves to piecewise-linear `GM_LineString`. (Compare with OpenDRIVE which has native clothoid support — a road-shape exchange between OpenDRIVE and CityGML therefore requires sampling the clothoid.)

### 2.1.3 — Surface primitives (2-D)

| ISO 19107 class | Definition | Use in CityGML |
|---|---|---|
| `GM_Surface` | A planar polygon — exterior ring (`GM_Ring`) + 0..* interior holes (more `GM_Ring`s) | The atomic 2-D primitive — used by every wall, roof, ground surface, traffic area, etc. |
| `GM_OrientableSurface` | A surface with explicit normal-vector orientation | Used when surface orientation must be explicit (per Part 3.3 — surface orientation rules) |
| `GM_PolyhedralSurface` | An aggregate of `GM_Surface`s sharing common edges (a closed or open polyhedron) | Building outer shell when expressed as a polyhedron rather than a `GM_Solid` |
| `GM_GenericSurface` | Base for any 2-D surface including curved (`GM_NURBS`-derived) | Conceptually allows curved surfaces; null-mapped in GML encoding |
| `GM_TriangulatedSurface` | Surface as a triangle mesh (no constraint on triangle position) | LOD3 building shell from photogrammetry |
| `GM_Tin` | Triangulated Irregular Network — triangles whose vertices form a Delaunay-style tessellation | `TINRelief.tin` (terrain DEM as a TIN) |
| `GM_MultiSurface` | An aggregate of `GM_Surface`s (no connectivity required) | The most common 2-D representation — used for LOD0 footprints, LOD2/3 thematic surfaces, terrain coverage |
| `GM_CompositeSurface` | A `GM_MultiSurface` whose constituent surfaces share boundaries (forms a connected 2-manifold) | Used when a 2-manifold property is essential |

### 2.1.4 — Solid primitives (3-D)

| ISO 19107 class | Definition | Use in CityGML |
|---|---|---|
| `GM_Solid` | A 3-D primitive bounded by a closed `GM_MultiSurface` (B-Rep) | The atomic 3-D primitive — used for LOD1 prisms, LOD2/3 buildings, BridgeRoom, BuildingRoom |
| `GM_CompositeSolid` | An aggregate of `GM_Solid`s sharing boundary surfaces (forms a connected 3-manifold) | Hierarchical building decomposition (Figure 9 — house = body + roof composed) |
| `GM_MultiSolid` | An aggregate of `GM_Solid`s (no connectivity required) | A multi-room building or a multi-part structure |
| `GM_MultiPrimitive` | Heterogeneous aggregate (any mix of points/curves/surfaces/solids) | Reserved escape hatch — not commonly used |

### 2.1.5 — Coverage primitives (from ISO 19123)

| ISO 19123 class | Definition | Use in CityGML |
|---|---|---|
| `CV_DiscreteGridPointCoverage` | A function from a regular grid of (x, y) positions to scalar values | `RasterRelief.grid` (raster DEM) |
| `CV_DomainObject` | The domain of a coverage | Co-cited with `CV_DiscreteGridPointCoverage` |

### 2.1.6 — Geometry restrictions in the GML encoding

The GML 3.2 encoding restricts the conceptual ISO 19107 primitives to a subset:

| Allowed | Null-mapped (excluded) |
|---|---|
| `gml:Point`, `gml:MultiPoint` | curved 0-D — n/a |
| `gml:LineString`, `gml:Curve` (with linear segments only), `gml:MultiCurve`, `gml:CompositeCurve` | `gml:Arc`, `gml:Circle`, `gml:Clothoid`, `gml:CubicSpline`, `gml:OffsetCurve`, B-spline curves |
| `gml:Polygon`, `gml:Surface`, `gml:MultiSurface`, `gml:CompositeSurface`, `gml:Tin`, `gml:TriangulatedSurface` | NURBS surfaces, `gml:Sphere`, `gml:Cone`, `gml:Cylinder`, `gml:OffsetSurface`, `gml:PolygonPatch` (curve-bounded) |
| `gml:Solid`, `gml:CompositeSolid`, `gml:MultiSolid` | none (3-D parametric primitives are null-mapped at the curve/surface level) |

This is the practical reason CityGML data exchange between BIM (IFC) and CityGML requires geometry conversion: BIM uses parametric NURBS, CityGML uses linearized polyhedra.

## 2.2 — Coordinate-list encoding

A position list in GML is encoded as `<gml:posList>x1 y1 z1 x2 y2 z2 …</gml:posList>` — flat triples of doubles. The `srsDimension="3"` attribute marks 3-D, `srsName` identifies the CRS. Example for a triangle in EPSG:32638 (UTM zone 38N):

```xml
<gml:Polygon srsName="EPSG:32638" srsDimension="3">
  <gml:exterior>
    <gml:LinearRing>
      <gml:posList>700123.45 2789456.78 12.5
                   700125.10 2789456.30 12.5
                   700124.20 2789458.20 12.5
                   700123.45 2789456.78 12.5</gml:posList>
    </gml:LinearRing>
  </gml:exterior>
</gml:Polygon>
```

The first and last position are always identical (rings are closed). For surfaces, the **outer ring is counter-clockwise** when viewed from outside the bounded space (per Part 3.3 — surface orientation rules); inner-ring (hole) orientations are reversed.

## 2.3 — `ImplicitGeometry` — prototypic objects + scene-graph instancing (clause 6.3.2, 7.2.5, 8.2.1.20)

CityGML adopts the *scene graph* concept from computer graphics: an object whose shape is repeated many times (every birch tree on a street, every standard "STOP" sign, every standard parking-meter pole) is defined once as a **prototype** in a local CRS and **instantiated** at multiple locations via a transformation matrix.

![Examples of prototypic shapes](_sources/citygml/spec_20_010/_images/figure-010.png)
*Figure 10 — Examples of prototypic shapes (source: Rheinmetall Defence Electronics).*

### 2.3.1 — `ImplicitGeometry` class properties (clause 8.2.1.20)

`ImplicitGeometry` is a Core-module class with the following properties:

| Property | Type | Multiplicity | Definition |
|---|---|---|---|
| `mimeType` | `MimeTypeValue` (codelist) | `[0..1]` | Format of the prototype geometry. Common values: `model/x3d+xml`, `model/gltf-binary`, `model/vnd.collada+xml`, `application/x-citygml-implicit-geometry` (for the inline `relativeGMLGeometry` form), or none |
| `libraryObject` | `URI` | `[0..1]` | External reference to a 3D model file (X3D, glTF, OBJ, COLLADA, ...) — alternative to `relativeGMLGeometry` |
| `relativeGMLGeometry` | `GM_Object` | `[0..1]` | Inline ISO 19107 geometry expressed in the prototype's local CRS |
| `transformationMatrix` | `TransformationMatrix4×4` | `[1..1]` | 4×4 row-major affine matrix — translation + rotation + scaling. Applied per instance |
| `referencePoint` | `GM_Point` | `[1..1]` | World-CRS anchor point for the instance — the local-CRS origin maps to this point after the transformation |

The instance pattern: an instance feature (e.g. a `SolitaryVegetationObject`) sets one of `lod0ImplicitRepresentation` ... `lod3ImplicitRepresentation` to point to an `ImplicitGeometry`. The `ImplicitGeometry` carries the local-frame prototype + the world-CRS anchor + the transformation matrix.

### 2.3.2 — Where implicit geometry is wired in

Per the per-class data dictionary (clause 8), every `AbstractSpace` carries:

| Property | Multiplicity | LOD |
|---|---|---|
| `lod0ImplicitRepresentation` | `[0..1]` | LOD0 |
| `lod1ImplicitRepresentation` | `[0..1]` | LOD1 |
| `lod2ImplicitRepresentation` | `[0..1]` | LOD2 |
| `lod3ImplicitRepresentation` | `[0..1]` | LOD3 |

`AbstractSpaceBoundary` carries the same per-LOD set but typically only LOD2/3 are used.

### 2.3.3 — Common consumers

The implicit-geometry pattern is used heavily for:

- **Vegetation**: every tree of a given species is one instance. Trees-as-prototypes with per-instance trunk-diameter scaling are the canonical example.
- **CityFurniture**: traffic signs (per-sign-code prototype), traffic lights (per-light-pattern prototype), bollards, lamp posts, benches, trash bins, hydrants, telephone booths.
- **BuildingFurniture / BridgeFurniture / TunnelFurniture**: indoor benches, stairs, fittings.
- **BuildingInstallation / BridgeInstallation**: AC units, antennas, balcony rails.

The advantage is dataset compactness: a city of 100,000 trees referencing 12 species prototypes is a 12-prototype + 100,000-instance dataset rather than 100,000 fully-modelled meshes.

### 2.3.4 — Local CRS for the prototype

The prototype's geometry is in a **local engineering CRS** — typically `(0, 0, 0)` is the prototype's anchor point (e.g. base of trunk for a tree, base of pole for a sign), z-axis is vertical, x-axis is the prototype's "front." The world-CRS instance anchor is the prototype's origin transformed by the world-frame matrix.

The transformation matrix (`TransformationMatrix4×4`) encodes:

```
| s_x*r_xx  s_y*r_xy  s_z*r_xz  t_x |
| s_x*r_yx  s_y*r_yy  s_z*r_yz  t_y |
| s_x*r_zx  s_y*r_zy  s_z*r_zz  t_z |
| 0         0         0         1   |
```

— so a single matrix carries scale (per-axis), rotation, and translation. The 4-row form lets it compose with other 4×4 affines (a chain of frame transformations to a global CRS).

## 2.4 — Point-cloud representation (clause 6.3.3, 7.9, 8.9)

**New in 3.0** — every feature type, *not just terrain or vegetation*, can carry a 3D point-cloud as its geometry, alongside or instead of CAD geometry. A `ClearanceSpace` of a road, a `BuildingRoom`, a `WallSurface`, a `Marking`, a `Hole` — any space or surface can be represented this way.

### 2.4.1 — `PointCloud` class (clause 8.9.1.1)

| Property | Type | Multiplicity | Definition |
|---|---|---|---|
| `pointCloud` | `GM_MultiPoint` | `[0..1]` | Inline points — `n` × 3D coords, with optional per-point attributes per ISO 19107 |
| `pointFile` | `URI` | `[0..1]` | External file reference (LAS, LAZ, PLY, E57, XYZ, PNTS, …) — alternative to inline `pointCloud` |
| (inherited) `gml:id`, `creationDate`, `terminationDate`, `validFrom`, `validTo` | bitemporal | inherited from `AbstractFeatureWithLifespan` | per-point-cloud version metadata |
| (inherited from `AbstractCityObject`) | | | `relatedTo`, `externalReference`, `generalizesTo` |

`AbstractPointCloud` is the abstract parent (`8.2.1.9`). The Core module declares `AbstractCityObject.pointCloud : 0..* AbstractPointCloud` — meaning *every* feature can carry one or more point-cloud representations, one per LOD or per theme (e.g. one for raw LiDAR, one for ground-classified, one for vegetation-classified).

### 2.4.2 — Per-point attributes

The ISO 19107 `GM_MultiPoint` doesn't natively carry per-point attributes — those come from the external file (LAS/LAZ format) or from a sidecar dictionary. The standard cites LAS/LAZ as the canonical external format. Typical per-point attributes:

| Attribute | Source | Notes |
|---|---|---|
| `intensity` | LAS field | LiDAR return intensity (0..65535 typically) |
| `returnNumber` / `numberOfReturns` | LAS field | for multi-return LiDAR |
| `classification` | LAS field | semantic class (ASPRS class — ground/low-veg/medium-veg/high-veg/building/water/road/...) |
| `RGB` | LAS extended record | colorized point cloud |
| `gpsTime` | LAS field | acquisition timestamp |
| `pointSourceID` | LAS field | source flight line / sensor |

When a point cloud is referenced by a feature, the relationship is purely associative — the feature's geometric extent is *implied* by the point cloud (no further bounding polygon is needed) but the encoding may also carry an explicit `gml:Envelope` or surface bound for query optimization.

### 2.4.3 — UML

![UML — Point Cloud model](_sources/citygml/spec_20_010/_images/figure-043.png)
*Figure 43 — UML diagram of the Point Cloud Model.*

## 2.5 — Coordinate Reference Systems (clause 6.3.4)

CityGML encodes 3D coordinates throughout (`(x, y, z)`). All CRS must conform to **ISO 19111:2019**.

### 2.5.1 — CRS family taxonomy

| CRS family | EPSG examples | When to use |
|---|---|---|
| **Geographic 3D** (lat / lon / ellipsoidal height) | `EPSG:4979` (WGS84 3D), `EPSG:4937` (ETRS89 3D), `EPSG:4326+5773` (WGS84 + EGM96) | Cross-jurisdiction global datasets; web-globe applications. Coordinates are angular for x/y |
| **Geocentric** (Earth-Centred Earth-Fixed X / Y / Z) | `EPSG:4978` (WGS84 ECEF), `EPSG:4936` (ETRS89 ECEF) | Spherical-earth simulations, satellite geodesy. Coordinates are metric and Cartesian-orthogonal but not aligned to "up" |
| **Projected 3D** (Easting / Northing / orthometric height) | `EPSG:32638` (UTM 38N for Doha, Qatar), `EPSG:32633` (UTM 33N for central Europe), `EPSG:25832` (ETRS89/UTM 32N), `EPSG:27700+5701` (OSGB36+ODN), `EPSG:6342` (NAD83(2011) + UTM 12N for the SW US) | **The most common production CRS** — coordinates are metric, locally Cartesian. Good for engineering applications |
| **Engineering CRS** (local) | application-specific, often EPSG:0 | Small-extent local datasets where the geographic context is irrelevant. CityGML 3.0 supports it but discourages for inter-organisation exchange |
| **Vertical CRS pair** | datum-specific — e.g. EGM96 (`EPSG:5773`), EVRF2007 (`EPSG:5621`), NAVD88 (`EPSG:5703`), MSL (multiple per region) | The vertical (z-axis) datum is independent of the horizontal datum and is named separately. CityGML datasets in projected horizontal CRS typically use a vertical CRS bound to the local mean-sea-level definition |

### 2.5.2 — Compound CRS

ISO 19111 allows declaring a **compound CRS** as the combination of a horizontal CRS + a vertical CRS, written as `<horizontal>+<vertical>`. Examples:

- `EPSG:32638+5773` — UTM zone 38N + EGM96 (Earth Gravity Model 1996)
- `EPSG:25832+5621` — ETRS89/UTM 32N + EVRF2007 (European Vertical Reference Frame 2007)

The CRS for the dataset is set on the `CityModel` element (or its containing `gml:Envelope` in a GML encoding) — *not* per-feature, *unless* a specific feature uses a different `EngineeringCRS` or local frame for an `ImplicitGeometry` prototype.

### 2.5.3 — Why absolute georeferencing matters for HD maps

Per clause 6.3.4: each 3D point in CityGML is **absolutely georeferenced** (CRS-grounded), unlike CAD/BIM where coordinates are model-local. This is essential for large structures — airports, railways, bridges, dams — where Earth curvature affects geometry (Kaden & Clemen 2017). A naive Cartesian model of a 100 km road treating coordinates as flat would accumulate vertical errors of >78 m at the antipodes of the model origin.

CityGML's approach is the inverse of OpenDRIVE's road-relative `(s, t, h)` system. The two work together: an OpenDRIVE road's reference line is a parametric curve in some CRS; CityGML can wrap that road as a `Road` whose geometry is the sampled `MultiSurface` in the same CRS.

### 2.5.4 — `BoundingShape`

Every `AbstractFeature` carries `boundedBy` — a `gml:Envelope` automatically bounding the feature's geometry. Used for spatial-index queries and for level-of-detail culling in viewers. `boundedBy` is auto-computed (not authored).

## 2.6 — Recursive aggregation in practice

A worked example from clause 6.3.1 (Figure 9):

| Level | Feature class | Geometry |
|---|---|---|
| 0 | `Building` (the whole) | `lod2Solid: GM_CompositeSolid` |
| 1 | `BuildingPart` "house" | `lod2Solid: GM_CompositeSolid` (sub-composite of level 0) |
| 1 | `BuildingPart` "garage" | `lod2Solid: GM_Solid` (sub-component of level 0) |
| 2 | `BuildingPart` "house body" | `lod2Solid: GM_Solid` (sub-component of level 1 "house") |
| 2 | `BuildingPart` "house roof" | `lod2Solid: GM_Solid` (sub-component of level 1 "house") |

The aggregation arrow is composition (filled diamond, ownership semantics — deleting level 0 deletes the descendants). The shared boundary between adjacent solids (e.g. the wall between the house body and the garage) is encoded *once* and referenced via XLink from both solids — see Part 1.7 for the topology-by-sharing rule.

# 3 — Space concept (clause 6.4)

This is **the** central conceptual innovation of CityGML 3.0. Every spatial feature is mapped onto one of two abstract roles — **Space** or **SpaceBoundary** — and the rest of the conceptual model derives from this. The space concept is the basis on which CityGML promotes geometry from per-thematic-module (CityGML 2.0) to Core (3.0): every thematic-module feature inherits its geometry handling from the space classes in Core.

## 3.1 — Spaces and Space Boundaries (clause 6.4.1)

The two normative definitions:

> A **Space** is an entity of volumetric extent in the real world. Buildings, water bodies, trees, rooms, and traffic spaces are examples for such entities with volumetric extent.
>
> A **Space Boundary** is an entity with areal extent in the real world. Space Boundaries delimit and connect Spaces. Examples are the wall surfaces and roof surfaces that bound a building, the water surface as boundary between the water body and air, the road surface as boundary between the ground and the traffic space, or the digital terrain model representing the space boundary between the over- and under-ground space.

Every CityGML feature is exactly one of these two — never both, never neither. The split is exhaustive.

### 3.1.1 — Concrete features classified as `AbstractSpace`

| Feature | Module | Why a Space |
|---|---|---|
| `Building` / `BuildingPart` | Building | A volumetric construction |
| `BuildingRoom` | Building | An interior volumetric cavity |
| `Storey` | Building | A horizontal levelling of a building (logical extent) |
| `BuildingUnit` | Building | A logical aggregation of rooms (apartment, business unit) |
| `BuildingConstructiveElement` | Building (via Construction) | A volumetric structural part — wall, beam, slab |
| `BuildingInstallation` | Building (via Construction) | A volumetric attached object — balcony, antenna, AC unit |
| `BuildingFurniture` | Building (via Construction) | Indoor fixed volumetric furniture |
| `Door` / `Window` | Construction | A filling element (volumetric) |
| `Bridge` / `BridgePart` | Bridge | A volumetric construction |
| `BridgeRoom` | Bridge | An interior volumetric cavity |
| `BridgeConstructiveElement` / `BridgeInstallation` / `BridgeFurniture` | Bridge | volumetric parts |
| `Tunnel` / `TunnelPart` | Tunnel | A volumetric construction |
| `HollowSpace` | Tunnel | The volumetric void inside a tunnel |
| `TunnelConstructiveElement` / `TunnelInstallation` / `TunnelFurniture` | Tunnel | volumetric parts |
| `OtherConstruction` | Construction | A volumetric construction not fitting Building/Bridge/Tunnel |
| `CityFurniture` | CityFurniture | A volumetric outdoor object |
| `SolitaryVegetationObject` | Vegetation | A volumetric plant (tree, shrub, …) |
| `PlantCover` | Vegetation | A volumetric or polygonal vegetation region (logical) |
| `WaterBody` | WaterBody | A volumetric body of water |
| `Road` / `Track` / `Square` / `Railway` / `Waterway` | Transportation | A logical volumetric space (the entire road as a logical entity) |
| `Section` / `Intersection` | Transportation | A logical volumetric segment of a road |
| `TrafficSpace` / `AuxiliaryTrafficSpace` | Transportation | The volumetric space available for / adjacent to traffic |
| `ClearanceSpace` | Transportation | The free volume above a TrafficArea |
| `Hole` | Transportation | A 3D opening in a road surface (manhole, drain) |
| `LandUse` | LandUse | A polygonal region of homogeneous land use |
| `ReliefFeature` | Relief | The terrain (a logical space — the "ground") |
| `CityObjectGroup` | CityObjectGroup | A logical aggregation (no own geometry) |
| `Version` / `VersionTransition` | Versioning | Logical containers for state snapshots |
| `Dynamizer` | Dynamizer | Logical container for time-series data |
| `GenericLogicalSpace` / `GenericOccupiedSpace` / `GenericUnoccupiedSpace` | Generics | Generic placeholders |

### 3.1.2 — Concrete features classified as `AbstractSpaceBoundary`

| Feature | Module | Bounds what |
|---|---|---|
| `WallSurface` | Construction | Lateral exterior surface of a Building/Bridge/Tunnel/OtherConstruction |
| `RoofSurface` | Construction | Top exterior surface of a Building/Bridge/Tunnel |
| `GroundSurface` | Construction | Bottom exterior surface (ground-touching) |
| `OuterCeilingSurface` | Construction | Underside of an over-hanging external surface (porch ceiling, balcony underside) |
| `OuterFloorSurface` | Construction | Top of a load-bearing external surface (balcony floor, terrace) |
| `CeilingSurface` | Construction | Interior ceiling (room → upstairs interface) |
| `FloorSurface` | Construction | Interior floor (room → downstairs interface) |
| `InteriorWallSurface` | Construction | Interior wall (between two rooms) |
| `DoorSurface` | Construction | The door's opening surface |
| `WindowSurface` | Construction | The window's opening surface |
| `ClosureSurface` | Core | Virtual sealing surface (Part 3.4) |
| `TrafficArea` | Transportation | Ground surface of a TrafficSpace |
| `AuxiliaryTrafficArea` | Transportation | Ground surface of an AuxiliaryTrafficSpace |
| `Marking` | Transportation | Painted pattern on a TrafficArea |
| `HoleSurface` | Transportation | Surface of a Hole |
| `WaterSurface` | WaterBody | Top of a WaterBody (air ↔ water) |
| `WaterGroundSurface` | WaterBody | Bottom of a WaterBody (water ↔ bed) |
| `WaterClosureSurface` | WaterBody | Virtual closure for partial water bodies |
| `TINRelief` | Relief | Terrain TIN |
| `RasterRelief` | Relief | Terrain raster |
| `MassPointRelief` | Relief | Terrain points |
| `BreaklineRelief` | Relief | Terrain feature lines |
| `LandUse` | LandUse | A polygonal land-use surface (NB: subclass of `AbstractThematicSurface` in 3.0) |
| `GenericThematicSurface` | Generics | Generic surface placeholder |

> **Note:** the spec subtypes `LandUse` as a subclass of `AbstractThematicSurface` (i.e. it's a SpaceBoundary, not a Space) — this is a significant change vs CityGML 2.0 where `LandUse` was its own top-level feature.

## 3.2 — Space taxonomy (Figure 22)

Spaces are further classified along two orthogonal axes (clause 6.4.1):

### 3.2.1 — Reality axis: physical vs logical

| Class | Definition | Examples |
|---|---|---|
| **`AbstractPhysicalSpace`** | Spaces fully or partially bounded by **physical** objects | Buildings, BuildingRooms, Trees, CityFurniture, WaterBodies, TrafficSpaces, Bridges, Tunnels |
| **`AbstractLogicalSpace`** | Spaces defined by **thematic considerations** — bounded by virtual / non-physical surfaces | Roads (the logical whole), Sections, Intersections, BuildingUnits (apartments), CityObjectGroups, LandUse, Versions, Dynamizers, generic logical containers |

The distinction follows Smith & Varzi's "fiat vs bona fide" boundary distinction (2000): physical spaces have *bona fide* (physically discoverable) boundaries; logical spaces have *fiat* (administratively-decreed) boundaries.

### 3.2.2 — Occupancy axis: occupied vs unoccupied (only on physical spaces)

| Class | Definition | Examples |
|---|---|---|
| **`AbstractOccupiedSpace`** | Volume **blocked by matter** — cannot be entered | Buildings, BuildingPart, BuildingFurniture, Door, Window, ConstructiveElements, CityFurniture, SolitaryVegetationObject, WaterBody, Hole (the physical opening), OtherConstruction, GenericOccupiedSpace |
| **`AbstractUnoccupiedSpace`** | Volume **not blocked** — physically traversable | BuildingRoom, BridgeRoom, HollowSpace (Tunnel), Storey, BuildingUnit, TrafficSpace, AuxiliaryTrafficSpace, ClearanceSpace, GenericUnoccupiedSpace |

Logical spaces don't have an occupancy axis — there's no matter to block.

The space-type classification per ISO 19108 robotics tradition (Elfes 1989): an "occupancy map" marks volume occupied by matter. `OccupiedSpace` aligns with this.

### 3.2.3 — Polymorphism rules

| Subclass | Direct parents | Notes |
|---|---|---|
| `AbstractOccupiedSpace` | `AbstractPhysicalSpace` | physical AND occupied |
| `AbstractUnoccupiedSpace` | `AbstractPhysicalSpace` | physical AND unoccupied |
| `AbstractLogicalSpace` | `AbstractSpace` | logical (occupancy axis irrelevant) |
| `AbstractPhysicalSpace` | `AbstractSpace` | abstract base for physical |
| `AbstractSpace` | `AbstractCityObject` | base for all spaces |

A concrete feature class declares its parent (single inheritance). It cannot be both `AbstractOccupiedSpace` and `AbstractUnoccupiedSpace` — these are disjoint subclasses.

![Occupied vs unoccupied spaces](_sources/citygml/spec_20_010/_images/figure-011.png)
*Figure 11 — Occupied and unoccupied spaces. Left: a building blocks space (Occupied). Right: a building room is free space (Unoccupied).*

## 3.3 — Modeling city objects by composition of spaces (clause 6.4.2)

Two compositional patterns are recognized — they describe how a complex object decomposes into simpler ones:

### 3.3.1 — Pattern 1: spatial partitioning (same polarity)

Parent and parts share the same `OccupiedSpace`/`UnoccupiedSpace` polarity. The parent is partitioned into smaller pieces of the same kind.

| Parent | Parts | Both polarity |
|---|---|---|
| `Building` (Occupied) | `BuildingPart` (Occupied) | Occupied |
| `Building` (Occupied) | `BuildingConstructiveElement` (Occupied) — wall, beam, slab | Occupied |
| `BuildingPart` (Occupied) | `BuildingConstructiveElement` (Occupied) | Occupied |
| `Bridge` (Occupied) | `BridgePart` (Occupied) | Occupied |
| `Tunnel` (Occupied) | `TunnelPart` (Occupied) | Occupied |
| `Road` (Logical) | `Section` (Logical), `Intersection` (Logical) | Logical |
| `Section` (Logical) | `TrafficSpace` (Unoccupied), `AuxiliaryTrafficSpace` (Unoccupied) | (logical → unoccupied — actually pattern-2 here) |

### 3.3.2 — Pattern 2: nesting of alternating space types

Parent and child have *opposite* polarities. Adding the child carves out free space (occupied → unoccupied) or fills free space (unoccupied → occupied).

| Parent (polarity) | Child (polarity) | Effect |
|---|---|---|
| `Building` (Occupied) | `BuildingRoom` (Unoccupied) | Carve out interior cavity |
| `BuildingRoom` (Unoccupied) | `BuildingFurniture` (Occupied) | Re-occupy part of the cavity |
| `BuildingRoom` (Unoccupied) | `Door`, `Window` (Occupied) | Filling elements occupy openings in walls |
| `Bridge` (Occupied) | `BridgeRoom` (Unoccupied) | Enclosed inspection passage |
| `Tunnel` (Occupied) | `HollowSpace` (Unoccupied) | The traversable interior |
| `HollowSpace` (Unoccupied) | `TunnelInstallation` (Occupied) | Lighting, signage |
| `Road` (Logical) | `TrafficSpace` (Unoccupied) | Traffic-allowed volume |
| `TrafficSpace` (Unoccupied) | `CityFurniture` (Occupied) | Lamp posts, traffic signs in the road |

### 3.3.3 — Worked example: a building with a courtyard, an apartment, a balcony, an AC unit

```
Building "Headquarters" (Occupied, top-level)
├── BuildingPart "Tower" (Occupied)
│   ├── BuildingConstructiveElement "external-wall-N" (Occupied)
│   ├── BuildingConstructiveElement "external-wall-E" (Occupied)
│   ├── ...
│   ├── BuildingRoom "lobby" (Unoccupied)
│   │   ├── BuildingFurniture "reception-desk" (Occupied)
│   │   └── Door "entrance" (Occupied — fills the opening)
│   ├── BuildingRoom "office-A" (Unoccupied)
│   │   ├── BuildingFurniture "desk-1" (Occupied)
│   │   ├── BuildingFurniture "chair-1" (Occupied)
│   │   └── Window "window-N1" (Occupied — fills the opening)
│   └── Storey "floor-3" (logical, alternative aggregation)
│       └── BuildingUnit "apartment-3A" (logical) → group rooms 301, 302, 303
├── BuildingInstallation "balcony-N3" (Occupied) — exterior cantilevered surface
└── BuildingInstallation "AC-unit-roof" (Occupied) — roof-mounted equipment
```

The same Building can be aggregated multiple ways simultaneously:

- by `BuildingPart` (physical decomposition)
- by `Storey` (horizontal logical decomposition)
- by `BuildingUnit` (apartment / unit logical decomposition)

These coexist — a `BuildingRoom` is part of *one* `BuildingPart` and *one* `Storey` and *one* `BuildingUnit` simultaneously (multi-parent aggregation).

## 3.4 — Surface orientation rules (clause 6.4.3)

Boundary surfaces of a space have **directed normals**. The rule:

> The surface normal must always point **toward the observer who would naturally view the space.**

| Space type | Where the observer is | Normal direction |
|---|---|---|
| `OccupiedSpace` | **Outside** the volume (matter is impenetrable) | Outward — away from the matter |
| `UnoccupiedSpace` | **Inside** the volume (matter is around the observer) | Inward — toward the cavity center |

### 3.4.1 — Geometry encoding implication

For a `GM_Surface`, the polygon's exterior ring is **counter-clockwise when viewed from the side the normal points to**. Practically:

- For a Building's `RoofSurface` (an OccupiedSpace boundary): exterior ring is counter-clockwise viewed from above (sky side).
- For a BuildingRoom's `CeilingSurface` (an UnoccupiedSpace boundary): exterior ring is counter-clockwise viewed from below (floor side).
- For a BuildingRoom's `FloorSurface`: exterior ring is counter-clockwise viewed from above (ceiling side, looking down).

When a surface is **shared** between an OccupiedSpace and an UnoccupiedSpace (e.g. a wall is the exterior of one room AND the interior of an adjacent room), the surface is encoded **once with one orientation**, and the dual reference uses `GM_OrientableSurface` with `orientation="-"` to flip the normal for the other party.

### 3.4.2 — Visualization implications

Renderers, lighting models, ray tracers, and shadow casting all depend on correctly-oriented normals. CityGML datasets that violate the orientation rule render with backward lighting (interior surfaces lit from the wrong side, exterior surfaces dark when the sun is behind them). Validators (citygml4j, the OGC Compliance Test) include orientation checks.

## 3.5 — Special boundary types

### 3.5.1 — `ClosureSurface` (clause 6.4.5, 8.2.1.19)

A virtual surface that **does not physically exist** but is needed for solid-geometry closure (volume computation, flood simulation, watertightness, indoor-graph generation). Used for:

- **Tunnel portals** — the open mouth of a tunnel; the tunnel's solid shell is sealed by a ClosureSurface across the portal so volume = (tunnel-shell-volume) is computable.
- **Pedestrian underpass entrances** — same as tunnels.
- **Hangar doors / open buildings** — buildings with one open side (e.g. an aircraft hangar) are sealed with a ClosureSurface across the door opening for B-Rep volume computation.
- **Open-arched entryways** — Romanesque arches, mosque iwans, gate-houses.
- **Building roof openings** (atria, light wells) where the geometry continues into the indoor space.

`ClosureSurface` rendering rules:

- In **close-range visualization** (architectural rendering) → suppress (don't render, the opening should appear as an opening).
- In **volumetric analysis** (flood, smoke, computational fluid dynamics) → honor (the surface is part of the solid boundary).
- In **wide-area visualization** (city-scale rendering for navigation) → typically suppress.

Renderers receiving CityGML data MUST be capable of toggling ClosureSurface visibility per-theme.

![Closure surfaces sealing subsurface entrances](_sources/citygml/spec_20_010/_images/figure-014.png)
*Figure 14 — Closure surfaces seal open structures so volumes can be computed without leaving a hole in the DTM (graphic: IGG Uni Bonn).*

### 3.5.2 — `TerrainIntersectionCurve` (TIC, clause 6.4.6)

A curve attached to any feature derived from `AbstractPhysicalSpace` denoting the **exact line where the terrain touches the object**. Each LOD may have its own TIC. The DTM is locally warped to fit the TIC, eliminating "floating" or "sinking" artifacts when terrains and objects come from different sources at different LODs.

A feature may have multiple disjoint TIC rings (e.g. building exterior + courtyard interior — see Figure 15).

| Feature class | Typical TIC count | Notes |
|---|---|---|
| Simple `Building` | 1 | exterior footprint |
| `Building` with courtyard | 2 | exterior + courtyard interior |
| `Building` with passages | 2+ | multiple disconnected ground-touch lines |
| `Bridge` | 2 | abutment 1 + abutment 2 |
| `Tunnel` | 2 | portal 1 + portal 2 |
| `CityFurniture` (lamp post) | 1 | base contact circle |
| `SolitaryVegetationObject` (tree) | 1 | trunk-base ring |

The TIC is encoded as `terrainIntersectionCurve : 0..* GM_MultiCurve` on `AbstractPhysicalSpace`. Each `MultiCurve` is one closed ring (or one open polyline if the contact is a path, e.g. a tunnel-portal arch).

### 3.5.3 — Where to use TIC

- Datasets combining **independent building captures + DTM** — TIC drives "skirt" generation that visually reconciles the two.
- Datasets at multiple LODs where the building's footprint at LOD0 differs from its LOD2 ground-truth (the building's wall detail at LOD2 may produce a slightly different ground-touch line than the LOD0 footprint).
- Updates — when only the DTM is updated, TIC ensures the building footprints retract/extend with the new terrain.

![Terrain Intersection Curves for a building and a tunnel](_sources/citygml/spec_20_010/_images/figure-015.png)
*Figure 15 — TerrainIntersectionCurve for a building (left, black) and a tunnel object (right, red). The tunnel's hollow space is sealed by a triangulated ClosureSurface.*

## 3.6 — Coherent semantical-geometrical modeling (clause 6.4.7)

A formal invariant: if a feature is *semantically* decomposed (e.g. a Building has WallSurfaces, RoofSurfaces, GroundSurfaces) and *geometrically* represented (e.g. as a `Solid` whose boundary `MultiSurface` consists of polygons), the two decompositions **must match** — every polygon of the boundary `MultiSurface` must equal the geometry of one of the thematic surfaces (in the same LOD).

Stadler & Kolbe (2007) discuss this invariant in detail — it's the basis of every CityGML conformance test that verifies *no floating polygons* / *every wall reachable from the building solid*.

### 3.6.1 — Geometric and semantic hierarchies

The **geometric hierarchy**: a Building's geometry (`GM_CompositeSolid`) consists of `GM_Solid`s which consist of `GM_MultiSurface`s which consist of `GM_Surface`s.

The **semantic hierarchy**: a Building consists of BuildingParts which consist of BuildingConstructiveElements which consist of WallSurfaces / RoofSurfaces / GroundSurfaces.

The invariant: **the leaves match.** A WallSurface in the semantic hierarchy *is* one of the polygons in the geometric hierarchy of the parent Building's solid. Same `gml:id` for the geometry → same physical surface in both views.

### 3.6.2 — Implementation: shared geometry via XLink

In the GML encoding:

```xml
<bldg:Building gml:id="bldg-001">
  <core:lod2Solid>
    <gml:Solid gml:id="solid-bldg-001">
      <gml:exterior>
        <gml:CompositeSurface>
          <gml:surfaceMember xlink:href="#wall-N"/>
          <gml:surfaceMember xlink:href="#wall-E"/>
          <gml:surfaceMember xlink:href="#wall-S"/>
          <gml:surfaceMember xlink:href="#wall-W"/>
          <gml:surfaceMember xlink:href="#roof-1"/>
          <gml:surfaceMember xlink:href="#ground-1"/>
        </gml:CompositeSurface>
      </gml:exterior>
    </gml:Solid>
  </core:lod2Solid>
  <core:boundary>
    <con:WallSurface gml:id="wall-N">
      <core:lod2MultiSurface>
        <gml:MultiSurface gml:id="wall-N-surface">
          <gml:surfaceMember>
            <gml:Polygon><!-- ring with positions --></gml:Polygon>
          </gml:surfaceMember>
        </gml:MultiSurface>
      </core:lod2MultiSurface>
    </con:WallSurface>
    <!-- ... more WallSurfaces, RoofSurfaces, GroundSurface ... -->
  </core:boundary>
</bldg:Building>
```

The same surface polygon appears once (inside the `WallSurface`) and is referenced from the Building's Solid via XLink. Conformant viewers, validators, and editors honor this sharing.

### 3.6.3 — Validation rule for coherent modelling

A CityGML conformance validator runs:

1. Collect every polygon `P` referenced (by id or value) by the Building's solid boundary.
2. Collect every polygon `P` that is the geometry of a thematic-surface child of the Building.
3. Assert: the two sets are equal — same number of polygons, same `gml:id`s, same coordinate values.

If they differ, the dataset is non-conformant — *floating semantic surfaces* (defined but not part of the solid) or *unclassified solid faces* (part of the solid but with no thematic surface) violate the invariant.

## 3.7 — UML — Space concept

![UML — Space Concepts](_sources/citygml/spec_20_010/_images/figure-022.png)
*Figure 22 — UML Space Concepts. `AbstractSpace` is the root; `AbstractPhysicalSpace` and `AbstractLogicalSpace` are direct subclasses; `AbstractOccupiedSpace` and `AbstractUnoccupiedSpace` are subclasses of `AbstractPhysicalSpace`. `AbstractSpaceBoundary` is parallel; `AbstractThematicSurface` (with `surfaceType`) is its main subclass; `ClosureSurface` is the special virtual subclass.*

# 4 — Levels of Detail (clause 6.4.4, 7.2.5)

CityGML 3.0 defines **four** Levels of Detail (LOD), down from five in CityGML 2.0 — **LOD4 is dropped** because indoor and outdoor representations are now both available at every LOD.

## 4.1 — LOD as multi-scale modelling

A CityGML feature MAY carry geometry at multiple LODs simultaneously — the dataset can serve LOD0 footprints to a navigation app, LOD2 thematic-surface buildings to an urban-planning tool, and LOD3 detail to a facade-engineering simulator, all from the same underlying object set.

Per clause 6.4.4, LOD is purely about **geometry detail**, not semantic decomposition. CityGML 3.0 unbinds the two: a Building can have full thematic-surface decomposition (Wall/Roof/Ground) at LOD0 if the data source supports it, and thematic surfaces can carry simpler geometry at higher LODs. Compare with CityGML 2.0 where thematic surfaces required LOD2+ and rooms required LOD4.

## 4.2 — LOD geometry-type table

The exact set of geometry types allowed for each LOD, per clause 6.4.4 + 7.2.5:

### 4.2.1 — `AbstractSpace` per-LOD properties

| LOD | Geometry property name | Allowed type | Typical use |
|---|---|---|---|
| **0** | `lod0Point` | `GM_Point` | A space's reference point — used as LOD0 representation of a Tree, CityFurniture, point-located building |
| **0** | `lod0MultiSurface` | `GM_MultiSurface` | Footprint / roof print / floor plan projected to terrain |
| **0** | `lod0MultiCurve` | `GM_MultiCurve` | Centerline / outline of a road, building edge, lane line |
| **1** | `lod1Solid` | `GM_Solid` | Extruded prism — building = footprint × height |
| **1** | `lod1MultiSurface` | `GM_MultiSurface` | Block-model surface representation (alternative to Solid) |
| **2** | `lod2Solid` | `GM_Solid` | Differentiated-shape volumetric model (e.g. building with proper roof shape, recessed entrance) |
| **2** | `lod2MultiSurface` | `GM_MultiSurface` | Shell representation when Solid isn't computed |
| **2** | `lod2MultiCurve` | `GM_MultiCurve` | Linear features at LOD2 (used for transportation centerlines, tree skeletons) |
| **3** | `lod3Solid` | `GM_Solid` | Architecturally detailed volume (windows, doors, balconies modeled as recesses) |
| **3** | `lod3MultiSurface` | `GM_MultiSurface` | Detailed shell representation |
| **3** | `lod3MultiCurve` | `GM_MultiCurve` | Linear features at LOD3 |
| 0–3 | `lod{0..3}ImplicitRepresentation` | `ImplicitGeometry` | Per-LOD prototype-instance (Part 2.3) |

### 4.2.2 — `AbstractSpaceBoundary` per-LOD properties

| LOD | Geometry property name | Allowed type | Typical use |
|---|---|---|---|
| **0** | `lod0MultiSurface` | `GM_MultiSurface` | LOD0 boundary surface |
| **0** | `lod0MultiCurve` | `GM_MultiCurve` | LOD0 line representation of a boundary |
| **2** | `lod2MultiSurface` | `GM_MultiSurface` | Per-thematic-surface decomposition (WallSurface, RoofSurface, …) |
| **2** | `lod2MultiCurve` | `GM_MultiCurve` | LOD2 line representation |
| **3** | `lod3MultiSurface` | `GM_MultiSurface` | Detailed thematic surface |
| **3** | `lod3MultiCurve` | `GM_MultiCurve` | LOD3 line representation |

Note: **LOD1 has no geometry properties for SpaceBoundaries.** This is intentional — at LOD1 the parent Space carries the full surface set as part of its Solid; introducing thematic-surface boundaries doesn't add information at this LOD.

## 4.3 — LOD0 — 2D footprints with elevation

LOD0 representations:

| Feature | Typical LOD0 representation |
|---|---|
| `Building` | `lod0MultiSurface` = footprint (the projected outline of the ground-touching boundary onto terrain) **OR** roof print (projected outline of all over-hanging surfaces) |
| `Bridge` | `lod0MultiCurve` = centerline; `lod0MultiSurface` = simplified deck outline projected onto terrain |
| `Tunnel` | `lod0MultiCurve` = portal-to-portal centerline; `lod0MultiSurface` = the portal openings |
| `Road` / `Section` / `Intersection` | `lod0MultiSurface` = ground-projection of the road area; `lod0MultiCurve` = centerline (one per Road) |
| `TrafficSpace` / `AuxiliaryTrafficSpace` | `lod0MultiCurve` = lane centerline (per granularity) |
| `TrafficArea` / `AuxiliaryTrafficArea` | `lod0MultiSurface` = the surface polygon at ground level |
| `Marking` | `lod0MultiSurface` = the painted polygon |
| `LandUse` | `lod0MultiSurface` = the polygonal extent |
| `SolitaryVegetationObject` | `lod0Point` = trunk-base point |
| `PlantCover` | `lod0MultiSurface` = the cover polygon |
| `CityFurniture` | `lod0Point` = the base anchor point |
| `WaterBody` | `lod0MultiSurface` = top-water polygon at MSL |

LOD0 is the most queryable — a city-wide LOD0 layer is essentially a 2.5D map.

## 4.4 — LOD1 — Block model (extruded prisms)

LOD1 representations:

| Feature | Typical LOD1 representation |
|---|---|
| `Building` | `lod1Solid` = footprint extruded by `measuredHeight`. The most common archive format (LOD1 building layers exist for thousands of cities globally — e.g. OpenStreetMap-derived) |
| `Bridge` | `lod1Solid` = simplified deck volume |
| `Tunnel` | `lod1Solid` = bounding solid of the tunnel cavity (for visualization only — interior is not modelled) |
| `Road` / `Section` / `Intersection` | `lod1Solid` = volumetric extrusion of the road area (rare — usually skipped at LOD1) |
| `TrafficSpace` | `lod1Solid` = box volume above the lane (rare) |
| `SolitaryVegetationObject` | `lod1Solid` = simple box bounding the tree canopy |
| `WaterBody` | `lod1Solid` = the water body as a flat-topped solid |
| `Relief` | `lod1MultiSurface` = simple terrain mesh |

LOD1 buildings are computed mechanically from a footprint + height; visually they look like a "cardboard city."

## 4.5 — LOD2 — Differentiated thematic decomposition

LOD2 introduces differentiated shape — proper roof types, recessed entries, distinct walls. Per-feature thematic surfaces (WallSurface, RoofSurface, GroundSurface) are typically populated.

| Feature | Typical LOD2 representation |
|---|---|
| `Building` | `lod2Solid` + WallSurface/RoofSurface/GroundSurface decomposition; the roof has shape (`roofType` codelist) — gabled, hipped, mansard, flat |
| `BuildingPart` | same |
| `Bridge` | `lod2Solid` = differentiated deck + pillars; thematic surfaces |
| `Tunnel` | `lod2Solid` = portal arch shape, interior cavity (HollowSpace at LOD2) |
| `Road` / `Section` / `Intersection` | `lod2MultiSurface` = differentiated road-area surfaces; per-TrafficArea decomposition |
| `Marking` | `lod2MultiSurface` = the polygon at ground level |
| `Hole` | `lod2Solid` = the manhole solid |
| `SolitaryVegetationObject` | `lod2Solid` = generic tree-shape solid (cylinder + cone, typically) |
| `WaterBody` | `lod2Solid` = bathymetric water-body volume |

Per the Beil et al. 2020a streetspace paper, LOD2 with full TrafficArea decomposition is the *recommended* level for vehicle-pedestrian simulation use cases.

## 4.6 — LOD3 — Architectural detail

LOD3 introduces architectural detail — windows, doors, balconies modelled as 3D recesses; per-element typing.

| Feature | Typical LOD3 representation |
|---|---|
| `Building` | `lod3Solid` with detailed boundary; WindowSurface + DoorSurface separately modelled; overhanging features as `OuterCeilingSurface`/`OuterFloorSurface` |
| `BuildingInstallation` | balconies, antennas, dormers, AC units modelled |
| `Bridge` | full structural detail — railings, lighting, articulated supports |
| `CityFurniture` | photogrammetric / drone-captured detail (often via `lod3ImplicitRepresentation`) |
| `SolitaryVegetationObject` | detailed tree mesh with branch detail (rare; usually still implicit-geometry prototype) |

LOD3 datasets are typically captured by drone photogrammetry, mobile-mapping LiDAR, or building-side facade scans. Production cost is one-to-two orders of magnitude higher than LOD2.

## 4.7 — Indoor + outdoor at any LOD (clause 6.4.4 — major change vs 2.0)

Three structural changes vs CityGML 2.0:

1. **LOD4 dropped.** Indoor elements (rooms, doors, hallways, stairs, furniture) are now valid at LOD0–3. A floor plan is LOD0 indoor; a fully-furnished interior is LOD3.
2. **Thematic surfaces no longer LOD-gated.** A Building can have `WallSurface` / `GroundSurface` at LOD0 or LOD1; doors/windows/openings can appear at any LOD. (In CityGML 2.0 these were LOD2/LOD3-only.)
3. **Mixed-LOD models are valid.** A Building's outer shell may be LOD1 while its interior is LOD3, or vice versa. The two views co-exist.

![Floor plan (LOD0) + combined LOD2 indoor/outdoor](_sources/citygml/spec_20_010/_images/figure-013.png)
*Figure 13 — Floor plan representation (LOD0) of a building (left), combined LOD2 indoor + outdoor representation (right).*

## 4.8 — Mixed-LOD authoring rules

A feature MAY carry geometry at multiple LODs simultaneously. Practical rules from clause 6.4.4 + Konde et al. 2018:

- **Each LOD must be self-consistent.** The set of geometries at a single LOD must obey the surface-orientation rule (Part 3.4) and the coherent-modelling invariant (Part 3.6) within that LOD.
- **Different LODs need NOT match.** A LOD0 footprint may have a different polygon than the projection of the LOD2 solid's ground surface (e.g. LOD0 from cadastral records, LOD2 from photogrammetry).
- **Cross-LOD references are allowed.** A LOD2 RoofSurface can reference its `lod3MultiSurface` representation when the same surface has both detail levels.
- **TerrainIntersectionCurve is per-LOD.** A Building has potentially up to four TICs (one per LOD).
- **Storey aggregation is LOD-agnostic.** A `Storey` aggregates `BuildingRoom`s across LODs — querying "rooms in storey 3" returns rooms regardless of their LOD.

## 4.9 — `IntegerBetween0and3` — the LOD-level type

CityGML uses the basic type `IntegerBetween0and3` (clause 8.2.2.7) for explicit LOD-level fields. Not every per-LOD property is named with the LOD baked-in (`lod0MultiSurface` etc.); some carry an explicit `lod` integer attribute (e.g. `ReliefFeature.lod`). The rule:

| Pattern | Used when |
|---|---|
| Per-LOD-named property (`lod0MultiSurface`, `lod1Solid`, …) | The property is on `AbstractSpace` or `AbstractSpaceBoundary` — the LOD is part of the property name |
| Explicit `lod : IntegerBetween0and3` | The property is on a non-space class — `ReliefFeature`, `AbstractReliefComponent`, `Appearance` (theme/LOD-keyed) |

## 4.10 — UML — Geometry and LOD

![UML — Geometry and LOD Concepts](_sources/citygml/spec_20_010/_images/figure-023.png)
*Figure 23 — UML Geometry and LOD Concepts. Per-LOD properties on `AbstractSpace` and `AbstractSpaceBoundary` enumerate which geometry types are permitted at each LOD.*

![Carport at multiple LODs](_sources/citygml/spec_20_010/_images/figure-020.png)
*Figure 20 — Representation of a carport as `OccupiedSpace` in different LODs. Red boxes are solids; green areas are surfaces. Surface normals (not shown) point outward.*

![Room at multiple LODs](_sources/citygml/spec_20_010/_images/figure-021.png)
*Figure 21 — Representation of a room as `UnoccupiedSpace` in different LODs. Red boxes are solids; green areas are surfaces. Surface normals (not shown) point inward.*

![Building at LOD 0–3](_sources/citygml/spec_20_010/_images/figure-012.png)
*Figure 12 — Representation of the same real-world building in the Levels of Detail 0–3 (also from the spec's clause 6.4.4 lead-in).*

## 4.11 — Application Domain Extensions inherit LOD automatically

Per clause 6.4.4, ADEs that subclass `AbstractSpace` / `AbstractSpaceBoundary` inherit *all four LODs* automatically — the LOD concept is part of the Core module rather than per-thematic-module. An ADE-defined feature class subclassing `AbstractOccupiedSpace` immediately gets `lod0Point`, `lod0MultiSurface`, `lod1Solid`, …, `lod3MultiCurve`, `lod0..3ImplicitRepresentation`, and `pointCloud` for free.

## 4.12 — LOD selection for HD-map exports

A consumer importing CityGML data for an HD-map application typically picks one LOD per feature class:

| Consumer use case | Buildings | Roads / TrafficSpaces / TrafficAreas | CityFurniture | Vegetation | Relief |
|---|---|---|---|---|---|
| **Routing / navigation** | LOD0 footprint | LOD0 centerline / LOD2 surface | LOD0 point | LOD0 point | LOD0 surface |
| **Visualization (web map)** | LOD1 block | LOD2 surface | LOD2 implicit | LOD2 implicit | LOD2 TIN |
| **Driving simulation** | LOD2 differentiated | LOD2/LOD3 differentiated | LOD2 implicit | LOD2 implicit | LOD2 TIN |
| **Energy modelling (Energy ADE)** | LOD2 with thematic surfaces | n/a | n/a | n/a | n/a |
| **HD-map export (Lanelet2 / OpenDRIVE)** | LOD0 footprint or skip | LOD2 with full TrafficArea + Marking decomposition | LOD0 point + class | LOD0 point | LOD2 TIN (for elevation) |

The HD-map use case is the union of routing + driving-simulation requirements: **footprints for context, LOD2 transportation for the navigable model, LOD2 implicit for furniture/vegetation, LOD2 TIN for elevation.**

# 5 — Appearance, Versioning, Dynamizer (clauses 6.5, 6.6)

Three "horizontal" cross-cutting modules that supplement geometry + semantics with **surface properties** (Appearance), **version history** (Versioning), and **time-varying values** (Dynamizer). Each can be combined with any thematic module.

## 5.1 — Appearance (clauses 6.5, 7.3, 8.3)

Appearance is **theme-keyed** — a single feature can carry several appearances, each tagged with a `theme` string. Per-LOD, per-theme. Examples of themes from the spec:

| `theme` value | Use |
|---|---|
| `rgbTexture` | Photorealistic RGB texture (the default visualization theme) |
| `infrared` | Infrared-radiation imagery — used for thermal analysis |
| `noisePollution2030` | Year-tagged noise-pollution simulation result |
| `solarIrradiation` | Solar-irradiation simulation result, often per-LOD |
| `earthquakeStress` | Structural-stress overlay |
| `worn` / `weathered` | Aged-surface variant |
| `summer` / `winter` | Seasonal variants |

Themes are **free-form character strings**, not a controlled vocabulary — applications publish their own theme conventions.

### 5.1.1 — Class hierarchy + properties

| Class | Stereotype | Subclass-of | Key properties |
|---|---|---|---|
| `AbstractAppearance` | `«FeatureType»` | `AbstractFeatureWithLifespan` | base for `Appearance` |
| `Appearance` (`8.3.1.3`) | `«FeatureType»` | `AbstractAppearance` | `theme: CharacterString [0..1]`, `surfaceData: 1..* AbstractSurfaceData` |
| `AbstractSurfaceData` (`8.3.1.1`) | `«FeatureType»` | `AbstractFeature` | `isFront: Boolean [0..1]` — is the texture/material on the front side or back side of the surface |
| `X3DMaterial` (`8.3.1.7`) | `«FeatureType»` | `AbstractSurfaceData` | (full table below) |
| `AbstractTexture` (`8.3.1.2`) | `«FeatureType»` | `AbstractSurfaceData` | `imageURI: URI [1..1]`, `mimeType: MimeTypeValue [0..1]`, `textureType: TextureType [0..1]`, `wrapMode: WrapMode [0..1]`, `borderColor: ColorPlusOpacity [0..1]` |
| `ParameterizedTexture` (`8.3.1.5`) | `«FeatureType»` | `AbstractTexture` | `textureParameterization: 1..* AbstractTextureParameterization` |
| `GeoreferencedTexture` (`8.3.1.4`) | `«FeatureType»` | `AbstractTexture` | `referencePoint: GM_Point [0..1]`, `orientation: TransformationMatrix2×2 [0..1]`, `preferWorldFile: Boolean [0..1]`, `target: URI [0..*]` |
| `AbstractTextureParameterization` (`8.3.5.1`) | `«DataType»` | (none) | base for `TexCoordList` and `TexCoordGen` |
| `TexCoordList` (`8.3.5.9`) | `«DataType»` | `AbstractTextureParameterization` | `ring: 1..* URI` (refs to `LinearRing`s), `textureCoordinates: 1..* DoubleList` (per-ring `(u, v)` pairs) |
| `TexCoordGen` (`8.3.5.8`) | `«DataType»` | `AbstractTextureParameterization` | `worldToTexture: TransformationMatrix3×4 [1..1]`, `crs: SC_CRS [0..1]` |
| `TextureAssociation` (`8.3.1.6`) | `«ObjectType»` | (none) | `target: URI [1..1]` — points to the surface geometry the texture is bound to |

### 5.1.2 — `X3DMaterial` properties (clause 8.3.1.7)

A non-textured material based on the X3D / COLLADA material model:

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `target` | `URI` | `[0..*]` | URIs of surface geometry objects this material applies to |
| `ambientIntensity` | `DoubleBetween0and1` | `[0..1]` | minimum % of `diffuseColor` visible regardless of light sources |
| `diffuseColor` | `Color` (3 doubles in [0,1]) | `[0..1]` | color of light diffusely reflected by the surface |
| `emissiveColor` | `Color` | `[0..1]` | color of light emitted by the surface |
| `specularColor` | `Color` | `[0..1]` | color of light directly reflected (specular highlight color) |
| `shininess` | `DoubleBetween0and1` | `[0..1]` | sharpness of specular highlight (higher = sharper) |
| `transparency` | `DoubleBetween0and1` | `[0..1]` | 0 = opaque, 1 = fully transparent |
| `isSmooth` | `Boolean` | `[0..1]` | `true` = Gouraud shading using vertex normals; `false` = flat shading per surface patch |
| (inherited) `isFront` | `Boolean` | `[0..1]` | front vs back side application |

### 5.1.3 — `AbstractTexture` properties (clause 8.3.1.2)

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `imageURI` | `URI` | `[1..1]` | URI of the external image data file |
| `mimeType` | `MimeTypeValue` | `[0..1]` | MIME type of the image (`image/png`, `image/jpeg`, `image/tiff`, `image/x-jp2`, …) |
| `textureType` | `TextureType` (enum) | `[0..1]` | `specific` / `typical` / `unknown` |
| `wrapMode` | `WrapMode` (enum) | `[0..1]` | `none` / `wrap` / `mirror` / `clamp` / `border` |
| `borderColor` | `ColorPlusOpacity` (3 or 4 doubles in [0,1]) | `[0..1]` | fallback color for surface area not covered by the texture (only when `wrapMode = border`) |
| (inherited) `isFront` | `Boolean` | `[0..1]` | |

### 5.1.4 — Texture parameterization

A `ParameterizedTexture` requires per-vertex `(u, v)` coordinates to map the image onto the surface. Two parameterization styles:

| Style | Class | Use |
|---|---|---|
| Per-ring `(u, v)` list | `TexCoordList` | Authored `(u, v)` per LinearRing — most common; matches the OBJ / glTF authoring convention |
| World-to-texture transform | `TexCoordGen` | A 3×4 matrix maps world-CRS coordinates to texture coordinates — used when the texture is procedurally derived |

Each `TexCoordList` carries `ring: 1..* URI` (references to `<gml:LinearRing>` elements within the geometry it parameterizes) plus `textureCoordinates: 1..* DoubleList` (one list per referenced ring; flat array of `u1 v1 u2 v2 …`).

### 5.1.5 — `GeoreferencedTexture` properties (clause 8.3.1.4)

A planimetric-projected texture — typically an aerial orthophoto draped on terrain. Wears its own georeference:

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `referencePoint` | `GM_Point` | `[0..1]` | the world-CRS center of the upper-left pixel |
| `orientation` | `TransformationMatrix2×2` | `[0..1]` | 2×2 rotation + scaling matrix (image-pixel ↔ world-CRS axes) |
| `preferWorldFile` | `Boolean` | `[0..1]` | `true` = use accompanying `.tfw` / `.jgw` world file over inline `referencePoint` + `orientation` |
| `target` | `URI` | `[0..*]` | surfaces this texture drapes onto |

The texture is effectively a raster overlay aligned to a planimetric CRS — viewers fetch the image, place it at `referencePoint`, rotate/scale per `orientation`, and drape it on whatever target surfaces lie underneath.

### 5.1.6 — `Color` and `ColorPlusOpacity` basic types

| Basic type | Definition | Constraint |
|---|---|---|
| `Color` (`8.3.2.1`) | List of three doubles in `[0, 1]` — RGB | `list->size() = 3` |
| `ColorPlusOpacity` (`8.3.2.2`) | List of three OR four doubles in `[0, 1]` — RGB or RGBA | `list->size() = 3 or list->size() = 4` |

Opacity 0 = fully transparent; 1 = fully opaque. CityGML's color model is **linear** in [0,1] — sRGB gamma is applied at render time, not in the data.

### 5.1.7 — `TextureType` enumeration (`8.3.6.1`)

| Value | Meaning |
|---|---|
| `specific` | Texture is bound to one specific surface (e.g. a building's south facade has its own photo) |
| `typical` | Texture is characteristic of a class — reusable across multiple instances (e.g. a generic asphalt texture) |
| `unknown` | Texture type is not specified |

### 5.1.8 — `WrapMode` enumeration (`8.3.6.2`)

Aligned with COLLADA / X3D wrap modes:

| Value | Meaning |
|---|---|
| `none` | Texture is applied "as is"; uncovered surface is fully transparent |
| `wrap` | Texture is repeated (tiled) until the surface is fully covered |
| `mirror` | Texture is repeated and mirrored at each tile boundary |
| `clamp` | Texture is stretched to the edges of the surface |
| `border` | Texture is applied "as is"; uncovered surface is filled with `borderColor` |

### 5.1.9 — UML

![UML — Appearance model](_sources/citygml/spec_20_010/_images/figure-027.png)
*Figure 27 — UML diagram of CityGML's Appearance model.*

![ADE classes of the Appearance module](_sources/citygml/spec_20_010/_images/figure-028.png)
*Figure 28 — ADE classes of the CityGML Appearance Module.*

## 5.2 — Versioning (clauses 6.6.1, 7.13, 8.13)

**New in 3.0** — adds explicit multi-version + history support beyond per-feature bitemporal time stamps. Workflow analogous to git: branches, transactions, merges.

### 5.2.1 — `Version` class (clause 8.13.1.1)

A named state of the city model — references the set of feature versions that belong to it.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `versionMember` | reference to `AbstractFeatureWithLifespan` | `[1..*]` | All feature versions that are part of this city model version |
| `tag` | `CharacterString` | `[0..*]` | Free-form tags for the version (e.g. `release-2025-Q1`, `pre-renovation`, `post-construction`) |
| (inherited) `name`, `description`, `creationDate`, `terminationDate`, `validFrom`, `validTo` | various | inherited | Standard feature metadata |

### 5.2.2 — `VersionTransition` class (clause 8.13.1.2)

A directed link between two `Version`s — describes the change.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `from` | reference to `Version` | `[0..1]` | Predecessor version |
| `to` | reference to `Version` | `[0..1]` | Successor version |
| `transaction` | `Transaction` (data type) | `[1..*]` | All transactions effecting this transition |
| `type` | `TransitionTypeValue` (enum) | `[0..1]` | `planned` / `realized` / `historicalSuccession` / `fork` / `merge` |
| `reason` | `CharacterString` | `[0..1]` | Why the transition was carried out |
| `clonePredecessor` | `Boolean` | `[1..1]` | If `true`, the successor version's member set is derived from the predecessor's by applying the listed transactions; if `false`, the successor explicitly enumerates its members |

### 5.2.3 — `Transaction` data type (clause 8.13.5.3)

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `type` | `TransactionTypeValue` (enum) | `[1..1]` | `insert` / `delete` / `replace` |
| `oldFeature` | reference to `AbstractFeatureWithLifespan` | `[0..1]` | The feature version *before* the transaction (empty for `insert`) |
| `newFeature` | reference to `AbstractFeatureWithLifespan` | `[0..1]` | The feature version *after* the transaction (empty for `delete`) |

### 5.2.4 — `TransactionTypeValue` enumeration (`8.13.6.1`)

| Value | Meaning |
|---|---|
| `insert` | A new feature was created (`oldFeature` is empty; `newFeature` carries the new instance) |
| `delete` | A feature ceases to exist (`oldFeature` carries the dropped instance; `newFeature` is empty) |
| `replace` | A feature is replaced by a new version (both `oldFeature` and `newFeature` populated) |

### 5.2.5 — `TransitionTypeValue` enumeration (`8.13.6.2`)

The standard defines exactly **5 values** — diverging in topology meaning:

| Value | Meaning |
|---|---|
| `planned` | Successor represents a *planned* future state — used for proposed plans, design alternatives, simulations |
| `realized` | Predecessor was the chosen plan from a set of alternative `planned` versions |
| `historicalSuccession` | Successor reflects a real historical update; SHALL be used for at most ONE transition outgoing from a version (single-line history) |
| `fork` | Successor is one of multiple alternatives — used when different teams update different parts, or simulation runs branch |
| `merge` | Successor converges multiple predecessors back into a common version |

The semantics align with version-control branching:

- `historicalSuccession` ≈ git's main branch (one linear-history line)
- `fork` ≈ git branch
- `merge` ≈ git merge
- `planned` / `realized` ≈ git "feature branch" + "merge into main" pattern, but with planning semantics

### 5.2.6 — Versioning workflow examples

Two design pattern examples from clause 6.6.1:

**Pattern A — single-history, multiple snapshots:**

```
Version v1 (tag: 2024-Q4)  → VersionTransition (type=historicalSuccession) → Version v2 (tag: 2025-Q1)
                                          ↓
                     Transactions:  insert(Building bldg-N1)
                                    replace(Building bldg-12345-v1 → bldg-12345-v2)
                                    delete(CityFurniture bench-23)
```

**Pattern B — planned/realized branching:**

```
Version v_current
       ├── VersionTransition (type=planned, reason="proposal-A") → Version v_proposalA
       ├── VersionTransition (type=planned, reason="proposal-B") → Version v_proposalB
       └── VersionTransition (type=planned, reason="proposal-C") → Version v_proposalC
                                                                          ↓
                                          (chosen) → VersionTransition (type=realized) → v_proposalC

After construction:
v_proposalC → VersionTransition (type=historicalSuccession) → v_after_construction
```

### 5.2.7 — Web Feature Service compatibility

Per clause 6.6.1, the Versioning module supports **branching** — multiple histories or multiple interpretations of the past — analogous to git branches. Versioning + Transitions are themselves *features*, so all versioning queries can be served via the standard OGC Web Feature Service (Vretanos 2010, OGC 09-025r2) — **no WFS extension is required** to manage versioned city models.

### 5.2.8 — UML

![UML — Versioning model](_sources/citygml/spec_20_010/_images/figure-053.png)
*Figure 53 — UML diagram of the Versioning Model.*

## 5.3 — Dynamizer (clauses 6.6.2, 7.6, 8.6)

**New in 3.0** — handles *high-frequency* property variation (sensor-driven; smart-meter readings; simulation outputs; sensor IoT integration). Allows time-varying data to be injected into otherwise-static city models without forcing every consumer to support time-series.

### 5.3.1 — `Dynamizer` class (clause 8.6.1.4)

A `Dynamizer` is a feature that *binds* a time-series of values to a target attribute on a target feature. The Dynamizer is a child of the target feature (per the Core's `cityObject.dynamizer` association — every `AbstractCityObject` may have 0..* Dynamizers).

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `attributeRef` | `CharacterString` | `[1..1]` | XPath or JSON-pointer expression identifying the *attribute* on the parent feature whose value the Dynamizer overrides |
| `startTime` | `TM_Position` (DateTime) | `[0..1]` | Beginning of the time span the Dynamizer overrides |
| `endTime` | `TM_Position` | `[0..1]` | End of the time span the Dynamizer overrides |
| `dynamicData` | `AbstractTimeseries` | `[0..1]` | The time-series data — inline or referencing an external file |
| `sensorConnection` | `SensorConnection` (data type) | `[0..1]` | Alternative — fetch data from a sensor service rather than supply inline |

Either `dynamicData` or `sensorConnection` is populated (not both — they're alternatives).

### 5.3.2 — `AbstractTimeseries` (clause 8.6.1.2)

Base for all time-series:

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `firstTimestamp` | `TM_Position` | `[0..1]` | Beginning of the time-series |
| `lastTimestamp` | `TM_Position` | `[0..1]` | End of the time-series |

### 5.3.3 — Time-series flavors (clause 8.6.1)

| Class | Subclass-of | Use |
|---|---|---|
| `AbstractAtomicTimeseries` (`8.6.1.1`) | `AbstractTimeseries` | Single contiguous time interval; abstract base for the three concrete atomic types |
| `GenericTimeseries` (`8.6.1.5`) | `AbstractAtomicTimeseries` | **Inline** time-value-pair list |
| `StandardFileTimeseries` (`8.6.1.6`) | `AbstractAtomicTimeseries` | External file in a standard format (OGC TimeseriesML, OGC Observations & Measurements) |
| `TabulatedFileTimeseries` (`8.6.1.7`) | `AbstractAtomicTimeseries` | External CSV / Excel / spreadsheet file |
| `CompositeTimeseries` (`8.6.1.3`) | `AbstractTimeseries` | Recursive aggregation of atomic + composite time-series with non-overlapping intervals |

### 5.3.4 — `AbstractAtomicTimeseries` (clause 8.6.1.1)

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `observationProperty` | `CharacterString` | `[1..1]` | The phenomenon being observed (e.g. `airTemperature`, `noLevel`, `co2Concentration`, `vehicleCount`, `electricityConsumption`) |
| `uom` | `CharacterString` | `[0..1]` | Unit of measurement (e.g. `degC`, `dB`, `ppm`, `count`, `kWh`) |

### 5.3.5 — `GenericTimeseries` (clause 8.6.1.5)

Inline list of `(time, value)` pairs.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `valueType` | `TimeseriesTypeValue` (enum) | `[1..1]` | Type of all values in the series |
| `timeValuePair` | `TimeValuePair` (data type) | `[1..*]` | The actual `(timestamp, value)` pairs |

`TimeseriesTypeValue` enumeration (`8.6.6.1`) — the value type can be:

| Value | Carried by `TimeValuePair` field |
|---|---|
| `integer` | `intValue: Integer` |
| `double` | `doubleValue: Real` |
| `string` | `stringValue: CharacterString` |
| `bool` | `boolValue: Boolean` |
| `uri` | `uriValue: URI` |
| `geometry` | `geometryValue: GM_Object` (the dynamic value is a geometry — moving objects, deforming features) |
| `implicitGeometry` | `implicitGeometryValue: ImplicitGeometry` |
| `appearance` | `appearanceValue: AbstractAppearance` (texture changes over time — e.g. seasonal changes) |

The OCL constraint on `GenericTimeseries.dataTypeOfValue` ensures every `TimeValuePair` has exactly the value field matching `valueType` populated.

### 5.3.6 — `TimeValuePair` data type (`8.6.5.10`)

| Attribute | Type | Multiplicity |
|---|---|---|
| `timestamp` | `TM_Position` | `[1..1]` |
| `intValue`, `doubleValue`, `stringValue`, `boolValue`, `uriValue`, `geometryValue`, `implicitGeometryValue`, `appearanceValue` | various | each `[0..1]` (exactly one is populated, gated by parent's `valueType`) |

### 5.3.7 — `StandardFileTimeseries` (clause 8.6.1.6)

External file in a standard format. The data type of the data has to be specified within the external file (CityGML doesn't infer it).

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `fileLocation` | `URI` | `[1..1]` | URI of the external file |
| `fileType` | `StandardFileTypeValue` (codelist) | `[1..1]` | Format identifier (`OGC_TimeseriesML`, `OGC_OandM`, etc. — open codelist) |
| `mimeType` | `MimeTypeValue` | `[0..1]` | MIME type |

### 5.3.8 — `TabulatedFileTimeseries` (clause 8.6.1.7)

External CSV / Excel / spreadsheet — extensive parsing config:

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `fileLocation` | `URI` | `[1..1]` | URI of the file |
| `fileType` | `TabulatedFileTypeValue` (codelist) | `[1..1]` | `CSV`, `XLSX`, `googleSheets`, … (open codelist) |
| `mimeType` | `MimeTypeValue` | `[0..1]` | MIME type |
| `valueType` | `TimeseriesTypeValue` (enum) | `[1..1]` | Type of values |
| `fieldSeparator` | `CharacterString` | `[1..1]` | Column separator (e.g. `,`, `\t`, `;`) |
| `decimalSymbol` | `Character` | `[0..1]` | `.` or `,` (region-specific decimal point) |
| `numberOfHeaderLines` | `Integer` | `[0..1]` | How many lines at the start of the file are headers |
| `timeColumnName` / `timeColumnNo` | `CharacterString` / `Integer` | each `[0..1]` | Column carrying the timestamp (one of the two MUST be set) |
| `valueColumnName` / `valueColumnNo` | `CharacterString` / `Integer` | each `[0..1]` | Column carrying the value (one of the two MUST be set) |
| `idColumnName` / `idColumnNo` | `CharacterString` / `Integer` | each `[0..1]` | Optional ID column (when the file has multiple datastreams interleaved) |
| `idValue` | `CharacterString` | `[0..1]` | The ID value to filter for (selects a subset of rows) |

OCL constraint: the two-of-three rule for time/value column names AND the requirement to pair `idValue` with `idColumnNo`/`idColumnName`.

### 5.3.9 — `SensorConnection` data type (clause 8.6.5.8)

Alternative to inline / file time-series — fetch data from a live sensor API.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `connectionType` | `SensorConnectionTypeValue` (codelist) | `[1..1]` | API type — `OGC_SensorThingsAPI`, `OGC_SOS`, `MQTT`, custom |
| `baseURL` | `URI` | `[0..1]` | Base URL of the API |
| `datastreamID` | `CharacterString` | `[0..1]` | Datastream identifier for the API |
| `linkToObservation` | (per spec, see clause 8.6.5.8 for full attribute list) | varies | Direct query string to retrieve observations |
| `authType` | `AuthenticationTypeValue` (codelist) | `[0..1]` | Authentication mechanism — `none`, `apiKey`, `oauth`, `basic`, custom |
| `sensorLocation` | reference to `AbstractCityObject` | `[0..1]` | The city object where the sensor is physically located (e.g. a CityFurniture lamp post that mounts a sensor) |

### 5.3.10 — Codelists (all open, all clause 8.6.4)

| Codelist | Examples (recommended SIG3D values) |
|---|---|
| `AuthenticationTypeValue` | `none`, `apiKey`, `oauth2`, `basic`, `digest`, `bearer`, `certificate` |
| `SensorConnectionTypeValue` | `OGC_SensorThingsAPI`, `OGC_SOS`, `OGC_SOS_v2`, `MQTT`, `MQTT_SparkplugB`, `proprietary`, `REST_JSON` |
| `StandardFileTypeValue` | `OGC_TimeseriesML`, `OGC_OandM_v2`, `WaterML2`, `proprietary` |
| `TabulatedFileTypeValue` | `CSV`, `TSV`, `XLSX`, `googleSheets`, `ODS` (LibreOffice) |
| `MimeTypeValue` (Core) | `text/csv`, `application/vnd.ms-excel`, `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, `application/json`, … |

### 5.3.11 — Use cases for HD-map applications

Per Beil et al. 2020a + the Road2CityGML3 guideline (section 6.5):

| Use case | Target attribute | Time-series source |
|---|---|---|
| Traffic-light state | `Intersection.signalState` (ADE-defined) | `MQTT` real-time push from a smart-traffic-controller |
| Induction-loop occupancy | `TrafficSpace.occupancy` | `OGC_SensorThingsAPI` from the loop's IoT gateway |
| Dynamic speed limit | `Marking.attributeRef='speedLimit'` (on a digital speed-limit sign) | `proprietary` REST API from the variable-message-sign system |
| Per-lane congestion level | `TrafficSpace.occupancy` (Occupancy data type, count / interval) | tabulated CSV from a traffic-simulation export |
| Air-quality variation | `LandUse.attributeRef='AQI'` | `OGC_SOS` from city sensor network |
| Tunnel ventilation status | `HollowSpace.attributeRef='ventilation'` | `MQTT` from BMS |

### 5.3.12 — UML

![Dynamizers link timeseries data to city objects](_sources/citygml/spec_20_010/_images/figure-016.png)
*Figure 16 — Dynamizers link timeseries data coming from different sources to specific properties of individual city objects.*

![UML — Dynamizer model](_sources/citygml/spec_20_010/_images/figure-034.png)
*Figure 34 — UML diagram of the Dynamizer Model.*

# 6 — Core module data dictionary (clauses 7.2, 8.2)

The Core module defines the abstract feature types, the space hierarchy, the `CityModel` container, and the basic data types used by every other module. Every CityGML implementation MUST support Core. Core is conformance class A.2 (`/req/req-class-core`).

## 6.1 — Abstract feature hierarchy (clause 8.2.1)

The full `AbstractFeature` chain. Every concrete CityGML feature inherits from these in order:

```
AnyFeature  (ISO 19109:2015)
  └── AbstractFeature                  (8.2.1.4)  +featureID, identifier, name, description
        └── AbstractFeatureWithLifespan (8.2.1.5)  +creationDate, terminationDate, validFrom, validTo
              ├── AbstractAppearance   (8.2.1.1)
              ├── AbstractVersion      (8.2.1.14)  → Versioning::Version
              ├── AbstractVersionTransition (8.2.1.15)  → Versioning::VersionTransition
              ├── CityModel            (8.2.1.17)  the top-level container
              └── AbstractCityObject   (8.2.1.2)   +relatedTo, externalReference, generalizesTo, appearance, genericAttribute, dynamizer, relativeToTerrain, relativeToWater
                    ├── AbstractDynamizer (8.2.1.3)  → Dynamizer::Dynamizer
                    ├── Address           (8.2.1.16) +xalAddress, multiPoint
                    ├── AbstractSpace     (8.2.1.10) +per-LOD geometry, +boundary, +area, +volume, +spaceType
                    │     ├── AbstractPhysicalSpace  (8.2.1.8)  +per-LOD TIC, +pointCloud
                    │     │     ├── AbstractOccupiedSpace   (8.2.1.7)  +lod1/2/3 ImplicitRepresentation
                    │     │     │     └── (Building, Bridge, Tunnel, CityFurniture, SolitaryVegetationObject, WaterBody, …)
                    │     │     └── AbstractUnoccupiedSpace (8.2.1.13)
                    │     │           └── (BuildingRoom, BridgeRoom, HollowSpace, TrafficSpace, AuxiliaryTrafficSpace, ClearanceSpace, …)
                    │     └── AbstractLogicalSpace  (8.2.1.6)
                    │           └── (Road, Track, Section, Intersection, Square, Railway, Waterway, ReliefFeature, CityObjectGroup, PlantCover, …)
                    └── AbstractSpaceBoundary  (8.2.1.11)
                          ├── AbstractThematicSurface  (8.2.1.12)  +per-LOD MultiSurface, +area
                          │     └── (WallSurface, RoofSurface, GroundSurface, TrafficArea, Marking, LandUse, …)
                          └── ClosureSurface           (8.2.1.19)
```

Note **`AbstractPointCloud`** (`8.2.1.9`) sits as a direct subclass of `AbstractFeature` (NOT under `AbstractCityObject`) — point clouds are themselves features but they are *not* city objects (they don't carry `relatedTo`, `externalReference`, etc.). They are referenced *from* `AbstractPhysicalSpace.pointCloud` and `AbstractThematicSurface.pointCloud`.

## 6.2 — `AbstractFeature` (clause 8.2.1.4)

Root of the CityGML class tree under `AnyFeature`.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `featureID` | `ID` | `[1..1]` | Unique identifier within the instance document |
| `identifier` | `ScopedName` | `[0..1]` | Globally-unique identifier (UUID, organization-issued) |
| `name` | `GenericName` | `[0..*]` | Multiple names allowed (e.g. an Intersection has one name per Road it belongs to) |
| `description` | `CharacterString` | `[0..1]` | Free-text description |
| `adeOfAbstractFeature` | `ADEOfAbstractFeature` | `[0..*]` | ADE hook |
| (in GML encoding) `boundedBy` | `gml:Envelope` | `[0..1]` | auto-computed bounding envelope |

## 6.3 — `AbstractFeatureWithLifespan` (clause 8.2.1.5)

Adds bitemporal lifecycle stamps. Direct parents of all "real" CityGML features.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `creationDate` | `DateTime` | `[0..1]` | Date the feature was added to the dataset (database time) |
| `terminationDate` | `DateTime` | `[0..1]` | Date the feature was removed from the dataset |
| `validFrom` | `DateTime` | `[0..1]` | Date the feature started to exist in the **real world** |
| `validTo` | `DateTime` | `[0..1]` | Date the feature ended to exist in the **real world** |
| `adeOfAbstractFeatureWithLifespan` | `ADEOfAbstractFeatureWithLifespan` | `[0..*]` | ADE hook |

## 6.4 — `AbstractCityObject` (clause 8.2.1.2)

The base for every CityGML thematic feature class. Adds the city-object semantics shared by every concrete feature.

### Associations

| Role | Target | Multiplicity | Definition |
|---|---|---|---|
| `appearance` | `AbstractAppearance` | `[1..*]` | Per-feature appearances (per theme) |
| `genericAttribute` | `AbstractGenericAttribute` | `[1..*]` | Per-feature generic typed attributes (Generics module) |
| `generalizesTo` | `AbstractCityObject` | `[1..*]` | Points to a generalized representation of the same real-world object at a coarser LOD |
| `externalReference` | `ExternalReference` (data type) | `[1..*]` | Links to records in external information systems (cadastres, BIM, OWL ontologies) |
| `relatedTo` | `AbstractCityObject` | `[1..*]` | Generic semantic relation to another city object — typed via `CityObjectRelation` in the encoding |
| `dynamizer` | `AbstractDynamizer` | `[1..*]` | Time-series overrides for static attribute values (Dynamizer module) |

### Attributes

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `relativeToTerrain` | `RelativeToTerrain` (enum) | `[0..1]` | Vertical position relative to terrain — see 6.10 |
| `relativeToWater` | `RelativeToWater` (enum) | `[0..1]` | Vertical position relative to water — see 6.10 |
| `adeOfAbstractCityObject` | `ADEOfAbstractCityObject` | `[0..*]` | ADE hook |

### Encoding pattern for `relatedTo` + `CityObjectRelation`

The conceptual model declares `AbstractCityObject.relatedTo : AbstractCityObject [1..*]` directly — but the **GML encoding wraps the relation in a typed `CityObjectRelation` object** (clause 8.2.1.18) to carry the `relationType`. Pattern:

```xml
<core:relatedTo>
  <core:CityObjectRelation>
    <core:relationType codeSpace="https://www.sig3d.org/codelists/standard/CityObjectRelationType">equal</core:relationType>
    <core:relatedTo xlink:href="#id_other_object"/>
  </core:CityObjectRelation>
</core:relatedTo>
```

## 6.5 — `CityModel` (clause 8.2.1.17)

The top-level container — the root element of every CityGML dataset. It is itself a feature (subclass of `AbstractFeatureWithLifespan`).

| Property | Type | Multiplicity | Definition |
|---|---|---|---|
| `cityModelMember` | `CityModelMember` (union) | `[1..*]` | All objects belonging to the city model |
| `engineeringCRS` | `EngineeringCRS` | `[0..1]` | Local engineering CRS supplied inline (alternative to a referenced EPSG CRS) |
| `adeOfCityModel` | `ADEOfCityModel` | `[0..*]` | ADE hook |
| (inherited) `featureID`, `identifier`, `name`, `description`, `creationDate`, `terminationDate`, `validFrom`, `validTo`, `boundedBy` | various | inherited | |

`CityModelMember` (`8.2.3.1`) is a **union** — every concrete top-level feature class participates as a possible member type:

| Union member | Target type | Use |
|---|---|---|
| `cityObjectMember` | `AbstractCityObject` | Concrete city objects (Buildings, Roads, …) |
| `appearanceMember` | `AbstractAppearance` | Top-level appearances |
| `versionMember` | `AbstractVersion` | Versioning module's Version objects |
| `versionTransitionMember` | `AbstractVersionTransition` | Versioning module's VersionTransition objects |
| `featureMember` | `AbstractFeature` | Generic feature members (per ISO 19109 `AnyFeature`) — for ADE-defined classes that don't inherit from `AbstractCityObject` |

![UML — City Models and City Objects](_sources/citygml/spec_20_010/_images/figure-019.png)
*Figure 19 — UML City Models and City Objects.*

![UML — CityGML Core module](_sources/citygml/spec_20_010/_images/figure-024.png)
*Figure 24 — UML diagram of CityGML's Core module.*

![Codelists, basic types, enumerations of Core](_sources/citygml/spec_20_010/_images/figure-026.png)
*Figure 26 — Basic Types, Enumerations, and Codelists from the CityGML Core module.*

## 6.6 — `AbstractSpace` properties (clause 8.2.1.10)

`AbstractSpace` declares the per-LOD geometry properties shared by every space. The full property set:

### Per-LOD geometry associations

| Role | Target | Multiplicity | LOD |
|---|---|---|---|
| `lod0Point` | `GM_Point` | `[0..1]` | 0 |
| `lod0MultiCurve` | `GM_MultiCurve` | `[0..1]` | 0 |
| `lod0MultiSurface` | `GM_MultiSurface` | `[0..1]` | 0 |
| `lod1Solid` | `GM_Solid` | `[0..1]` | 1 |
| `lod2Solid` | `GM_Solid` | `[0..1]` | 2 |
| `lod2MultiCurve` | `GM_MultiCurve` | `[0..1]` | 2 |
| `lod2MultiSurface` | `GM_MultiSurface` | `[0..1]` | 2 |
| `lod3Solid` | `GM_Solid` | `[0..1]` | 3 |
| `lod3MultiCurve` | `GM_MultiCurve` | `[0..1]` | 3 |
| `lod3MultiSurface` | `GM_MultiSurface` | `[0..1]` | 3 |
| `boundary` | `AbstractSpaceBoundary` | `[1..*]` | (per-LOD via the boundary's own LOD properties) |

> **Important:** `AbstractSpace` does NOT have a `lod1MultiSurface` or `lod1MultiCurve` — only `lod1Solid` at LOD1. (In contrast, `AbstractThematicSurface` does have `lod1MultiSurface` — see 6.7.)

### Attributes

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `area` | `QualifiedArea` (data type) | `[0..*]` | Per-feature qualified area measurements (gross / net / usable / …) |
| `volume` | `QualifiedVolume` (data type) | `[0..*]` | Per-feature qualified volume measurements |
| `spaceType` | `SpaceType` (enum) | `[0..1]` | Closure-property classification — `closed` / `open` / `semiOpen` |
| `adeOfAbstractSpace` | `ADEOfAbstractSpace` | `[0..*]` | ADE hook |

## 6.7 — `AbstractPhysicalSpace`, `AbstractOccupiedSpace`, `AbstractUnoccupiedSpace` (clauses 8.2.1.6 – 8.2.1.13)

`AbstractPhysicalSpace` adds per-LOD Terrain Intersection Curves and the point-cloud association:

| Role | Target | Multiplicity | Definition |
|---|---|---|---|
| `lod1TerrainIntersectionCurve` | `GM_MultiCurve` | `[0..1]` | TIC at LOD1 |
| `lod2TerrainIntersectionCurve` | `GM_MultiCurve` | `[0..1]` | TIC at LOD2 |
| `lod3TerrainIntersectionCurve` | `GM_MultiCurve` | `[0..1]` | TIC at LOD3 |
| `pointCloud` | `AbstractPointCloud` | `[0..1]` | Point-cloud representation of the physical space |

`AbstractOccupiedSpace` adds **implicit-geometry per-LOD representations** (LOD1, 2, 3 — note: NOT LOD0):

| Role | Target | Multiplicity | Definition |
|---|---|---|---|
| `lod1ImplicitRepresentation` | `ImplicitGeometry` | `[0..1]` | Implicit (prototype-instance) geometry at LOD1 |
| `lod2ImplicitRepresentation` | `ImplicitGeometry` | `[0..1]` | LOD2 |
| `lod3ImplicitRepresentation` | `ImplicitGeometry` | `[0..1]` | LOD3 |

`AbstractUnoccupiedSpace` adds nothing of its own (just an `adeOfAbstractUnoccupiedSpace` hook) — the distinction with `AbstractOccupiedSpace` is purely structural (no implicit-geometry, since unoccupied spaces are typically uniquely-shaped cavities rather than re-usable prototypes).

`AbstractLogicalSpace` adds nothing — purely a marker class.

## 6.8 — `AbstractSpaceBoundary` and `AbstractThematicSurface`

`AbstractSpaceBoundary` (`8.2.1.11`) declares only `adeOfAbstractSpaceBoundary` — it's purely a marker.

`AbstractThematicSurface` (`8.2.1.12`) is the base for every typed boundary surface and adds the per-LOD MultiSurface properties:

| Role | Target | Multiplicity | LOD |
|---|---|---|---|
| `lod0MultiSurface` | `GM_MultiSurface` | `[0..1]` | 0 |
| `lod0MultiCurve` | `GM_MultiCurve` | `[0..1]` | 0 |
| `lod1MultiSurface` | `GM_MultiSurface` | `[0..1]` | 1 |
| `lod2MultiSurface` | `GM_MultiSurface` | `[0..1]` | 2 |
| `lod3MultiSurface` | `GM_MultiSurface` | `[0..1]` | 3 |
| `pointCloud` | `AbstractPointCloud` | `[0..1]` | (per LOD via the point cloud's metadata) |

| Attribute | Type | Multiplicity |
|---|---|---|
| `area` | `QualifiedArea` | `[0..*]` |
| `adeOfAbstractThematicSurface` | `ADEOfAbstractThematicSurface` | `[0..*]` |

> **Important:** `AbstractThematicSurface` has `lod1MultiSurface` (which `AbstractSpace` does not). It does NOT have `lod2MultiCurve` / `lod3MultiCurve` (which `AbstractSpace` does). The asymmetry reflects: spaces can carry curves at LOD2/3 (e.g. centerlines); surfaces are typically rendered as full surfaces rather than curves above LOD0.

## 6.9 — `ImplicitGeometry` (clause 8.2.1.20)

A reusable prototype geometry. Stereotype `«ObjectType»` — it's not a feature (no lifespan, no city-object semantics).

| Property | Type | Multiplicity | Definition |
|---|---|---|---|
| `objectID` | `ID` | `[1..1]` | Unique identifier (independent of the parent feature's `featureID`) |
| `transformationMatrix` | `TransformationMatrix4×4` | `[1..1]` | 4×4 row-major affine — translation + rotation + scaling |
| `referencePoint` | `GM_Point` | `[1..1]` | World-CRS anchor point — local-CRS origin maps to this point |
| `relativeGeometry` | `GM_Object` | `[0..1]` | Inline ISO 19107 geometry in the prototype's local CRS |
| `libraryObject` | `URI` | `[0..1]` | External 3D-model file URI (X3D, glTF, OBJ, COLLADA) — alternative to `relativeGeometry` |
| `mimeType` | `MimeTypeValue` | `[0..1]` | MIME type of `libraryObject` |
| `appearance` | `AbstractAppearance` | `[1..*]` | Per-prototype appearances (material, texture) |

The `ImplicitGeometry` object is referenced by features via per-LOD `lod{0..3}ImplicitRepresentation` properties on `AbstractOccupiedSpace` (Part 2.3).

## 6.10 — Enumerations (clause 8.2.6)

Three closed enumerations defined in Core:

### `RelativeToTerrain` (`8.2.6.1`)

5 values describing vertical position relative to the surrounding terrain:

| Value | Definition |
|---|---|
| `entirelyAboveTerrain` | The city object is located entirely above the terrain |
| `substantiallyAboveTerrain` | For the most part above the terrain |
| `substantiallyAboveAndBelowTerrain` | Half above, half below the terrain |
| `substantiallyBelowTerrain` | For the most part below the terrain |
| `entirelyBelowTerrain` | Entirely below the terrain |

### `RelativeToWater` (`8.2.6.2`)

6 values:

| Value | Definition |
|---|---|
| `entirelyAboveWaterSurface` | Entirely above the water surface |
| `substantiallyAboveWaterSurface` | Mostly above the water surface |
| `substantiallyAboveAndBelowWaterSurface` | Half above, half below |
| `substantiallyBelowWaterSurface` | Mostly below |
| `entirelyBelowWaterSurface` | Entirely below |
| `temporarilyAboveAndBelowWaterSurface` | Position varies with water level (e.g. tidal zone) |

### `SpaceType` (`8.2.6.3`)

3 values describing closure properties of a Space:

| Value | Definition |
|---|---|
| `closed` | Space has boundaries at the bottom, top, and on all sides (e.g. a sealed room) |
| `open` | Space has at most a boundary at the bottom (e.g. an open courtyard) |
| `semiOpen` | Space has a boundary at the bottom AND on at least one side (e.g. a covered porch with three walls) |

## 6.11 — Basic types (clause 8.2.2)

11 basic types declared in Core:

| Type | Definition | Constraint |
|---|---|---|
| `Code` (`8.2.2.1`) | Code-list value: a `String` term/keyword/name + optional `codeSpace: URI` referencing the authority defining the term | none |
| `DoubleBetween0and1` (`8.2.2.2`) | `Real` ∈ [0, 1] | `value >= 0 and value <= 1` |
| `DoubleBetween0and1List` (`8.2.2.3`) | List of `DoubleBetween0and1` | (list of constrained doubles) |
| `DoubleList` (`8.2.2.4`) | Ordered sequence of `Real` | none |
| `DoubleOrNilReason` (union, `8.2.3.2`) | A `Real` *or* a `NilReason` | exactly one of `value` / `nilReason` populated |
| `DoubleOrNilReasonList` (`8.2.2.5`) | List of `DoubleOrNilReason` | none |
| `ID` (`8.2.2.6`) | Unique identifier (XML NCName per ISO 19136) | NCName syntax |
| `IntegerBetween0and3` (`8.2.2.7`) | `Integer` ∈ {0, 1, 2, 3} — used for LOD-level fields | `0 <= value <= 3` |
| `MeasureOrNilReasonList` (`8.2.2.8`) | List of `Measure` ∪ `NilReason` with `uom: UnitOfMeasure` | (compound) |
| `TransformationMatrix2×2` (`8.2.2.9`) | 4 doubles, row-major | `list->size() = 4` |
| `TransformationMatrix3×4` (`8.2.2.10`) | 12 doubles, row-major | `list->size() = 12` |
| `TransformationMatrix4×4` (`8.2.2.11`) | 16 doubles, row-major | `list->size() = 16` |

## 6.12 — Unions (clause 8.2.3)

Three union types in Core:

| Union | Members | Use |
|---|---|---|
| `CityModelMember` (`8.2.3.1`) | `cityObjectMember` / `appearanceMember` / `featureMember` / `versionMember` / `versionTransitionMember` | The 5 categories of `CityModel` member |
| `DoubleOrNilReason` (`8.2.3.2`) | `value: Real` / `nilReason: NilReason` | Optional value with explicit reason for absence |
| `NilReason` (`8.2.3.3`) | `nilReasonEnumeration: NilReasonEnumeration` (codelist value) / `URI` (free-form reason URI) | The why-is-this-missing carrier |

## 6.13 — Code lists in Core (clause 8.2.4)

10 code lists declared in Core. All are *open* — values are external registries.

| Code list | Use | Recommended codespace |
|---|---|---|
| `IntervalValue` (`8.2.4.1`) | Time period qualifier on quantitative attributes (e.g. `Occupancy.interval`) | SIG3D recommends `https://www.sig3d.org/codelists/standard/...` |
| `MimeTypeValue` (`8.2.4.2`) | MIME type of an external resource (image, point-cloud file, …) | IANA media-type registry URI: `https://www.iana.org/assignments/media-types/...` |
| `NilReasonEnumeration` (`8.2.4.3`) | Reason for missing value | Common values: `inapplicable`, `missing`, `template`, `unknown`, `withheld`, `other:reason` |
| `OccupantTypeValue` (`8.2.4.4`) | Type of occupant in `Occupancy` | e.g. `inhabitant`, `employee`, `visitor`, `student`, `customer` |
| `OtherRelationTypeValue` (`8.2.4.5`) | Subclass of `RelationTypeValue` for application-specific relations | `userDefined:<URI>` patterns |
| `QualifiedAreaTypeValue` (`8.2.4.6`) | Type of area (`gross`, `net`, `usable`, `nonUsable`, `cleanable`, `internal`, …) | SIG3D area-type registry |
| `QualifiedVolumeTypeValue` (`8.2.4.7`) | Type of volume (`gross`, `net`, `usable`, `internal`, …) | SIG3D volume-type registry |
| `RelationTypeValue` (`8.2.4.8`) | Top-level codelist for `CityObjectRelation.relationType`. Has three subclasses: `OtherRelationTypeValue`, `TemporalRelationTypeValue`, `TopologicalRelationTypeValue` | varies by relation kind |
| `TemporalRelationTypeValue` (`8.2.4.9`) | Subclass of `RelationTypeValue` — Allen-style temporal relations (`before`, `after`, `during`, `meets`, `overlaps`, `contains`, `equals`, `started-by`, `finished-by`, `inverse-…`) | Allen relations |
| `TopologicalRelationTypeValue` (`8.2.4.10`) | Subclass of `RelationTypeValue` — DE-9IM topological relations (`equal`, `disjoint`, `meets`, `overlaps`, `contains`, `within`, `crosses`, `touches`, `covers`, `coveredBy`) | OGC Simple Features / DE-9IM |

## 6.14 — Data types in Core (clause 8.2.5)

The 24 data types in Core split into:

### Concrete data types (4 application-relevant + 20 ADE hooks)

| Data type | Purpose |
|---|---|
| `AbstractGenericAttribute` (`8.2.5.1`) | Abstract base for typed generic attributes (Generics module) |
| `ExternalReference` (`8.2.5.20`) | Link to a record in an external system (cadastre, BIM, OWL ontology) — see below |
| `Occupancy` (`8.2.5.21`) | "How many people / vehicles in this space" — see below |
| `QualifiedArea` (`8.2.5.22`) | Typed area measurement — `area: Area` + `typeOfArea: QualifiedAreaTypeValue` |
| `QualifiedVolume` (`8.2.5.23`) | Typed volume measurement — `volume: Volume` + `typeOfVolume: QualifiedVolumeTypeValue` |
| `XALAddress` (`8.2.5.24`) | OASIS xAL 3.0 address envelope (used by `Address.xalAddress`) |

The 20 `ADEOf<Class>` data types (clauses 8.2.5.2 – 8.2.5.19) are ADE hooks for every Core class. Each is empty in the conceptual model — it gets populated by ADE-defined property attachments.

### `ExternalReference` (`8.2.5.20`)

A reference to a record in an external information system — used for cross-system linkage to cadastres (German ALKIS / ATKIS, OS UK MasterMap, …), BIM (IFC), OWL ontologies.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `informationSystem` | `URI` | `[0..1]` | URI of the external system (e.g. `https://geodata.uk/oS-mastermap`) |
| `targetResource` | `URI` | `[1..1]` | URI of the specific record in the external system |
| `relationType` | `URI` | `[0..1]` | URI of the relation type — typically an ontology relation like OWL `sameAs` (`http://www.w3.org/2002/07/owl#sameAs`) |

### `Occupancy` (`8.2.5.21`)

A typed occupancy count. Used on any space (`AbstractSpace.occupancy: 0..* Occupancy`).

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `numberOfOccupants` | `Integer` | `[1..1]` | Head count (or vehicle count, or any countable matter) |
| `interval` | `IntervalValue` (codelist) | `[0..1]` | Time-period qualifier — e.g. `peak` / `min` / `max` / `average` / `target` |
| `occupantType` | `OccupantTypeValue` (codelist) | `[0..1]` | Type of occupant — `inhabitant`, `employee`, `student`, `vehicle`, `pedestrian`, … |

### `QualifiedArea` and `QualifiedVolume`

| Field | Type | Multiplicity |
|---|---|---|
| `QualifiedArea.area` | `Area` (ISO 19107 measure) | `[1..1]` |
| `QualifiedArea.typeOfArea` | `QualifiedAreaTypeValue` (codelist) | `[1..1]` |
| `QualifiedVolume.volume` | `Volume` (ISO 19107 measure) | `[1..1]` |
| `QualifiedVolume.typeOfVolume` | `QualifiedVolumeTypeValue` (codelist) | `[1..1]` |

Multiple `QualifiedArea` / `QualifiedVolume` entries can be attached to one space — the typing distinguishes them (gross vs net vs usable).

### `XALAddress` (`8.2.5.24`)

The address-envelope data type. Carries an embedded **OASIS xAL 3.0 (eXtensible Address Language)** Address element. xAL is itself a separate XML schema (`urn:oasis:names:tc:ciq:xal:3`) and supports addresses for every country without CityGML schema extension. Used by `Address.xalAddress` (clause 8.2.1.16).

## 6.15 — `Address` (clause 8.2.1.16)

Every `AbstractCityObject` MAY have one or more addresses — typically used on `Building`, `BuildingUnit`, `BuildingPart`, `Storey`. Subclass of `AbstractFeature` (note: NOT `AbstractCityObject` — Address is a special case).

| Property | Type | Multiplicity | Definition |
|---|---|---|---|
| `xalAddress` | `XALAddress` (data type) | `[1..1]` | The xAL Address element — wraps thoroughfare, locality, country, postal code, etc. |
| `multiPoint` | `GM_MultiPoint` | `[0..1]` | Geographic point(s) representing where the address-recipient is located (typically the entrance) |
| `adeOfAddress` | `ADEOfAddress` | `[0..*]` | ADE hook |

xAL address structure example (Doha, Qatar):

```xml
<core:Address gml:id="addr-001">
  <core:multiPoint>
    <gml:MultiPoint srsName="EPSG:32638"><!-- entrance point --></gml:MultiPoint>
  </core:multiPoint>
  <core:xalAddress>
    <xal:Address>
      <xal:Country><xal:NameElement>Qatar</xal:NameElement></xal:Country>
      <xal:AdministrativeArea><xal:NameElement>Ad-Dawhah</xal:NameElement></xal:AdministrativeArea>
      <xal:Locality><xal:NameElement>Doha</xal:NameElement></xal:Locality>
      <xal:Thoroughfare>
        <xal:NameElement>Corniche Street</xal:NameElement>
        <xal:Number>123</xal:Number>
      </xal:Thoroughfare>
      <xal:PostCode>00000</xal:PostCode>
    </xal:Address>
  </core:xalAddress>
</core:Address>
```

## 6.16 — `CityObjectRelation` (clause 8.2.1.18)

Stereotype `«ObjectType»` — the typed-edge wrapper for `AbstractCityObject.relatedTo`.

| Property | Type | Multiplicity | Definition |
|---|---|---|---|
| `relationType` | `RelationTypeValue` (codelist `8.2.4.8`) | `[1..1]` | Type of relation — typically a `TopologicalRelationTypeValue` (`equal`, `meets`, …) or `TemporalRelationTypeValue` |
| `genericAttribute` | `AbstractGenericAttribute` | `[1..*]` | Per-relation typed attributes |

The actual *target* of the relation (the related object) is wrapped inside the `core:relatedTo` XLink within the `CityObjectRelation` XML element — see 6.4 for the encoding pattern. Used heavily in transportation modelling (Part 10) to link a `TrafficArea` that is geometrically equal to a `RoofSurface` (road on bridge).

## 6.17 — `ClosureSurface` (clause 8.2.1.19)

The virtual sealing surface (Part 3.4). Subclass of `AbstractThematicSurface` — inherits all per-LOD MultiSurface properties.

| Property | Type | Multiplicity |
|---|---|---|
| `adeOfClosureSurface` | `ADEOfClosureSurface` | `[0..*]` |
| (inherited from `AbstractThematicSurface`) | per-LOD MultiSurface, area | per the parent |

`ClosureSurface` is not a typed surface — it has no `class` / `function` / `usage` codelists. The semantics is "this is a virtual surface" and renderers know to suppress it in close-range visualization.

## 6.18 — `AbstractGenericAttribute` and the typed-attribute hierarchy

Defined in Core but populated by Generics module subclasses (clause 8.7.5):

```
AbstractGenericAttribute  («DataType», 8.2.5.1)
  ├── StringAttribute      («DataType», 8.7.5.11)  +value: CharacterString
  ├── IntAttribute         («DataType», 8.7.5.9)   +value: Integer
  ├── DoubleAttribute      («DataType», 8.7.5.7)   +value: Real
  ├── MeasureAttribute     («DataType», 8.7.5.10)  +value: Measure (number + UoM)
  ├── DateAttribute        («DataType», 8.7.5.6)   +value: Date
  ├── UriAttribute         («DataType», 8.7.5.12)  +value: URI
  ├── CodeAttribute        («DataType», 8.7.5.5)   +value: Code (with codespace)
  └── GenericAttributeSet  («DataType», 8.7.5.8)   +genericAttribute: AbstractGenericAttribute [0..*]   (recursive container)
```

Every subclass also carries `name: CharacterString [1..1]` (the attribute name). All are attachable to any `AbstractCityObject` via `genericAttribute: 0..* AbstractGenericAttribute`.

## 6.19 — `boundary` association — what bounds what (clause 8.2.1.10)

Every `AbstractSpace` carries `boundary: 1..* AbstractSpaceBoundary`. Each thematic module restricts which boundary classes are allowed (per the per-module Table 33 / Table 40 / etc.). Common patterns:

| Space class | Allowed boundary classes |
|---|---|
| `Building` | `WallSurface`, `RoofSurface`, `GroundSurface`, `OuterCeilingSurface`, `OuterFloorSurface`, `ClosureSurface`, `Door`, `Window`, `GenericThematicSurface`, ADE-defined |
| `BuildingRoom` | `InteriorWallSurface`, `CeilingSurface`, `FloorSurface`, `ClosureSurface`, `Door`, `Window`, ADE-defined |
| `TrafficSpace` | `TrafficArea`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `AuxiliaryTrafficSpace` | `AuxiliaryTrafficArea`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `Hole` | `HoleSurface`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `WaterBody` | `WaterSurface`, `WaterGroundSurface`, `ClosureSurface`, ADE-defined |
| `Tunnel` | `WallSurface`, `RoofSurface`, `GroundSurface`, `OuterCeilingSurface`, `OuterFloorSurface`, `ClosureSurface`, ADE-defined |
| `HollowSpace` (tunnel cavity) | `InteriorWallSurface`, `CeilingSurface`, `FloorSurface`, `ClosureSurface`, ADE-defined |

The full per-module boundary tables appear in Parts 7–10.

## 6.20 — UML

![UML — Core module](_sources/citygml/spec_20_010/_images/figure-024.png)
*Figure 24 — UML diagram of CityGML's core module.*

![ADE classes of Core](_sources/citygml/spec_20_010/_images/figure-025.png)
*Figure 25 — ADE classes of the CityGML Core module.*

![Codelists, basic types, enumerations of Core](_sources/citygml/spec_20_010/_images/figure-026.png)
*Figure 26 — Basic Types, Enumerations, and Codelists from the CityGML Core module.*

# 7 — Construction + Building / Bridge / Tunnel modules

The most heavily-developed thematic area of CityGML. **Construction** is the new abstract base introduced in 3.0 to factor out concepts shared by Building, Bridge, and Tunnel — every building, bridge, and tunnel is a `Construction` with the same core attributes (lifecycle, height, elevation, events) and the same surface / installation / element / furniture / filling-element decomposition. The three thematic modules then add their domain-specific subdivisions: Building adds rooms, storeys, units; Tunnel adds hollow spaces; Bridge adds movability.

## 7.1 — Construction module structural overview (clause 7.15, 8.15)

`AbstractConstruction` (`8.15.1.1`) is the abstract base. Subclass-of: `AbstractOccupiedSpace`. Concrete and abstract subclasses:

```
AbstractConstruction              «FeatureType»  → AbstractOccupiedSpace
  ├── AbstractBuilding            «FeatureType»  (Building module — 8.17.1.1)
  │     ├── Building              «TopLevelFeatureType»  (8.17.1.3)
  │     └── BuildingPart          «FeatureType»  (8.17.1.7)
  ├── AbstractBridge              «FeatureType»  (Bridge module — 8.16.1.1)
  │     ├── Bridge                «TopLevelFeatureType»  (8.16.1.2)
  │     └── BridgePart            «FeatureType»  (8.16.1.6)
  ├── AbstractTunnel              «FeatureType»  (Tunnel module — 8.18.1.1)
  │     ├── Tunnel                «TopLevelFeatureType»  (8.18.1.3)
  │     └── TunnelPart            «FeatureType»  (8.18.1.7)
  └── OtherConstruction           «TopLevelFeatureType»  (8.15.1.14)  — retaining wall, dam, pylon, mast, fence, etc.
```

Three ortho-decomposition class families also live in Construction:

```
AbstractConstructionSurface       «FeatureType»  → AbstractThematicSurface
  ├── WallSurface                 «FeatureType»  (8.15.1.18)
  ├── RoofSurface                 «FeatureType»  (8.15.1.17)
  ├── GroundSurface               «FeatureType»  (8.15.1.12)
  ├── OuterCeilingSurface         «FeatureType»  (8.15.1.15)
  ├── OuterFloorSurface           «FeatureType»  (8.15.1.16)
  ├── CeilingSurface              «FeatureType»  (8.15.1.8)
  ├── FloorSurface                «FeatureType»  (8.15.1.11)
  └── InteriorWallSurface         «FeatureType»  (8.15.1.13)

AbstractConstructiveElement       «FeatureType»  → AbstractOccupiedSpace
  └── (BuildingConstructiveElement, BridgeConstructiveElement, TunnelConstructiveElement)

AbstractInstallation              «FeatureType»  → AbstractOccupiedSpace
  └── (BuildingInstallation, BridgeInstallation, TunnelInstallation)

AbstractFurniture                 «FeatureType»  → AbstractOccupiedSpace
  └── (BuildingFurniture, BridgeFurniture, TunnelFurniture)

AbstractFillingElement            «FeatureType»  → AbstractOccupiedSpace
  ├── Door                        «FeatureType»  (8.15.1.9)
  └── Window                      «FeatureType»  (8.15.1.19)

AbstractFillingSurface            «FeatureType»  → AbstractThematicSurface
  ├── DoorSurface                 «FeatureType»  (8.15.1.10)
  └── WindowSurface               «FeatureType»  (8.15.1.20)
```

![UML — Construction model](_sources/citygml/spec_20_010/_images/figure-058.png)
*Figure 58 — UML diagram of the Construction Model.*

![ADE classes of the Construction module](_sources/citygml/spec_20_010/_images/figure-059.png)
*Figure 59 — ADE classes of the CityGML Construction module.*

![Codelists from the Construction module](_sources/citygml/spec_20_010/_images/figure-060.png)
*Figure 60 — Codelists from the CityGML Construction module.*

## 7.2 — `AbstractConstruction` properties (clause 8.15.1.1)

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `conditionOfConstruction` | `ConditionOfConstructionValue` (enum, see 7.3) | `[0..1]` | Lifecycle status (per INSPIRE) |
| `dateOfConstruction` | `Date` | `[0..1]` | Date the construction was completed |
| `dateOfDemolition` | `Date` | `[0..1]` | Date the construction was demolished |
| `constructionEvent` | `ConstructionEvent` (data type, see 7.5) | `[0..*]` | Typed life-cycle events |
| `elevation` | `Elevation` (data type, see 7.5) | `[0..*]` | Typed qualified elevations |
| `height` | `Height` (data type, see 7.5) | `[0..*]` | Typed qualified heights |
| `occupancy` | `Occupancy` (Core data type) | `[0..*]` | Number of persons / animals / movables |
| `adeOfAbstractConstruction` | `ADEOfAbstractConstruction` | `[0..*]` | ADE hook |
| (inherited from `AbstractOccupiedSpace`) | per-LOD geometry, per-LOD `lod1/2/3ImplicitRepresentation`, `boundary`, `pointCloud`, `lod1/2/3TerrainIntersectionCurve`, `area`, `volume`, `spaceType` | inherited | |
| (inherited from `AbstractCityObject`) | `appearance`, `genericAttribute`, `generalizesTo`, `externalReference`, `relatedTo`, `dynamizer`, `relativeToTerrain`, `relativeToWater` | inherited | |

## 7.3 — Construction enumerations (clause 8.15.6)

### `ConditionOfConstructionValue` (`8.15.6.1`)

**6 values**, INSPIRE-aligned:

| Value | Definition |
|---|---|
| `projected` | Construction is being designed; works have not yet started |
| `underConstruction` | Construction is under initial construction; not yet functional. (Excludes maintenance work — only initial construction) |
| `functional` | Construction is functional |
| `declined` | Construction cannot be used under normal conditions, but main elements (walls, roof) are still present |
| `ruin` | Construction has been partly demolished; some main elements (roof, walls) destroyed but visible remains exist |
| `demolished` | Construction has been demolished; no more visible remains |

### `HeightStatusValue` (`8.15.6.2`)

**2 values**:

| Value | Definition |
|---|---|
| `measured` | Height directly or indirectly measured |
| `estimated` | Height estimated, not measured |

### `RelationToConstruction` (`8.15.6.3`)

**3 values** — used on `AbstractInstallation.relationToConstruction`:

| Value | Definition |
|---|---|
| `inside` | Installation is positioned inside the construction |
| `outside` | Installation is positioned outside the construction |
| `bothInsideAndOutside` | Installation is positioned both inside and outside (e.g. an antenna passing through the roof) |

## 7.4 — Construction code lists (clause 8.15.4)

11 code lists in the Construction module — all open:

| Code list | Use | Recommended SIG3D values |
|---|---|---|
| `DoorClassValue` (`8.15.4.1`) | `Door.class` | `1000`=mainDoor, `1010`=sideDoor, `1020`=garageDoor, `1030`=emergencyExit, `1040`=loadingDock |
| `DoorFunctionValue` (`8.15.4.2`) | `Door.function` | `1000`=primaryAccess, `1010`=fireExit, `1020`=loadingBay, `1030`=service |
| `DoorUsageValue` (`8.15.4.3`) | `Door.usage` | `1000`=public, `1010`=staff, `1020`=residents, `1030`=service |
| `ElevationReferenceValue` (`8.15.4.4`) | `Elevation.elevationReference`, `Height.lowReference`/`highReference` | `topOfConstruction`, `bottomOfConstruction`, `entrance`, `lowestFloor`, `highestFloor`, `aboveGroundLevel`, `belowGroundLevel`, `topOfRoof`, `topOfChimney`, `meanSeaLevel`, `topOfFoundation` |
| `EventValue` (`8.15.4.5`) | `ConstructionEvent.event` | `1000`=permitIssued, `1010`=startOfConstruction, `1020`=topping-out, `1030`=completionOfConstruction, `1040`=initialOccupation, `1050`=renovation, `1060`=partialDemolition, `1070`=repurposing, `1080`=damageEvent |
| `OtherConstructionClassValue` (`8.15.4.6`) | `OtherConstruction.class` | `1000`=retainingWall, `1010`=dam, `1020`=pylon, `1030`=mast, `1040`=fence, `1050`=siloTower, `1060`=cellTower, `1070`=industrialChimney, `1080`=cooling tower, `1090`=monument, `1100`=billboard, `1110`=outdoorArt |
| `OtherConstructionFunctionValue` (`8.15.4.7`) | `OtherConstruction.function` | `1000`=erosionControl, `1010`=trafficNoiseAbatement, `1020`=propagationOfSignals, `1030`=advertising, `1040`=publicArt, `1050`=memorial |
| `OtherConstructionUsageValue` (`8.15.4.8`) | `OtherConstruction.usage` | (open) |
| `WindowClassValue` (`8.15.4.9`) | `Window.class` | `1000`=fixedWindow, `1010`=hingedWindow, `1020`=slidingWindow, `1030`=tiltAndTurnWindow, `1040`=skylightWindow, `1050`=glassDoor |
| `WindowFunctionValue` (`8.15.4.10`) | `Window.function` | `1000`=lightTransmission, `1010`=ventilation, `1020`=emergencyExit, `1030`=display, `1040`=passiveSolar |
| `WindowUsageValue` (`8.15.4.11`) | `Window.usage` | (open) |

## 7.5 — Construction data types (clause 8.15.5)

Three application-relevant data types (the rest are ADE hooks):

### `ConstructionEvent` (`8.15.5.21`)

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `dateOfEvent` | `Date` | `[1..1]` | Date the event took / will take place |
| `event` | `EventValue` (codelist) | `[1..1]` | Event type code |
| `description` | `CharacterString` | `[0..1]` | Free-text additional info |

### `Elevation` (`8.15.5.22`)

INSPIRE-aligned typed elevation:

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `elevationValue` | `DirectPosition` | `[1..1]` | The elevation value (a 0-D position in the CRS — typically just a z-coordinate) |
| `elevationReference` | `ElevationReferenceValue` (codelist) | `[1..1]` | Where on the construction the elevation is measured (`topOfConstruction`, `bottomOfConstruction`, `entrance`, …) |

### `Height` (`8.15.5.23`)

INSPIRE-aligned typed height — vertical distance between two reference points:

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `value` | `Length` | `[1..1]` | Height value |
| `lowReference` | `ElevationReferenceValue` (codelist) | `[1..1]` | The low point used (e.g. `bottomOfConstruction`) |
| `highReference` | `ElevationReferenceValue` (codelist) | `[1..1]` | The high point used (e.g. `topOfRoof`) |
| `status` | `HeightStatusValue` (enum) | `[1..1]` | `measured` or `estimated` |

A Construction may have multiple `Height` measurements — one for each `(lowRef, highRef)` pair the dataset author cares about (e.g. one for `bottomOfConstruction` → `topOfRoof`, another for `aboveGroundLevel` → `topOfRoof`).

## 7.6 — Construction surface boundary classes

Eight typed surface classes (all subclasses of `AbstractConstructionSurface`, which is a subclass of `AbstractThematicSurface`):

| Class | Definition (per spec) | Where used |
|---|---|---|
| `WallSurface` (`8.15.1.18`) | Surface that is part of the building facade visible from the outside | Exterior of `Building`, `Bridge`, `Tunnel`, `OtherConstruction` |
| `RoofSurface` (`8.15.1.17`) | Surface that delimits major roof parts of a construction | Top of `Building`, `Bridge`, `Tunnel` |
| `GroundSurface` (`8.15.1.12`) | Surface that represents the ground plate of a construction. The polygon is congruent with the footprint | Bottom-touching surface |
| `OuterCeilingSurface` (`8.15.1.15`) | Surface belonging to the outer building shell with normal pointing **downwards** (e.g. ceiling of a loggia / underside of a balcony / arcade ceiling) | Overhang underside |
| `OuterFloorSurface` (`8.15.1.16`) | Surface belonging to the outer construction shell with normal pointing **upwards** (e.g. floor of a loggia, balcony floor, terrace) | Overhang topside |
| `CeilingSurface` (`8.15.1.8`) | Interior ceiling of a construction (e.g. ceiling of a room) | Interior — between room and storey above |
| `FloorSurface` (`8.15.1.11`) | Interior floor of a construction (e.g. floor of a room) | Interior — between room and storey below |
| `InteriorWallSurface` (`8.15.1.13`) | Surface visible from inside a construction (e.g. interior wall of a room) | Interior — between two rooms or between room and exterior |

Each surface class has the per-LOD `lod{0,1,2,3}MultiSurface` properties (Part 6.7) and an `area: 0..* QualifiedArea` attribute. None has a `class` / `function` / `usage` codelist — the class identity *is* the typing.

`AbstractConstructionSurface` adds one association beyond `AbstractThematicSurface`:

| Role | Target | Multiplicity | Definition |
|---|---|---|---|
| `fillingSurface` | `AbstractFillingSurface` (DoorSurface/WindowSurface) | `[1..*]` | Surfaces that seal the openings within this construction surface |

So a `WallSurface` with two windows holds 2 `WindowSurface` references via `fillingSurface`.

## 7.7 — `AbstractConstructiveElement` (clause 8.15.1.3)

Volumetric structural / non-structural elements: walls, beams, columns, slabs, foundations, piles, pylons, anchorages.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `isStructuralElement` | `Boolean` | `[0..1]` | If `true`, the element is essential — cannot be omitted without collapse (e.g. a bridge pylon, a load-bearing wall) |
| `filling` | `AbstractFillingElement` (Door/Window) | `[1..*]` | Filling elements (doors, windows) that fill openings in this constructive element |
| `boundary` | `AbstractThematicSurface` | `[1..*]` | (inherited) bounding surfaces |
| `adeOfAbstractConstructiveElement` | `ADEOfAbstractConstructiveElement` | `[0..*]` | ADE hook |
| (inherited from `AbstractOccupiedSpace`) | per-LOD geometry, per-LOD implicit representation | inherited | |

Concrete subclasses are `BuildingConstructiveElement`, `BridgeConstructiveElement`, `TunnelConstructiveElement` — each adds its own `class` / `function` / `usage` codelists (per the parent thematic module).

## 7.8 — `AbstractInstallation` (clause 8.15.1.7)

Non-structural attached elements: balconies, antennas, AC units, dormers, chimneys, lighting, signage, ventilation grids.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `relationToConstruction` | `RelationToConstruction` (enum) | `[0..1]` | `inside` / `outside` / `bothInsideAndOutside` |
| `boundary` | `AbstractThematicSurface` | `[1..*]` | (inherited) bounding surfaces |
| `adeOfAbstractInstallation` | `ADEOfAbstractInstallation` | `[0..*]` | ADE hook |

Concrete subclasses: `BuildingInstallation`, `BridgeInstallation`, `TunnelInstallation`.

## 7.9 — `AbstractFurniture` (clause 8.15.1.6)

Fixed furniture: tables, sinks, chairs, fittings, benches, planters, lockers, sanitary fixtures.

Concrete subclasses: `BuildingFurniture`, `BridgeFurniture`, `TunnelFurniture`. No additional attributes beyond `adeOfAbstractFurniture` and inherited properties.

## 7.10 — Filling elements + filling surfaces

Two parallel hierarchies for openings:

### Filling elements (volumetric)

| Class | Definition | Properties |
|---|---|---|
| `AbstractFillingElement` (`8.15.1.4`) | Abstract base for elements that fill openings | only `adeOfAbstractFillingElement` |
| `Door` (`8.15.1.9`) | A construction for closing an opening intended for access or egress (per ISO 6707-1) | `class`, `function`, `usage` (each its own codelist), `boundary: 1..* DoorSurface`, `address: 1..* Address` |
| `Window` (`8.15.1.19`) | A construction for closing an opening intended primarily to admit light and/or provide ventilation (per ISO 6707-1) | `class`, `function`, `usage`, `boundary: 1..* WindowSurface` |

### Filling surfaces (boundary surfaces)

| Class | Definition |
|---|---|
| `AbstractFillingSurface` (`8.15.1.5`) | Abstract base; subclass of `AbstractThematicSurface` |
| `DoorSurface` (`8.15.1.10`) | Boundary surface of a `Door` *or* a surface that seals an opening filled by a door. Carries `address: 1..* Address` |
| `WindowSurface` (`8.15.1.20`) | Boundary surface of a `Window` *or* a surface that seals an opening filled by a window |

### Modeling pattern

A Door has *both* a 3-D representation (the `Door` filling element with volume) AND a surface representation (one or more `DoorSurface` boundary surfaces). The Door's `boundary` association points to its DoorSurfaces. The same DoorSurface can also be used as a "sealing" surface that fills a hole in a WallSurface (e.g. when only the surface is modelled, not the volumetric door).

Example aggregation:

```
Building "office-tower"
  └── lod3Solid → solid bounded by:
        ├── WallSurface (north) → fillingSurface:
        │     ├── DoorSurface "main-entrance"
        │     ├── WindowSurface "win-N1"
        │     └── WindowSurface "win-N2"
        ├── WallSurface (east)
        ├── …
        └── RoofSurface (top)
  └── filling (associated to the Building's BuildingConstructiveElement(s)):
        ├── Door "main-entrance" → boundary: 1..* DoorSurface
        └── Window "win-N1" → boundary: 1..* WindowSurface
```

## 7.11 — `OtherConstruction` (clause 8.15.1.14)

A `«TopLevelFeatureType»` for any construction not fitting Building/Bridge/Tunnel:

| Attribute | Type | Multiplicity |
|---|---|---|
| `class` | `OtherConstructionClassValue` (codelist) | `[0..1]` |
| `function` | `OtherConstructionFunctionValue` (codelist) | `[0..*]` |
| `usage` | `OtherConstructionUsageValue` (codelist) | `[0..*]` |

Typical SIG3D-recommended values for `OtherConstructionClassValue`:

| Code | Name | Examples |
|---|---|---|
| 1000 | `retainingWall` | Earth-retaining structures, seawalls |
| 1010 | `dam` | Hydroelectric, flood-control dams |
| 1020 | `pylon` | Power-line pylons, suspension-bridge towers |
| 1030 | `mast` | Communication masts, flagpoles |
| 1040 | `fence` | Boundary fences, security fences |
| 1050 | `siloTower` | Grain silos, water silos |
| 1060 | `cellTower` | Cellular communication towers |
| 1070 | `industrialChimney` | Factory smokestacks |
| 1080 | `coolingTower` | Power-station cooling towers |
| 1090 | `monument` | Statues, war memorials, public-art structures |
| 1100 | `billboard` | Outdoor advertising structures (large — small ones go in CityFurniture) |
| 1110 | `outdoorArt` | Sculptures, fountains, public-art installations |

## 7.12 — Building module (clauses 7.17, 8.17)

The Building module decomposes a building hierarchically with a rich set of subdivisions.

## 7.12.1 — Building feature classes

```
AbstractBuilding                  «FeatureType»  (8.17.1.1) → AbstractConstruction
  ├── Building                    «TopLevelFeatureType»  (8.17.1.3)
  └── BuildingPart                «FeatureType»  (8.17.1.7)

BuildingConstructiveElement       «FeatureType»  (8.17.1.4)  → AbstractConstructiveElement  — load-bearing walls, beams, slabs, columns, foundations
BuildingInstallation              «FeatureType»  (8.17.1.6)  → AbstractInstallation         — balconies, antennas, AC units, dormers, chimneys, awnings
BuildingFurniture                 «FeatureType»  (8.17.1.5)  → AbstractFurniture            — built-in tables, fitted kitchens, sanitary fixtures, lockers
BuildingRoom                      «FeatureType»  (8.17.1.8)  → AbstractUnoccupiedSpace      — interior cavities (rooms)

AbstractBuildingSubdivision       «FeatureType»  (8.17.1.2)  → AbstractLogicalSpace
  ├── Storey                      «FeatureType»  (8.17.1.10) — horizontal floor / level
  └── BuildingUnit                «FeatureType»  (8.17.1.9)  — apartment, business unit, hotel suite
```

## 7.12.2 — `AbstractBuilding` / `Building` / `BuildingPart` attributes (clause 8.17.1)

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `BuildingClassValue` (codelist `8.17.4.1`) | `[0..1]` | Coarse class — `1000`=residential, `1010`=commercial, `1020`=industrial, `1030`=educational, `1040`=religious, `1050`=public-administration, `1060`=cultural, `1070`=sports, `1080`=recreational, `1090`=hospital, `1100`=hotel, `1110`=transportation, `1120`=agricultural, `1130`=military, `9999`=other |
| `function` | `BuildingFunctionValue` (codelist `8.17.4.5`) | `[0..*]` | Designed function (per SIG3D) — e.g. `1000`=apartmentHouse, `1010`=officeBuilding, `1020`=retailStore, `1030`=warehouse, `1040`=factory, `1050`=hospital, `1060`=school, `1070`=stadium, `1080`=museum, `1090`=mosque, `1100`=church, `1110`=temple, `1120`=parkingGarage, `1130`=trainStation, `1140`=airportTerminal |
| `usage` | `BuildingUsageValue` (codelist `8.17.4.18`) | `[0..*]` | Actual usage (may differ from designed function) |
| `roofType` | `RoofTypeValue` (codelist `8.17.4.19`) | `[0..1]` | Roof shape — see 7.12.3 |
| `storeysAboveGround` | `Integer` | `[0..1]` | Count of storeys above ground level |
| `storeysBelowGround` | `Integer` | `[0..1]` | Count of basement / cellar levels |
| `storeyHeightsAboveGround` | `MeasureOrNilReasonList` | `[0..1]` | Per-storey heights — list of `Length` values matching `storeysAboveGround` count |
| `storeyHeightsBelowGround` | `MeasureOrNilReasonList` | `[0..1]` | Per-storey heights matching `storeysBelowGround` count |
| `address` | `Address` | `[1..*]` | Postal address(es) |
| `adeOfAbstractBuilding` | `ADEOfAbstractBuilding` | `[0..*]` | ADE hook |
| (inherited from `AbstractConstruction`) | `conditionOfConstruction`, `dateOfConstruction`, `dateOfDemolition`, `constructionEvent`, `elevation`, `height`, `occupancy` | inherited | |
| (inherited from `AbstractOccupiedSpace`) | per-LOD geometry, per-LOD implicit representation, per-LOD TIC, point-cloud, boundary | inherited | |

`Building.buildingPart : 0..* BuildingPart` — composition association for sub-buildings.

## 7.12.3 — `RoofTypeValue` codelist (`8.17.4.19`) — recommended SIG3D values

The most extensive Building-related codelist. Recommended values from SIG3D code-list catalog:

| Code | Name | Description |
|---|---|---|
| 1000 | `flat` | Flat roof |
| 1010 | `monopitch` (shed) | Single-slope roof |
| 1020 | `dualPent` | Two parallel slopes (different from gabled — no ridge) |
| 1030 | `gabled` | Two-sloped roof with ridge |
| 1040 | `hipped` | All four sides sloped, meeting at ridge |
| 1050 | `halfHipped` | Hipped at one end, gabled at the other |
| 1060 | `pavilion` | Pyramidal four-sided roof, all sides equal, no ridge — typical mosque dome support |
| 1070 | `mansard` | Two-pitch on each side; lower pitch steeper than upper |
| 1080 | `gambrel` | Like mansard but only two sides; common on barns |
| 1090 | `domed` | Dome shape (hemispherical or pointed) — typical mosque main roof |
| 1100 | `vault` | Barrel vault |
| 1110 | `barrelVault` | Cylindrical vault — a long barrel shape |
| 1120 | `pyramidal` | Pyramid shape |
| 1130 | `octagonal` | 8-sided pyramid |
| 1140 | `saltbox` | Asymmetric gabled — steeper on one side |
| 1150 | `clerestory` | Flat or low-slope with raised central section for windows |
| 1160 | `spherical` | Spherical (e.g. observatory) |
| 9999 | `other` | Catch-all |

### `BuildingClassValue` — recommended SIG3D values

| Code | Name | Description |
|---|---|---|
| 1000 | `residential` | Houses, apartment buildings |
| 1010 | `commercial` | Offices, retail |
| 1020 | `industrial` | Factories, warehouses |
| 1030 | `educational` | Schools, universities |
| 1040 | `religious` | Mosques, churches, temples, synagogues |
| 1050 | `publicAdministration` | Government buildings, post offices |
| 1060 | `cultural` | Museums, libraries, theatres |
| 1070 | `sports` | Stadiums, sports halls, swimming pools |
| 1080 | `recreational` | Cinemas, restaurants, leisure centres |
| 1090 | `medical` | Hospitals, clinics |
| 1100 | `accommodation` | Hotels, hostels |
| 1110 | `transportation` | Train stations, airport terminals, parking garages |
| 1120 | `agricultural` | Barns, stables |
| 1130 | `military` | Military buildings |
| 9999 | `other` | Catch-all |

## 7.12.4 — `BuildingRoom` (clause 8.17.1.8)

An interior unoccupied volumetric cavity. Subclass of `AbstractUnoccupiedSpace`.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `BuildingRoomClassValue` (codelist `8.17.4.12`) | `[0..1]` | Type of room |
| `function` | `BuildingRoomFunctionValue` (codelist `8.17.4.13`) | `[0..*]` | Designed function — `1000`=livingRoom, `1010`=bedroom, `1020`=kitchen, `1030`=bathroom, `1040`=corridor, `1050`=stairway, `1060`=lobby, `1070`=office, `1080`=meetingRoom, `1090`=storage, `1100`=garage, `1110`=cellar |
| `usage` | `BuildingRoomUsageValue` (codelist `8.17.4.14`) | `[0..*]` | Actual usage |
| `roomHeight` | `RoomHeight` (data type `8.17.5.11`) | `[0..*]` | Typed room height |
| `address` | `Address` | `[1..*]` | Optional address (some rooms have their own addresses — e.g. apartments in a complex) |

`RoomHeight` data type:

| Attribute | Type | Multiplicity |
|---|---|---|
| `value` | `Length` | `[1..1]` |
| `lowReference` | `RoomElevationReferenceValue` (codelist `8.17.4.20`) | `[1..1]` |
| `highReference` | `RoomElevationReferenceValue` (codelist `8.17.4.20`) | `[1..1]` |
| `status` | `HeightStatusValue` (enum) | `[1..1]` |

### `RoomElevationReferenceValue` (`8.17.4.20`) — recommended values

Open codelist for room reference points: `floorTop`, `floorBottom`, `ceilingTop`, `ceilingBottom`, `topOfFloorJoists`, `topOfDropCeiling`, `topOfStructure`.

## 7.12.5 — `Storey` (clause 8.17.1.10)

A logical horizontal level (a floor of a building). Subclass of `AbstractBuildingSubdivision` → `AbstractLogicalSpace`.

| Attribute | Type | Multiplicity |
|---|---|---|
| `class` | `BuildingSubdivisionClassValue` (codelist `8.17.4.15`) | `[0..1]` |
| `function` | `BuildingSubdivisionFunctionValue` (codelist `8.17.4.16`) | `[0..*]` |
| `usage` | `BuildingSubdivisionUsageValue` (codelist `8.17.4.17`) | `[0..*]` |
| `storeysAboveGround` | `Integer` | `[0..1]` |
| `storeysBelowGround` | `Integer` | `[0..1]` |
| `sortKey` | `Integer` | `[0..1]` | Storey ordering (negative = basement) |

Storey example: `Storey storey-3` aggregates `BuildingRoom`s `301`, `302`, `303`, `304`, `corridor-3`, `stairway-3`. The same rooms may belong to a `BuildingUnit` simultaneously.

## 7.12.6 — `BuildingUnit` (clause 8.17.1.9)

A logical aggregation of rooms — apartment, business unit, hotel suite, retail store inside a mall.

| Attribute | Type | Multiplicity |
|---|---|---|
| `class` | `BuildingSubdivisionClassValue` (codelist) | `[0..1]` |
| `function` | `BuildingSubdivisionFunctionValue` (codelist) | `[0..*]` |
| `usage` | `BuildingSubdivisionUsageValue` (codelist) | `[0..*]` |
| `address` | `Address` | `[1..*]` |

A `BuildingUnit` aggregates `BuildingRoom`s and may also reference `Storey`s. Useful for cadastral / commercial-real-estate use cases — each unit has its own address, owner, lease.

## 7.12.7 — `BuildingPart` — sub-buildings

A `BuildingPart` is a structural sub-building with its own roof / walls / installation. Same attributes as `Building` (both inherit from `AbstractBuilding`). Used for building complexes that have visually distinct sub-structures (an L-shaped building, a building with a tower, twin towers connected by a ground-level lobby).

Aggregation: `Building.buildingPart : 0..* BuildingPart`.

A `BuildingPart` MAY have its own `BuildingPart` children (recursive — buildings can be aggregated several levels deep). The OCL constraint: a `BuildingPart` can have at most one `Building` ancestor (no diamond inheritance via shared sub-parts).

## 7.12.8 — Building's allowed boundary surfaces (Table 33 in clause 7.17.1)

Per the conformance rule `req-class-building/boundaries`:

| Space class | Allowed boundary surfaces |
|---|---|
| `Building` / `BuildingPart` | `WallSurface`, `RoofSurface`, `GroundSurface`, `OuterCeilingSurface`, `OuterFloorSurface`, `ClosureSurface`, `Door`-via-`DoorSurface`, `Window`-via-`WindowSurface`, `GenericThematicSurface`, ADE-defined |
| `BuildingRoom` | `InteriorWallSurface`, `CeilingSurface`, `FloorSurface`, `ClosureSurface`, `DoorSurface`, `WindowSurface`, `GenericThematicSurface`, ADE-defined |
| `BuildingConstructiveElement` | `WallSurface`, `RoofSurface`, `GroundSurface`, `OuterCeilingSurface`, `OuterFloorSurface`, `CeilingSurface`, `FloorSurface`, `InteriorWallSurface`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `BuildingInstallation` | same as BuildingConstructiveElement |
| `BuildingFurniture` | `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `Door` | `DoorSurface`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `Window` | `WindowSurface`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |

## 7.12.9 — UML — Building

![UML — Building model](_sources/citygml/spec_20_010/_images/figure-064.png)
*Figure 64 — UML diagram of CityGML's building model.*

![ADE classes of the Building module](_sources/citygml/spec_20_010/_images/figure-065.png)
*Figure 65 — ADE classes of the CityGML Building module.*

![Codelists from the Building module](_sources/citygml/spec_20_010/_images/figure-066.png)
*Figure 66 — Codelists from the CityGML Building module.*

## 7.13 — Bridge module (clauses 7.16, 8.16)

`Bridge` mirrors `Building` structurally. Subclasses: `BridgePart`, `BridgeConstructiveElement`, `BridgeInstallation`, `BridgeFurniture`, `BridgeRoom`. `AbstractBridge` is the common base.

## 7.13.1 — Bridge classes

```
AbstractBridge                    «FeatureType»  (8.16.1.1) → AbstractConstruction
  ├── Bridge                      «TopLevelFeatureType»  (8.16.1.2)
  └── BridgePart                  «FeatureType»  (8.16.1.6)
BridgeConstructiveElement         «FeatureType»  (8.16.1.3)  — pylons, abutments, deck slabs, supports, anchorages
BridgeInstallation                «FeatureType»  (8.16.1.5)  — railings, lighting, signage, cable stays
BridgeFurniture                   «FeatureType»  (8.16.1.4)  — benches, planters on the bridge deck
BridgeRoom                        «FeatureType»  (8.16.1.7)  → AbstractUnoccupiedSpace  — enclosed bridge interior (e.g. inspection passage inside the box girder)
```

## 7.13.2 — `Bridge` attributes

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `BridgeClassValue` (codelist `8.16.4.1`) | `[0..1]` | Typological class — `1000`=archBridge, `1010`=beamBridge, `1020`=cantileverBridge, `1030`=cableStayedBridge, `1040`=suspensionBridge, `1050`=trussBridge, `1060`=baileyBridge, `1070`=movableBridge, `1080`=stoneBridge, `1090`=woodenBridge |
| `function` | `BridgeFunctionValue` (codelist `8.16.4.5`) | `[0..*]` | Designed function — `1000`=roadBridge, `1010`=railwayBridge, `1020`=pedestrianBridge, `1030`=bicycleBridge, `1040`=combined-pedestrian-bicycleBridge, `1050`=aqueduct (water-conveying), `1060`=viaduct, `1070`=overpass, `1080`=underpass, `1090`=footbridge |
| `usage` | `BridgeUsageValue` (codelist `8.16.4.15`) | `[0..*]` | Actual use — same value space as `function` typically |
| `isMovable` | `Boolean` | `[0..1]` | `true` for drawbridges, swing-bridges, lift-bridges, bascule-bridges |
| `adeOfAbstractBridge` | `ADEOfAbstractBridge` | `[0..*]` | ADE hook |
| (inherited from `AbstractConstruction`) | full set | inherited | |

`Bridge.bridgePart : 0..* BridgePart` — composition.

## 7.13.3 — Bridge code lists (clause 8.16.4)

15 code lists in the Bridge module. The triple `class` + `function` + `usage` exists for each subdivision: `Bridge`, `BridgeConstructiveElement`, `BridgeInstallation`, `BridgeFurniture`, `BridgeRoom`.

| `BridgeConstructiveElementClassValue` (`8.16.4.2`) — recommended values | Examples |
|---|---|
| 1000 | `pylon` |
| 1010 | `abutment` |
| 1020 | `pier` |
| 1030 | `deckSlab` |
| 1040 | `boxGirder` |
| 1050 | `cableStay` |
| 1060 | `suspensionCable` |
| 1070 | `arch` |
| 1080 | `truss` |
| 1090 | `bearingPad` |
| 1100 | `expansionJoint` |

| `BridgeInstallationClassValue` (`8.16.4.9`) — recommended values | Examples |
|---|---|
| 1000 | `railing` |
| 1010 | `parapet` |
| 1020 | `lighting` |
| 1030 | `signage` |
| 1040 | `crashBarrier` |
| 1050 | `noiseBarrier` |
| 1060 | `windscreen` |
| 1070 | `drainage` |

## 7.13.4 — UML — Bridge

![UML — Bridge model](_sources/citygml/spec_20_010/_images/figure-061.png)
*Figure 61 — UML diagram of the Bridge Model.*

![ADE classes of the Bridge module](_sources/citygml/spec_20_010/_images/figure-062.png)
*Figure 62 — ADE classes of the CityGML Bridge module.*

![Codelists from the Bridge module](_sources/citygml/spec_20_010/_images/figure-063.png)
*Figure 63 — Codelists from the CityGML Bridge module.*

## 7.14 — Tunnel module (clauses 7.18, 8.18)

`Tunnel` mirrors `Building`/`Bridge`. The key distinction: tunnels have a `HollowSpace` rather than a `BuildingRoom` — emphasizing that a tunnel cavity is logically a *void* in the surrounding earth/rock, not a constructed room.

## 7.14.1 — Tunnel classes

```
AbstractTunnel                    «FeatureType»  (8.18.1.1) → AbstractConstruction
  ├── Tunnel                      «TopLevelFeatureType»  (8.18.1.3)
  └── TunnelPart                  «FeatureType»  (8.18.1.7)
TunnelConstructiveElement         «FeatureType»  (8.18.1.4)  — lining, segments, ribs, anchorages
TunnelInstallation                «FeatureType»  (8.18.1.6)  — lighting, signage, ventilation grids, fire-suppression, escape signs
TunnelFurniture                   «FeatureType»  (8.18.1.5)  — emergency cabinets, mounted equipment
HollowSpace                       «FeatureType»  (8.18.1.2)  → AbstractUnoccupiedSpace  — the traversable interior void
```

## 7.14.2 — `Tunnel` attributes

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `TunnelClassValue` (codelist `8.18.4.4`) | `[0..1]` | Typological class — `1000`=cutAndCoverTunnel, `1010`=boredTunnel, `1020`=immersedTunnel, `1030`=segmentalTunnel, `1040`=mineTunnel, `1050`=cavernTunnel |
| `function` | `TunnelFunctionValue` (codelist `8.18.4.8`) | `[0..*]` | Designed function — `1000`=roadTunnel, `1010`=railwayTunnel, `1020`=metroTunnel, `1030`=pedestrianTunnel, `1040`=utilityTunnel, `1050`=mineTunnel, `1060`=waterTunnel, `1070`=aqueductTunnel, `1080`=combinedTunnel |
| `usage` | `TunnelUsageValue` (codelist `8.18.4.15`) | `[0..*]` | Actual use |
| `adeOfAbstractTunnel` | `ADEOfAbstractTunnel` | `[0..*]` | ADE hook |
| (inherited from `AbstractConstruction`) | full set | inherited | |

`Tunnel.tunnelPart : 0..* TunnelPart` — composition for sub-tunnels (e.g. main bore + escape gallery).

## 7.14.3 — `HollowSpace` (clause 8.18.1.2)

The traversable void inside a tunnel. Subclass of `AbstractUnoccupiedSpace`.

| Attribute | Type | Multiplicity |
|---|---|---|
| `class` | `HollowSpaceClassValue` (codelist `8.18.4.1`) | `[0..1]` |
| `function` | `HollowSpaceFunctionValue` (codelist `8.18.4.2`) | `[0..*]` |
| `usage` | `HollowSpaceUsageValue` (codelist `8.18.4.3`) | `[0..*]` |

`HollowSpaceClassValue` recommended values: `mainBore`, `serviceTunnel`, `escapeGallery`, `crossPassage`, `ventilationShaft`, `pumpStation`.

## 7.14.4 — Tunnel allowed boundaries

| Space class | Allowed boundary surfaces |
|---|---|
| `Tunnel` / `TunnelPart` | `WallSurface`, `RoofSurface`, `GroundSurface`, `OuterCeilingSurface`, `OuterFloorSurface`, `ClosureSurface`, ADE-defined |
| `HollowSpace` | `InteriorWallSurface`, `CeilingSurface`, `FloorSurface`, `ClosureSurface`, ADE-defined |
| `TunnelConstructiveElement` | full set of construction surfaces |
| `TunnelInstallation` | full set of construction surfaces |

`ClosureSurface` is heavily used at tunnel portals (Part 3.5.1) — the portal opening is sealed by a virtual closure for solid-volume computation.

## 7.14.5 — UML — Tunnel

![UML — Tunnel model](_sources/citygml/spec_20_010/_images/figure-067.png)
*Figure 67 — UML diagram of the Tunnel Model.*

![ADE classes of the Tunnel module](_sources/citygml/spec_20_010/_images/figure-068.png)
*Figure 68 — ADE classes of the CityGML Tunnel module.*

![Codelists from the Tunnel module](_sources/citygml/spec_20_010/_images/figure-069.png)
*Figure 69 — Codelists from the CityGML Tunnel module.*

# 8 — CityFurniture, CityObjectGroup, Generics

Three "miscellaneous" thematic modules. CityFurniture catalogs every fixed outdoor object (lamp posts, traffic signs, benches, hydrants, …); CityObjectGroup provides logical aggregation of arbitrary city objects; Generics is the escape hatch for application-specific extensions without ADE schema work.

## 8.1 — CityFurniture module (clauses 7.4, 8.4)

The CityFurniture module supports representation of objects or pieces of equipment that are installed in the outdoor environment for various purposes — decoration, explanation, or control. City furniture objects are **relatively small, immovable, usually of prototypical form** — meaning they are typically modelled with `ImplicitGeometry` (see Part 2.3). The module has **just one feature class** (`CityFurniture`), but the codelist values fully define a rich taxonomy.

The Road2CityGML3 guideline (TUM-GIS) emphasises that for street-space modelling, CityFurniture is the carrier for **traffic signs, traffic lights, lamp posts, signposts, bus stops, bicycle racks, benches, and bollards** — i.e. most of what's relevant to an HD-map dataset's "furniture" layer.

## 8.1.1 — `CityFurniture` class (clause 8.4.1.1)

`CityFurniture` is a `«TopLevelFeatureType»` — direct member of `CityModel`. Subclass of `AbstractOccupiedSpace`.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `CityFurnitureClassValue` (codelist `8.4.4.1`) | `[0..1]` | The specific *kind* of furniture (see catalog below) |
| `function` | `CityFurnitureFunctionValue` (codelist `8.4.4.2`) | `[0..*]` | Designed purpose |
| `usage` | `CityFurnitureUsageValue` (codelist `8.4.4.3`) | `[0..*]` | Actual use (typically same as function) |
| `adeOfCityFurniture` | `ADEOfCityFurniture` | `[0..*]` | ADE hook |
| (inherited from `AbstractOccupiedSpace`) | full set: per-LOD geometry, per-LOD `lod1/2/3ImplicitRepresentation`, per-LOD TIC, point-cloud, boundary, area, volume, spaceType | inherited | |
| (inherited from `AbstractCityObject`) | `appearance`, `genericAttribute`, `generalizesTo`, `externalReference`, `relatedTo`, `dynamizer`, `relativeToTerrain`, `relativeToWater` | inherited | |

The conformance rule (`/req/cityfurniture/boundaries`, Table 17) restricts boundary surfaces to: `Core::ClosureSurface`, `Generics::GenericThematicSurface`, ADE-defined surfaces. Note: **no `WallSurface` / `RoofSurface` etc.** — CityFurniture features are typically too small to merit thematic-surface decomposition.

## 8.1.2 — Typical geometry pattern: ImplicitGeometry per furniture class

Most CityFurniture instances use `lod0Point` + `lod{1,2,3}ImplicitRepresentation`:

- `lod0Point` carries the **anchor location** (base of pole, base of bench, center of hydrant) in world CRS.
- `lod1ImplicitRepresentation` references a coarse prototype (a simple cylinder for a pole, a box for a sign).
- `lod2ImplicitRepresentation` references a generic typological prototype (a properly-shaped lamp head, a properly-shaped bench).
- `lod3ImplicitRepresentation` references a high-detail prototype (e.g. a photogrammetric mesh of a specific lamp design).

A city of 50,000 lamp posts therefore typically uses 5–20 prototype geometries (one per design family) plus 50,000 instance features. Each instance also carries an `azimuth` (orientation of the sign or directional fixture) — typically as a `MeasureAttribute` generic attribute or via the `transformationMatrix` rotation component.

## 8.1.3 — `CityFurnitureClassValue` — recommended SIG3D values + concrete element catalog

This is the codelist the user explicitly called out as needing concrete enumeration. The SIG3D-recommended `class` values cover every standard urban-furniture item:

### Traffic-control elements

| Code | Name | What it is |
|---|---|---|
| 1000 | `trafficSign` | Regulatory, warning, informational, directional, mandatory traffic sign |
| 1010 | `trafficLight` | Vehicular traffic signal (red-yellow-green head) |
| 1020 | `pedestrianTrafficLight` | Pedestrian crossing signal (walk/don't-walk) |
| 1030 | `signpost` | Street-name sign, finger-post, direction sign |
| 1040 | `kilometerStone` / `milestone` | Distance-marker stone |
| 1050 | `varMessageSign` | Electronic variable-message sign / dynamic speed limit display |
| 1060 | `parkingMeter` | Coin-/card-operated parking meter |
| 1070 | `pole` | Generic pole (when the mounted device class is unspecified) |

### Barriers + boundary elements

| Code | Name | What it is |
|---|---|---|
| 1100 | `bollard` | Short upright post — pedestrian/vehicle separator |
| 1110 | `barrier` | Movable barrier — gate arm, security barrier |
| 1120 | `crashBarrier` | Roadside guardrail — Armco-style |
| 1130 | `pedestrianBarrier` | Sidewalk-edge railing |
| 1140 | `chain` | Decorative chain barrier between bollards |
| 1150 | `noiseBarrier` | Roadside noise wall |

### Lighting

| Code | Name | What it is |
|---|---|---|
| 1200 | `streetLamp` | Standard mast-mounted lamp |
| 1210 | `decorativeLamp` | Heritage/ornamental lamp |
| 1220 | `floodlight` | Stadium / market-square flood lamp |
| 1230 | `pathLight` / `bollardLight` | Low pedestrian-path light |
| 1240 | `wallLight` | Wall-mounted exterior lamp |

### Seating + dwelling elements

| Code | Name | What it is |
|---|---|---|
| 1300 | `bench` | Public seating |
| 1310 | `seat` | Single-person seating |
| 1320 | `picnicTable` | Park picnic table |
| 1330 | `shelter` / `busShelter` | Bus-stop / tram-stop covered shelter |
| 1340 | `kiosk` | Newsstand, ticket booth, information kiosk |
| 1350 | `phoneBooth` | Telephone booth (legacy) |
| 1360 | `weatherShelter` | Pedestrian weather shelter |

### Sanitary + utility elements

| Code | Name | What it is |
|---|---|---|
| 1400 | `trashBin` | Public waste bin |
| 1410 | `recyclingBin` | Material-specific recycling bin |
| 1420 | `dogWasteBin` | Dog-waste-only bin |
| 1430 | `hydrant` | Fire hydrant |
| 1440 | `manholeCover` | (Note: properly modelled as `Hole` in Transportation, but small ones can sit here) |
| 1450 | `drinkingFountain` | Public drinking fountain |
| 1460 | `publicToilet` | Free-standing public toilet structure |
| 1470 | `accessControlBox` | Access-control / utility cabinet |
| 1480 | `electricVehicleChargingStation` | EV charging station (post + cable) |

### Information + advertising

| Code | Name | What it is |
|---|---|---|
| 1500 | `advertisingColumn` | Cylindrical poster column (Litfaßsäule, Morris column) |
| 1510 | `infoBoard` | Information board / wayfinding sign |
| 1520 | `mapBoard` | City-map signboard |
| 1530 | `vendingMachine` | Free-standing vending machine |
| 1540 | `mailBox` / `postBox` | Mailbox / postal collection box |
| 1550 | `phoneCabinet` | Telecom street cabinet |
| 1560 | `weatherBoard` | Weather-station enclosure |

### Bicycle + micromobility elements

| Code | Name | What it is |
|---|---|---|
| 1600 | `bicycleRack` | Bicycle parking stand |
| 1610 | `bicycleStand` | Single bicycle stand |
| 1620 | `bicycleShelter` | Covered bicycle parking |
| 1630 | `eScooterStand` | Designated e-scooter parking |

### Decorative + ceremonial elements

| Code | Name | What it is |
|---|---|---|
| 1700 | `flagPole` | Flag pole |
| 1710 | `statue` | Public statue |
| 1720 | `sculpture` | Public sculpture / outdoor art |
| 1730 | `fountain` | Decorative water fountain |
| 1740 | `obelisk` | Obelisk monument |
| 1750 | `warMemorial` | War memorial monument |
| 1760 | `sundial` | Sundial |
| 1770 | `clockTower` (small free-standing) | Free-standing public clock |
| 1780 | `gardenOrnament` | Decorative garden element (planter, urn, pedestal) |
| 1790 | `flowerBed` (raised, free-standing) | Free-standing planter |

### Sport + recreational elements

| Code | Name | What it is |
|---|---|---|
| 1800 | `playgroundEquipment` | Slide, swing, climbing-frame, see-saw |
| 1810 | `outdoorFitnessEquipment` | Outdoor gym apparatus |
| 1820 | `sportsBench` | Sport-event seating bench |
| 1830 | `goalPost` | Sports goal-post (football, hockey) |

### Catch-all

| Code | Name | What it is |
|---|---|---|
| 9999 | `other` / `unknown` | Catch-all for items not in the codespace |

> **Note:** all codelists are **open** — applications MAY publish their own codespace with extended values. The SIG3D values above are the most common interoperable set; consult the codespace URI on each instance to know which register applies.

## 8.1.4 — `CityFurnitureFunctionValue` — recommended values

| Code | Name | Use |
|---|---|---|
| 1000 | `trafficControl` | All traffic-control devices (signs, signals, barriers, meters) |
| 1010 | `trafficGuiding` | Direction signs, signposts, kilometer markers |
| 1020 | `lighting` | All lighting elements |
| 1030 | `wasteCollection` | All waste-collection elements |
| 1040 | `seating` | All seating |
| 1050 | `shelter` | Weather/bus shelters |
| 1060 | `bicycleParking` | All bicycle-parking elements |
| 1070 | `vehicleParking` | Parking meters, charging stations |
| 1080 | `information` | Maps, info-boards, kiosks |
| 1090 | `advertising` | Advertising columns, billboards |
| 1100 | `decoration` | Statues, sculptures, fountains, gardens |
| 1110 | `recreation` | Playground, outdoor fitness |
| 1120 | `sanitation` | Toilets, hydrants, drinking fountains |
| 1130 | `safety` | Hydrants, emergency phones, crash barriers |
| 1140 | `commemoration` | Memorials, milestones |

## 8.1.5 — `CityFurnitureUsageValue` — typical values

Typically same value space as `function`. A `bench` whose function is `seating` may have `usage = seating`. A `bench` repurposed for use as a `barrier` would have `function=seating, usage=barrier`.

## 8.1.6 — Composite-furniture pattern (per Road2CityGML3 § 6.1)

Real-world furniture is often a *composite*: a pole with multiple signs and one traffic light is a single physical structure but multiple `CityFurniture` instances. The Road2CityGML3 guideline recommends:

```
CityObjectGroup "intersection-NW-pole-cluster"  (logical grouping)
  ├── role="pole"        → CityFurniture "pole-1234"        (class=pole)
  ├── role="trafficLight" → CityFurniture "tl-r1"            (class=trafficLight)
  ├── role="trafficSign"  → CityFurniture "sign-priority"    (class=trafficSign)
  ├── role="trafficSign"  → CityFurniture "sign-noEntry"     (class=trafficSign)
  └── role="trafficLight" → CityFurniture "tl-r2"            (class=trafficLight, mounted higher)
```

This pattern groups physically-connected furniture into one logical CityObjectGroup so applications can render / query / animate the whole cluster together.

## 8.1.7 — Country-specific traffic-sign codes

Per Road2CityGML3 § 6.1: many countries use standardized codes to identify traffic-sign types. The recommendation is to use the **national code as the `class` codespace value** — e.g. for Germany, `Z 274.1` (Verkehrszeichen, Vereinheitlichungsnummer) or for Qatar, MOI sign-codes; for OpenDRIVE-derived datasets, the OpenDRIVE Signal Reference catalog code (see [opendrive.md Part 11](opendrive.md#11--signal-reference-catalog)).

A typical encoding:

```xml
<frn:CityFurniture gml:id="sign-doha-corniche-12">
  <core:lod0Point>
    <gml:Point srsName="EPSG:32638"><gml:pos>700123.45 2789456.78 12.5</gml:pos></gml:Point>
  </core:lod0Point>
  <frn:class codeSpace="https://www.moi.gov.qa/codelists/trafficSigns">B14</frn:class>
  <frn:function codeSpace="https://www.sig3d.org/codelists/standard/CityFurnitureFunction">1000</frn:function>
  <core:lod2ImplicitRepresentation>
    <core:ImplicitGeometry>
      <core:libraryObject>https://library.example.com/signs/MOI-B14.glb</core:libraryObject>
      <core:mimeType>model/gltf-binary</core:mimeType>
      <core:transformationMatrix>1 0 0 0  0 1 0 0  0 0 1 0  0 0 0 1</core:transformationMatrix>
      <core:referencePoint>
        <gml:Point><gml:pos>700123.45 2789456.78 14.0</gml:pos></gml:Point>
      </core:referencePoint>
    </core:ImplicitGeometry>
  </core:lod2ImplicitRepresentation>
</frn:CityFurniture>
```

## 8.1.8 — UML — CityFurniture

![UML — CityFurniture model](_sources/citygml/spec_20_010/_images/figure-029.png)
*Figure 29 — UML diagram of CityGML's City Furniture model.*

![ADE classes and Code Lists of CityFurniture](_sources/citygml/spec_20_010/_images/figure-030.png)
*Figure 30 — ADE classes and Code Lists of the CityGML CityFurniture module.*

## 8.2 — CityObjectGroup module (clauses 7.5, 8.5)

The `CityObjectGroup` module supports user-defined application-specific aggregation of city objects. Examples (from clause 7.5):

- All buildings in a specific region (cadastral district, administrative ward)
- The result of a query (e.g. all buildings with `function = hospital`)
- Objects put together for visualization (e.g. all street furniture in the historic district)
- Composite physical structures (e.g. all CityFurniture mounted on one pole, see Part 8.1.6)
- Cadastral parcels (a parcel is a logical group of buildings + plant cover + paved areas)

## 8.2.1 — `CityObjectGroup` class (clause 8.5.1.1)

`«TopLevelFeatureType»`. Subclass of `AbstractLogicalSpace`.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `groupMember` | `Role` (object type, see 8.2.2) | `[1..*]` | All members of the group |
| `parent` | reference to `AbstractCityObject` | `[0..1]` | Optional parent city object — gives the group a hierarchical anchor (e.g. an Intersection grouping its CityFurniture has the Intersection as parent) |
| `class` | `CityObjectGroupClassValue` (codelist `8.5.4.1`) | `[0..1]` | Broad grouping kind |
| `function` | `CityObjectGroupFunctionValue` (codelist `8.5.4.2`) | `[0..*]` | Thematic purpose |
| `usage` | `CityObjectGroupUsageValue` (codelist `8.5.4.3`) | `[0..*]` | Actual use |
| `adeOfCityObjectGroup` | `ADEOfCityObjectGroup` | `[0..*]` | ADE hook |

`CityObjectGroupFunctionValue` recommended SIG3D values:

| Code | Name | Use |
|---|---|---|
| 1000 | `tourism` | Tourist-attraction grouping |
| 1010 | `cadastralParcel` | Cadastral parcel grouping |
| 1020 | `historicalDistrict` | Historic-conservation district |
| 1030 | `marketingArea` | Commercial-zone grouping |
| 1040 | `enclave` | Geographic enclave |
| 1050 | `cluster` | Spatial cluster (proximity-based) |
| 1060 | `compound` | Building compound (campus-style aggregation) |
| 1070 | `simulationGroup` | Group used as input to a simulation |
| 1080 | `visualization` | Group used for visualization (e.g. "show all benches in red") |

## 8.2.2 — `Role` class (clause 8.5.1.2)

`«ObjectType»` — a typed-membership wrapper.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `role` | `Code` (string with optional codespace) | `[0..1]` | Application-specific role-of-this-member-in-this-group (e.g. `pole`, `trafficLight`, `trafficSign`, `parent-building`, `child-building`, `representative`) |
| `groupMember` | reference to `AbstractCityObject` | `[1..1]` | The actual member |

The `role` value has an optional codespace — applications can publish their own role vocabularies.

## 8.2.3 — Recursion + nesting

`CityObjectGroup` is itself a `«TopLevelFeatureType»` — meaning a `CityObjectGroup` can be a member of *another* `CityObjectGroup`. Pattern:

```
CityObjectGroup "city-of-Doha"
  ├── role="district" → CityObjectGroup "Corniche-district"
  │     ├── role="building" → Building "tower-1"
  │     ├── role="building" → Building "tower-2"
  │     └── role="streetSegment" → CityObjectGroup "corniche-street"
  │           ├── role="road" → Road "corniche-road"
  │           ├── role="furniture" → CityFurniture "lamp-1"
  │           └── role="furniture" → CityFurniture "lamp-2"
  ├── role="district" → CityObjectGroup "West-Bay-district"
  └── role="district" → CityObjectGroup "Souk-Waqif-district"
```

The recursion has no depth limit. Beware: cyclic groups (group A contains B, B contains A) violate the implicit acyclicity invariant — no validator check exists in the spec, but most consumers assume DAG structure.

## 8.2.4 — UML — CityObjectGroup

![UML — CityObjectGroup model](_sources/citygml/spec_20_010/_images/figure-031.png)
*Figure 31 — UML diagram of the City Object Group Model.*

![ADE classes of the CityObjectGroup module](_sources/citygml/spec_20_010/_images/figure-032.png)
*Figure 32 — ADE classes of the CityGML CityObjectGroup module.*

![Codelists from the CityObjectGroup module](_sources/citygml/spec_20_010/_images/figure-033.png)
*Figure 33 — Codelists from the CityGML CityObjectGroup module.*

## 8.3 — Generics module (clauses 7.7, 8.7)

The "escape hatch" for ad-hoc data — application-specific concepts that don't merit their own ADE schema.

## 8.3.1 — Generic feature classes

Four feature classes — all `«TopLevelFeatureType»` (except `GenericThematicSurface`):

| Class | Stereotype | Subclass-of | Use |
|---|---|---|---|
| `GenericLogicalSpace` (`8.7.1.1`) | `«TopLevelFeatureType»` | `AbstractLogicalSpace` | Placeholder for a thematic logical space not covered by an existing module — e.g. a city-zone ADE under development |
| `GenericOccupiedSpace` (`8.7.1.2`) | `«TopLevelFeatureType»` | `AbstractOccupiedSpace` | Placeholder for a volumetric occupied object (e.g. a stockpile, a temporary container, a market stall) |
| `GenericUnoccupiedSpace` (`8.7.1.4`) | `«TopLevelFeatureType»` | `AbstractUnoccupiedSpace` | Placeholder for a volumetric unoccupied space (e.g. a privacy zone, a noise-impact area) |
| `GenericThematicSurface` (`8.7.1.3`) | `«FeatureType»` | `AbstractThematicSurface` | Placeholder for an arbitrary boundary surface — e.g. graffiti regions, painted text on walls, decorative panels, vehicle-parking rectangles |

Each carries the standard triple — `class`, `function`, `usage` — with its own (open) codelist:

| Class | Class codelist | Function codelist | Usage codelist |
|---|---|---|---|
| `GenericLogicalSpace` | `GenericLogicalSpaceClassValue` (`8.7.4.1`) | `GenericLogicalSpaceFunctionValue` (`8.7.4.2`) | `GenericLogicalSpaceUsageValue` (`8.7.4.3`) |
| `GenericOccupiedSpace` | `GenericOccupiedSpaceClassValue` (`8.7.4.4`) | `GenericOccupiedSpaceFunctionValue` (`8.7.4.5`) | `GenericOccupiedSpaceUsageValue` (`8.7.4.6`) |
| `GenericUnoccupiedSpace` | `GenericUnoccupiedSpaceClassValue` (`8.7.4.10`) | `GenericUnoccupiedSpaceFunctionValue` (`8.7.4.11`) | `GenericUnoccupiedSpaceUsageValue` (`8.7.4.12`) |
| `GenericThematicSurface` | `GenericThematicSurfaceClassValue` (`8.7.4.7`) | `GenericThematicSurfaceFunctionValue` (`8.7.4.8`) | `GenericThematicSurfaceUsageValue` (`8.7.4.9`) |

## 8.3.2 — Typed generic attributes (clause 8.7.5)

Eight typed-attribute classes — all `«DataType»`, all subclass of `AbstractGenericAttribute` (Core):

| Class | Value type | Multiplicity of value | Use |
|---|---|---|---|
| `StringAttribute` (`8.7.5.11`) | `CharacterString` | `[1..1]` | String-valued attribute |
| `IntAttribute` (`8.7.5.9`) | `Integer` | `[1..1]` | Integer attribute |
| `DoubleAttribute` (`8.7.5.7`) | `Real` | `[1..1]` | Floating-point attribute |
| `MeasureAttribute` (`8.7.5.10`) | `Measure` | `[1..1]` | Number + unit-of-measure |
| `DateAttribute` (`8.7.5.6`) | `Date` | `[1..1]` | Date attribute |
| `UriAttribute` (`8.7.5.12`) | `URI` | `[1..1]` | URI-valued attribute (e.g. for external linkages without using `ExternalReference`) |
| `CodeAttribute` (`8.7.5.5`) | `Code` (string + codespace URI) | `[1..1]` | Codelist-valued attribute |
| `GenericAttributeSet` (`8.7.5.8`) | `0..* AbstractGenericAttribute` | recursive | Aggregate / namespace for grouped attributes |

Every typed attribute also carries `name: CharacterString [1..1]`. Attached to any `AbstractCityObject` via the `genericAttribute: 0..* AbstractGenericAttribute` association (declared in Core).

## 8.3.3 — Use-case patterns

Three typical patterns:

### Pattern A — runtime-configurable per-feature properties

```xml
<bldg:Building gml:id="bldg-001">
  <core:genericAttribute>
    <gen:DoubleAttribute name="energyConsumptionKWh" value="125000.5"/>
  </core:genericAttribute>
  <core:genericAttribute>
    <gen:StringAttribute name="ownerName" value="Acme Properties Ltd."/>
  </core:genericAttribute>
  <core:genericAttribute>
    <gen:DateAttribute name="lastInspection" value="2025-03-15"/>
  </core:genericAttribute>
  <core:genericAttribute>
    <gen:UriAttribute name="iconURL" value="https://example.com/icons/bldg-001.png"/>
  </core:genericAttribute>
</bldg:Building>
```

### Pattern B — namespaced grouped attributes via `GenericAttributeSet`

```xml
<core:genericAttribute>
  <gen:GenericAttributeSet name="energyAudit2025">
    <gen:DoubleAttribute name="annualEnergyKWh" value="125000.5"/>
    <gen:DoubleAttribute name="solarPanelOutputKWh" value="15000.0"/>
    <gen:DateAttribute name="auditDate" value="2025-09-15"/>
    <gen:StringAttribute name="auditorOrganization" value="National Energy Office"/>
  </gen:GenericAttributeSet>
</core:genericAttribute>
```

### Pattern C — generic feature for an as-yet-unmodelled element type

```xml
<gen:GenericOccupiedSpace gml:id="market-stall-12">
  <gen:class codeSpace="https://example.com/codelists/markets">temporaryStall</gen:class>
  <gen:function>retail</gen:function>
  <core:lod0Point>
    <gml:Point srsName="EPSG:32638"><gml:pos>700100 2789400 12.0</gml:pos></gml:Point>
  </core:lod0Point>
  <core:genericAttribute>
    <gen:StringAttribute name="vendorName" value="Souk Waqif Spice Co."/>
  </core:genericAttribute>
  <core:validFrom>2025-12-15T08:00:00</core:validFrom>
  <core:validTo>2026-01-05T20:00:00</core:validTo>
</gen:GenericOccupiedSpace>
```

The temporary holiday-market stall is real, occupies a real volume, has business attributes — but no thematic CityGML class fits. `GenericOccupiedSpace` carries it without ADE work.

## 8.3.4 — Generic-attribute name conventions

Per the Users Guide:

- Attribute names SHOULD be **camelCase** matching CityGML conventions.
- Names SHOULD be domain-prefixed if the attribute belongs to an application namespace (e.g. `energyAudit:annualEnergyKWh`).
- An external **register** SHOULD publish attribute names + their semantics — application interoperability requires consumers to know what `vendorName` means.
- Reusable attribute sets SHOULD use `GenericAttributeSet` for namespacing.

## 8.3.5 — UML — Generics

![UML — Generics model](_sources/citygml/spec_20_010/_images/figure-037.png)
*Figure 37 — UML diagram of the Generics Model.*

![ADE classes of the Generics module](_sources/citygml/spec_20_010/_images/figure-038.png)
*Figure 38 — ADE classes of the CityGML Generics module.*

![Codelists from the Generics module](_sources/citygml/spec_20_010/_images/figure-039.png)
*Figure 39 — Codelists from the CityGML Generics module.*

## 8.3.6 — Generics vs ADE — when to use which

| Scenario | Use |
|---|---|
| Single-application data, names known only at runtime | **Generics** — generic attributes |
| Single-application data, recurring across many features, well-defined names | **Generics** with `GenericAttributeSet` for namespacing |
| One-off feature type that doesn't need to be validated by other tools | **GenericOccupiedSpace** / `GenericLogicalSpace` |
| Cross-organization standardized extension, validated by tools, stacked with other extensions | **ADE** — define a per-namespace UML/XSD schema |
| New feature class meant to become a future CityGML standard | **ADE**, then propose addition to next CityGML version |

# 9 — LandUse, Relief, Vegetation, WaterBody

The "outdoors" thematic modules — polygonal land regions, terrain, plants, water.

## 9.1 — LandUse module (clauses 7.8, 8.8)

A `LandUse` is *an area of the Earth's surface dedicated to a specific land use or having a specific land cover with or without vegetation, such as sand, rock, mud flats, forest, grasslands, or wetlands.* (Clause 8.8.1.1).

## 9.1.1 — `LandUse` class (clause 8.8.1.1)

`«TopLevelFeatureType»`. Subclass of `AbstractThematicSurface` — i.e. **LandUse is a SpaceBoundary, not a Space**. This is a CityGML 3.0 change vs CityGML 2.0 (where LandUse was a top-level feature).

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `LandUseClassValue` (codelist `8.8.4.1`) | `[0..1]` | The specific land-use type |
| `function` | `LandUseFunctionValue` (codelist `8.8.4.2`) | `[0..*]` | Designed purpose |
| `usage` | `LandUseUsageValue` (codelist `8.8.4.3`) | `[0..*]` | Actual use |
| `adeOfLandUse` | `ADEOfLandUse` | `[0..*]` | ADE hook |
| (inherited from `AbstractThematicSurface`) | per-LOD `lod{0,1,2,3}MultiSurface`, per-LOD `lod{0,2,3}MultiCurve`, point cloud, area | inherited | |

Geometry: `MultiSurface` at LOD0/2/3, `MultiCurve` at LOD0/2/3. Most commonly `lod0MultiSurface` for cadastral-style flat land-use layers.

## 9.1.2 — `LandUseClassValue` — recommended SIG3D values

The most useful land-use codes (SIG3D-recommended, INSPIRE-aligned, partly aligned with European CORINE Land Cover):

### Built-up classes

| Code | Name | Description |
|---|---|---|
| 1000 | `residentialArea` | Predominantly housing |
| 1010 | `denseUrbanArea` | High-density mixed-use |
| 1020 | `commercialArea` | Predominantly retail/office |
| 1030 | `industrialArea` | Predominantly factories/warehouses |
| 1040 | `mixedUseArea` | Residential + commercial mix |
| 1050 | `harborArea` | Port / dock area |
| 1060 | `airportArea` | Airport zones (terminals, runways, taxiways) |
| 1070 | `railwayArea` | Rail-yards, marshalling yards, depots |
| 1080 | `recreationalArea` | Parks, sports fields, allotments, playgrounds |
| 1090 | `cemeteryArea` | Cemeteries, columbaria |
| 1100 | `landfillArea` | Waste-disposal sites |
| 1110 | `quarryArea` | Mineral-extraction sites |
| 1120 | `constructionSiteArea` | Active construction zones |
| 1130 | `parkingArea` | Surface parking lots (when not modelled as Square) |

### Agricultural classes

| Code | Name | Description |
|---|---|---|
| 1200 | `agriculturalArea` | Cropland, fields |
| 1210 | `pastureArea` | Grazing land |
| 1220 | `vineyardArea` | Vineyards |
| 1230 | `orchardArea` | Tree fruit / nut farms |
| 1240 | `gardenAllotment` | Community garden plots |
| 1250 | `farmstead` | Farm buildings + immediate surroundings |
| 1260 | `pondAquacultureArea` | Fish farms, shrimp farms |

### Natural classes

| Code | Name | Description |
|---|---|---|
| 1300 | `forestArea` | Forest / woodland |
| 1310 | `meadow` | Open grassland |
| 1320 | `heath` | Heath / scrubland |
| 1330 | `bareRockArea` | Exposed bedrock |
| 1340 | `bareSoilArea` | Exposed soil |
| 1350 | `dunes` | Sand dunes |
| 1360 | `glacier` | Permanent ice / glacier |
| 1370 | `wetland` | Marsh, swamp, peatland |
| 1380 | `desertArea` | Arid desert |
| 1390 | `coastalArea` | Beach, coast, intertidal zone |

### Water classes (LandUse as boundary; `WaterBody` is the parallel concept)

| Code | Name | Description |
|---|---|---|
| 1400 | `inlandWaterArea` | Lakes, rivers, ponds (when modelled as land cover, not as `WaterBody`) |
| 1410 | `marineWaterArea` | Coastal sea / ocean (when modelled as boundary) |

### Infrastructure classes

| Code | Name | Description |
|---|---|---|
| 1500 | `transportationArea` | Roads, rail (when modelled at landuse level rather than per-Road) |
| 1510 | `energyInfrastructureArea` | Power-station grounds, electrical-substation grounds |
| 1520 | `waterInfrastructureArea` | Water-treatment plants, reservoirs |
| 1530 | `telecomArea` | Telecom infrastructure |

### Catch-all

| 9999 | `other` / `unknown` | (open codelist — applications add their own values) |

## 9.1.3 — UML — LandUse

![UML — LandUse model](_sources/citygml/spec_20_010/_images/figure-040.png)
*Figure 40 — UML diagram of the Land Use Model.*

![ADE classes of the LandUse module](_sources/citygml/spec_20_010/_images/figure-041.png)
*Figure 41 — ADE classes of the CityGML Land Use module.*

![Codelists from the LandUse module](_sources/citygml/spec_20_010/_images/figure-042.png)
*Figure 42 — Codelists from the CityGML Land Use module.*

## 9.2 — Relief module (clauses 7.10, 8.10)

The Relief module supports terrain representation. CityGML supports terrain at different LODs / accuracies / resolutions. Terrain may be specified as:

- a **regular raster or grid** (`RasterRelief`)
- a **TIN (triangulated irregular network)** (`TINRelief`)
- by **break-lines** (`BreaklineRelief`)
- by **mass points** (`MassPointRelief`)

A single `ReliefFeature` may aggregate multiple components — e.g. a TIN component covering a large area + breakline-relief components for cliffs / ridges + mass-point-relief components for high-detail areas.

## 9.2.1 — `ReliefFeature` class (clause 8.10.1.5)

`«TopLevelFeatureType»`. Subclass of `AbstractSpaceBoundary` — i.e. terrain is a SpaceBoundary (the boundary between underground and above-ground spaces).

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `reliefComponent` | `AbstractReliefComponent` | `[1..*]` | Aggregated terrain components |
| `lod` | `IntegerBetween0and3` | `[1..1]` | LOD of the relief feature as a whole |
| `adeOfReliefFeature` | `ADEOfReliefFeature` | `[0..*]` | ADE hook |

## 9.2.2 — `AbstractReliefComponent` class (clause 8.10.1.1)

`«FeatureType»`. Abstract base. Subclass of `AbstractSpaceBoundary`.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `lod` | `IntegerBetween0and3` | `[1..1]` | LOD of the component |
| `extent` | `GM_Surface` | `[0..1]` | The 2-D polygonal area of validity (with constraint: must be a single GM_Polygon patch) |
| `adeOfAbstractReliefComponent` | `ADEOfAbstractReliefComponent` | `[0..*]` | ADE hook |

The `extent` polygon defines *where* the component applies — used to clip / merge multiple components (e.g. a coarse TIN covering a city + a high-detail RasterRelief covering only the airport).

## 9.2.3 — `TINRelief` (clause 8.10.1.6)

A terrain represented as a **triangulated irregular network**.

| Association | Type | Multiplicity |
|---|---|---|
| `tin` | `GM_TriangulatedSurface` | `[1..1]` |
| (inherited) `lod`, `extent` | | inherited |

TIN is the most common LiDAR-derived terrain format — variable triangle density (denser where features warrant detail).

## 9.2.4 — `RasterRelief` (clause 8.10.1.4)

A terrain represented as a **regular raster grid** — DEM as a grid of cells with elevation values.

| Association | Type | Multiplicity |
|---|---|---|
| `grid` | `CV_DiscreteGridPointCoverage` (ISO 19123) | `[1..1]` |

The `grid` is a coverage with a regular spatial resolution (e.g. 1 m × 1 m pixels). External raster files (GeoTIFF, ENVI, ARC ASCII Grid) are referenced via the coverage's metadata.

## 9.2.5 — `MassPointRelief` (clause 8.10.1.3)

A terrain represented as **unstructured 3D points** — typically raw LiDAR returns or photogrammetric point clouds.

| Association | Type | Multiplicity |
|---|---|---|
| `pointCloud` | `AbstractPointCloud` | `[0..1]` |
| `reliefPoints` | `GM_MultiPoint` | `[0..1]` |

Either inline `reliefPoints` (small point sets) or external `pointCloud` (bulk LiDAR via LAS/LAZ). MassPointRelief is the input typically processed into `TINRelief` or `RasterRelief` for visualization, but can be retained for high-fidelity analysis.

## 9.2.6 — `BreaklineRelief` (clause 8.10.1.2)

A terrain represented as **3-D feature lines** — ridges, valleys, scarps, ditches, edges, building-foundation lines.

| Association | Type | Multiplicity |
|---|---|---|
| `breaklines` | `GM_MultiCurve` | `[0..1]` |
| `ridgeOrValleyLines` | `GM_MultiCurve` | `[0..1]` |

The two associations distinguish:

- `breaklines` — discontinuities in slope (kerbstones, edge of paving, retaining-wall tops, ditch bottoms)
- `ridgeOrValleyLines` — slope-orientation transitions (top of ridge, bottom of valley)

Breakline-relief is typically supplementary to TIN-relief — the breaklines guide TIN triangulation so triangle edges align with feature lines.

## 9.2.7 — Combining components

A typical ReliefFeature for a city:

```
ReliefFeature gml:id="city-dem-2025" lod=2
  ├── reliefComponent: RasterRelief lod=2  extent=<full city polygon>
  │     grid: <DEM 1m × 1m raster from LiDAR>
  ├── reliefComponent: BreaklineRelief lod=2  extent=<full city polygon>
  │     breaklines: <kerbstones, retaining walls — extracted from LiDAR returns>
  │     ridgeOrValleyLines: <ridges, valleys — extracted from contour analysis>
  └── reliefComponent: TINRelief lod=3  extent=<airport polygon>
        tin: <0.1 m triangulated mesh of airport runways/taxiways>
```

The application interprets multiple components per geographic location by precedence: high-LOD components override low-LOD components in their `extent` polygon.

## 9.2.8 — UML — Relief

![UML — Relief module](_sources/citygml/spec_20_010/_images/figure-045.png)
*Figure 45 — UML diagram of Relief module.*

![ADE classes of the Relief module](_sources/citygml/spec_20_010/_images/figure-046.png)
*Figure 46 — ADE classes of the CityGML Relief module.*

## 9.3 — Vegetation module (clauses 7.12, 8.12)

CityGML's vegetation model distinguishes:

- **`SolitaryVegetationObject`** — individual vegetation objects (trees, shrubs, individual bushes)
- **`PlantCover`** — vegetation areas / biotopes (forests, plant communities, lawns, hedges)

Both inherit from `AbstractVegetationObject` which itself inherits from `AbstractOccupiedSpace` — vegetation occupies space.

## 9.3.1 — `SolitaryVegetationObject` (clause 8.12.1.3)

`«TopLevelFeatureType»`. An individual tree, shrub, or other discrete plant.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `SolitaryVegetationObjectClassValue` (codelist `8.12.4.4`) | `[0..1]` | Type — `1000`=tree, `1010`=shrub, `1020`=other |
| `function` | `SolitaryVegetationObjectFunctionValue` (codelist `8.12.4.5`) | `[0..*]` | Designed purpose — `1000`=ornamental, `1010`=fruitProducing, `1020`=shade, `1030`=windbreak, `1040`=privacyScreen |
| `usage` | `SolitaryVegetationObjectUsageValue` (codelist `8.12.4.6`) | `[0..*]` | Actual use |
| `species` | `SpeciesValue` (codelist `8.12.4.7`) | `[0..1]` | Botanical species name |
| `height` | `Length` | `[0..1]` | Distance from highest point of vegetation to lowest point of terrain at the bottom of the object |
| `trunkDiameter` | `Length` | `[0..1]` | Trunk diameter (typically at breast height — DBH) |
| `crownDiameter` | `Length` | `[0..1]` | Crown / canopy diameter |
| `rootBallDiameter` | `Length` | `[0..1]` | Root-ball diameter — for replanting calculations |
| `maxRootBallDepth` | `Length` | `[0..1]` | Vertical distance from lowest root-ball point to terrain |
| `adeOfSolitaryVegetationObject` | `ADEOfSolitaryVegetationObject` | `[0..*]` | ADE hook |
| (inherited from `AbstractOccupiedSpace`) | per-LOD geometry, per-LOD implicit representation, per-LOD TIC, point cloud, boundary | inherited | |

`SpeciesValue` is an open codelist — recommended codespaces:

| Codespace | Source | Example value |
|---|---|---|
| GBIF backbone taxonomy | <https://www.gbif.org/species> | `5285520` (= *Phoenix dactylifera*, Date Palm) |
| ITIS | <https://www.itis.gov> | `28765` (= *Phoenix dactylifera*) |
| Catalog of Life | <https://www.catalogueoflife.org> | `4ZXR8` (= *Phoenix dactylifera*) |
| Plain Latin name | `urn:species:scientific` | `Phoenix dactylifera` |
| USDA PLANTS | `https://plants.usda.gov` | `PHDA4` (US-only) |

## 9.3.2 — `PlantCover` (clause 8.12.1.2)

`«TopLevelFeatureType»`. A space covered by vegetation (a forest, hedge, lawn, garden, plant community).

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `PlantCoverClassValue` (codelist `8.12.4.1`) | `[0..1]` | Type — `1000`=forest, `1010`=hedge, `1020`=grassland, `1030`=meadow, `1040`=garden |
| `function` | `PlantCoverFunctionValue` (codelist `8.12.4.2`) | `[0..*]` | Designed purpose |
| `usage` | `PlantCoverUsageValue` (codelist `8.12.4.3`) | `[0..*]` | Actual use |
| `averageHeight` | `Length` | `[0..1]` | Mean canopy height |
| `minHeight` | `Length` | `[0..1]` | Minimum canopy height |
| `maxHeight` | `Length` | `[0..1]` | Maximum canopy height |
| `adeOfPlantCover` | `ADEOfPlantCover` | `[0..*]` | ADE hook |
| (inherited) | per-LOD geometry | inherited | |

### `PlantCoverClassValue` — recommended SIG3D values

| Code | Name | Examples |
|---|---|---|
| 1000 | `forest` | Coniferous, deciduous, mixed forest |
| 1010 | `hedge` | Hedgerow boundary |
| 1020 | `lowGrass` | Lawn, pasture |
| 1030 | `tallGrass` | Steppe, savannah |
| 1040 | `reeds` | Reed beds, wetland reeds |
| 1050 | `bambooThicket` | Bamboo grove |
| 1060 | `mossLichenCommunity` | Tundra moss / lichen mat |
| 1070 | `cropland` | Annual / perennial cropland |
| 1080 | `orchard` | Tree-fruit orchard |
| 1090 | `vineyard` | Vineyard |
| 1100 | `garden` | Domestic garden |

### `PlantCoverFunctionValue` — recommended values

| Code | Name |
|---|---|
| 1000 | `ornamental` |
| 1010 | `commercialAgriculture` |
| 1020 | `windbreak` |
| 1030 | `noiseAbatement` |
| 1040 | `erosionControl` |
| 1050 | `urbanCooling` |
| 1060 | `habitatProvision` |
| 1070 | `recreation` |

## 9.3.3 — UML — Vegetation

![UML — Vegetation model](_sources/citygml/spec_20_010/_images/figure-050.png)
*Figure 50 — UML diagram of the Vegetation Model.*

![ADE classes of the Vegetation module](_sources/citygml/spec_20_010/_images/figure-051.png)
*Figure 51 — ADE classes of the CityGML Vegetation module.*

![Codelists from the Vegetation module](_sources/citygml/spec_20_010/_images/figure-052.png)
*Figure 52 — Codelists from the CityGML Vegetation module.*

## 9.4 — WaterBody module (clauses 7.14, 8.14)

The WaterBody module supports thematic + 3D-geometry representation of rivers, canals, lakes, basins. Per clause 8.14: it does **NOT** include hydrological dynamics or fluid flow — those are out of scope (and live in WaterML, OGC's separate hydrological standard).

## 9.4.1 — `WaterBody` class (clause 8.14.1.2)

`«TopLevelFeatureType»`. Subclass of `AbstractOccupiedSpace` — water occupies volume.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `boundary` | `AbstractWaterBoundarySurface` | `[1..*]` | Surfaces bounding the water body |
| `class` | `WaterBodyClassValue` (codelist `8.14.4.1`) | `[0..1]` | Type of water body |
| `function` | `WaterBodyFunctionValue` (codelist `8.14.4.2`) | `[0..*]` | Designed purpose |
| `usage` | `WaterBodyUsageValue` (codelist `8.14.4.3`) | `[0..*]` | Actual use |
| `adeOfWaterBody` | `ADEOfWaterBody` | `[0..*]` | ADE hook |
| (inherited from `AbstractOccupiedSpace`) | per-LOD geometry, per-LOD implicit, per-LOD TIC, point cloud | inherited | |

### `WaterBodyClassValue` — recommended SIG3D values

| Code | Name | Examples |
|---|---|---|
| 1000 | `lake` | Natural standing water body |
| 1010 | `pond` | Small standing water body (< 0.5 km²) |
| 1020 | `river` | Natural flowing water body |
| 1030 | `stream` | Small flowing water body |
| 1040 | `canal` | Artificial water channel |
| 1050 | `reservoir` | Artificially impounded water (e.g. behind dam) |
| 1060 | `basin` | Stilling basin, retention basin |
| 1070 | `harbour` | Harbour, marina |
| 1080 | `estuary` | River mouth |
| 1090 | `lagoon` | Coastal lagoon |
| 1100 | `coastalSea` | Coastal sea / continental shelf |
| 1110 | `puddle` | Temporary water |
| 1120 | `ditch` | Small drainage channel |
| 1130 | `fairway` | Designated navigable channel within larger body |

## 9.4.2 — Boundary surface classes

`AbstractWaterBoundarySurface` (`8.14.1.1`) is the abstract base. Subclass of `AbstractThematicSurface`.

Three concrete subclasses:

### `WaterSurface` (`8.14.1.4`)

The upper exterior interface — water ↔ atmosphere boundary.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `waterLevel` | `WaterLevelValue` (codelist `8.14.4.4`) | `[0..1]` | Which water level the surface represents |
| `adeOfWaterSurface` | `ADEOfWaterSurface` | `[0..*]` | ADE hook |

`WaterLevelValue` recommended values:

| Code | Name | Definition |
|---|---|---|
| `meanLevel` | Mean Sea Level / Mean Lake Level | The averaged level over a long observation period |
| `lowestLevel` | Lowest Recorded Level | Lowest level ever observed |
| `highestLevel` | Highest Recorded Level | Highest level ever observed |
| `meanLowLevel` | Mean Low Water | Mean of low tide / low-flow levels |
| `meanHighLevel` | Mean High Water | Mean of high tide / high-flow levels |
| `meanLowSpringLevel` | Mean Low Water Springs | Mean of low waters at spring tides |
| `meanHighSpringLevel` | Mean High Water Springs | Mean of high waters at spring tides |
| `meanLowNeapLevel` | Mean Low Water Neaps | At neap tides |
| `meanHighNeapLevel` | Mean High Water Neaps | At neap tides |
| `currentLevel` | Current Level | Real-time observation (use with `Dynamizer` for time-series) |

### `WaterGroundSurface` (`8.14.1.3`)

The bottom exterior boundary — bed of the water body.

Inherits all of `AbstractThematicSurface`. No own attributes beyond `adeOfWaterGroundSurface`.

### `(ClosureSurface)` (Core)

Virtual surface for partial water bodies (e.g. river segment that ends at a dataset boundary — the artificial cross-section is sealed by a `ClosureSurface`).

## 9.4.3 — Modelling pattern: a river segment

```
WaterBody gml:id="river-thames-segment-12"
  class=river
  function=navigation
  usage=navigation,recreation
  ├── lod2Solid: <volumetric water body — top, bottom, and two end-cap closure surfaces>
  └── boundary:
        ├── WaterSurface "thames-12-top"  (lod2MultiSurface, waterLevel=meanLevel)
        ├── WaterGroundSurface "thames-12-bed"  (lod2MultiSurface)
        ├── ClosureSurface "thames-12-upstream-cap"  (virtual cross-section at upstream end)
        └── ClosureSurface "thames-12-downstream-cap"  (virtual cross-section at downstream end)
```

The Solid is sealed by the four boundary surfaces. The closure surfaces are virtual — renderers suppress them while volume calculations honour them.

## 9.4.4 — UML — WaterBody

![UML — WaterBody model](_sources/citygml/spec_20_010/_images/figure-055.png)
*Figure 55 — UML diagram of the Water Body Model.*

![ADE classes of the WaterBody module](_sources/citygml/spec_20_010/_images/figure-056.png)
*Figure 56 — ADE classes of the CityGML Water Body module.*

![Codelists from the WaterBody module](_sources/citygml/spec_20_010/_images/figure-057.png)
*Figure 57 — Codelists from the CityGML Water Body module.*

## 9.5 — PointCloud module (clauses 7.9, 8.9)

The PointCloud module supports point-cloud-as-feature-geometry — every CityGML feature can carry a point cloud as its geometric representation, alongside or instead of CAD/B-Rep geometry.

## 9.5.1 — `PointCloud` class (clause 8.9.1.1)

`«FeatureType»`. Subclass of `AbstractPointCloud` (Core).

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `points` | `GM_MultiPoint` | `[0..1]` | Inline 3-D point set |
| `pointFile` | `URI` | `[0..1]` | URI of external point-cloud file (LAS, LAZ, PLY, E57, XYZ) |
| `pointFileSrsName` | `CharacterString` | `[0..1]` | CRS used by the external file |
| `mimeType` | `MimeTypeValue` | `[0..1]` | MIME type of the external file |
| `adeOfPointCloud` | `ADEOfPointCloud` | `[0..*]` | ADE hook |

OCL constraint `inlineOrExternalPointCloud`: exactly one of inline `points` *or* the external-file triple (`pointFile` + `mimeType` + `pointFileSrsName`) is populated.

A PointCloud can be associated with any `AbstractCityObject` via `pointCloud: 0..1 AbstractPointCloud`. Examples:

- `MassPointRelief.pointCloud` — terrain points
- `Building.pointCloud` — point-cloud building shell
- `WallSurface.pointCloud` — per-wall LiDAR returns
- `CityFurniture.pointCloud` — point-cloud lamp post

## 9.5.2 — UML — PointCloud

![UML — PointCloud model](_sources/citygml/spec_20_010/_images/figure-043.png)
*Figure 43 — UML diagram of the Point Cloud Model.*

![ADE classes of the PointCloud module](_sources/citygml/spec_20_010/_images/figure-044.png)
*Figure 44 — ADE classes of the CityGML Point Cloud module.*

# 10 — Transportation module (clauses 7.11, 8.11)

> **Major rewrite in CityGML 3.0** — the OpenDRIVE / Lanelet2 / HD-map overlap is concentrated here. The Transportation module is the most relevant module for any HD-map application.

The Transportation module defines central elements of traffic infrastructure:

- transportation objects **`Road`**, **`Track`**, **`Square`** for movement of vehicles, bicycles, pedestrians
- transportation object **`Railway`** for movement of wheeled vehicles on rails
- transportation object **`Waterway`** for movement of vessels on or in water bodies

Per clause 8.11: *Transportation features may be represented as a network and/or as a collection of spaces or surface elements embedded in a three-dimensional space* — i.e. the same dataset can carry both a routable graph (linear) AND polygonal/volumetric surface representations.

## 10.1 — Class hierarchy

Sixteen classes in the Transportation module. The full inheritance chain:

```
AbstractTransportationSpace        «FeatureType»  (8.11.1.1)  → AbstractUnoccupiedSpace
  ├── Road                         «TopLevelFeatureType»  (8.11.1.10)
  ├── Track                        «TopLevelFeatureType»  (8.11.1.13)
  ├── Square                       «TopLevelFeatureType»  (8.11.1.12)
  ├── Railway                      «TopLevelFeatureType»  (8.11.1.9)
  ├── Waterway                     «TopLevelFeatureType»  (8.11.1.16)
  ├── Section                      «FeatureType»          (8.11.1.11)  — segment of a Road / Track / Railway / Waterway
  └── Intersection                 «FeatureType»          (8.11.1.7)   — shared crossing of multiple transportation objects

TrafficSpace                       «FeatureType»  (8.11.1.15)  → AbstractUnoccupiedSpace
AuxiliaryTrafficSpace              «FeatureType»  (8.11.1.3)   → AbstractUnoccupiedSpace
ClearanceSpace                     «FeatureType»  (8.11.1.4)   → AbstractUnoccupiedSpace
Hole                               «FeatureType»  (8.11.1.5)   → AbstractUnoccupiedSpace

TrafficArea                        «FeatureType»  (8.11.1.14)  → AbstractThematicSurface
AuxiliaryTrafficArea               «FeatureType»  (8.11.1.2)   → AbstractThematicSurface
Marking                            «FeatureType»  (8.11.1.8)   → AbstractThematicSurface
HoleSurface                        «FeatureType»  (8.11.1.6)   → AbstractThematicSurface
```

> **Important corrections** (vs my earlier doc): `AbstractTransportationSpace` subclasses `AbstractUnoccupiedSpace` — NOT `AbstractLogicalSpace`. Roads are unoccupied physical spaces (the volumetric space above the road is traversable air). `Marking` is a `«FeatureType»`, NOT a `«TopLevelFeatureType»` — Markings are owned by the parent transportation space.

![UML — Transportation model](_sources/citygml/spec_20_010/_images/figure-047.png)
*Figure 47 — UML diagram of the Transportation Model.*

![Streetspace context: road infrastructure + furniture + vegetation + buildings](_sources/citygml/road2citygml3/_images/streetspace.PNG)
*Streetspace model — combination of Transportation + CityFurniture + Vegetation + Building (illustration based on SketchUp model — Road2CityGML3 Figure 1).*

![CityGML 3.0 Transportation module overview](_sources/citygml/road2citygml3/_images/citygml3_transportation.png)
*Road2CityGML3 Figure 2 — UML overview of the CityGML 3.0 Transportation module.*

## 10.2 — Aggregation hierarchy: how roads decompose

The five **top-level** transportation features (`Road`, `Track`, `Railway`, `Waterway`, `Square`) decompose hierarchically:

```
Road / Track / Railway / Waterway
  ├── section: 0..* Section            → the linear segments
  └── intersection: 0..* Intersection  → the junction segments

Section / Intersection (each is a transportation space):
  ├── trafficSpace: 0..* TrafficSpace            → traversable spaces
  ├── auxiliaryTrafficSpace: 0..* AuxiliaryTrafficSpace  → adjacent non-traversable spaces
  ├── marking: 0..* Marking                       → painted markings on the road
  └── hole: 0..* Hole                             → manholes, drains

TrafficSpace
  ├── boundary: 1..* TrafficArea                  → ground surfaces
  └── clearanceSpace: 0..* ClearanceSpace         → overhead clearance envelopes

AuxiliaryTrafficSpace
  └── boundary: 1..* AuxiliaryTrafficArea         → ground surfaces (kerbs, medians, …)

Hole
  └── boundary: 1..* HoleSurface                  → surfaces of the opening
```

The exception: `Square` is *not* segmented into Sections / Intersections (per Road2CityGML3 § 3.9 — squares are unstructured / open). Squares decompose directly into `TrafficSpace` and `AuxiliaryTrafficSpace`.

## 10.3 — `Road` class (clause 8.11.1.10) — the central concept

`«TopLevelFeatureType»`. Subclass of `AbstractTransportationSpace`. The Road is the central concept — it is a **named, unique, top-level entity** representing an entire road as a whole (the entirety of "Corniche Street" or "Boulevard Saint-Germain").

### 10.3.1 — `Road` properties

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `section` | `Section` | `[1..*]` | All sections that are part of the road (composition) |
| `intersection` | `Intersection` | `[1..*]` | All intersections that are part of the road. Note: shared intersections are referenced (XLink) by the *other* roads; one of the roads owns the intersection |
| `class` | `RoadClassValue` (codelist `8.11.4.14`) | `[0..1]` | Specific road type — `1000`=street, `1010`=motorway, `1020`=highway, `1030`=ruralRoad, `1040`=urbanRoad, `1050`=residentialRoad |
| `function` | `RoadFunctionValue` (codelist `8.11.4.15`) | `[0..*]` | Designed function — `1000`=trunkRoad, `1010`=primaryRoad, `1020`=secondaryRoad, `1030`=tertiaryRoad, `1040`=accessRoad, `1050`=serviceRoad |
| `usage` | `RoadUsageValue` (codelist `8.11.4.16`) | `[0..*]` | Actual use |
| `adeOfRoad` | `ADEOfRoad` | `[0..*]` | ADE hook |
| (inherited from `AbstractTransportationSpace`) | `auxiliaryTrafficSpace`, `hole`, `trafficSpace`, `marking`, `occupancy`, `trafficDirection` | inherited | (see 10.4) |
| (inherited from `AbstractUnoccupiedSpace` → `AbstractCityObject`) | per-LOD geometry, `relatedTo`, `externalReference`, `appearance`, `dynamizer` | inherited | |

### 10.3.2 — Road authoring rules (per Road2CityGML3 § 3.1)

A Road MUST:

- contain a unique `gml:id` attribute.

A Road SHOULD:

- be **distinguished by individual names** stored as a `gml:name` attribute. Multiple `Road` features with the same name should be **separate Road objects** if the road is geographically disconnected (multi-segment same-name roads — e.g. two arms of a divided "Main Street"). For roads without names, **logical aggregations** of underlying sections/intersections should be used instead of an unnamed Road.
- **cover the entire width** of the corresponding transportation infrastructure including sidewalks, bicycle lanes, kerbstones, etc., adjacent to the carriageway. A Road is NOT just the driving lanes — it's the whole street-corridor extent.
- consist of individual `Section`s and `Intersection`s (not just one big polygon).

A Road CAN:

- contain multiple `function` and `usage` attributes.
- contain a `class` attribute.
- share `Intersection`s with other roads (via XLink — see 10.5).

### 10.3.3 — Long uninterrupted roads (motorways)

Long uninterrupted Roads such as freeways or motorways CAN be segmented into multiple `Section`s **directly connected to each other (without intermediate Intersections)** — Sections do NOT need to alternate with Intersections. (Per Road2CityGML3 § 3.2.)

![Three Road objects with shared Intersections](_sources/citygml/road2citygml3/_images/roads.PNG)
*Road2CityGML3 Figure 8 — Three Road objects (purple, yellow, green) with shared Intersections.*

## 10.4 — `AbstractTransportationSpace` (clause 8.11.1.1)

The abstract base of `Road`, `Track`, `Square`, `Railway`, `Waterway`, `Section`, `Intersection`. Defines the **shared** transportation properties:

| Association | Target | Multiplicity | Definition |
|---|---|---|---|
| `auxiliaryTrafficSpace` | `AuxiliaryTrafficSpace` | `[1..*]` | Aggregated adjacent non-traffic spaces (kerbs, medians, shoulders) |
| `hole` | `Hole` | `[1..*]` | Aggregated road-surface openings |
| `trafficSpace` | `TrafficSpace` | `[1..*]` | Aggregated traversable spaces |
| `marking` | `Marking` | `[1..*]` | Aggregated painted markings |

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `occupancy` | `Occupancy` (Core data type) | `[0..*]` | Information on residency of persons / vehicles in the transportation space |
| `trafficDirection` | `TrafficDirectionValue` (enum) | `[0..1]` | Direction of traffic flow relative to the linear geometry |
| `adeOfAbstractTransportationSpace` | `ADEOfAbstractTransportationSpace` | `[0..*]` | ADE hook |

`TrafficDirectionValue` (clause 8.11.6.2) — **3 enumerated values** (NOT 4; my earlier table was wrong):

| Value | Definition |
|---|---|
| `forwards` | Traffic flows in the direction of the corresponding linear geometry |
| `backwards` | Traffic flows in the opposite direction of the linear geometry |
| `both` | Traffic flows in both directions |

(The spec does NOT include `none` — bidirectional / no-traffic is encoded with `both` or by leaving the attribute unset.)

## 10.5 — `Section` and `Intersection` — segmentation pattern

Per clause 8.11 + Road2CityGML3 § 3.2: Roads (or Tracks, Railways, Waterways) **should be decomposed into individual Sections and Intersections.** This is the universal pattern.

### 10.5.1 — `Section` (clause 8.11.1.11)

A transportation space that is a segment of a Road / Track / Railway / Waterway. `«FeatureType»`, subclass of `AbstractTransportationSpace`.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `SectionClassValue` (codelist `8.11.4.17`) | `[0..1]` | Type — `roadCorridor`, `deadEnd`, `culDeSac`, `entryRamp`, `exitRamp`, `mergeLane` |
| `adeOfSection` | `ADEOfSection` | `[0..*]` | ADE hook |
| (inherited) full set of TransportationSpace properties | | inherited | |

A Section:

- MUST contain a unique `gml:id` attribute.
- SHOULD cover the **entire width** of the road (corresponds to granularity `area` — the whole road as one Section)
- CAN contain a `class` attribute.
- Sections do NOT need to alternate with Intersections — adjacent Sections directly are valid (e.g. a long motorway divided into multiple Sections for length manageability).

![Typical Section between two Intersections](_sources/citygml/road2citygml3/_images/section.PNG)
*Road2CityGML3 Figure 9 — A typical Section (orange outline) between two intersections.*

### 10.5.2 — `Intersection` (clause 8.11.1.7)

A transportation space that is a **shared segment of multiple Road, Track, Railway, or Waterway objects.** Examples: a crossing of two roads, a level crossing of a road and a railway. `«FeatureType»`, subclass of `AbstractTransportationSpace`.

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `IntersectionClassValue` (codelist `8.11.4.9`) | `[0..1]` | Type — see 10.5.3 |
| `adeOfIntersection` | `ADEOfIntersection` | `[0..*]` | ADE hook |
| (inherited) full set | | inherited | |

An Intersection:

- MUST contain a unique `gml:id` attribute.
- SHOULD have **multiple `gml:name` attributes** — one for each Road it is part of (e.g. an intersection of "Corniche Street" and "Al-Sadd Street" carries `<gml:name>Corniche Street</gml:name>` AND `<gml:name>Al-Sadd Street</gml:name>`).
- SHOULD indicate its type via `class`.
- CAN be **shared by multiple Roads** using the XLink mechanism — see 10.6.
- SHOULD be modelled with the **minimal extent** — the surface area shared by multiple roads. Expanding the Intersection into adjacent Sections is permitted but discouraged.

### 10.5.3 — `IntersectionClassValue` — recommended values

| Code | Name | Description |
|---|---|---|
| 1000 | `intersection` | Generic crossing |
| 1010 | `roundabout` | Roundabout / circular intersection |
| 1020 | `tIntersection` | T-junction (3-way) |
| 1030 | `yIntersection` | Y-junction (3-way) |
| 1040 | `crossroads` | 4-way crossing |
| 1050 | `staggeredJunction` | Offset 4-way (two T-junctions) |
| 1060 | `motorway-interchange` | Multi-road grade-separated interchange |
| 1070 | `levelCrossing` | Road / railway level crossing |
| 1080 | `forkJunction` | Road forks into two |
| 1090 | `mergeJunction` | Two roads merge into one |
| 1100 | `boxJunction` | Yellow-box junction (UK) |
| 1110 | `priorityIntersection` | Right-of-way controlled by signs |
| 1120 | `signalizedIntersection` | Traffic-signal controlled |
| 1130 | `accessControlled` | Gated entry to private area |
| 9999 | `unknown` | |

## 10.6 — How Roads link together — the XLink mechanism (per Road2CityGML3 § 2.4)

Three mechanisms for connecting Roads, Sections, Intersections, TrafficSpaces:

### 10.6.1 — Shared `Intersection` via XLink

When multiple Roads cross at a single `Intersection`, the Intersection's geometry exists ONCE in the dataset. **One** of the participating Roads "owns" the Intersection (composition); the others reference it via `xlink:href`.

```xml
<core:cityObjectMember>
  <tran:Road gml:id="UUID_corniche_street">
    <gml:name>Corniche Street</gml:name>
    <tran:section>
      <tran:Section gml:id="UUID_corniche_section_1">…</tran:Section>
    </tran:section>
    <tran:section>
      <tran:Section gml:id="UUID_corniche_section_2">…</tran:Section>
    </tran:section>
    <tran:intersection>
      <tran:Intersection gml:id="UUID_intersection_corniche_alsadd">
        <gml:name>Corniche Street</gml:name>
        <gml:name>Al-Sadd Street</gml:name>
        <tran:class>1040</tran:class>
        <!-- composition: TrafficSpaces, AuxiliaryTrafficSpaces, Markings -->
      </tran:Intersection>
    </tran:intersection>
  </tran:Road>
</core:cityObjectMember>

<core:cityObjectMember>
  <tran:Road gml:id="UUID_alsadd_street">
    <gml:name>Al-Sadd Street</gml:name>
    <tran:section>
      <tran:Section gml:id="UUID_alsadd_section_1">…</tran:Section>
    </tran:section>
    <tran:section>
      <tran:Section gml:id="UUID_alsadd_section_2">…</tran:Section>
    </tran:section>
    <tran:intersection xlink:href="#UUID_intersection_corniche_alsadd"/>
  </tran:Road>
</core:cityObjectMember>
```

The Intersection has **two** `<gml:name>` attributes — one per Road it belongs to. Identifying which Road "owns" the intersection in storage is arbitrary; the data is symmetric.

### 10.6.2 — `predecessor` / `successor` on `TrafficSpace`

Routing connectivity is encoded at the **TrafficSpace level** — typically at granularity `lane`:

```xml
<tran:TrafficSpace gml:id="UUID_lane_in_corniche_section_1_lane_2">
  <tran:granularity>lane</tran:granularity>
  <tran:trafficDirection>forwards</tran:trafficDirection>
  <tran:class>drivingLane</tran:class>
  <tran:successor xlink:href="#UUID_lane_in_intersection_lane_through"/>
  <tran:predecessor xlink:href="#UUID_lane_at_motorway_exit"/>
  <core:boundary>
    <tran:TrafficArea gml:id="…">
      <core:lod2MultiSurface>…</core:lod2MultiSurface>
      <tran:function>1000</tran:function>  <!-- drivingLane -->
      <tran:surfaceMaterial>1</tran:surfaceMaterial>  <!-- asphalt -->
    </tran:TrafficArea>
  </core:boundary>
</tran:TrafficSpace>
```

Per Road2CityGML3 § 2.4.1: `predecessor` / `successor` is **especially recommended for linear representations of TrafficSpaces in granularity `lane`** (used by routing applications), but is also valid for other granularities and geometric representations.

### 10.6.3 — `CityObjectRelation` for semantic equality

When two surfaces are **geometrically identical but semantically distinct** (e.g. a road on a bridge — the road's TrafficArea AND the bridge's RoofSurface refer to the same surface), use a `CityObjectRelation` of type `equal`:

```xml
<tran:TrafficArea gml:id="id_trafficarea6_bridge_deck">
  <core:relatedTo>
    <core:CityObjectRelation>
      <core:relationType codeSpace="…/RelationType">equal</core:relationType>
      <core:relatedTo xlink:href="#id_roofSurface_bridge_deck"/>
    </core:CityObjectRelation>
  </core:relatedTo>
  <core:lod2MultiSurface>…</core:lod2MultiSurface>
  <tran:function>1100</tran:function>  <!-- motorway -->
</tran:TrafficArea>
```

(Per Road2CityGML3 § 5.2 + XML example 5.) Use `CityObjectRelation` rather than re-using XLinks for this — `CityObjectRelation` makes the *equality semantics* explicit; an XLink alone makes geometry sharing implicit.

## 10.7 — Three levels of granularity (per Road2CityGML3 § 2.2.2)

The granularity concept is the core decomposition decision for the road model. **Three** levels are recognized, but **only two** are values of the `GranularityValue` enumeration:

### 10.7.1 — Granularity levels

| Level | Encoded as | What it means |
|---|---|---|
| **`area`** | NOT a `GranularityValue` — implied by absence of TrafficSpaces | The entire width of a Road is modelled as ONE single Section / Intersection. No further decomposition into TrafficSpaces. The Section's `boundary` is one big polygon |
| **`way`** | `GranularityValue.way` | One TrafficSpace per **surface function** — distinct TrafficSpace per carriageway, sidewalk, bicycle path, pedestrian crossing, parking bay |
| **`lane`** | `GranularityValue.lane` | One TrafficSpace per **individual lane** — each driving lane, each parking lane, each emergency lane |

Note: **`GranularityValue` enumeration (clause 8.11.6.1) has only `lane` and `way`.** The "area" level is encoded by *not having any TrafficSpaces* — the Section/Intersection alone provides the area-level representation.

### 10.7.2 — Visual comparison

![Three levels of granularity for polygonal Road representations](_sources/citygml/road2citygml3/_images/granularity.PNG)
*Road2CityGML3 Figure 3 — Three granularity levels for polygonal (surface-based) representations of Roads.*

![Three levels of granularity for linear Road representations](_sources/citygml/road2citygml3/_images/granularity_linear.PNG)
*Road2CityGML3 Figure 4 — Three granularity levels for linear representations (red = driving, blue = pedestrian, green = bicycle).*

### 10.7.3 — Granularity is per-feature

The `granularity` attribute is per-`TrafficSpace` and per-`AuxiliaryTrafficSpace`. A dataset CAN mix granularities — most main roads at granularity `way`, motorways at granularity `lane` for routing, parking lots at granularity `way` for the carriageway and `lane` for individual stalls. Per Road2CityGML3 § 2.2.3, the `granularity` attribute is **mandatory** on every TrafficSpace and AuxiliaryTrafficSpace.

## 10.8 — `TrafficSpace` (clause 8.11.1.15)

The volumetric space available for traffic. `«FeatureType»`. Subclass of `AbstractUnoccupiedSpace`.

### 10.8.1 — Properties

| Attribute / Association | Type | Multiplicity | Definition |
|---|---|---|---|
| `granularity` | `GranularityValue` (enum) | **`[1..1]` — mandatory** | `way` or `lane` |
| `trafficDirection` | `TrafficDirectionValue` (enum) | `[0..1]` | `forwards` / `backwards` / `both` |
| `class` | `TrafficSpaceClassValue` (codelist `8.11.4.28`) | `[0..1]` | Specific traffic-space type |
| `function` | `TrafficSpaceFunctionValue` (codelist `8.11.4.29`) | `[0..*]` | Designed purpose |
| `usage` | `TrafficSpaceUsageValue` (codelist `8.11.4.30`) | `[0..*]` | Actual use |
| `occupancy` | `Occupancy` (Core data type) | `[0..*]` | Person / vehicle counts (typically time-varying via Dynamizer) |
| `boundary` | `TrafficArea` | `[1..*]` | Ground surfaces bounding the TrafficSpace (inherited) |
| `clearanceSpace` | `ClearanceSpace` | `[1..*]` | Overhead clearance envelope(s) |
| **`predecessor`** | `TrafficSpace` (XLink) | `[1..*]` | Upstream connectivity for routing |
| **`successor`** | `TrafficSpace` (XLink) | `[1..*]` | Downstream connectivity for routing |
| `adeOfTrafficSpace` | `ADEOfTrafficSpace` | `[0..*]` | ADE hook |

### 10.8.2 — TrafficSpace authoring rules (per Road2CityGML3 § 3.3)

A `TrafficSpace`:

- MUST contain a unique `gml:id` attribute.
- MUST contain a `granularity` attribute.
- SHOULD contain a `function` attribute.
- CAN contain a `class` attribute.
- CAN contain multiple `function` attributes (e.g. a tramway rail-road has function `drivingLane` AND function `rail`).
- CAN contain multiple `usage` attributes.
- CAN contain a `trafficDirection` attribute (forwards/backwards/both).
- CAN contain an `occupancy` attribute.
- CAN have an optional `ClearanceSpace`.
- CAN be linked via predecessor/successor to other TrafficSpaces.
- can be modelled with **volumetric or linear representations**. Point clouds are also possible.
- volumetric representations can be generated by **extruding** corresponding TrafficAreas by a certain amount. *In Germany, for example, car driving lanes typically have a free-space height of 4.5 m and sidewalks of 2.5 m* (Road2CityGML3 § 3.3).
- does NOT have to be represented geometrically (a TrafficSpace WITHOUT geometry is still valid — its boundary TrafficArea defines the area).

![Volumetric TrafficSpaces with different heights](_sources/citygml/road2citygml3/_images/trafficspace.PNG)
*Road2CityGML3 Figure 11 — Volumetric TrafficSpaces with different heights according to their function (left); TrafficSpaces underneath a Building underpass (right).*

## 10.9 — `TrafficArea` (clause 8.11.1.14)

The physical ground surface of a TrafficSpace. `«FeatureType»`. Subclass of `AbstractThematicSurface`.

### 10.9.1 — Properties

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `TrafficAreaClassValue` (codelist `8.11.4.25`) | `[0..1]` | Specific surface type |
| `function` | `TrafficAreaFunctionValue` (codelist `8.11.4.26`) | `[0..*]` | Designed purpose (driving lane, footpath, …) |
| `usage` | `TrafficAreaUsageValue` (codelist `8.11.4.27`) | `[0..*]` | Allowed use (pedestrian, car, …) |
| `surfaceMaterial` | `SurfaceMaterialValue` (codelist `8.11.4.21`) | `[0..1]` | Pavement type |
| `adeOfTrafficArea` | `ADEOfTrafficArea` | `[0..*]` | ADE hook |
| (inherited) per-LOD MultiSurface, point cloud, area | | inherited | |

### 10.9.2 — `TrafficAreaFunctionValue` — recommended SIG3D values (Road2CityGML3 Table 2)

These are the actual **named codes** from the published Road2CityGML3 reference register:

| Code | Name | What this surface is for |
|---|---|---|
| **1** | `driving_lane` | Standard motor-vehicle lane |
| **2** | `footpath` | Pedestrian-only sidewalk |
| **3** | `cyclepath` | Bicycle-only path |
| **4** | `combined foot-/cyclepath` | Shared pedestrian + bicycle path |
| **5** | `square` | Square / plaza surface |
| **7** | `parking_lay_by` | Parking lay-by (parking parallel to the road) |
| **8** | `rail` | Rail (typically tramway in mixed traffic) |
| **9** | `rail_road_combined` | Combined rail + road surface (level crossing) |
| **20** | `crosswalk` | Pedestrian crossing |
| **32** | `bus_lay_by` | Bus stop / bus pull-in |
| **33** | `motorway` | Motorway driving surface |
| **36** | `emergency_lane` | Emergency / hard shoulder |
| **37** | `road_works` | Active road-works area |
| **9999** | `unknown` | Catch-all |

> The SIG3D codespace URI: `https://www.sig3d.org/codelists/standard/transportation/3.0/TrafficArea_function.xml`

### 10.9.3 — `TrafficAreaUsageValue` — recommended SIG3D values (Road2CityGML3 Table 1)

| Code | Name | Who can use it |
|---|---|---|
| **1** | `pedestrian` | Pedestrians |
| **2** | `car` | Passenger cars |
| **3** | `truck` | Trucks |
| **4** | `bus, taxi` | Buses + taxis (combined value used in SIG3D) |
| **5** | `train` | Trains |
| **6** | `bicycle` | Bicycles |
| **7** | `motorcycle` | Motorcycles |
| **8** | `tram` | Trams |
| **15** | `emergency` | Emergency vehicles |

A TrafficArea may carry **multiple `usage` values** — e.g. a pedestrian crossing has both `function=crosswalk, function=driving_lane` AND `usage=pedestrian, usage=car` (cars cross the crossing when no pedestrians, pedestrians cross when no cars).

### 10.9.4 — `SurfaceMaterialValue` — recommended SIG3D values (Road2CityGML3 Table 4)

| Code | Name |
|---|---|
| **1** | `asphalt` |
| **2** | `concrete` |
| **3** | `pavement` |
| **4** | `cobblestone` |
| **5** | `gravel` |
| **8** | `soil` |
| **9** | `sand` |
| **10** | `grass` |

(Codes 6, 7 reserved by SIG3D for steel / metal / rubber — not all jurisdictions populate.)

### 10.9.5 — Authoring rules (per Road2CityGML3 § 3.4)

A TrafficArea:

- MUST contain a unique `gml:id`.
- SHOULD contain a `function` attribute.
- CAN contain a `class` attribute.
- CAN contain **multiple `function` attributes** (e.g. a pedestrian crossing has `function=driving_lane` AND `function=footpath`).
- CAN contain multiple `usage` attributes.
- SHOULD **NOT have overlapping geometries** — instead, separate TrafficAreas with multiple function values should be used. A pedestrian crossing surface is ONE TrafficArea with multiple functions, NOT two overlapping TrafficAreas.

![Section with one carriageway — TrafficArea decomposition](_sources/citygml/road2citygml3/_images/trafficareas_onecarriageway.PNG)
*Road2CityGML3 Figure 12 — Section with one carriageway decomposed into TrafficAreas (blue) and AuxiliaryTrafficAreas (purple).*

![Section with two carriageways — TrafficArea decomposition](_sources/citygml/road2citygml3/_images/trafficareas_twocarriageway.PNG)
*Road2CityGML3 Figure 13/14 — Section with two carriageways including parking bays + bus lay-bys.*

## 10.10 — `AuxiliaryTrafficSpace` (clause 8.11.1.3) and `AuxiliaryTrafficArea` (clause 8.11.1.2)

Non-traffic but transportation-adjacent spaces and their ground surfaces — kerbstones, raised medians, traffic islands, road shoulders, road channels, green areas, flower beds within the road extent.

Same shape as `TrafficSpace` / `TrafficArea` but with auxiliary codelists:

### 10.10.1 — `AuxiliaryTrafficAreaFunctionValue` — recommended SIG3D values (Road2CityGML3 Table 3)

| Code | Name | What this is |
|---|---|---|
| **1010** | `shoulder` | Hard / soft road shoulder |
| **1020** | `green_area` | Grass / green strip within the road extent |
| **1220** | `kerbstone` | Standard kerbstone (separates lane from sidewalk) |
| **1240** | `restricted` | Restricted-access strip — typically a no-go zone |
| **1300** | `traffic_island` | Traffic island (a refuge in the middle of the road) |
| **1400** | `raised_median` | Raised central median |
| **1500** | `low kerbstone` | Low-profile kerbstone (allows occasional vehicle crossing) |
| **1600** | `border` | Border strip (between footpath and building / property) |
| **1700** | `road_channel` | Drainage channel / gutter |

### 10.10.2 — Modelling subtle 3D structures (per Road2CityGML3 § 2.3.4)

**Kerbstones, raised medians**: extrude the corresponding 2D AuxiliaryTrafficArea polygon by ~0.15 m to create a subtle 3D box. Two patterns:

- **MultiSurface pattern**: extrude as a `MultiSurface` — the 6 faces of the box are stored.
- **Volumetric Solid pattern**: extrude as a `GM_Solid`. The Solid's surfaces correspond to the AuxiliaryTrafficArea (bottom face) and other adjacent surfaces. The volume above is the corresponding `AuxiliaryTrafficSpace`.

![Kerbstone + raised median modelling](_sources/citygml/road2citygml3/_images/kerbstone.PNG)
*Road2CityGML3 Figure 6 — Modelling raised sidewalks, kerbstones, raised medians.*

## 10.11 — `Marking` (clause 8.11.1.8)

Painted markings on the road. **Subsumes lane lines, arrows, crosswalks, stop lines, painted text, painted symbols** — a single class type with the variety captured by `class` codelist values.

### 10.11.1 — Properties

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `MarkingClassValue` (codelist `8.11.4.10`) | `[0..1]` | The kind of marking |
| `adeOfMarking` | `ADEOfMarking` | `[0..*]` | ADE hook |
| (inherited from `AbstractThematicSurface`) | per-LOD MultiSurface, point cloud, area | inherited | |

`Marking` is a `«FeatureType»`, NOT a `«TopLevelFeatureType»` — Markings are owned by their parent `Road`, `Section`, or `Intersection` via the `marking` association.

### 10.11.2 — `MarkingClassValue` — recommended SIG3D values (Road2CityGML3 Table 5)

The actual published codes:

| Code | Name | What it represents |
|---|---|---|
| **11** | `road_marking` | Generic painted road marking (catch-all for unspecified) |
| **12** | `road_marking_direction` | Directional marking (typically the larger directional symbols painted on the surface) |
| **13** | `road_marking_lane` | Generic lane marking (when the broken/solid distinction isn't recorded) |
| **14** | `road_marking_restricted` | Restricted area / yellow-box / hatched area |
| **15** | `road_marking_crosswalk` | Pedestrian crossing — zebra |
| **16** | `road_marking_stop` | Stop bar / stop line |
| **121** | `arrowRight` | Right-turn arrow |
| **122** | `arrowLeft` | Left-turn arrow |
| **123** | `arrowStraight` | Straight arrow |
| **124** | `arrowStraightRight` | Straight + right turn |
| **125** | `arrowStraightLeft` | Straight + left turn |
| **131** | `road_marking_lane_broken` | Broken (dashed) lane line |
| **132** | `road_marking_lane_solid` | Solid lane line |
| **140** | `symbol_bicycle` | Bicycle symbol |
| **150** | `symbol_other` | Other surface symbol (school zone, school crossing, bus only, pedestrian only) |

### 10.11.3 — Authoring rules (per Road2CityGML3 § 3.6)

A Marking:

- MUST contain a unique `gml:id`.
- SHOULD contain a `class` attribute.
- SHOULD be **represented as additional surfaces independent of granularity** — i.e. Markings live at the same level whether the parent uses `way` or `lane` granularity.
- SHOULD be represented with **individual objects for each Marking** — separate Marking instances per painted item (one per arrow, one per stop bar, one per crosswalk).
- SHOULD use polygonal geometries depicting the **actual shape** of each Marking (not just centerlines).
- CAN span multiple `(Auxiliary)TrafficArea`s (e.g. a crosswalk crosses both directions of a road).
- CAN be linked to a corresponding TrafficArea via `CityObjectRelation` to indicate validity (e.g. "this marking applies to *that* lane").
- Individual lines part of a dashed line CAN be aggregated.
- **Coloured surfaces (e.g. red bicycle path) should NOT be modelled as Markings** but as the corresponding TrafficArea with a suitable colour or texture (Appearance module).

![Different types of Markings — stop lines, dashed lines, arrows, crosswalks](_sources/citygml/road2citygml3/_images/markings.PNG)
*Road2CityGML3 Figure 15 — Different types of Markings.*

## 10.12 — `ClearanceSpace` (clause 8.11.1.4)

The free volume above a TrafficArea within which a mobile object can move without obstruction. `«FeatureType»`. Subclass of `AbstractUnoccupiedSpace`.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `ClearanceSpaceClassValue` (codelist `8.11.4.7`) | `[0..*]` | Type of clearance space |
| `adeOfClearanceSpace` | `ADEOfClearanceSpace` | `[0..*]` | ADE hook |
| (inherited) | per-LOD geometry, boundary | inherited | |

`ClearanceSpaceClassValue` recommended values:

| Code | Name |
|---|---|
| 1000 | `vehicleClearance` (general) |
| 1010 | `truckClearance` (taller trucks) |
| 1020 | `oversizeLoadClearance` |
| 1030 | `pedestrianClearance` |
| 1040 | `bicycleClearance` |
| 1050 | `tramClearance` |
| 1060 | `railClearance` |

ClearanceSpace heights vary per jurisdiction:

- Standard car lane: ~4.5 m height
- Sidewalk (pedestrian): ~2.5 m
- Truck lane: ~5 m
- Oversize-load lane: 6+ m
- Bridge underpass: variable, typically ≥ 4.5 m (signed)

A `ClearanceSpace` is typically a `GM_Solid` — the 3D box bounding the clearance envelope. Its top surface is a `ClosureSurface` (virtual) when modelled volumetrically.

## 10.13 — `Hole` (clause 8.11.1.5) and `HoleSurface` (clause 8.11.1.6)

`Hole` represents an opening in the surface of a Road / Track / Square — manholes, drains, gullies, road damage. `«FeatureType»`. Subclass of `AbstractUnoccupiedSpace`.

| Attribute | Type | Multiplicity | Definition |
|---|---|---|---|
| `class` | `HoleClassValue` (codelist `8.11.4.8`) | `[0..1]` | Type of hole |
| `boundary` | `AbstractThematicSurface` (typically `HoleSurface` + ClosureSurface) | `[1..*]` | Surfaces bounding the hole |
| (inherited) | per-LOD geometry | inherited | |

`HoleClassValue` recommended values:

| Code | Name | Examples |
|---|---|---|
| 1000 | `manhole` | Manhole cover (utility access) |
| 1010 | `drain` | Storm drain inlet |
| 1020 | `gully` | Roadside gully |
| 1030 | `inspectionShaft` | Inspection / cleanout |
| 1040 | `roadwayOpening` | General road opening (pothole, repair pit) |

`HoleSurface` (clause 8.11.1.6) is the physical ground surface of the hole — typically the slightly-recessed grating or cover. Subclass of `AbstractThematicSurface`.

A hole MAY span multiple transportation objects (one Hole spanning two adjacent TrafficAreas).

![Manhole modelling as Hole](_sources/citygml/road2citygml3/_images/manhole.PNG)
*Road2CityGML3 Figure 16 — Manhole covers modelled as Holes.*

## 10.14 — `Track`, `Square`, `Railway`, `Waterway`

Each is a `«TopLevelFeatureType»` analogous to Road but for non-road infrastructure.

### 10.14.1 — `Track` (clause 8.11.1.13)

A small path mainly used by pedestrians. Same composition pattern as Road (Sections + Intersections). Attributes: `class` (`TrackClassValue`), `function` (`TrackFunctionValue`), `usage` (`TrackUsageValue`).

`TrackClassValue` recommended values: `1000`=footpath, `1010`=cyclewayPath, `1020`=horseTrail, `1030`=hikingTrail, `1040`=skiTrail, `1050`=mountainTrail.

### 10.14.2 — `Square` (clause 8.11.1.12)

An unstructured plaza, parking lot, or large sealed surface. Per Road2CityGML3 § 3.9, a Square:

- MUST contain a unique `gml:id`.
- **is NOT segmented into Sections and Intersections** — squares are unstructured.
- SHOULD contain a `function` attribute (e.g. `parking_lot` vs `plaza`).
- CAN contain multiple `function` and `usage` attributes.
- CAN be segmented into individual `(Auxiliary)TrafficSpace`s bounded by `(Auxiliary)TrafficArea`s — e.g. parking-lot stalls modelled as individual TrafficAreas.

`SquareClassValue` recommended values: `plaza`, `parkingLot`, `marketplace`, `forecourt`, `esplanade`, `gasStation`, `truckRestArea`, `loadingArea`.

![Square — parking lot example](_sources/citygml/road2citygml3/_images/square.PNG)
*Road2CityGML3 Figure 18 — A parking lot segmented into individual TrafficAreas (parking stalls + driving surfaces) modelled as a Square.*

![Plaza Square](_sources/citygml/road2citygml3/_images/plaza.PNG)
*Road2CityGML3 Figure 19 — A plaza modelled as a Square surrounded by Tracks.*

### 10.14.3 — `Railway` (clause 8.11.1.9)

A transportation space used by wheeled vehicles on rails. Same composition as Road. Attributes:

| Code list | Recommended values |
|---|---|
| `RailwayClassValue` (`8.11.4.11`) | `mainLine`, `branchLine`, `industrialLine`, `tramway`, `subway`, `lightRail`, `funicular`, `cogRailway` |
| `RailwayFunctionValue` (`8.11.4.12`) | `passenger`, `freight`, `mixed`, `service` |
| `RailwayUsageValue` (`8.11.4.13`) | `inUse`, `disused`, `abandoned`, `under-construction` |

### 10.14.4 — `Waterway` (clause 8.11.1.16)

A transportation space used for vessel movement. Same composition as Road. Attributes — `WaterwayClassValue` (canal / fairway / channel / lock), `WaterwayFunctionValue` (commercial / recreational / drainage), `WaterwayUsageValue`.

## 10.15 — Modelling examples (Road2CityGML3 § 4)

### 10.15.1 — Single Section with one carriageway (Road2CityGML3 § 4.1)

A simple road segment between two junctions with one direction of travel:

```xml
<core:cityObjectMember>
  <tran:Road gml:id="UUID_Little_Lonsdale_Street">
    <gml:name>Little_Lonsdale_Street</gml:name>
    <tran:section>
      <tran:Section gml:id="UUID_20044">
        <tran:trafficSpace>
          <tran:TrafficSpace gml:id="UUID_TS_4c95049e">
            <tran:granularity>way</tran:granularity>
            <core:boundary>
              <tran:TrafficArea gml:id="UUID_TA_0bd21839">
                <core:lod2MultiSurface>
                  <gml:MultiSurface srsName="EPSG:32755" srsDimension="3">
                    <!-- geometry definition -->
                  </gml:MultiSurface>
                </core:lod2MultiSurface>
                <tran:function>2</tran:function>          <!-- footpath -->
                <tran:surfaceMaterial>3</tran:surfaceMaterial>  <!-- pavement -->
              </tran:TrafficArea>
            </core:boundary>
          </tran:TrafficSpace>
        </tran:trafficSpace>
        <!-- additional (Auxiliary)TrafficSpaces -->
      </tran:Section>
    </tran:section>
  </tran:Road>
</core:cityObjectMember>
```

![Section with one carriageway](_sources/citygml/road2citygml3/_images/section_1carriageway.PNG)
*Road2CityGML3 Figure 20.*

### 10.15.2 — Section with two carriageways (Road2CityGML3 § 4.2)

A road with bidirectional traffic — divided central median, two TrafficSpaces (one per direction):

![Section with two carriageways](_sources/citygml/road2citygml3/_images/section_2carriageways.PNG)
*Road2CityGML3 Figure 21.*

### 10.15.3 — Three-way Intersection (Road2CityGML3 § 4.3)

Three Sections meeting at one shared Intersection:

```xml
<core:cityObjectMember>
  <tran:Road gml:id="UUID_Queensberry_Street">
    <gml:name>Queensberry_Street</gml:name>
    <tran:section>
      <tran:Section gml:id="UUID_22497">…</tran:Section>
    </tran:section>
    <tran:intersection xlink:href="#UUID_20555"/>  <!-- shared with Rathdowne_Street -->
  </tran:Road>
</core:cityObjectMember>

<core:cityObjectMember>
  <tran:Road gml:id="UUID_Rathdowne_Street">
    <gml:name>Rathdowne_Street</gml:name>
    <tran:section>
      <tran:Section gml:id="UUID_20554">…</tran:Section>
    </tran:section>
    <tran:section>
      <tran:Section gml:id="UUID_20556">…</tran:Section>
    </tran:section>
    <tran:intersection>
      <tran:Intersection gml:id="UUID_20555">
        <gml:name>Queensberry_Street</gml:name>
        <gml:name>Rathdowne_Street</gml:name>
        <!-- (Auxiliary)TrafficSpaces with corresponding (Auxiliary)TrafficAreas -->
      </tran:Intersection>
    </tran:intersection>
  </tran:Road>
</core:cityObjectMember>
```

![Three-way Intersection](_sources/citygml/road2citygml3/_images/3way.PNG)
*Road2CityGML3 Figure 22 — Intersection with three adjacent Sections.*

### 10.15.4 — Four-way Intersection (Road2CityGML3 § 4.4)

Four Sections of two crossing Roads. Same structure as 10.15.3 but with two Sections per Road and the Intersection has four legs.

![Four-way Intersection](_sources/citygml/road2citygml3/_images/4way.PNG)
*Road2CityGML3 Figure 23.*

### 10.15.5 — Roundabouts (Road2CityGML3 § 4.5 + § 4.6)

**Small roundabouts**: model as a single `Intersection` with `class=1010 roundabout`. Same XML structure as a 4-way Intersection.

![Small roundabout](_sources/citygml/road2citygml3/_images/roundabout.PNG)
*Road2CityGML3 Figure 24 — Small roundabout modelled as one Intersection with four adjacent Sections.*

**Large roundabouts**: divide into multiple Sections (the curved arcs of the roundabout) connected by multiple Intersections (the entry / exit points):

![Large roundabout](_sources/citygml/road2citygml3/_images/large_roundabout.png)
*Road2CityGML3 Figure 25 — A large roundabout segmented into multiple Sections (orange) and Intersections (blue).*

### 10.15.6 — Side streets and dead ends (§§ 4.7, 4.8)

Sections do NOT need to alternate with Intersections. Adjacent Sections directly are valid:

![Small side streets](_sources/citygml/road2citygml3/_images/smallsections.PNG)
*Road2CityGML3 Figure 26 — Small side streets modelled as individual Sections directly connected to larger Sections (without intermediate Intersections).*

![Dead end](_sources/citygml/road2citygml3/_images/deadend.PNG)
*Road2CityGML3 Figure 27 — Dead end modelled as an individual Section. Recommended: connect dead ends with an Intersection rather than directly to another Section.*

### 10.15.7 — Complex motorway interchange (§ 4.9)

Motorway entries and exits should be modelled as individual Sections. The interchange is segmented into smaller Sections + Intersections, each further divided into TrafficAreas + AuxiliaryTrafficAreas:

![Complex motorway interchange](_sources/citygml/road2citygml3/_images/interchange.PNG)
*Road2CityGML3 Figure 28 — A complex motorway interchange (CityGML 3.0 derived from OpenDRIVE data using the `r:trån` open-source converter).*

## 10.16 — Multi-modal integration (Road2CityGML3 § 5)

### 10.16.1 — Roads + Railways — level crossing (§ 5.1.1)

A level crossing shared by Road and Railway is modelled as a single `Intersection` referenced by both the Road's and the Railway's `intersection` association. TrafficAreas within the Intersection contain **multiple `function` values** (e.g. `function=driving_lane, function=rail` simultaneously).

![Railway level crossing](_sources/citygml/road2citygml3/_images/levelcrossing2.PNG)
*Road2CityGML3 Figure 29 — Level crossing of a Road and a Railway sharing an Intersection.*

### 10.16.2 — Tramway within a Road (§ 5.1.2)

A tramway running within a Road is modelled as TrafficAreas with multiple function values (`function=driving_lane, function=rail`):

![Tramway within a Road](_sources/citygml/road2citygml3/_images/tramway.PNG)
*Road2CityGML3 Figure 30 — Tramway within a Road. The tramway's TrafficAreas are linked to multiple Intersections via XLinks.*

![Tramway object diagram](_sources/citygml/road2citygml3/_images/tramway1.PNG)
*Road2CityGML3 Figure 31 — Object-level diagram showing a tramway TrafficArea participating in multiple Intersections.*

### 10.16.3 — Roads on Bridges (§ 5.2)

The road surface on a bridge is **simultaneously** a `TrafficArea` (part of the Road) AND a `RoofSurface` (part of the Bridge). Encoded via `CityObjectRelation` of type `equal`:

```xml
<tran:TrafficArea gml:id="id_trafficarea6">
  <core:relatedTo>
    <core:CityObjectRelation>
      <core:relationType>equal</core:relationType>
      <core:relatedTo xlink:href="#id_roofSurface2"/>
    </core:CityObjectRelation>
  </core:relatedTo>
  <core:lod2MultiSurface>
    <!-- geometry definition -->
  </core:lod2MultiSurface>
</tran:TrafficArea>
```

The TrafficArea and the bridge's RoofSurface share the same physical surface but live as separate features in their respective thematic modules. Useful for queries that want bridge-deck info via the Bridge module *or* traffic info via the Road.

![Roads on bridges — shared surfaces](_sources/citygml/road2citygml3/_images/road_bridge.PNG)
*Road2CityGML3 Figure 32 — Shared surfaces by Roads and Bridges using CityObjectRelations.*

![Bridge with shared surfaces](_sources/citygml/road2citygml3/_images/roadbridge.PNG)
*Road2CityGML3 Figure 33 — TrafficAreas part of a Road simultaneously modelled as RoofSurfaces part of a Bridge.*

### 10.16.4 — Roads through Tunnels (§ 5.3)

Roads can run through Tunnel objects — the road's TrafficSpaces sit inside the tunnel's `HollowSpace`. The two are linked via `CityObjectRelation` (similar to the bridge pattern).

![Roads in a tunnel](_sources/citygml/road2citygml3/_images/roadintunnel.PNG)
*Road2CityGML3 Figure 34 — Roads running through a 3D Tunnel model.*

### 10.16.5 — Roads within Buildings (parking garages) (§ 5.4)

Transportation networks can extend INTO Buildings — e.g. a parking-garage entry. In this case, TrafficAreas are simultaneously `FloorSurface` or `RoofSurface` features of the Building. Linked via `CityObjectRelation`.

![Roads in a parking garage](_sources/citygml/road2citygml3/_images/garage.PNG)
*Road2CityGML3 Figure 36 — Modelling shared surfaces by Buildings and Roads (e.g. within a parking garage) using CityObjectRelations.*

![CityFurniture in a parking garage](_sources/citygml/road2citygml3/_images/garage1.PNG)
*Road2CityGML3 Figure 35 — Individual CityFurniture objects with different functions, part of a CityObjectGroup (parking-garage scenario).*

### 10.16.6 — Roads + Waterways (§ 5.5)

Same Intersection-sharing concept as Roads + Railways — a ford crossing where a Road and a Waterway share a level Intersection.

## 10.17 — Bus lay-bys + bus stops (Road2CityGML3 § 3.4 example)

A typical bus stop pattern:

- The **road-surface part** where the bus pulls in is a `TrafficArea` with `function=32 bus_lay_by`.
- The **shelter** is a `CityFurniture` instance with `class=1330 busShelter`.
- The shelter and the lay-by are typically grouped via `CityObjectGroup`.

![Bus lay-by + bus stop](_sources/citygml/road2citygml3/_images/buslayby.PNG)
*Road2CityGML3 — Bus lay-by lane modelled as a TrafficArea (function = 32, bus_lay_by).*

![Bus stop with shelter as CityFurniture](_sources/citygml/road2citygml3/_images/busstop.PNG)
*Road2CityGML3 Figure 39 — Bus stop with shelter modelled as CityFurniture.*

## 10.18 — Allowed boundary surfaces (Table 40 in clause 7.11.1)

Per the conformance rule `req-class-transportation/boundaries`, each transportation space class has a restricted set of allowed boundary surfaces. The **complete table** from clause 7.11:

| Space class | Allowed boundary surfaces |
|---|---|
| `AbstractTransportationSpace` (and its concrete subclasses Road / Track / Square / Railway / Waterway / Section / Intersection) | `Marking`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `AuxiliaryTrafficSpace` | `AuxiliaryTrafficArea`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `ClearanceSpace` | `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `Hole` | `HoleSurface`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |
| `TrafficSpace` | `TrafficArea`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined |

Note: a Road / Section / Intersection itself is bounded only by `Marking`s + `ClosureSurface` + Generic — the actual ground surfaces (`TrafficArea`, `AuxiliaryTrafficArea`) are reached *via* the contained TrafficSpaces and AuxiliaryTrafficSpaces.

## 10.19 — Recommended attributes summary (per Road2CityGML3 § 2.2.3)

### 10.19.1 — Required attributes

| Class | Required attribute |
|---|---|
| Every transportation feature | unique `gml:id` |
| `TrafficSpace` / `AuxiliaryTrafficSpace` | `granularity` (`way` or `lane`) |

### 10.19.2 — Recommended attributes

| Class | Recommended attribute(s) | Why |
|---|---|---|
| `Road` | `gml:name` | Roads should be named |
| `Section` / `Intersection` | `gml:name(s)` per Road | Intersections have multiple names (one per crossing road) |
| `TrafficSpace` | implicit via parent hierarchy — `Section` or `Intersection` it belongs to | The `gml:id` chain establishes containment |
| `(Auxiliary)TrafficArea` | `function` | The "what is this" answer |
| `(Auxiliary)TrafficArea` | `surfaceMaterial` | Pavement type |
| `(Auxiliary)TrafficArea` | area in m² (as `gen:DoubleAttribute`) | Useful generic attribute |

## 10.20 — Topology + connectivity summary

CityGML transportation handles routing topology through three orthogonal mechanisms:

1. **`predecessor` / `successor` XLinks on `TrafficSpace`** — the directed edges of the routing graph. Most useful at granularity `lane` for routing applications. (Per Road2CityGML3 § 2.4.1.)

2. **Boundary sharing via XLink** — a Section and its bordering Intersection may **share boundary geometries** (XLink to `gml:LinearRing`). Lets one geometry exist once and be referenced from multiple features.

3. **`CityObjectRelation` for semantic equality** — Roads on Bridges (TrafficArea = RoofSurface), Roads in Tunnels (TrafficSpace inside HollowSpace), Roads in Buildings (TrafficArea = FloorSurface), Tramway in Road (TrafficArea participating in multiple roads/railway intersections).

There is no separate topology module — connectivity is encoded as a property graph on the spaces themselves. Tools building routing graphs walk:

```
Road → section → Section → trafficSpace → TrafficSpace → predecessor/successor → TrafficSpace
                                                       ↘ boundary → TrafficArea → CityObjectRelation → other features
```

## 10.21 — Codelists summary (clause 8.11.4)

The Transportation module declares **33 code lists** (clause 8.11.4.1 – 8.11.4.33). The taxonomy is consistent: one `Class` + one `Function` + one `Usage` codelist per concrete feature class.

| Class | Class codelist | Function codelist | Usage codelist |
|---|---|---|---|
| `AuxiliaryTrafficArea` | `8.11.4.1` | `8.11.4.2` | `8.11.4.3` |
| `AuxiliaryTrafficSpace` | `8.11.4.4` | `8.11.4.5` | `8.11.4.6` |
| `ClearanceSpace` | `8.11.4.7` | (none) | (none) |
| `Hole` | `8.11.4.8` | (none) | (none) |
| `Intersection` | `8.11.4.9` | (none) | (none) |
| `Marking` | `8.11.4.10` | (none) | (none) |
| `Railway` | `8.11.4.11` | `8.11.4.12` | `8.11.4.13` |
| `Road` | `8.11.4.14` | `8.11.4.15` | `8.11.4.16` |
| `Section` | `8.11.4.17` | (none) | (none) |
| `Square` | `8.11.4.18` | `8.11.4.19` | `8.11.4.20` |
| (Surface material — shared) | `8.11.4.21` `SurfaceMaterialValue` | n/a | n/a |
| `Track` | `8.11.4.22` | `8.11.4.23` | `8.11.4.24` |
| `TrafficArea` | `8.11.4.25` | `8.11.4.26` | `8.11.4.27` |
| `TrafficSpace` | `8.11.4.28` | `8.11.4.29` | `8.11.4.30` |
| `Waterway` | `8.11.4.31` | `8.11.4.32` | `8.11.4.33` |

The codelist values are **not enumerated in the spec** — they live in external registries. SIG3D maintains the canonical set at <https://www.sig3d.org/codelists/standard/> (used throughout this Part 10).

## 10.22 — UML

![UML — Transportation model](_sources/citygml/spec_20_010/_images/figure-047.png)
*Figure 47 — UML diagram of the Transportation Model.*

![ADE classes of the Transportation module](_sources/citygml/spec_20_010/_images/figure-048.png)
*Figure 48 — ADE classes of the CityGML Transportation module.*

![Codelists from the Transportation module](_sources/citygml/spec_20_010/_images/figure-049.png)
*Figure 49 — Codelists from the CityGML Transportation module.*

# 11 — Conformance, ADE, encodings, codelist registry

## 11.1 — Conformance classes (clause 2.3, Annex A)

Per clause 2.3, conformance is defined per-module — a system claims conformance to one or more **Conformance Classes**. Annex A defines 18 conformance classes. **Conformance to Core is mandatory** for any CityGML implementation; all others are optional and additive.

| § | Conformance class | URI | Module | Depends on |
|---|---|---|---|---|
| A.2 | Core | `/conf/core` | Core | (none — base) |
| A.3 | Appearance | `/conf/appearance` | Appearance | Core |
| A.4 | CityFurniture | `/conf/cityfurniture` | CityFurniture | Core |
| A.5 | CityObjectGroup | `/conf/cityobjectgroup` | CityObjectGroup | Core |
| A.6 | Dynamizer | `/conf/dynamizer` | Dynamizer | Core |
| A.7 | Generics | `/conf/generics` | Generics | Core |
| A.8 | LandUse | `/conf/landuse` | LandUse | Core |
| A.9 | PointCloud | `/conf/pointcloud` | PointCloud | Core |
| A.10 | Relief | `/conf/relief` | Relief | Core |
| A.11 | Transportation | `/conf/transportation` | Transportation | Core |
| A.12 | Vegetation | `/conf/vegetation` | Vegetation | Core |
| A.13 | Versioning | `/conf/versioning` | Versioning | Core |
| A.14 | WaterBody | `/conf/waterbody` | WaterBody | Core |
| A.15 | Construction | `/conf/construction` | Construction | Core |
| A.16 | Bridge | `/conf/bridge` | Bridge | Core + Construction |
| A.17 | Building | `/conf/building` | Building | Core + Construction |
| A.18 | Tunnel | `/conf/tunnel` | Tunnel | Core + Construction |
| A.19 | ADE | `/conf/ade` | (Application Domain Extension) | Core |

Annex A is **normative** — every conformance class lists the abstract test suite (per-class assertions). Implementations claiming conformance to a class MUST pass every test in that class. Tests are organized by category:

### 11.1.1 — Test categories

| Category | Tests |
|---|---|
| **`/req/<module>/classes`** | Every UML class defined or referenced in the module SHALL be representable in the IS, with all attributes, associations, multiplicities, and constraints |
| **`/req/<module>/boundaries`** | The IS SHALL only support boundary surface types listed in the module's boundary table (e.g. Table 33 for Building, Table 40 for Transportation) |
| **`/req/<module>/ade/use`** | ADE element + property extensions SHALL NOT be used unless conformance with the ADE Requirements Class is also claimed |

### 11.1.2 — Sample test details (Core, A.2)

Selected normative tests for the Core conformance class:

| Test ID | Assertion |
|---|---|
| `/req/core/classes/AbstractFeature` | Every IS class derived from `AbstractFeature` SHALL include `featureID: ID [1..1]`, `identifier: ScopedName [0..1]`, `name: GenericName [0..*]`, `description: CharacterString [0..1]` |
| `/req/core/classes/AbstractFeatureWithLifespan` | Every feature with lifespan SHALL include `creationDate: DateTime [0..1]`, `terminationDate: DateTime [0..1]`, `validFrom: DateTime [0..1]`, `validTo: DateTime [0..1]` |
| `/req/core/classes/AbstractCityObject` | All city objects SHALL be classifiable as one of `AbstractSpace` / `AbstractSpaceBoundary` / `AbstractDynamizer` / `AbstractVersion` / `AbstractVersionTransition` / `Address` / `Appearance` |
| `/req/core/classes/AbstractSpace` | Every space class SHALL implement per-LOD geometry properties (`lod0Point`, `lod0MultiCurve`, `lod0MultiSurface`, `lod1Solid`, `lod2Solid`, `lod2MultiSurface`, `lod2MultiCurve`, `lod3Solid`, `lod3MultiSurface`, `lod3MultiCurve`) |
| `/req/core/spaces/classification` | Every concrete space MUST be exactly one of: `AbstractOccupiedSpace` / `AbstractUnoccupiedSpace` / `AbstractLogicalSpace`. Disjoint subclassing — no class can mix |
| `/req/core/citymodel/members` | `CityModel.cityModelMember` SHALL only contain features stereotyped `«TopLevelFeatureType»` plus appearances + versions + version transitions |
| `/req/core/external-reference` | `ExternalReference.targetResource: URI [1..1]` SHALL resolve to a syntactically valid URI |

### 11.1.3 — Sample test details (Transportation, A.11)

Selected tests:

| Test ID | Assertion |
|---|---|
| `/req/transportation/boundaries` | TrafficSpace boundaries SHALL only be `TrafficArea`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined; AuxiliaryTrafficSpace boundaries SHALL only be `AuxiliaryTrafficArea`, `ClosureSurface`, `GenericThematicSurface`, ADE-defined; etc. (per Table 40) |
| `/req/transportation/granularity` | `TrafficSpace.granularity` and `AuxiliaryTrafficSpace.granularity` SHALL be present and SHALL be one of `lane` or `way` |
| `/req/transportation/decomposition` | `Road.section` SHALL contain at least one Section UNLESS the entire road is modelled as a single Section + Intersection |
| `/req/transportation/intersection-naming` | A shared Intersection SHOULD carry one `gml:name` per Road it belongs to |
| `/req/transportation/marking-class` | Each `Marking` SHOULD have a `class` value |

## 11.2 — Application Domain Extensions (ADE) — clause 9

The full ADE design rules. Five subsections in clause 9.

### 11.2.1 — Clause 9.1 — General rules

- Every ADE has its own UML schema with its own XML namespace.
- ADEs MAY define new feature types AND/OR augment existing CityGML types with new properties.
- **Multiple ADEs MAY be combined** in one dataset — each ADE has its own namespace and they don't conflict (subject to the rules in 9.5 about not redefining the same property in multiple ADEs).
- ADE schemas MUST be **defined and published** before being used in production datasets.

### 11.2.2 — Clause 9.2 — Defining new ADE model elements

Three patterns for defining new ADE classes:

| Pattern | Use |
|---|---|
| **Subclass an existing CityGML class** | New feature type that specializes an existing one (e.g. `ApartmentBuilding` subclass of `Building`) |
| **Subclass an abstract Core class** | New feature type that doesn't fit any existing thematic module (e.g. `UtilityNode` subclass of `AbstractOccupiedSpace`) |
| **Define new code lists / data types** | New typed values for attributes — live in the ADE's own namespace |

Single-inheritance constraint: an ADE feature type MUST inherit from **at most ONE** CityGML class (no diamond inheritance for `«FeatureType»` — multiple inheritance is reserved for ISO 19109 metaclasses).

### 11.2.3 — Clause 9.3 — Augmenting existing types

To attach a new property to an existing CityGML class, define an `ADEOf<ClassName>` data type whose properties are added to instances of the class. The pattern (illustrated in Figure 86 with the Energy ADE):

```
ADEOfBuilding  («DataType», declared in CityGML Building module — clause 8.17.5.3)
  └── EnergyProperties  («DataType», declared in Energy ADE)
        ├── annualEnergyConsumption: Energy
        ├── thermalZone: ThermalZone
        ├── solarPotential: Real
        └── …
```

When an instance encodes:

```xml
<bldg:Building gml:id="bldg-001">
  <core:adeOfBuilding>
    <energy:EnergyProperties>
      <energy:annualEnergyConsumption uom="kWh">125000</energy:annualEnergyConsumption>
      <energy:thermalZone>…</energy:thermalZone>
    </energy:EnergyProperties>
  </core:adeOfBuilding>
</bldg:Building>
```

The Energy ADE's properties hang off the Building via the `adeOfBuilding` association (which is defined in Core to take any subclass of `ADEOfBuilding`). Tools that don't know the Energy ADE see the Building correctly but ignore the `EnergyProperties` extension.

![ADE example — Energy properties on a Building](_sources/citygml/spec_20_010/_images/figure-086.png)
*Figure 86 — A Building is augmented with `EnergyProperties` (a subclass of the data type `ADEOfBuilding`).*

### 11.2.4 — Clause 9.4 — Encoding of ADEs

Each encoding standard defines its own ADE-encoding rules:

| Encoding | ADE encoding mechanism |
|---|---|
| **GML 3.2** | Per-ADE XSD schema with substitution-group anchors keyed to parent feature elements |
| **CityJSON** | Per-ADE JSON-Schema with `extensions` field on each instance |
| **JSON-FG** | OGC API Features extension mechanism |

For GML, an ADE schema declares:

```xml
<xsd:element name="EnergyProperties" type="energy:EnergyPropertiesType"
             substitutionGroup="bldg:adeOfBuilding"/>
```

This tells GML parsers: when encountering an `<energy:EnergyProperties>` element inside `<bldg:Building>/<core:adeOfBuilding>`, treat it as a substitution for the abstract `bldg:adeOfBuilding` element. Tools without the Energy ADE schema warn (unknown element in known position) but continue parsing.

### 11.2.5 — Clause 9.5 — Requirements + recommendations

The full MUST / SHOULD / MAY rule list:

#### UML rules (9.5.1)

- ADE classes SHALL use the same UML colour scheme + stereotypes as CityGML proper.
- ADE classes SHALL be marked `«FeatureType»` / `«TopLevelFeatureType»` / `«ObjectType»` / `«DataType»` / `«CodeList»` / `«Enumeration»` consistent with their conceptual role.

#### Class rules (9.5.2)

- ADE classes SHALL inherit from at most one CityGML class.
- ADE classes SHALL not redefine inherited properties.
- ADE classes SHOULD reuse CityGML basic types (`Code`, `Length`, `Measure`, `Date`, …) when applicable.

#### Property rules (9.5.3)

- New properties added via `ADEOf<Class>` SHALL not collide with property names of the parent class.
- Property names SHALL use lowerCamelCase (CityGML convention).
- Multiplicity SHALL be specified.

## 11.3 — Encoding standards (clause 2.2)

The conceptual model is encoding-agnostic. OGC publishes (and the community maintains) several encoding standards:

### 11.3.1 — GML 3.2 / XML encoding

The **historically primary and most mature** encoding. Defined in OGC 21-006 (separate document). Tooling chain:

| Tool | What it does |
|---|---|
| **3D City Database (3DCityDB)** | PostGIS / Oracle Spatial-based persistent store for CityGML 2.0 + 3.0 datasets |
| **citygml4j** | Java library for parsing / writing CityGML XML (FZI-developed, reference implementation for many features) |
| **FME (Safe Software)** | ETL toolchain — heavy CityGML support |
| **Esri ArcGIS** | Plug-in for CityGML import / export |
| **TUM impexp** | Bidirectional import/export tool integrated with 3DCityDB |
| **opengis.ch / QGIS** | QGIS plugins for CityGML viewing |

The XSD encoding bundle is mirrored under [`_sources/citygml/xsd/`](_sources/citygml/xsd/) — 16 modular schemas that import each other via `<xsd:import>`:

| Schema file | Module | Purpose |
|---|---|---|
| `cityGMLBase.xsd` | Core + PointCloud | Foundational types, CityModel root, Spaces, Boundaries, ImplicitGeometry, Address, Occupancy, ExternalReference, point-cloud |
| `appearance.xsd` | Appearance | Themes, materials, textures |
| `building.xsd` | Building | Building, BuildingPart, BuildingRoom, Storey, BuildingUnit, BuildingConstructiveElement, BuildingInstallation, BuildingFurniture |
| `bridge.xsd` | Bridge | Bridge, BridgePart, BridgeRoom, BridgeConstructiveElement, BridgeInstallation, BridgeFurniture |
| `cityFurniture.xsd` | CityFurniture | CityFurniture |
| `cityObjectGroup.xsd` | CityObjectGroup | CityObjectGroup, Role |
| `construction.xsd` | Construction | AbstractConstruction, all construction surface classes (WallSurface/RoofSurface/...), AbstractConstructiveElement, AbstractInstallation, AbstractFurniture, Door, Window, OtherConstruction |
| `dynamizer.xsd` | Dynamizer | Dynamizer, AbstractTimeseries, AbstractAtomicTimeseries, GenericTimeseries, StandardFileTimeseries, TabulatedFileTimeseries, CompositeTimeseries, SensorConnection, TimeValuePair |
| `generics.xsd` | Generics | GenericLogicalSpace, GenericOccupiedSpace, GenericUnoccupiedSpace, GenericThematicSurface, all typed-attribute classes |
| `landUse.xsd` | LandUse | LandUse |
| `relief.xsd` | Relief | ReliefFeature, AbstractReliefComponent + 4 subclasses |
| `transportation.xsd` | Transportation | All 16 transportation classes |
| `tunnel.xsd` | Tunnel | Tunnel, TunnelPart, HollowSpace, TunnelConstructiveElement, TunnelInstallation, TunnelFurniture |
| `vegetation.xsd` | Vegetation | SolitaryVegetationObject, PlantCover |
| `versioning.xsd` | Versioning | Version, VersionTransition, Transaction |
| `waterBody.xsd` | WaterBody | WaterBody, WaterSurface, WaterGroundSurface |

### 11.3.2 — CityJSON encoding

Community standard maintained by TU Delft 3D Geoinformation group. JSON-based; simpler to parse, smaller files (typically 10× smaller than equivalent CityGML XML), browser-friendly. Status:

- **CityJSON 2.0** supports CityGML 3.0 conceptual model
- File extension `.city.json`
- Per-vertex deduplication built into the format (no XLink needed for shared geometries)
- Includes `extensions` mechanism for ADE encoding
- Specs at <https://www.cityjson.org/>

### 11.3.3 — JSON-FG encoding

OGC's own JSON encoding. Spec: OGC 17-003 (Features + Geometries JSON). Used by OGC API Features for serving CityGML data via standard REST APIs.

### 11.3.4 — 3DPS / OGC API – 3D GeoVolumes

Server-side delivery of 3D geospatial data (including CityGML-derived data) via streaming protocols (3D Tiles, B3DM, glTF) — specs OGC 22-025 (OGC API – 3D GeoVolumes) and adjacent.

### 11.3.5 — RDF encoding

The CityGML conceptual model has a planned RDF encoding (work-in-progress). Allows CityGML datasets to be queried via SPARQL and merged with other linked-data sources (e.g. DBpedia).

## 11.4 — Codelist registry (informative)

CityGML codelist values are external — the standard does NOT enumerate them. The canonical published registries:

| Registry | URL | Coverage |
|---|---|---|
| **OGC CityGML 3.0 codelist register** | <https://docs.ogc.org/is/20-010/codelists/> | Reference register; minimal default values |
| **SIG3D Special Interest Group 3D codelist catalog** | <https://www.sig3d.org/codelists/standard/> | The most-used recommended values for CityGML 2.0 + 3.0 (transferable per Road2CityGML3 § 2.2.4) |
| **INSPIRE Building Theme code lists** | <https://inspire.ec.europa.eu/codelist/> | EU-aligned values for `ConditionOfConstruction`, `BuildingFunction`, `BuildingClass` |
| **Per-jurisdiction code lists** | (varies) | National catalog authorities — German ALKIS, Dutch IMGeo, UK OS MasterMap, Qatar MOI — each publishes its own codespace |

Per the open-codelist convention: every codelist value carries a `codeSpace` URI identifying the register defining the value. A consumer that doesn't recognize the codespace SHOULD treat the value as opaque text but preserve it round-trip.

## 11.5 — Glossary (Annex C — normative)

Annex C defines every term used in the standard. Selected entries:

### 11.5.1 — General terms (C.1)

| Term | Definition |
|---|---|
| **conceptual model** | A model that describes a universe of discourse using concepts (ISO 19101) |
| **conceptual schema** | A formal description of a conceptual model |
| **codelist** | A list of permissible values defined in a separate register; the value set is extensible without schema change |
| **conformance test class** | A set of normative tests that an implementation must pass to claim conformance to a CityGML module |
| **feature** | An abstraction of a real-world phenomenon (ISO 19101) |
| **feature attribute** | Characteristic of a feature; has a name, data type, and value (ISO 19109) |
| **feature type** | A named class of features with the same set of attributes |
| **levels of detail (LOD)** | Multiple, alternative spatial representations of the same real-world feature at different fidelities |
| **life-cycle information** | Bitemporal (real-world ↔ database) timestamps describing when an object exists in reality and when its representation is in the dataset |
| **measurement** | A set of operations to determine the value of a quantity |
| **observation** | An act of measuring, estimating, or otherwise determining the value of a property |
| **property** | A facet or attribute of an object; has a name and data type |
| **schema** | A formal description of a model |
| **sensor** | An entity that produces an observation by measuring some property |
| **timeseries** | A sequence of observations / values indexed by time |
| **version** | A specific state of a feature within its life cycle |

### 11.5.2 — ISO concepts referenced (C.2)

| Concept | ISO source | Use in CityGML |
|---|---|---|
| `Area` | ISO 19103 | Measure type for `QualifiedArea.area` |
| `Boolean` | ISO 19103 | Various flags |
| `CC_CoordinateOperation` | ISO 19111 | CRS operations |
| `Character` / `CharacterString` | ISO 19103 | Text values |
| `CRS` | ISO 19111 | Coordinate Reference System |
| `Date` / `DateTime` | ISO 19108 | Lifecycle / event timestamps |
| `Distance` | ISO 19103 | Measure type |
| `EngineeringCRS` | ISO 19111 | Local-frame CRS |
| `FeatureType` | ISO 19109 | Metaclass (UML stereotype) |
| `GenericName` / `ScopedName` | ISO 19103 | Naming |
| `Geometry`, `GM_*` (Point, LineString, Surface, Solid, MultiPoint, MultiCurve, MultiSurface, MultiSolid, CompositePoint, CompositeSolid, GenericSurface, OrientableSurface, PolyhedralSurface, Position, Primitive) | ISO 19107 | All spatial primitives |
| `Integer` / `Real` / `Number` | ISO 19103 | Numeric types |
| `Length` | ISO 19103 | Linear measure with UoM |
| `Measure` | ISO 19103 | Generic measure with UoM |
| `Point` | ISO 19107 | 0-D primitive |
| `RS_ReferenceSystem` | ISO 19111 | Reference system |
| `Solid` | ISO 19107 | 3-D primitive |
| `Time` / `TM_Duration` / `TM_TemporalPosition` | ISO 19108 | Temporal types |
| `UnitOfMeasure` | ISO 19103 | UoM specification |
| `URI` | RFC 3986 | URIs |
| `Volume` | ISO 19103 | Measure type |
| `Internet of Things` (IoT) | (informative) | Used in Dynamizer |

## 11.6 — Backward compatibility — CityGML 2.0 → 3.0 (Annex B)

Annex B (informative) summarizes the migration from CityGML 2.0:

| Change | 2.0 → 3.0 |
|---|---|
| **LOD4 dropped** | Indoor + outdoor at every LOD now. LOD4-only features (rooms, doors) move to LOD0–3 |
| **Construction module new** | Building / Bridge / Tunnel now share `AbstractConstruction` base. Pulled-up: `WallSurface`, `RoofSurface`, etc. (lived in Building 2.0; live in Construction 3.0) |
| **Space concept new** | All features now classified as Space or SpaceBoundary; geometry properties moved to Core |
| **Versioning module new** | Multi-version + transaction model |
| **Dynamizer module new** | Time-series property values |
| **PointCloud as universal** | Every feature can carry a point cloud; previously was a separate feature type |
| **Transportation rewritten** | TrafficSpace + AuxiliaryTrafficSpace + Marking + Hole + ClearanceSpace are new; `TransportationComplex` retired |
| **CityObjectGroup revised** | Now uses typed `Role` membership |
| **LandUse moved to ThematicSurface** | LandUse 2.0 was a top-level feature; LandUse 3.0 is a `«TopLevelFeatureType»` AbstractThematicSurface |
| **roomHeight as data type** | New typed-height carrier on BuildingRoom |
| **bitemporal timestamps universal** | All features now carry `creationDate`, `terminationDate`, `validFrom`, `validTo` |

Migration is mostly mechanical:

- Existing `bldg:WallSurface` etc. live now in the `con:` namespace
- Existing `tran:TransportationComplex` / `tran:Road` (2.0) → `tran:Road` + Sections + TrafficSpaces (3.0)
- Existing `gen:GenericCityObject` → `gen:GenericOccupiedSpace` / `gen:GenericLogicalSpace`

# 12 — Sources & references

## 12.1 — Primary normative sources

### 12.1.1 — OGC CityGML 3.0 Conceptual Model Standard (20-010)

- **Bibliographic reference** — Open Geospatial Consortium. *OGC City Geography Markup Language (CityGML) Part 1: Conceptual Model Standard*. Version 3.0.0. OGC Standard 20-010. Editors: T. H. Kolbe, T. Kutzner, C. S. Smyth, C. Nagel, C. Roensdorf, C. Heazel. Submitted 2021-03-02; approved 2021-06-04; published 2021-09-13.
- **Online**: <https://docs.ogc.org/is/20-010/20-010.html>
- **Local mirror**: [`_sources/citygml/spec_20_010/index.html`](_sources/citygml/spec_20_010/index.html) — 12.6 MB self-contained HTML
- **Plain-text body** for grep/search: [`_sources/citygml/spec_20_010/spec_body.txt`](_sources/citygml/spec_20_010/spec_body.txt) — 619 KB
- **Figures** — 72 figures extracted from the HTML's base64-embedded images. Catalog: [`_sources/citygml/spec_20_010/_images/manifest.txt`](_sources/citygml/spec_20_010/_images/manifest.txt). Notable figures referenced in this doc:
  - Figure 8 — Module overview
  - Figure 9 — Recursive aggregation
  - Figure 11 — Occupied vs unoccupied spaces
  - Figure 12 — Building at LOD 0–3
  - Figure 13 — Floor plan + LOD2 indoor/outdoor
  - Figure 14 — Closure surfaces
  - Figure 15 — Terrain Intersection Curves
  - Figure 16 — Dynamizers
  - Figures 17–22 — UML packages, City Models, Spaces
  - Figures 24–26 — Core UML
  - Figures 27–28 — Appearance UML
  - Figures 29–30 — CityFurniture UML
  - Figures 31–33 — CityObjectGroup UML
  - Figure 34 — Dynamizer UML
  - Figures 37–39 — Generics UML
  - Figures 40–42 — LandUse UML
  - Figure 43–44 — PointCloud UML
  - Figure 45–46 — Relief UML
  - Figures 47–49 — Transportation UML
  - Figures 50–52 — Vegetation UML
  - Figure 53 — Versioning UML
  - Figures 55–57 — WaterBody UML
  - Figures 58–60 — Construction UML
  - Figures 61–63 — Bridge UML
  - Figures 64–66 — Building UML
  - Figures 67–69 — Tunnel UML
  - Figure 86 — Energy ADE example

### 12.1.2 — OGC CityGML 3.0 Conceptual Model Users Guide (20-066)

- **Bibliographic reference** — Open Geospatial Consortium. *OGC City Geography Markup Language (CityGML) 3.0 Conceptual Model Users Guide*. OGC Best Practice 20-066.
- **Online**: <https://docs.ogc.org/guides/20-066.html>
- **Local mirror**: [`_sources/citygml/users_guide_20_066/index.html`](_sources/citygml/users_guide_20_066/index.html)
- **Plain-text body**: [`_sources/citygml/users_guide_20_066/guide_body.txt`](_sources/citygml/users_guide_20_066/guide_body.txt)
- **Figures**: 22 figures extracted to [`_sources/citygml/users_guide_20_066/_images/`](_sources/citygml/users_guide_20_066/_images/)

The Users Guide expands the Standard with worked examples and module tutorials — particularly recommended for reading the `Building`, `CityObjectGroup`, `Generics` discussions.

### 12.1.3 — CityGML 3.0 GML/XML encoding XSDs

- **Source repository** — <https://github.com/opengeospatial/CityGML-3.0/tree/master/Encoding>
- **Local mirror** — [`_sources/citygml/xsd/`](_sources/citygml/xsd/) — 16 XSD schemas

The XSD bundle implements the GML 3.2 encoding of CityGML 3.0. See Part 11.3.1 for the per-module schema breakdown.

## 12.2 — Companion + supplementary references

### 12.2.1 — Road2CityGML3 guideline (TUM-GIS)

The most thorough applied reference for the Transportation module — the source of the modelling examples in Part 10.

- **Authors**: TUM Chair of Geoinformatics (Beil, Kutzner, Kolbe, Schwab, …)
- **Online**: <https://tum-gis.github.io/road2citygml3/guideline/guideline.html>
- **Local mirror**: [`_sources/citygml/road2citygml3/guideline.html`](_sources/citygml/road2citygml3/guideline.html)
- **Plain text**: [`_sources/citygml/road2citygml3/guideline_body.txt`](_sources/citygml/road2citygml3/guideline_body.txt)
- **Images**: 43 PNGs at [`_sources/citygml/road2citygml3/_images/`](_sources/citygml/road2citygml3/_images/)
- **License**: CC BY 4.0
- **Linked open dataset**: example datasets at <https://github.com/tum-gis/road2citygml3-data>
- **Companion tool**: `r:trån` — open-source OpenDRIVE → CityGML 3.0 converter, <https://github.com/tum-gis/rtron>

### 12.2.2 — SIG3D codelist catalog (recommended values)

- **URL**: <https://www.sig3d.org/codelists/standard/>
- **Source**: Special Interest Group 3D (German-speaking GIS community, formed 2002)
- **Use**: Recommended codespace values for transportation, building, city furniture, vegetation, land use codelists. Compatible with both CityGML 2.0 and 3.0 (per Road2CityGML3 § 2.2.4).

### 12.2.3 — INSPIRE Building Theme

- **URL**: <https://inspire.ec.europa.eu/theme/bu>
- **Source**: European Commission INSPIRE directive
- **Use**: EU-aligned codelist values for `BuildingFunction`, `BuildingClass`, `ConditionOfConstruction`, `ElevationReference`, `RoofType`. The CityGML 3.0 INSPIRE-aligned codespaces in the Building module derive from this.

### 12.2.4 — Wikipedia article

- **Local mirror**: [`_sources/citygml/wiki/citygml_wikipedia.html`](_sources/citygml/wiki/citygml_wikipedia.html)
- **Use**: high-level historical context only

### 12.2.5 — 3DCityDB project (PostGIS implementation)

- **URL**: <https://www.3dcitydb.org/>
- **Source**: TUM Chair of Geoinformatics
- **Use**: Reference open-source database implementation for CityGML 2.0 + 3.0 — PostGIS / Oracle Spatial schemas, importer/exporter (3DCityDB-Importer-Exporter), Web Feature Service / WMS / 3D Tiles publishing tools.

### 12.2.6 — citygml4j (Java reference library)

- **URL**: <https://github.com/citygml4j/citygml4j>
- **Source**: TUM Chair of Geoinformatics (Claus Nagel)
- **Use**: De-facto reference Java implementation for parsing + writing CityGML XML (and CityJSON 2.0). Used by 3DCityDB importer/exporter and FME plug-ins.

### 12.2.7 — pyCityGML / CityJSON ecosystem

- **CityJSON spec**: <https://www.cityjson.org/>
- **TU Delft 3D Geoinformation Group**: <https://3d.bk.tudelft.nl/>
- **Use**: Primary maintainers of CityJSON and ecosystem tools (cjio, cjvalidate, cityjson2cjio).

## 12.3 — Cited literature (full references)

The CityGML 3.0 spec body cites these papers + books. Listed here for traceability.

### 12.3.1 — Foundational papers

- **Kolbe 2009** — T. H. Kolbe, *Representing and Exchanging 3D City Models with CityGML*, in J. Lee & S. Zlatanova (eds.), *3D Geo-Information Sciences*, Lecture Notes in Geoinformation and Cartography, Springer, pp. 15–31, 2009.
- **Stadler & Kolbe 2007** — A. Stadler, T. H. Kolbe, *Spatio-semantic coherence in the integration of 3D city models*, Proceedings of the 5th International ISPRS Symposium on Spatial Data Quality, Enschede, 2007.
- **Kolbe & Gröger 2003** — T. H. Kolbe, G. Gröger, *Towards unified 3D city models*, Joint ISPRS Commission III/IV Workshop on Challenges in Geospatial Analysis, Integration and Visualization, Stuttgart, 2003.

### 12.3.2 — Application + LOD references

- **Biljecki et al. 2015** — F. Biljecki, J. Stoter, H. Ledoux, S. Zlatanova, A. Çöltekin, *Applications of 3D city models: state of the art review*, ISPRS International Journal of Geo-Information, 4(4):2842–2889, 2015.
- **Biljecki et al. 2018** — F. Biljecki, K. Kumar, C. Nagel, *CityGML Application Domain Extension (ADE): overview of developments*, Open Geospatial Data, Software and Standards, 3:13, 2018.
- **Konde, Tauscher, Häfele, Kolbe 2018** — A. Konde, M. Tauscher, K. H. Häfele, T. H. Kolbe, *Floor plans in CityGML*, Proceedings of the 13th 3D GeoInfo Conference, ISPRS Annals IV-4/W7, pp. 25–32, 2018.

### 12.3.3 — Theoretical references

- **Smith & Varzi 2000** — B. Smith, A. C. Varzi, *Fiat and bona fide boundaries*, Philosophy and Phenomenological Research, 60(2):401–420, 2000. (Source of the physical-vs-logical-space distinction in CityGML.)
- **Elfes 1989** — A. Elfes, *Using occupancy grids for mobile robot perception and navigation*, Computer (IEEE), 22(6):46–57, 1989. (Source of the "occupied space" terminology in CityGML 3.0.)
- **Foley, van Dam, Feiner, Hughes 2002** — J. D. Foley, A. van Dam, S. K. Feiner, J. F. Hughes, *Computer Graphics: Principles and Practice*, 3rd edition, Addison-Wesley, 2002. (B-Rep reference.)

### 12.3.4 — Versioning + Dynamizer

- **Chaturvedi, Smyth, Gesquière, Kutzner, Kolbe 2015** — K. Chaturvedi, C. S. Smyth, G. Gesquière, T. Kutzner, T. H. Kolbe, *Managing versions and history within semantic 3D city models for the next generation of CityGML*, in Proceedings of 3D Geoinfo, Springer, 2015.
- **Chaturvedi & Kolbe 2019** — K. Chaturvedi, T. H. Kolbe, *Towards establishing cross-platform interoperability for sensors in smart cities*, Sensors, 19(3):562, 2019.

### 12.3.5 — CRS + geodesy

- **Kaden & Clemen 2017** — R. Kaden, C. Clemen, *Comparison of geodetic and CAD coordinate systems for design and construction*, Allgemeine Vermessungs-Nachrichten, 124(11–12):297–306, 2017.

### 12.3.6 — Streetspace + Transportation (Road2CityGML3 references)

- **Beil & Kolbe 2017** — C. Beil, T. H. Kolbe, *CityGML and the streets of New York — A proposal for detailed street space modelling*, Int. Arch. Photogramm. Remote Sens. Spat. Inf. Sci, IV-4/W5, pp. 9–16, 2017.
- **Beil, Ruhdorfer, Coduro, Kolbe 2020a** — C. Beil, R. Ruhdorfer, T. Coduro, T. H. Kolbe, *Detailed Streetspace Modelling for Multiple Applications: Discussions on the Proposed CityGML 3.0 Transportation Model*, ISPRS International Journal of Geo-Information, 9(10):603, 2020.
- **Beil & Kolbe 2020b** — C. Beil, T. H. Kolbe, *Combined modelling of multiple transportation infrastructure within 3D city models and its implementation in CityGML 3.0*, ISPRS Annals VI-4/W1, pp. 29–36, 2020.
- **Schwab, Beil, Kolbe 2020** — B. Schwab, C. Beil, T. H. Kolbe, *Spatio-semantic road space modeling for vehicle-pedestrian simulation to test automated driving systems*, Sustainability, 12(9):3799, 2020.
- **Boersma 2019** — F. Boersma, *Modelling different levels of detail of roads and intersections in 3D city models*, MSc Thesis, TU Delft, 2019.
- **Tamminga 2019** — G. Tamminga, *A Novel Design of the Transport Infrastructure for Traffic Simulation Models*, PhD Thesis, TU Delft, 2019.
- **Labetski, van Gerwen, Tamminga, Ledoux, Stoter 2018** — A. Labetski, S. van Gerwen, G. Tamminga, H. Ledoux, J. Stoter, *A proposal for an improved transportation model in CityGML*, ISPRS Archives XLII-4/W10, pp. 89–96, 2018.

### 12.3.7 — ADE references

- **Becker et al. 2011** — Utility Network ADE — T. Becker, C. Nagel, T. H. Kolbe, *Integrated 3D modeling of multi-utility networks and their interdependencies for critical infrastructure analysis*, in Advances in 3D Geo-Information Sciences, Springer, 2011.
- **Kutzner et al. 2018** — Utility Network ADE 2018 — T. Kutzner, A. Rieth, T. H. Kolbe, *The Utility Network Application Domain Extension for CityGML*, in Open Geospatial Data, Software and Standards, 2018.
- **Nouvel et al. 2015** — Energy ADE — R. Nouvel, S. Schulte, U. Eicker, V. Coors, *CityGML-based 3D city model for energy diagnostics and urban energy policy support*, IBPSA Building Simulation, 2015.
- **Agugiaro et al. 2018** — Energy ADE 2018 — G. Agugiaro, J. Benner, P. Cipriano, R. Nouvel, *The Energy Application Domain Extension for CityGML*, Open Geospatial Data, Software and Standards, 3:2, 2018.
- **Czerwinski et al. 2007** — Noise ADE — A. Czerwinski, A. Sandmann, J. Stöcker-Meier, L. Plümer, *Sustainable SDI for EU noise mapping in NRW — best practice for INSPIRE*, International Journal of Spatial Data Infrastructures Research, 2(1):90–111, 2007.
- **Kutzner, Chaturvedi, Kolbe 2020** — T. Kutzner, K. Chaturvedi, T. H. Kolbe, *CityGML 3.0: New functions open up new applications*, PFG—Journal of Photogrammetry, Remote Sensing and Geoinformation Science, 88(1):43–61, 2020.

### 12.3.8 — OGC standards referenced normatively

- **OGC 12-006** — *OGC Sensor Observation Service*, version 2.0
- **OGC 15-001** — *OGC 3D Portrayal Service*, version 1.0
- **OGC 15-078r6** — *OGC SensorThings API* — Part 1: Sensing
- **OGC 16-098** — *Future City Pilot Phase 1*, Engineering Report (Dynamizer reference)
- **OGC 09-025r2** — *OGC Web Feature Service 2.0 Interface Standard* — Vretanos 2010, P. A. Vretanos
- **OGC 21-006** — *CityGML 3.0 GML Encoding* (separate document — the GML mapping)
- **OGC 17-003** — *OGC API — Features* (the JSON-FG ancestry)

### 12.3.9 — ISO standards referenced normatively

- **ISO 19103:2015** — Geographic information — Conceptual schema language (UML profile)
- **ISO 19107:2003** — Geographic information — Spatial schema (geometry / topology classes)
- **ISO 19108:2006** — Geographic information — Temporal schema
- **ISO 19109:2015** — Geographic information — Rules for application schema (`AnyFeature` parent)
- **ISO 19111:2019** — Geographic information — Referencing by coordinates (CRS)
- **ISO 19123:2005** — Geographic information — Schema for coverage geometry and functions
- **ISO 19136:2007** — Geographic information — Geography Markup Language (GML) base spec
- **ISO/IEC 19507:2012** — Information technology — Object Constraint Language (OCL)
- **OASIS xAL 3.0** — eXtensible Address Language — used in `Address.xalAddress`
- **ISO 6707-1** — Buildings and civil engineering works — Vocabulary (Door + Window definitions per `Door` clause 8.15.1.9 and `Window` clause 8.15.1.19)

## 12.4 — Mirrored source archive — directory tree

```
docs/standards/_sources/citygml/                     ─ 90 MB / 175 files
├── spec_20_010/                          OGC 20-010 — primary normative spec
│   ├── index.html                        12.6 MB self-contained HTML
│   ├── spec_body.txt                     plain-text rendering for grep / reference
│   └── _images/                          72 figures extracted from base64
│       ├── figure-001.png … figure-070.png
│       ├── figure-086.png                ADE example (Energy ADE on Building)
│       ├── unnumbered-001.png            CityGML logo
│       └── manifest.txt                  figure ↔ caption mapping
├── users_guide_20_066/                   OGC 20-066 — Conceptual Model Users Guide
│   ├── index.html                        6.5 MB
│   ├── guide_body.txt                    plain-text
│   └── _images/                          22 figures (image-001.png … image-022.png)
├── xsd/                                  GML/XML encoding schemas (16 files, 256 KB)
│   ├── cityGMLBase.xsd                   Core
│   ├── appearance.xsd                    Appearance
│   ├── bridge.xsd                        Bridge
│   ├── building.xsd                      Building
│   ├── cityFurniture.xsd                 CityFurniture
│   ├── cityObjectGroup.xsd               CityObjectGroup
│   ├── construction.xsd                  Construction
│   ├── dynamizer.xsd                     Dynamizer
│   ├── generics.xsd                      Generics
│   ├── landUse.xsd                       LandUse
│   ├── relief.xsd                        Relief
│   ├── transportation.xsd                Transportation
│   ├── tunnel.xsd                        Tunnel
│   ├── vegetation.xsd                    Vegetation
│   ├── versioning.xsd                    Versioning
│   └── waterBody.xsd                     WaterBody
├── road2citygml3/                        TUM-GIS Transportation modelling reference
│   ├── guideline.html
│   ├── guideline_body.txt
│   └── _images/                          43 PNGs — section / intersection / roundabout / interchange / tramway / bridge / tunnel / parking-garage examples
├── wiki/
│   └── citygml_wikipedia.html
├── images/                               (reserved — populate as needed)
└── papers/                               (reserved — populate as needed)
```

## 12.5 — Index of figures referenced

A consolidated index of every spec figure used in this doc:

| Figure | Source archive path | Used in Part(s) |
|---|---|---|
| 1 — UML notation | `spec_20_010/_images/figure-001.png` | 1 |
| 2–6 — UML colour-scheme legend | `figure-002.png` … `figure-006.png` | 1 |
| 7 — Example UML colour scheme | `figure-007.png` | 1 |
| 8 — Module overview | `figure-008.png` | 1 |
| 9 — Recursive aggregation | `figure-009.png` | 1, 2 |
| 10 — Prototypic shapes | `figure-010.png` | 2 |
| 11 — Occupied vs unoccupied spaces | `figure-011.png` | 3 |
| 12 — Building at LOD 0–3 | `figure-012.png` | 4 |
| 13 — Floor plan + LOD2 indoor/outdoor | `figure-013.png` | 4 |
| 14 — Closure surfaces | `figure-014.png` | 3 |
| 15 — Terrain Intersection Curves | `figure-015.png` | 3 |
| 16 — Dynamizers | `figure-016.png` | 5 |
| 17 — UML packages | `figure-017.png` | 1 |
| 18 — ISO Standards usage | `figure-018.png` | (not yet used) |
| 19 — UML City Models + Objects | `figure-019.png` | 6 |
| 20 — Carport at multiple LODs | `figure-020.png` | 4 |
| 21 — Room at multiple LODs | `figure-021.png` | 4 |
| 22 — UML Space Concepts | `figure-022.png` | 3 |
| 23 — UML Geometry + LOD | `figure-023.png` | 4 |
| 24 — UML Core | `figure-024.png` | 6 |
| 25 — ADE classes of Core | `figure-025.png` | 6 |
| 26 — Basic types / enums / codelists of Core | `figure-026.png` | 6 |
| 27 — UML Appearance | `figure-027.png` | 5 |
| 28 — ADE classes of Appearance | `figure-028.png` | 5 |
| 29 — UML CityFurniture | `figure-029.png` | 8 |
| 30 — ADE classes + codelists of CityFurniture | `figure-030.png` | 8 |
| 31 — UML CityObjectGroup | `figure-031.png` | 8 |
| 32 — ADE classes of CityObjectGroup | `figure-032.png` | 8 |
| 33 — Codelists of CityObjectGroup | `figure-033.png` | 8 |
| 34 — UML Dynamizer | `figure-034.png` | 5 |
| 37 — UML Generics | `figure-037.png` | 8 |
| 38 — ADE classes of Generics | `figure-038.png` | 8 |
| 39 — Codelists of Generics | `figure-039.png` | 8 |
| 40 — UML LandUse | `figure-040.png` | 9 |
| 41 — ADE classes of LandUse | `figure-041.png` | 9 |
| 42 — Codelists of LandUse | `figure-042.png` | 9 |
| 43 — UML PointCloud | `figure-043.png` | 2, 9 |
| 44 — ADE classes of PointCloud | `figure-044.png` | 9 |
| 45 — UML Relief | `figure-045.png` | 9 |
| 46 — ADE classes of Relief | `figure-046.png` | 9 |
| 47 — UML Transportation | `figure-047.png` | 10 |
| 48 — ADE classes of Transportation | `figure-048.png` | 10 |
| 49 — Codelists of Transportation | `figure-049.png` | 10 |
| 50 — UML Vegetation | `figure-050.png` | 9 |
| 51 — ADE classes of Vegetation | `figure-051.png` | 9 |
| 52 — Codelists of Vegetation | `figure-052.png` | 9 |
| 53 — UML Versioning | `figure-053.png` | 5 |
| 55 — UML WaterBody | `figure-055.png` | 9 |
| 56 — ADE classes of WaterBody | `figure-056.png` | 9 |
| 57 — Codelists of WaterBody | `figure-057.png` | 9 |
| 58 — UML Construction | `figure-058.png` | 7 |
| 59 — ADE classes of Construction | `figure-059.png` | 7 |
| 60 — Codelists of Construction | `figure-060.png` | 7 |
| 61 — UML Bridge | `figure-061.png` | 7 |
| 62 — ADE classes of Bridge | `figure-062.png` | 7 |
| 63 — Codelists of Bridge | `figure-063.png` | 7 |
| 64 — UML Building | `figure-064.png` | 7 |
| 65 — ADE classes of Building | `figure-065.png` | 7 |
| 66 — Codelists of Building | `figure-066.png` | 7 |
| 67 — UML Tunnel | `figure-067.png` | 7 |
| 68 — ADE classes of Tunnel | `figure-068.png` | 7 |
| 69 — Codelists of Tunnel | `figure-069.png` | 7 |
| 70 — UML Packages (Annex) | `figure-070.png` | 1 |
| 86 — Energy ADE on Building | `figure-086.png` | 1, 11 |

Road2CityGML3 figures used in Part 10:

| Figure (R2C3 numbering) | Source archive path | Used in Part 10 |
|---|---|---|
| 1 — Streetspace overview | `road2citygml3/_images/streetspace.PNG` | 10.1 |
| 2 — Transportation UML | `road2citygml3/_images/citygml3_transportation.png` | 10.1 |
| 3 — Three granularity levels (polygon) | `road2citygml3/_images/granularity.PNG` | 10.7 |
| 4 — Three granularity levels (linear) | `road2citygml3/_images/granularity_linear.PNG` | 10.7 |
| 6 — Kerbstone modelling | `road2citygml3/_images/kerbstone.PNG` | 10.10 |
| 8 — Three Roads with shared Intersections | `road2citygml3/_images/roads.PNG` | 10.3 |
| 9 — Section between Intersections | `road2citygml3/_images/section.PNG` | 10.5 |
| 10 — Two Intersections | `road2citygml3/_images/intersection.PNG` | (referenced in 10.5) |
| 11 — Volumetric TrafficSpaces | `road2citygml3/_images/trafficspace.PNG` | 10.8 |
| 12 — Section with one carriageway | `road2citygml3/_images/trafficareas_onecarriageway.PNG` | 10.9 |
| 13/14 — Section with two carriageways | `road2citygml3/_images/trafficareas_twocarriageway.PNG` | 10.9 |
| 15 — Different Markings | `road2citygml3/_images/markings.PNG` | 10.11 |
| 16 — Manhole as Hole | `road2citygml3/_images/manhole.PNG` | 10.13 |
| 17 — Tracks in a park | `road2citygml3/_images/tracks.PNG` | (Track section) |
| 18 — Square as parking lot | `road2citygml3/_images/square.PNG` | 10.14 |
| 19 — Plaza Square | `road2citygml3/_images/plaza.PNG` | 10.14 |
| 20 — Section with one carriageway | `road2citygml3/_images/section_1carriageway.PNG` | 10.15 |
| 21 — Section with two carriageways | `road2citygml3/_images/section_2carriageways.PNG` | 10.15 |
| 22 — 3-way Intersection | `road2citygml3/_images/3way.PNG` | 10.15 |
| 23 — 4-way Intersection | `road2citygml3/_images/4way.PNG` | 10.15 |
| 24 — Small roundabout | `road2citygml3/_images/roundabout.PNG` | 10.15 |
| 25 — Large roundabout | `road2citygml3/_images/large_roundabout.png` | 10.15 |
| 26 — Side streets | `road2citygml3/_images/smallsections.PNG` | 10.15 |
| 27 — Dead end | `road2citygml3/_images/deadend.PNG` | 10.15 |
| 28 — Motorway interchange | `road2citygml3/_images/interchange.PNG` | 10.15 |
| 29 — Railway level crossing | `road2citygml3/_images/levelcrossing2.PNG` | 10.16 |
| 30 — Tramway in Road | `road2citygml3/_images/tramway.PNG` | 10.16 |
| 31 — Tramway object diagram | `road2citygml3/_images/tramway1.PNG` | 10.16 |
| 32 — Roads on Bridges (CityObjectRelations) | `road2citygml3/_images/road_bridge.PNG` | 10.16 |
| 33 — TrafficArea = RoofSurface | `road2citygml3/_images/roadbridge.PNG` | 10.16 |
| 34 — Roads in a Tunnel | `road2citygml3/_images/roadintunnel.PNG` | 10.16 |
| 35 — Parking-garage CityFurniture | `road2citygml3/_images/garage1.PNG` | 10.16 |
| 36 — Parking-garage roads | `road2citygml3/_images/garage.PNG` | 10.16 |
| 38 — Bus lay-by | `road2citygml3/_images/buslayby.PNG` | 10.17 |
| 39 — Bus stop CityFurniture | `road2citygml3/_images/busstop.PNG` | 10.17 |

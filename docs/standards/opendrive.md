# OpenDRIVE — exhaustive standard reference

Objective survey of the [ASAM OpenDRIVE 1.8.1](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/index.html) static-road-network description format. This document is a faithful reference to the standard as published by the Association for Standardisation of Automation and Measuring Systems ([ASAM e.V.](https://www.asam.net/)). It reproduces every element's structure, every controlled-vocabulary value, every coordinate-system convention, every geometric primitive, every regulation/junction/object/signal modeling pattern, and the supplementary [Signal Reference catalog](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Signal_reference/latest/signal-catalog/00_preface/00_introduction.html).

Diagrams and UML class diagrams are reproduced from the canonical sources.

## Table of contents

1. [Architecture & data model](#1--architecture--data-model)
2. [Coordinate systems](#2--coordinate-systems)
3. [Geometry primitives](#3--geometry-primitives)
4. [Roads (chapter 10)](#4--roads-chapter-10)
5. [Lanes (chapter 11)](#5--lanes-chapter-11)
6. [Junctions (chapter 12)](#6--junctions-chapter-12)
7. [Objects (chapter 13)](#7--objects-chapter-13)
8. [Signals (chapter 14)](#8--signals-chapter-14)
9. [Railroads (chapter 15)](#9--railroads-chapter-15)
10. [Annexes — enumerations, data types, checker rules, revision history](#10--annexes)
11. [Signal Reference catalog](#11--signal-reference-catalog)
12. [XSD schemas + sources index](#12--xsd-schemas--sources-index)

## Bibliographic citation

ASAM e.V. (2024). *ASAM OpenDRIVE® v1.8.1 — Static Road Network Description.* Released 2024-11-21. Free public spec at [`publications.pages.asam.net/.../v1.8.1/specification/`](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/index.html). License: ASAM Standard License (free download with email registration; redistribution restrictions apply).

Companion publications:

- **ASAM OpenDRIVE Signal Reference 1.0.0** — separate per-country sign + traffic-light catalog. [`publications.pages.asam.net/.../signal-catalog/`](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Signal_reference/latest/signal-catalog/00_preface/00_introduction.html).
- **ASAM OpenDRIVE Junction Guideline 1.0.0** — non-normative best-practice guide for modeling junctions.
- **ASAM OpenCRG** — sister standard for high-resolution road-surface descriptions (curved regular grid). Plugged into OpenDRIVE via `<surface>` elements.
- **ASAM OpenSCENARIO** — sister standard for dynamic content (traffic participants, scenarios) on top of an OpenDRIVE road network.

---

# 1 — Architecture & data model

> Source files cited in this section: [`00_preface/00_introduction.html`](_sources/opendrive/spec_v1_8_1/00_preface/00_introduction.html) · [`01_scope/01_scope.html`](_sources/opendrive/spec_v1_8_1/01_scope/01_scope.html) · [`06_general_architecture/06_01_introduction.html`](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_01_introduction.html) · [`06_02_attributes.html`](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_02_attributes.html) · [`06_03_root_element.html`](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_03_root_element.html) · [`06_04_header.html`](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_04_header.html) · [`06_05_overview_elements.html`](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_05_overview_elements.html) · [`07_additional_data/07_00_additional_data.html`](_sources/opendrive/spec_v1_8_1/07_additional_data/07_00_additional_data.html) · XSD schemas under [`_sources/opendrive/xsd/`](_sources/opendrive/xsd/)

## 1.1 — Scope

ASAM OpenDRIVE specifies the **modeling approach for describing static road networks for driving-simulation applications** using the Extensible Markup Language (XML). The format file extension is `.xodr`. OpenDRIVE explicitly does *not* define **dynamic content** (traffic participants, moving objects, scenarios) — that lives in [ASAM OpenSCENARIO](https://www.asam.net/standards/detail/openscenario/), which references an OpenDRIVE network for static context.

Static road networks described by OpenDRIVE may be authored from scratch or derived from real-world data. They contain:

- **Road definitions** — geometry in plan view, lateral and elevation profiles, lanes, road marks
- **Signals** — and their validity for specific roads and lanes
- **Objects along roads** — including traffic islands, barriers, buildings, etc.
- **Junctions** — junction types (common, direct, virtual, crossing), connections, junction areas
- **Junction groups** — logical aggregations of related junctions (e.g. roundabouts)
- **References to controllers for traffic lights** — synchronized signal grouping
- **Tram and railway tracks**

Every OpenDRIVE element can be extended via user-defined data through the universal `<userData>` element (see [§ 1.5](#15--user-extensibility)) — for example to attach an external 3D model reference to a speed-limit sign.

![ASAM Open-X relationship](_sources/opendrive/spec_v1_8_1/_images/00_preface/overview_open_x.png)

OpenDRIVE belongs to the **ASAM Open-X family** of simulation standards. OpenDRIVE provides the static road network; OpenCRG provides high-resolution road-surface descriptions that attach to OpenDRIVE; OpenSCENARIO provides dynamic content (vehicles, scenarios) on top of an OpenDRIVE network.

## 1.2 — File-format conventions

### 1.2.1 — XML conformance

OpenDRIVE files are XML 1.0 documents. The 1.8.0 schema is XSD 1.1 (the `<xs:assert>` and `<xs:alternative>` constructs in the XSDs require an XSD-1.1-aware validator — OpenDRIVE 1.5 and earlier used XSD 1.0). The 1.8.1 XSD bundle is split across seven schema files under `_sources/opendrive/xsd/`: `OpenDRIVE_Core.xsd`, `OpenDRIVE_Road.xsd`, `OpenDRIVE_Lane.xsd`, `OpenDRIVE_Junction.xsd`, `OpenDRIVE_Object.xsd`, `OpenDRIVE_Signal.xsd`, `OpenDRIVE_Railroad.xsd` (see [§ 12](#12--xsd-schemas--sources-index)).

Namespace: `xmlns="https://code.asam.net/simulation/standard/opendrive_schema/"`.

### 1.2.2 — Attribute conventions

All attributes used in an OpenDRIVE file are fully annotated in the UML model. Per [§ 6.2 *Attributes*](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_02_attributes.html):

- **Units** — when applicable, the attribute's unit is stated. Standard units are SI (m, m/s, rad, kg, etc.); legacy attributes occasionally use km/h.
- **Type** — a primitive (`string`, `double`, `float`, `integer`, `boolean`) or a complex type referring to another element/enumeration in the spec.
- **Value range** — described relative to the type. Common range constraints: `t_grZero` (greater than zero), `t_grEqZero` (greater than or equal to zero).

The UML notation used throughout the spec:

![UML notation](_sources/opendrive/spec_v1_8_1/_images/00_preface/uml_notation.drawio.svg)

Attribute-level UML conventions:

![UML attribute notation](_sources/opendrive/spec_v1_8_1/_images/00_preface/uml_attributes.png)

### 1.2.3 — Versioning

`<header>` always carries `revMajor` + `revMinor` (e.g. `revMajor=1`, `revMinor=8` → OpenDRIVE 1.8). Consumers should validate the file against the schema corresponding to the declared version. The 1.8.1 patch release retains `revMinor=8`; consumers distinguish 1.8.0 vs 1.8.1 via the schema namespace or by checking for 1.8.1-introduced elements.

### 1.2.4 — Normative vs informative content

The spec separates normative (binding) sections from informative (non-binding) ones (per [§ 0 — Introduction → Conventions](_sources/opendrive/spec_v1_8_1/00_preface/00_introduction.html)):

| Section | Normative or informative |
|---|---|
| Foreword | Informative |
| Introduction | Informative |
| Scope (chapter 1) | Normative |
| Normative references (chapter 2) | Informative |
| Terms and definitions (chapter 3) | Normative |
| Abbreviations (chapter 4) | Normative |
| Backward compatibility (chapter 5) | Normative |
| All technical chapters (6–15) | Normative |
| Annexes | Per-annex — heading carries `(normative)` or `(informative)` |
| Bibliography | Informative |
| **Notes / Footnotes / Examples** | Informative — the spec must be usable without them |

## 1.3 — Root element `<OpenDRIVE>`

The root element of every `.xodr` file. Per [§ 6.3 *Root element*](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_03_root_element.html):

| Attribute | Required | Notes |
|---|---|---|
| `xmlns` | yes | Fixed to `https://code.asam.net/simulation/standard/opendrive_schema/` |

| Property | Value |
|---|---|
| **Delimiters** | `<OpenDRIVE>...</OpenDRIVE>` |
| **Parent** | none |
| **Instances** | exactly 1 per file |

The Core class UML:

![UML — Core class (OpenDRIVE root)](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_1CD0AF4A_F90A_4a0e_A14A_05ABEC0D1ACB.png)

## 1.4 — `<header>` element

The very first element inside `<OpenDRIVE>`. Mandatory. Carries general information about the OpenDRIVE file, default regulations, and georeferencing.

![UML — Header class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_8ED3471B_7252_4771_ADDB_FFD1ACE9AA18.png)

### 1.4.1 — `<header>` attributes

| Name | Type | Use | Unit | Description |
|---|---|---|---|---|
| `revMajor` | integer | **required** | — | Major revision of the OpenDRIVE format (always `1`) |
| `revMinor` | integer | **required** | — | Minor revision (`8` for OpenDRIVE 1.8) |
| `name` | string | optional | — | Database name |
| `version` | string | optional | — | Version of this road network (operator-defined) |
| `date` | string | optional | — | ISO-8601 timestamp of database creation (preference: `YYYY-MM-DDThh:mm:ss`) |
| `north` | double | optional | m | Maximum inertial y value |
| `south` | double | optional | m | Minimum inertial y value |
| `east` | double | optional | m | Maximum inertial x value |
| `west` | double | optional | m | Minimum inertial x value |
| `vendor` | string | optional | — | Vendor / authoring-tool name |

Bounding-box attributes (`north` / `south` / `east` / `west`) define the inertial-frame extent of the network — useful for consumers that need to allocate memory or partition the map without parsing every road geometry.

### 1.4.2 — `<header>` children

| Child | Spec section | Multiplicity | Purpose |
|---|---|---|---|
| `<geoReference>` | [§ 8.5 Georeferencing](#256--85--geo-referencing) | 0..1 | PROJ.4 string for converting the inertial frame to a geographic CRS |
| `<offset>` | [§ 8.5 Georeferencing](#256--85--geo-referencing) | 0..1 | Global xyz + heading offset added to every reference-line coordinate at use time |
| `<license>` | § 6.4.2 (introduced 1.8.0) | 0..1 | Licensing info for the file (SPDX-aware) |
| `<defaultRegulations>` | § 6.4.3 (introduced 1.8.0) | 0..1 | Per-country / per-road-type / per-signal-type default regulations |
| `<userData>` | § 1.5 below | 0..* | Universal extension hook |

### 1.4.3 — `<license>` element (introduced 1.8.0)

```xml
<license name="Creative Commons Attribution 4.0"
         spdxid="CC-BY-4.0"
         resource="https://creativecommons.org/licenses/by/4.0/"
         text="..."/>
```

| Attribute | Type | Use | Notes |
|---|---|---|---|
| `name` | string | **required** | The full name of the license. Informational only |
| `spdxid` | string | optional | SPDX license identifier (`CC-BY-4.0`, `MIT`, etc.) — also accepts SPDX License Expressions and custom `LicenseRef-...` forms |
| `resource` | string | optional | URL to the full license text |
| `text` | string | optional | The full license text inline |

### 1.4.4 — `<defaultRegulations>` element (introduced 1.8.0)

Defines defaults for road-type-specific and signal-type-specific regulations that apply across the whole file unless overridden per-road, per-lane or per-signal. Examples cited in the spec: rural road speed limit (100 km/h Germany, 80 km/h Netherlands); right-on-red turn legality varying per country.

Two child elements:

#### `<roadRegulations>` (multiplicity 0..*)

Default regulation per road type.

| Attribute | Type | Use | Introduced | Notes |
|---|---|---|---|---|
| `type` | `e_roadType` | **required** | 1.8.0 | The road type the regulation applies to (see [§ 4.4](#44--road-type-104) for the road-type enumeration) |

Carries one or more `<semantics>` children specifying the rules.

#### `<signalRegulations>` (multiplicity 0..*)

Default regulation per signal type. Same shape as `<roadRegulations>` but keyed by signal type/subtype/country tuple.

The point of `<defaultRegulations>` is to avoid repeating per-road / per-signal speed-limit + right-of-way / right-on-red information thousands of times when a single country-wide default applies. Per-road, per-lane, or per-signal overrides take precedence.

## 1.5 — User extensibility — `<userData>` and `<include>`

Every OpenDRIVE element supports two extension mechanisms (per [§ 7 *Additional data*](_sources/opendrive/spec_v1_8_1/07_additional_data/07_00_additional_data.html)):

### 1.5.1 — `<userData>`

A free-form child element accepted by every OpenDRIVE element. Used to attach application-specific metadata that the OpenDRIVE format itself doesn't model — e.g. external 3D-model references on a speed-limit sign, simulator-tuning hints on a road, vendor-private keys.

```xml
<signal id="100" type="274" subtype="50" country="DE" ...>
    <userData code="simulation_3d_model" value="path/to/sign_274_50.glb"/>
</signal>
```

`<userData>` is a generic key-value extension point. Unrecognized `userData` is round-tripped through readers/writers without modification.

### 1.5.2 — `<include>`

Used to split a large OpenDRIVE file into multiple files, or to import shared definitions. The `<include>` element references an external file that gets concatenated logically into the current document at parse time.

## 1.6 — Element overview tree

The complete OpenDRIVE element hierarchy, per [§ 6.5 *Overview of elements*](_sources/opendrive/spec_v1_8_1/06_general_architecture/06_05_overview_elements.html):

```
<OpenDRIVE>                                 — root (§ 1.3)
├── <header>                                — § 1.4
│   ├── <geoReference>                      — § 2.5
│   ├── <offset>                            — § 2.5
│   ├── <license>                           — § 1.4.3 (1.8.0+)
│   └── <defaultRegulations>                — § 1.4.4 (1.8.0+)
│       ├── <roadRegulations>+
│       └── <signalRegulations>+
├── <road>+                                 — § 4 (chapter 10)
│   ├── <link>                              — § 4.3
│   │   ├── <predecessor>
│   │   └── <successor>
│   ├── <type>+                             — § 4.4
│   │   └── <speed>
│   ├── <planView>                          — § 3 (chapter 9)
│   │   └── <geometry>+
│   │       ├── <line>                      — § 3.3
│   │       ├── <spiral>                    — § 3.4
│   │       ├── <arc>                       — § 3.5
│   │       ├── <poly3>                     — § 3.7 (deprecated)
│   │       └── <paramPoly3>                — § 3.6
│   ├── <elevationProfile>                  — § 4.5
│   │   └── <elevation>+
│   ├── <lateralProfile>                    — § 4.5
│   │   ├── <superelevation>+
│   │   ├── <shape>+
│   │   └── <crg>*
│   ├── <lanes>                             — § 5 (chapter 11)
│   │   ├── <laneOffset>+
│   │   └── <laneSection>+
│   │       ├── <left>
│   │       │   └── <lane>+
│   │       ├── <center>
│   │       │   └── <lane>
│   │       └── <right>
│   │           └── <lane>+
│   ├── <objects>                           — § 7 (chapter 13)
│   │   ├── <object>*
│   │   ├── <objectReference>*
│   │   ├── <tunnel>*
│   │   └── <bridge>*
│   ├── <signals>                           — § 8 (chapter 14)
│   │   ├── <signal>*
│   │   └── <signalReference>*
│   ├── <surface>                           — § 4.6 (CRG)
│   │   └── <CRG>*
│   └── <railroad>                          — § 9 (chapter 15)
│       └── <switch>*
├── <controller>*                           — § 8.5 (chapter 14.6)
│   └── <control>+
├── <junction>*                             — § 6 (chapter 12)
│   ├── <connection>+
│   │   ├── <predecessor>?                  — direct/virtual junctions
│   │   ├── <successor>?
│   │   └── <laneLink>*
│   ├── <crossPath>*
│   ├── <controller>*
│   ├── <surface>?                          — junction CRG
│   ├── <boundary>?
│   ├── <priority>*
│   └── <signalSynchronizationGroup>*
├── <junctionGroup>*                        — § 6.13
│   └── <junctionReference>+
├── <station>*                              — § 9.4 (chapter 15)
│   └── <platform>+
└── <userData>*                             — § 1.5
```

A road network is therefore a **flat collection of `<road>` and `<junction>` elements at the top level**, with each `<road>` containing a complete description of its planView (geometry), elevation, lateral profile, lanes, objects, and signals.

## 1.7 — Identifiers and uniqueness

OpenDRIVE uses **string IDs** throughout. Per the XSD schema:

| Element | ID attribute | Uniqueness scope |
|---|---|---|
| `<road>` | `id` | unique within the file |
| `<junction>` | `id` | unique within the file (shares ID-space with roads — both are top-level routable units) |
| `<lane>` | `id` (integer) | scoped to the parent `<laneSection>` — `0` is the center, positive ids are left of the reference line, negative ids are right (see [§ 5](#5--lanes-chapter-11)) |
| `<connection>` | `id` | unique within the parent `<junction>` |
| `<object>` | `id` | unique within the file |
| `<signal>` | `id` | unique within the file |
| `<controller>` | `id` | unique within the file |
| `<junctionGroup>` | `id` | unique within the file |
| `<station>` | `id` | unique within the file |

Cross-references use ID strings (e.g. `<predecessor elementId="42" elementType="road" .../>`).

A road has `junction="-1"` if it is **not** part of a junction; otherwise `junction` carries the ID of the junction it belongs to.

## 1.8 — Backward compatibility

Per [§ 5 *Backward compatibility*](_sources/opendrive/spec_v1_8_1/05_backward_compatibility/05_backward_compatibility.html):

- Files written in older versions remain readable in newer parsers as long as the new parser supports the older schema's elements.
- Deprecated elements (e.g. `<poly3>` from § 9.7) remain in the schema for backward compatibility but new files should not emit them.
- Elements introduced in a specific version (e.g. `<license>` in 1.8.0) carry an explicit `Introduced: <version>` annotation in the spec.

The full per-version delta is in [Annex F — Revision history](_sources/opendrive/spec_v1_8_1/16_annexes/revision_history/ASAM_OpenDRIVE_revision_history_V1-8-0.html); see [§ 10.7](#107--revision-history-annex-f) below for a summary.

---

# 2 — Coordinate systems

> Source files cited in this section: [`08_01_introduction.html`](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_01_introduction.html) · [`08_02_inertial_coordinate_system.html`](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_02_inertial_coordinate_system.html) · [`08_03_reference_line_coordinate_system.html`](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_03_reference_line_coordinate_system.html) · [`08_04_local_coordinate_system.html`](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_04_local_coordinate_system.html) · [`08_05_geo_referencing.html`](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_05_geo_referencing.html)

OpenDRIVE uses **three coordinate systems** that interact:

1. **Inertial** (x, y, z) — global, world-anchored
2. **Road reference line** (s, t, h) — road-anchored, follows the reference line
3. **Local** (u, v, z) — element-anchored, attached to objects/signals

![Coordinate-system overview](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_overview.png)

![Coordinate-system interaction](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_interact.png)

The local u/v/z coordinate system is positioned/oriented relative to the road reference line s/t/h system. The road reference line s/t/h system is positioned/oriented relative to the inertial x/y/z system by specifying the origin's coordinates plus heading/roll/pitch rotation angles.

![Combined view](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_all_2.png)

## 2.1 — Inertial coordinate system

Right-handed system per **ISO 8855** (the automotive vehicle-dynamics axis convention). Per [§ 8.2](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_02_inertial_coordinate_system.html):

| Axis | Direction (default) |
|---|---|
| `x` | right (geographically: east) |
| `y` | up the page (geographically: north) |
| `z` | out of the drawing plane (geographically: up) |

![Inertial coordinate system + rotations](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_inertial.png)

Elements (objects, signals) placed within the inertial coordinate system are oriented using **heading, then pitch, then roll** in that order:

| Rotation | Axis | At 0.0 | At +π/2 |
|---|---|---|---|
| `heading` | around z | x' points in x-direction (east) | x' points in y-direction (north) |
| `pitch` | around y' (after heading) | x''/y'' plane = x'/y' plane | direction x'' = -z' = -z |
| `roll` | around x'' (after pitch) | x'''/y''' plane = x''/y'' plane | direction z''' = -y'' |

![Inertial rotation sequence example](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_inertial_example.png)

## 2.2 — Road reference line coordinate system (s, t, h)

The road reference line is **always located within the x/y plane** of the inertial system — it is a planar curve that does not climb in z. A road reference line coordinate system runs along this curve.

Per [§ 8.3](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_03_reference_line_coordinate_system.html):

| Axis | Definition |
|---|---|
| `s` | Coordinate along the road reference line, measured in **meters from the beginning** of the reference line, calculated **in the x/y plane** (does **not** include elevation profile). |
| `t` | Lateral position, perpendicular to s. **Positive to the left** of the reference line. May be rotated around s by superelevation (banking). |
| `h` | Up direction, orthogonal to s/t plane in a right-handed system. |

| Rotation | Axis |
|---|---|
| `heading` | around the h-axis |
| `superelevation` | around the s-axis (banking) |
| (no pitch) | s/t/h has **no pitch** — elevation is handled per [§ 4.5](#45--elevation-and-lateral-profiles) |

![Road reference line coordinate system](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/ref_line_sys.png)

![Road reference line with rotations](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/ref_line_sys_rot.png)

### 2.2.1 — Heading + superelevation interaction

![Heading in road reference line](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/ref_line_sys_heading.png)

The reference-line system is anchored in inertial space by the origin's `(x, y)` coordinates plus the **heading angle** of the s-axis at the origin.

![Roll induced by superelevation](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/ref_line_sys_superele.png)

When a road has superelevation (banking), the t-axis tilts. **t-values are measured in the superelevated lane plane**, not projected to x/y. The lane's `@width` attribute is the actual physical width along the tilted t-axis — the projected width in x/y differs.

### 2.2.2 — Elevation interaction

![Elevation in road reference line](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/ref_line_sys_ele.png)

Per spec: "**Elevation has no effect on the length of s.**" The s coordinate measures arc length in the x/y plane only — the road's actual 3D length (with elevation gain) is longer.

### 2.2.3 — Object/signal positioning relative to reference line

> "Objects and signals are placed in their own s/t-coordinate system and are not rotated by superelevation. They specify their position relative to the road reference line and then can be rotated individually."

- The object's `@t` attribute **is** rotated by superelevation (so a sign at the lane border stays at the border under banking).
- The object's `@zOffset` attribute is calculated in the **inertial z-direction**. `zOffset = 0` → object placed at the local elevation at this s-position.
- **To place an object on the road surface accounting for superelevation**, the `@zOffset` must match the height offset induced by the superelevation at that s, t position.

The road-based s/t coordinate system, viewed from above, with origin at the start of the road reference line:

![Reference-line-based s/t coordinate system](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_s-t-road-based.drawio.svg)

## 2.3 — Local coordinate system (u, v, z)

Right-handed per ISO 8855. Per [§ 8.4](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_04_local_coordinate_system.html):

| Axis | Default direction (no rotation) |
|---|---|
| `u` | Forward — matches `s` |
| `v` | Left — matches `t` |
| `z` | Up — matches `h` |

![Local coordinate system + rotations](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_local.png)

The local system anchors **per-object** geometry. Within the local system, the same heading-then-pitch-then-roll rotation order applies (see [§ 2.1](#21--inertial-coordinate-system) table). `heading=0.0` means u' is along the original u-direction; `heading=+π/2` means u' is along v.

![Local rotations applied](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_local_example.png)

The local system is positioned in road-reference-line space by giving its origin in s/t/h plus the heading of u relative to s:

![Local positioned in road reference line](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/coo_sys_all_1.png)

## 2.4 — Coordinate-system reference summary

| System | Coords | Anchor | Used for |
|---|---|---|---|
| Inertial | (x, y, z) | World — defined absolutely or via `<geoReference>` | World-frame placement; the inertial frame the entire road network sits in |
| Road reference line | (s, t, h) | Per-road, follows the road's reference line | All road-internal geometry: lanes, signals, objects, elevation profile, lateral profile |
| Local | (u, v, z) | Per-object/signal, attached to a single element's local frame | Per-element internal geometry (e.g. an object's outline polygon vertices in u/v) |

## 2.5 — Georeferencing — `<geoReference>` and `<offset>`

OpenDRIVE georeferences via [PROJ](https://proj.org/) strings — the same projection-spec format used by the GIS world. The `<header>` carries up to one `<geoReference>` and up to one `<offset>`.

![<geoReference> + <offset>](_sources/opendrive/spec_v1_8_1/_images/08_coordinate_systems/geo_ref.png)

### 2.5.1 — `<geoReference>` element

Carries the PROJ string for converting OpenDRIVE inertial coordinates (after offset) to a geographic CRS. Per [§ 8.5](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/08_05_geo_referencing.html):

| Property | Value |
|---|---|
| **UML class** | `t_header_GeoReference` |
| **XML tag** | `<geoReference>` |
| **Multiplicity** | 0..1 |

The PROJ string lives as **CDATA** inside the element body (because it may contain characters that conflict with XML attribute syntax):

```xml
<geoReference>
<![CDATA[+proj=utm +zone=32 +ellps=GRS80 +towgs84=0,0,0,0,0,0,0 +units=m +no_defs]]>
</geoReference>
```

**Recommendations** from the spec:

- Use official EPSG parameter sets — see [EPSG.io](https://epsg.io/). Don't change parameter values.
- For UTM and similar systems with implicit false easting/northing (`+x_0`, `+y_0`), don't override these — instead use the `<offset>` element below.
- If the projection definition is missing entirely, consumers should assume a **local Cartesian coordinate system**.

### 2.5.2 — `<offset>` element

Translates and (optionally) rotates the whole network in the inertial frame. Useful for keeping coordinates near (0,0) to avoid IEEE-754 precision loss when the absolute UTM coordinates are large (millions of meters from the false-easting origin).

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `x` | double | **required** | m | Inertial x offset |
| `y` | double | **required** | m | Inertial y offset |
| `z` | double | **required** | m | Inertial z offset |
| `hdg` | double | **required** | rad | Heading offset (rotation around resulting z-axis) |

### 2.5.3 — Offset → world transform

The offset is applied to OpenDRIVE inertial coords using an affine transformation with z-axis rotation:

```
xWorld = xODR * cos(hdg) - yODR * sin(hdg) + xOffset
yWorld = xODR * sin(hdg) + yODR * cos(hdg) + yOffset
zWorld = zODR + zOffset
```

If `hdg = 0` (recommended), this simplifies to:

```
xWorld = xODR + xOffset
yWorld = yODR + yOffset
zWorld = zODR + zOffset
```

The offset must be applied **before** running the PROJ-string projection — i.e. always: `(ODR coords) + offset → world coords → PROJ → geographic coords`.

### 2.5.4 — Centered-coordinates rule

Annex E checker rule `asam.net:xodr:1.7.0:header.offset.centered_coords`: "The `<offset>` element should be such that the x and y coordinates of ASAM OpenDRIVE are approximately centered around (0; 0)." This avoids float-precision issues in float32-based downstream tooling.

---

# 3 — Geometry primitives

> Source files cited in this section: [`09_01_introduction.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_01_introduction.html) · [`09_02_road_reference_line.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_02_road_reference_line.html) · [`09_03_straight_line.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_03_straight_line.html) · [`09_04_spiral.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_04_spiral.html) · [`09_05_arc.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_05_arc.html) · [`09_06_param_poly3.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_06_param_poly3.html) · [`09_07_poly3.html`](_sources/opendrive/spec_v1_8_1/09_geometries/09_07_poly3.html)

OpenDRIVE describes road reference-line geometry as a **sequence of parametric primitives**. Per [§ 9.1](_sources/opendrive/spec_v1_8_1/09_geometries/09_01_introduction.html), five primitive types exist:

- **Straight line** (`<line>`) — § 3.3
- **Spiral / clothoid** (`<spiral>`) — § 3.4 — linearly changing curvature
- **Arc** (`<arc>`) — § 3.5 — constant curvature
- **Parametric cubic curve** (`<paramPoly3>`) — § 3.6 — independent cubic polynomials in u and v
- **Cubic polynom** (`<poly3>`, **deprecated** in 1.8.0) — § 3.7

![Geometry primitive overview](_sources/opendrive/spec_v1_8_1/_images/09_geometry/geom_overview.png)

Combinations of these primitives produce arbitrarily complex road courses:

![Reference line built from line + arc + spiral](_sources/opendrive/spec_v1_8_1/_images/09_geometry/adding_primitives.png)

> **Practical guidance** (per [§ 9.1](_sources/opendrive/spec_v1_8_1/09_geometries/09_01_introduction.html)): "To avoid leaps in the curvature, spirals should be used to connect line elements with arc elements." A direct line→arc transition has a discontinuous curvature; a spiral inserted between them ramps the curvature linearly.

## 3.1 — `<planView>` and `<geometry>`

The plan view holds the road reference line as a sequence of `<geometry>` elements. Each `<geometry>` contains exactly one of the five geometry-primitive sub-elements.

### `<planView>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_planView` |
| **XML tag** | `<planView>` |
| **Multiplicity** | exactly 1 (per `<road>`) |

Contains the geometry elements that lay out the road reference line in the x/y plane.

### `<geometry>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_planView_geometry` |
| **XML tag** | `<geometry>` |
| **Multiplicity** | 1..* |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate of the start position |
| `x` | double | **required** | m | Inertial x at the start position |
| `y` | double | **required** | m | Inertial y at the start position |
| `hdg` | double | **required** | rad | Start orientation (inertial heading) |
| `length` | `t_grZero` | **required** | m | Length of the segment along the reference line |

UML for the RoadGeometry class:

![UML — RoadGeometry class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_8A007E88_354E_463e_9D40_944248350DFB.png)

## 3.2 — Reference-line rules

The road reference line is the **basic element of every road**. All road geometry (lanes, signals, objects) is defined relative to it. The reference line runs in the s direction; lateral deviations run in t. **The direction of the reference line does not indicate driving direction** — driving direction is determined by lane configuration.

![Individual parts of a road](_sources/opendrive/spec_v1_8_1/_images/09_geometry/road_elements.png)

Per [§ 9.2 Rules](_sources/opendrive/spec_v1_8_1/09_geometries/09_02_road_reference_line.html), every road reference line must satisfy:

| Rule ID | Rule |
|---|---|
| `road.geometry.refline_exists` | Each road must have a road reference line |
| `road.geometry.only_one_refline` | Exactly one reference line per road |
| `road.geometry.elem_asc_order` | `<geometry>` elements must be defined in ascending `s` order |
| `road.geometry.one_geom_elem_per_spec` | Each `<geometry>` contains exactly one geometry-primitive child |
| `road.geometry.contact_point` | If two roads connect without a junction, the new road's reference line begins at the predecessor/successor's `<contactPoint>`. The two reference lines may be oriented in opposite directions |
| `road.geometry.refline_no_gaps` | The reference line must have no gaps |
| `road.geometry.refline_no_kinks` | The reference line should have no kinks (curvature discontinuities) |
| (implicit) | The `s` of each `<geometry>` equals the sum of all prior `<geometry>` `length`s |

> The reference line "usually runs in the center of the road but may be laterally offset" (lane offset relative to the reference line is handled separately via `<laneOffset>` — see [§ 5.2](#52--laneoffset-114)).

## 3.3 — `<line>` — Straight line

The simplest primitive — an empty element under `<geometry>`. The `<geometry>` element's `s`, `x`, `y`, `hdg`, `length` fully describe the line's start, direction, and extent.

![Straight line geometry](_sources/opendrive/spec_v1_8_1/_images/09_geometry/straight_line.png)

| Property | Value |
|---|---|
| **UML class** | `t_road_planView_geometry_line` |
| **XML tag** | `<line>` |
| **Attributes** | none — completely described by the parent `<geometry>` |

```xml
<planView>
  <geometry s="0.0" x="-47.17" y="0.728" hdg="0.655" length="57.28">
    <line/>
  </geometry>
</planView>
```

## 3.4 — `<spiral>` — Clothoid

A clothoid (Euler spiral) — a curve whose curvature changes **linearly** along its arc length. Per [§ 9.4](_sources/opendrive/spec_v1_8_1/09_geometries/09_04_spiral.html):

> "Spirals may be used to describe the transition from a `<line>` element to an `<arc>` element without causing leaps in the curvature."

![Spiral / clothoid](_sources/opendrive/spec_v1_8_1/_images/09_geometry/spiral.png)

| Property | Value |
|---|---|
| **UML class** | `t_road_planView_geometry_spiral` |
| **XML tag** | `<spiral>` |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `curvStart` | double | **required** | 1/m | Curvature at the start. Positive = left curve (counter-clockwise). Negative = right curve (clockwise). |
| `curvEnd` | double | **required** | 1/m | Curvature at the end. Same sign convention. |

Curvature is interpolated **linearly** in arc length s ∈ [0, length]:
```
κ(s) = curvStart + (curvEnd − curvStart) × (s / length)
```

**Rule**: `curvStart` and `curvEnd` should not be equal (otherwise the curve is an arc — use `<arc>` instead).

```xml
<geometry s="100.0" x="38.00" y="-1.81" hdg="0.33" length="30.00">
  <spiral curvStart="0.0" curvEnd="0.013"/>
</geometry>
```

## 3.5 — `<arc>` — Constant-curvature arc

A circular arc with constant curvature throughout the segment.

![Arc geometry](_sources/opendrive/spec_v1_8_1/_images/09_geometry/arc.png)

| Property | Value |
|---|---|
| **UML class** | `t_road_planView_geometry_arc` |
| **XML tag** | `<arc>` |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `curvature` | double | **required** | 1/m | Constant curvature. Positive = left curve. Negative = right curve. |

**Rule**: `curvature` should not be zero (use `<line>` for zero curvature).

The radius of the arc is `r = 1 / |curvature|`. Total turn angle is `length × curvature` (signed).

```xml
<planView>
  <geometry s="3.66" x="-4.64" y="4.34" hdg="5.30" length="9.20">
    <arc curvature="-0.127"/>
  </geometry>
</planView>
```

## 3.6 — `<paramPoly3>` — Parametric cubic curve

The most flexible geometry primitive. **Two independent cubic polynomials** in a parameter `p`, one for u (forward) and one for v (lateral), both expressed in the `<geometry>` element's local u/v coordinate frame.

![Parametric cubic curve — example 1](_sources/opendrive/spec_v1_8_1/_images/09_geometry/param_poly_1.png)

![Parametric cubic curve — example 2](_sources/opendrive/spec_v1_8_1/_images/09_geometry/param_poly_2.png)

![Parametric cubic curve — example 3](_sources/opendrive/spec_v1_8_1/_images/09_geometry/param_poly_3.png)

Per [§ 9.6](_sources/opendrive/spec_v1_8_1/09_geometries/09_06_param_poly3.html):

> "Parametric cubic curves are used for complex curves that are to be generated from measurement data. Parametric cubic curves are more flexible and allow a greater variety of road courses than cubic polynoms. In comparison to cubic polynoms that are defined in a x/y coordinate system or as local u/v coordinates, the coordinates x and y are interpolated separately by their own splines with respect to a common interpolation parameter p."

**Polynomial form** (per [§ 9.6.1](_sources/opendrive/spec_v1_8_1/09_geometries/09_06_param_poly3.html)):

```
u(p) = aU + bU·p + cU·p² + dU·p³
v(p) = aV + bV·p + cV·p² + dV·p³
```

| Property | Value |
|---|---|
| **UML class** | `t_road_planView_geometry_paramPoly3` |
| **XML tag** | `<paramPoly3>` |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `aU` | double | **required** | m | Polynom coefficient a for u |
| `bU` | double | **required** | (dimensionless) | Polynom coefficient b for u |
| `cU` | double | **required** | 1/m | Polynom coefficient c for u |
| `dU` | double | **required** | 1/m² | Polynom coefficient d for u |
| `aV` | double | **required** | m | Polynom coefficient a for v |
| `bV` | double | **required** | (dimensionless) | Polynom coefficient b for v |
| `cV` | double | **required** | 1/m | Polynom coefficient c for v |
| `dV` | double | **required** | 1/m² | Polynom coefficient d for v |
| `pRange` | `e_paramPoly3_pRange` | **required** | — | Parameter range — see below |

### 3.6.1 — `pRange` enum

| Value | Meaning |
|---|---|
| `arcLength` | `p ∈ [0, length]` (where `length` comes from the parent `<geometry>`) |
| `normalized` | `p ∈ [0, 1]`. Coefficient units listed above are valid only for `arcLength`; in `normalized` mode the coefficients are dimensionless |

### 3.6.2 — `<paramPoly3>` validity rules

| Rule | Constraint |
|---|---|
| `road.geometry.paramPoly3.valid_parameters` | The local u/v coordinate system should be aligned with the s/t system at the start point — meaning the curve starts in the direction given by `@hdg` at position `(@x, @y)`. To achieve this: `aU = aV = bV = 0`, `bU > 0` |
| `road.geometry.paramPoly3.arcLength_range` | If `pRange="arcLength"`, then `p ∈ [0, length]` |
| `road.geometry.paramPoly3.normalized_range` | If `pRange="normalized"`, then `p ∈ [0, 1]` |
| `road.geometry.paramPoly3.length_match` | The actual curve length (numerically integrated over `p`) should match the parent `<geometry>`'s `@length` |

```xml
<geometry s="0.0" x="680453.94" y="5422483.64" hdg="5.29" length="65.66">
  <paramPoly3 aU="0.0" bU="1.0" cU="-4.67e-9" dU="-2.63e-8"
              aV="0.0" bV="1.67e-16" cV="-1.99e-4" dV="-1.32e-9"
              pRange="arcLength"/>
</geometry>
```

## 3.7 — `<poly3>` — Cubic polynom (deprecated in 1.8.0)

Per [§ 9.7](_sources/opendrive/spec_v1_8_1/09_geometries/09_07_poly3.html), the `<poly3>` form represents the road reference line as a single cubic polynomial:

```
v(u) = a + b·u + c·u² + d·u³
```

in the `<geometry>` element's local u/v coordinate frame.

![Cubic polynomial example](_sources/opendrive/spec_v1_8_1/_images/09_geometry/poly3.png)

| Property | Value |
|---|---|
| **UML class** | `t_road_planView_geometry_poly3` |
| **XML tag** | `<poly3>` |
| **Status** | **DEPRECATED 1.8.0** — superseded by `<paramPoly3>` |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `a` | double | **required** | m | Polynom parameter a |
| `b` | double | **required** | 1/m | Polynom parameter b |
| `c` | double | **required** | 1/m² | Polynom parameter c |
| `d` | double | **required** | 1/m³ | Polynom parameter d |

**Limitation that motivated deprecation**: a single `v(u)` form **cannot represent curved segments where two or more y-values exist at the same x-coordinate** — i.e. curves that fold back on themselves. The `<paramPoly3>` form (with independent splines on u and v) lifts this limitation.

```xml
<geometry s="0.0" x="-68.86" y="0.42" hdg="0.65" length="25.62">
  <poly3 a="0.0" b="0.0" c="0.0147" d="-0.00058"/>
</geometry>
```

## 3.8 — Choosing among primitives

| Use case | Recommended primitive |
|---|---|
| Long straight road | `<line>` |
| Constant-radius curve | `<arc>` |
| Smooth transition between line and arc (no curvature jumps) | `<spiral>` (clothoid) |
| Curve fitted from measurement data, with possible folds | `<paramPoly3>` |
| (Legacy only — pre-1.8.0 maps) | `<poly3>` |

The traditional roadway-engineering pattern is **line → spiral → arc → spiral → line** for entering a turn, which keeps curvature continuous (no centripetal-acceleration jumps for vehicles transitioning through the segments).

---

# 4 — Roads (chapter 10)

> Source files cited in this section: [`10_01_introduction.html`](_sources/opendrive/spec_v1_8_1/10_roads/10_01_introduction.html) · [`10_02_properties_for_road_sections.html`](_sources/opendrive/spec_v1_8_1/10_roads/10_02_properties_for_road_sections.html) · [`10_03_road_linkage.html`](_sources/opendrive/spec_v1_8_1/10_roads/10_03_road_linkage.html) · [`10_04_road_type.html`](_sources/opendrive/spec_v1_8_1/10_roads/10_04_road_type.html) · [`10_05_elevation.html`](_sources/opendrive/spec_v1_8_1/10_roads/10_05_elevation.html) · [`10_06_road_surface.html`](_sources/opendrive/spec_v1_8_1/10_roads/10_06_road_surface.html)

A road is the core element of the OpenDRIVE network. Each road runs along one road reference line and is described by a `<road>` element. Multiple `<road>` elements may exist; each may cover a long stretch, a short segment between junctions, or even multiple physical roads.

## 4.1 — `<road>` element

| Property | Value |
|---|---|
| **UML class** | `t_road` |
| **XML tag** | `<road>` (multiplicity 1..*) |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `id` | string | **required** | — | Unique road ID within the file. If interpretable as integer, should comply with `uint32_t` |
| `junction` | string | **required** | — | Junction ID this road belongs to (for connecting roads, cross paths, junction boundaries). `-1` if the road is not part of a junction |
| `length` | `t_grZero` | **required** | m | Total length of the reference line in the x/y plane (elevation gain not included) |
| `name` | string | optional | — | Free-form road name |
| `rule` | `e_trafficRule` | optional | — | Basic traffic rule. `RHT` (right-hand traffic, default) or `LHT` (left-hand traffic). Default if absent: `RHT` |

**Rules**:

- A road must have at least the **center lane** (lane id `0`).
- Vehicles may drive in **both directions** of the road reference line; the standard direction is determined by `@rule`.

UML diagram of the Road class:

![UML — Road class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_E70C4B2B_6DDE_4179_A15E_75EF81E5C66F.png)

### 4.1.1 — Road overlap rules

| Rule | Constraint |
|---|---|
| `road.overlap_inside_junction` | Roads with the **same junction id** may overlap on the same level (e.g. multiple connecting roads inside one junction). Roads on different driving levels (e.g. a bridge) are not subject to this rule |
| `road.no_overlap_outside_junction` | Roads outside any junction must not overlap |
| `road.no_overlap_self` | A road must not overlap with itself |

The total road length should equal the sum of the lengths of all `<geometry>` elements in its `<planView>`.

## 4.2 — Road sections vs road cross sections (§ 10.2)

Per [§ 10.2](_sources/opendrive/spec_v1_8_1/10_roads/10_02_properties_for_road_sections.html), OpenDRIVE makes a key distinction:

| Concept | Scope | Examples |
|---|---|---|
| **Road cross section** | The orthogonal slice of the road at a given s. Properties valid for the **entire width** of the road at that s. | superelevation, road type, default traffic rules |
| **Road section** | A range along s where a property is uniform; the property may be valid for **specific lanes only**, not the whole width | lanes, lane sections, road elevation |

A new section (cross-section property change or per-lane property change) starts at a new `s` value within the parent `<road>`. The section's length is **implicit** — it ends at the next section's start. **Sections must be in ascending `s` order.**

## 4.3 — Road linkage (§ 10.3)

Roads connect to other roads or to junctions. Isolated roads are also allowed.

![Road linkage rules — allowed / prohibited / recommended](_sources/opendrive/spec_v1_8_1/_images/10_roads/allow_link_1.png)

![Road linkage cases](_sources/opendrive/spec_v1_8_1/_images/10_roads/allow_link_2.png)

![Road linkage within a junction](_sources/opendrive/spec_v1_8_1/_images/10_roads/allow_link_3.png)

Definitions:

| Concept | Definition |
|---|---|
| **Successor** | The element connected to the **end** of the road reference line |
| **Predecessor** | The element connected to the **start** of the road reference line |

### 4.3.1 — `<link>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_link` |
| **XML tag** | `<link>` (multiplicity 0..1) |

Children: `<predecessor>` (0..1), `<successor>` (0..1). Isolated roads omit `<link>` entirely.

UML diagram of the Link class:

![UML — Link class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_4C4C33F7_889B_4892_ACCF_0127F3BA1B7B.png)

### 4.3.2 — `<predecessor>` / `<successor>` attributes

| Attribute | Type | Use | Description |
|---|---|---|---|
| `elementType` | `e_road_link_elementType` | **required** | Type of linked element: `road` or `junction` |
| `elementId` | string | **required** | ID of the linked road or junction |
| `contactPoint` | `e_contactPoint` | optional | Where on the linked element the connection happens — `start` or `end` |
| `elementS` | `t_grEqZero` | optional | Alternative to `contactPoint` for **virtual junctions** — connection within the predecessor (not at start/end). Only valid when `elementType="road"` |
| `elementDir` | `e_elementDir` | optional | Direction on the predecessor at which the road is entered. Required when `elementS` is used |

### 4.3.3 — Road-linkage rules

| Rule | Constraint |
|---|---|
| `road.linkage.is_junction_needed` | Two roads may only be linked directly if the linkage is unambiguous. If predecessor/successor relationships are ambiguous, a junction must be used |
| `road.linkage.road_link_attribute_usage` | When linking to a road: use `@elementType`, `@elementId`, `@contactPoint` |
| `road.linkage.junc_link_attribute_usage` | When linking to a common junction or direct junction: use `@elementType`, `@elementId` only (no `@contactPoint`) |
| `road.linkage.virtjunc_link_attribute_usage` | When linking to a virtual junction: use `@elementType`, `@elementId`, `@elementS`, `@elementDir` |
| (consistency) | `<predecessor>` / `<successor>` must be defined at **both sides** of the linkage and be consistent |
| (self-loop) | A road may serve as its own predecessor or successor (loop) |

## 4.4 — Road type (§ 10.4)

The road type defines the road's main purpose and associated default traffic rules. Valid for the **entire road cross section** but may change along s by emitting multiple `<type>` elements.

### 4.4.1 — `<type>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_type` |
| **XML tag** | `<type>` (multiplicity 0..*) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `s` | `t_grEqZero` | **required** | s-coordinate where this road type begins |
| `type` | `e_roadType` | **required** | Road type from the enumeration (see § 4.4.2) |
| `country` | `e_countryCode` | optional | ISO 3166-1 alpha-2 country code; specifies which national rules apply |

A `<type>` element is valid until the next `<type>` element (in s order) or until the end of the road.

### 4.4.2 — `e_roadType` enumeration values (per Annex A)

The full enumeration is defined in [Annex A — Enumerations](_sources/opendrive/spec_v1_8_1/16_annexes/enumerations/map_uml_enumerations.html). Common values:

| Value | Meaning |
|---|---|
| `unknown` | Type not specified |
| `rural` | Road outside a city / village |
| `motorway` | Highway / autobahn |
| `town` | Road within a city |
| `lowSpeed` | 30 km/h zone |
| `pedestrian` | Pedestrian-only path |
| `bicycle` | Bicycle-only path |
| `townExpressway` | Urban expressway |
| `townCollector` | Urban collector road |
| `townArterial` | Urban arterial road |
| `townPrivate` | Private road in town |
| `townLocal` | Local road in town |
| `townPlayStreet` | Play street (very-low-speed shared zone) |

### 4.4.3 — Road-type rules

| Rule | Constraint |
|---|---|
| `road.type.create_new_type_in_parent` | When the road type changes, a new `<type>` element must be created within the same `<road>` |
| `road.type.only_alpha_2_country_codes` | Use ISO 3166-1 ALPHA-2 country codes only (ALPHA-3 not allowed because state identifiers require ALPHA-2) |
| `road.type.lane_type_may_differ_from_parent` | Single lanes may have a different type than their parent road. Road type and lane type are independent properties — both apply if specified |
| `road.type.elem_asc_order` | `<type>` elements must be in ascending `s` order |

### 4.4.4 — `<speed>` — speed limit per road type

The default speed limit for a road type is carried in a `<speed>` child of `<type>`:

| Property | Value |
|---|---|
| **UML class** | `t_road_type_speed` |
| **XML tag** | `<speed>` (multiplicity 0..1, child of `<type>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `max` | `t_maxSpeed` | **required** | Either a string (`"no limit"` / `"undefined"`) or a numerical value in the unit specified by `@unit`. If `@unit` is absent, m/s is the default |
| `unit` | `e_unitSpeed` | **required** | Unit of `@max`. Values defined in Annex A — `m/s`, `km/h`, `mph` |

**Rules**:

- A maximum speed may be defined per `<type>` element.
- Single lanes may override the road's speed limit via the lane-level `<speed>` element ([§ 5.7.1](#571--lane-speed)).
- **Speed limits derived from signals always take precedence over road-type / lane-level defaults.**

## 4.5 — Elevation and lateral profiles (§ 10.5)

A road can elevate (vertical curvature in s) and bank (lateral cross-slope in t) independently. Per [§ 10.5](_sources/opendrive/spec_v1_8_1/10_roads/10_05_elevation.html), four elevation mechanisms exist:

1. **Road elevation** along s ([§ 4.5.1](#451--elevationprofile-and-elevation))
2. **Lateral profile** orthogonal to s ([§ 4.5.2](#452--lateralprofile))
3. **Road CRG surface** ([§ 4.6](#46--road-crg-surface-106)) — high-resolution surface attached
4. **Object CRG surface** — same idea attached to a specific object

![Types of elevation](_sources/opendrive/spec_v1_8_1/_images/10_roads/types_elevation.png)

> Per spec: **"The length s does not change with the elevation."** The s coordinate is always measured in the x/y plane; the road's actual 3D length (with elevation gain) is longer than s but is not used as a coordinate axis.

### 4.5.1 — `<elevationProfile>` and `<elevation>`

| Property | Value |
|---|---|
| **UML class (parent)** | `t_road_elevationProfile` |
| **XML tag (parent)** | `<elevationProfile>` (multiplicity 0..1) |
| **UML class (child)** | `t_road_elevationProfile_elevation` |
| **XML tag (child)** | `<elevation>` (multiplicity 0..*) |

`<elevation>` attributes:

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate where this elevation segment begins |
| `a` | double | **required** | m | Polynom parameter `a` — elevation at `s` (when `ds=0`) |
| `b` | double | **required** | (dimensionless) | Polynom parameter `b` |
| `c` | double | **required** | 1/m | Polynom parameter `c` |
| `d` | double | **required** | 1/m² | Polynom parameter `d` |

**Elevation calculation** (cubic polynomial in `ds`, where `ds` is distance from this segment's start):

```
elev(ds) = a + b·ds + c·ds² + d·ds³
```

`ds` resets to zero at each new `<elevation>`. The absolute s-position is `s_start + ds`. Each `<elevation>` element is valid until the next one starts (in ascending `s` order).

The default elevation is zero. When `<geoReference>` is used, the absolute meaning of "zero" depends on the projection (typically WGS84 ellipsoid height).

### 4.5.2 — `<lateralProfile>`

| Property | Value |
|---|---|
| **UML class** | `t_road_lateralProfile` |
| **XML tag** | `<lateralProfile>` (multiplicity 0..1) |

The lateral profile carries cross-slope and surface-shape information **relative to the elevation of the road reference line**. It contains three child element types:

#### `<superelevation>` — banking around s-axis

![Superelevation](_sources/opendrive/spec_v1_8_1/_images/10_roads/superelevation.png)

The superelevation tilts the road cross-section around the s-axis (banking), e.g. for cornering aid. It is mathematically the **roll angle of the road cross section around the road reference line**:

- Positive superelevation → road falls to the right side
- Negative superelevation → road falls to the left side

Superelevation does not change a lane's actual `@width` — it changes the projected width in x/y.

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate of segment start |
| `a` | double | **required** | rad | Polynom param `a` — superelevation at `s` |
| `b` | double | **required** | rad/m | Polynom param `b` |
| `c` | double | **required** | rad/m² | Polynom param `c` |
| `d` | double | **required** | rad/m³ | Polynom param `d` |

Cubic polynomial in `ds` from segment start: `superelev(ds) = a + b·ds + c·ds² + d·ds³`.

#### `<shape>` — cross-section shape (3D form along t at a given s)

Shape elements describe the road cross-section's actual 3D form across the road width — useful for crowned roads, gutters, etc.

![Combined shape + superelevation](_sources/opendrive/spec_v1_8_1/_images/10_roads/combo_shape_superele.png)

![Cross-section surface — flat](_sources/opendrive/spec_v1_8_1/_images/10_roads/cross_section_surface.png)

![Cross-section surface — strip-by-strip](_sources/opendrive/spec_v1_8_1/_images/10_roads/cross_section_surface_strips.png)

![Min-t shape constraint](_sources/opendrive/spec_v1_8_1/_images/10_roads/road_shape_min_t.png)

![Road-shape construction](_sources/opendrive/spec_v1_8_1/_images/10_roads/road_shape.png)

`<shape>` attributes:

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate where this shape applies |
| `t` | double | **required** | m | t-coordinate where the polynomial is centered |
| `a` | double | **required** | m | Polynom param `a` (height at this t) |
| `b` | double | **required** | (varies) | Polynom param `b` |
| `c` | double | **required** | (varies) | Polynom param `c` |
| `d` | double | **required** | (varies) | Polynom param `d` |

Multiple `<shape>` elements at the same `s` describe a piecewise polynomial across the cross section.

#### `<crg>` (within `<lateralProfile>`)

A reference to an OpenCRG file scoped to the lateral profile. See [§ 4.6](#46--road-crg-surface-106) for the full CRG mechanism.

## 4.6 — Road CRG surface (§ 10.6)

[OpenCRG](https://www.asam.net/standards/detail/opencrg/) (Curved Regular Grid) is a sister ASAM standard for **high-resolution road surface** descriptions — pothole, cobblestone, surface-friction patterns. OpenCRG data is referenced from OpenDRIVE via `<surface>` → `<CRG>` elements (within `<road>` and within `<lateralProfile>`).

OpenDRIVE itself does NOT carry surface visual representations or pixel data; OpenCRG files do. OpenCRG can also model **friction values** along the road surface.

![Detailed road surface from CRG](_sources/opendrive/spec_v1_8_1/_images/10_roads/road_surface.png)

OpenCRG data is organized in a regular grid laid out along its own reference line (analogous to OpenDRIVE's reference line):

![OpenCRG u/v + x/y systems](_sources/opendrive/spec_v1_8_1/_images/10_roads/opencrg_introductory_example.png)

The CRG file is positioned along the OpenDRIVE road via `@tOffset` and orientation:

![CRG positioning along OpenDRIVE reference line](_sources/opendrive/spec_v1_8_1/_images/10_roads/crg_position_1.png)

![CRG orientation — same vs reverse](_sources/opendrive/spec_v1_8_1/_images/10_roads/crg_orientation.png)

### 4.6.1 — CRG attachment modes

CRG may be applied to an OpenDRIVE road in **four modes**, controlled by `@mode` on `<CRG>`:

| Mode | OpenCRG reference line | Total height | Typical use |
|---|---|---|---|
| `attached` | discarded | OpenDRIVE height + OpenCRG height | Relative road height to road surface (incl. elevation, lateral profile, lane height) |
| `attached0` | discarded | OpenCRG height only | Absolute height measurement |
| `genuine` | shifted + rotated so beginning matches OpenDRIVE position | OpenCRG height only | Combining complete OpenCRG tracks (e.g. racing tracks) with OpenDRIVE network |
| `global` | unmodified | OpenCRG height only | Used on junctions |

#### `attached` mode

![CRG mode attached](_sources/opendrive/spec_v1_8_1/_images/10_roads/crg_attached.png)

The CRG reference line is **replaced** by the OpenDRIVE road reference line. Per-position CRG height is added to OpenDRIVE elevation/superelevation/crossfall:

```
(u, v)_CRG = (s − sOffset, t − tOffset)_OpenDRIVE
totalHeight(road, s, t) = crgEvaluv2z(crg, u, v) × zScale + zOffset
                          + laneHeightNoCRG(road, s, t)
```

![CRG attached + elevation](_sources/opendrive/spec_v1_8_1/_images/10_roads/crg_attached_2.png)

#### `attached0` mode

![CRG mode attached0](_sources/opendrive/spec_v1_8_1/_images/10_roads/crg_attached0.png)

Same as `attached` but the OpenDRIVE elevation is treated as zero — only CRG data drives total height.

#### `genuine` mode

![CRG mode genuine](_sources/opendrive/spec_v1_8_1/_images/10_roads/crg_genuine.png)

The CRG reference line is shifted + rotated so its beginning matches the OpenDRIVE position. CRG height alone determines total height. Used when a CRG track was authored independently and is being placed into an OpenDRIVE network.

#### `global` mode

The CRG reference line is unchanged. Used inside junctions where the CRG dataset already represents the absolute position.

### 4.6.2 — `<surface>` and `<CRG>` elements

Within `<road>`:

| Element | Multiplicity | Notes |
|---|---|---|
| `<surface>` | 0..1 | Container for road CRG surface attachment |
| `<surface>/<CRG>` | 0..* | Each `<CRG>` references one OpenCRG file with attachment parameters |

`<CRG>` attributes (selection):

| Attribute | Type | Use | Notes |
|---|---|---|---|
| `file` | string | **required** | Path to the OpenCRG file |
| `sStart` | `t_grEqZero` | required | s where this CRG applies |
| `sEnd` | `t_grEqZero` | required | s where this CRG ends |
| `mode` | enum | required | `attached` / `attached0` / `genuine` / `global` |
| `purpose` | enum | optional | `elevation` (default) or `friction` |
| `orientation` | enum | optional | `same` (default) or `opposite` — direction of the CRG reference line vs OpenDRIVE's |
| `sOffset` | double | optional | s offset on the CRG reference line |
| `tOffset` | double | optional | t offset of the CRG center from OpenDRIVE's reference line |
| `zOffset` | double | optional | constant z offset added to CRG-derived height |
| `zScale` | double | optional | scale factor on CRG-derived height |
| `hOffset` | double | optional | heading offset (only for `genuine` mode) |

> **Important**: `@sStart` and `@sEnd` should be set exactly to the CRG file's data boundaries. Otherwise consistent total-height calculation cannot be guaranteed.

### 4.6.3 — Friction via OpenCRG

Setting `@purpose="friction"` reuses the same CRG-attachment machinery to overlay a **friction map** on the road. The CRG height channel is repurposed as a friction coefficient (typically μ ∈ [0, 1.5]). Multiple `<CRG>` elements may stack (one for elevation, one for friction).

---

# 5 — Lanes (chapter 11)

> Source files cited in this section: [`11_01_introduction.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_01_introduction.html) · [`11_02_lane_groups.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_02_lane_groups.html) · [`11_03_lane_sections.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_03_lane_sections.html) · [`11_04_lane_offset.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_04_lane_offset.html) · [`11_05_lane_link.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_05_lane_link.html) · [`11_06_lane_geometry.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_06_lane_geometry.html) · [`11_07_lane_properties.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_07_lane_properties.html) · [`11_08_road_markings.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_08_road_markings.html) · [`11_09_specific_lane_rules.html`](_sources/opendrive/spec_v1_8_1/11_lanes/11_09_specific_lane_rules.html)

## 5.1 — Lane numbering convention

Lanes are attached to the road reference line and **defined from inside to outside**. A minimum road definition requires the **center lane** plus at least one additional lane with non-zero width.

The center lane has **no width** and serves as the reference for lane numbering. Lane IDs:

- Center lane → `id=0` (no width)
- Lanes with **positive `id`** → numbered ascending from center outward in **positive t-direction** (i.e. to the **left** of the reference line)
- Lanes with **negative `id`** → numbered descending from center outward in **negative t-direction** (i.e. to the **right** of the reference line)

For a no-offset road, the center lane is identical to the road reference line.

> **Note on driving direction**: Lane numbering and t-direction don't inherently encode driving direction. The road's `@rule` (RHT/LHT) determines the standard direction; the lane's own `@direction` attribute (introduced 1.8.0) overrides per-lane.

## 5.2 — `<lanes>`, `<laneOffset>`, `<laneSection>`

### 5.2.1 — `<lanes>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_lanes` |
| **XML tag** | `<lanes>` (multiplicity 1, child of `<road>`) |

Children:

- `<laneOffset>*` (multiplicity 0..*) — shifts the center lane laterally relative to the reference line
- `<laneSection>+` (multiplicity 1..*) — at least one section per road

### 5.2.2 — `<laneOffset>` element

A `<laneOffset>` shifts the center lane (and therefore the entire lane configuration) laterally away from the road reference line — typically used to model local lateral shifts like turn-bay widenings without splitting the lane section.

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate of segment start |
| `a` | double | **required** | m | Polynom param `a` — offset at `s` (when `ds=0`) |
| `b` | double | **required** | (dimensionless) | Polynom param `b` |
| `c` | double | **required** | 1/m | Polynom param `c` |
| `d` | double | **required** | 1/m² | Polynom param `d` |

Cubic polynomial in `ds` from segment start: `offset(ds) = a + b·ds + c·ds² + d·ds³`. Each `<laneOffset>` is valid until the next one starts.

> **Consistency with `<shape>`**: Because the road `<shape>` uses linear interpolation along s, lane offsets should also use linear interpolation (i.e. `c = d = 0`) when combined with shape definitions, to keep the two consistent.
>
> **Border-mutual-exclusion rule** (`road.lanes.lane_offset.no_offset_if_border_defined`): There must be no `<laneOffset>` if `<border>` definitions are present.

### 5.2.3 — `<laneSection>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_lanes_laneSection` |
| **XML tag** | `<laneSection>` (multiplicity 1..*, child of `<lanes>`) |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate of section start |
| `singleSide` | `t_bool` | optional | — | If true, this section is valid for one side (left, center, or right) only — depending on which child elements are present |

Children: exactly one `<center>`, plus at least one of `<left>` and `<right>`.

A new `<laneSection>` is required whenever the **number of lanes changes** along a road. Sections must be in ascending `s` order; the distance between two succeeding sections must be > 0.

`<laneSection>` rules:

| Rule | Constraint |
|---|---|
| `road.lane_section.lane_sect_req` | Each road shall have at least one lane section |
| `road.lane_section.elem_asc_order` | `<laneSection>` elements must be in ascending `s` order |
| `road.lane_section.valid_length` | Length of each lane section must be > 0 |
| (implicit) | The first lane section must have `@s="0.0"` |

### 5.2.4 — `<left>`, `<center>`, `<right>` lane groups

Per [§ 11.2](_sources/opendrive/spec_v1_8_1/11_lanes/11_02_lane_groups.html), lanes within a section are organized into three groups:

| Group | Multiplicity | Lane IDs | Notes |
|---|---|---|---|
| `<left>` | 0..1 | positive (ascending: 1, 2, 3, ...) | Left lanes |
| `<center>` | 1 | exactly `0` (and exactly one `<lane>`) | Center lane only |
| `<right>` | 0..1 | negative (descending: -1, -2, -3, ...) | Right lanes |

## 5.3 — `<lane>` element

The lane element. Per [§ 11.2](_sources/opendrive/spec_v1_8_1/11_lanes/11_02_lane_groups.html):

| Attribute | Type | Use | Introduced | Description |
|---|---|---|---|---|
| `id` | integer | **required** | — | Lane ID. `0` for center; positive for left; negative for right |
| `type` | `e_laneType` | **required** (left/right) / optional (center, 1.8.0+) | — | Lane type — see [§ 5.4](#54--lane-type-e_lanetype) |
| `level` | `t_bool` | optional | — | If `true`, do not apply superelevation to this lane (keep flat in absolute z). Default `false`: superelevation applied |
| `direction` | `e_lane_direction` | optional | 1.8.0 | Driving direction. If absent, derived from `<left>`/`<right>` group + road's `@rule` (RHT/LHT). `forward`, `backward`, or `both` |
| `dynamicLaneDirection` | `t_bool` | optional | 1.8.0 | If `true`, direction can change dynamically during simulation. Default `false` |
| `dynamicLaneType` | `t_bool` | optional | 1.8.0 | If `true`, lane type can change dynamically (e.g. VMS-controlled stop lane → driving lane). Default `false` |
| `advisory` | `e_laneAdvisory` | optional | 1.8.0 | If true, lane can also be used by neighbouring lane (e.g. bike lane usable by cars under certain rules) |
| `roadWorks` | `t_bool` | optional | 1.8.0 | If `true`, lane is under construction |

### 5.3.1 — Lane numbering rules

| Rule | Constraint |
|---|---|
| `road.lane.center_lane` | Each road shall have a center lane |
| `road.lane.center_lane_no_width` | The center lane shall have no `<width>` element |
| `road.lane.center_lane_id` | The center lane has `id=0` |
| `road.lane.lane_order` | Numbering starts at 1 next to center in +t direction (ascending), and -1 next to center in -t direction (descending) |
| `road.lane.lane_order_no_gaps` | Numbering must be consecutive, no gaps |
| `road.lane.lane_id_unique` | Lane IDs must be unique within a `<laneSection>` |

### 5.3.2 — Lane example

```xml
<lanes>
  <laneSection s="0.0">
    <left>
      <lane id="2" type="border" level="false">
        <link/>
        <width sOffset="0.0" a="1.0" b="0.0" c="0.0" d="0.0"/>
      </lane>
      <lane id="1" type="driving" level="false">
        <link/>
        <width sOffset="0.0" a="4.0" b="0.0" c="0.0" d="0.0"/>
      </lane>
    </left>
    <center>
      <lane id="0">...</lane>
    </center>
    <right>
      <lane id="-1" type="driving" level="false">
        <link/>
        <width sOffset="0.0" a="4.0" b="0.0" c="0.0" d="0.0"/>
      </lane>
      <lane id="-2" type="border" level="false">
        <link/>
        <width sOffset="0.0" a="1.0" b="0.0" c="0.0" d="0.0"/>
      </lane>
    </right>
  </laneSection>
</lanes>
```

## 5.4 — Lane type (`e_laneType`)

Per [§ 11.7.1](_sources/opendrive/spec_v1_8_1/11_lanes/11_07_lane_properties.html), the lane type defines the main purpose and traffic rules. Defined per lane.

| Type | Notes |
|---|---|
| `shoulder` | Soft border at the edge of the road |
| `border` | Hard border at the edge of the road. Usually same height as the drivable lane |
| `driving` | Normal drivable road that is not one of the other types |
| `stop` | Hard shoulder on motorways for emergency stops |
| `restricted` | Lane on which cars should not drive. Same height as drivable lanes; typically separated with lines (often dotted) |
| `parking` | Lane with parking spaces |
| `median` | Sits between driving lanes leading in opposite directions; typically separates traffic on large roads |
| `biking` | Reserved for cyclists |
| `walking` | Pedestrian sidewalk |
| `curb` | Curb stones — usually different height than adjacent drivable lanes |
| `entry` | Parallel to main road, merges into it (acceleration lanes) |
| `exit` | Parallel to main road, leads to an exit (deceleration lanes) |
| `onRamp` | Ramp leading to a motorway from rural/urban roads |
| `offRamp` | Ramp leading away from a motorway onto rural/urban roads |
| `connectingRamp` | Ramp connecting two motorways (motorway junctions) |
| `slipLane` | Lane on which drivers change roads without entering the main intersection |
| `none` | Outermost edge of the road; no actual content. Purpose: indicate "OpenDRIVE is still present" if a (human) driver leaves the road |

**Deprecated lane types** (do not emit; readers should still parse):
- `sidewalk` → use `walking`
- `bidirectional` → use `@direction="both"` instead

The full enumeration including deprecated values is defined in [Annex A — Enumerations](_sources/opendrive/spec_v1_8_1/16_annexes/enumerations/map_uml_enumerations.html).

### 5.4.1 — Lane-type usage examples

![Motorway lane types](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_type_64.png)

A one-directional motorway: 3 `driving` lanes, a `stop` lane (emergency), `border` to the oncoming carriageway, `shoulder` lanes at the outer edges, `none` lane indicating the road's end.

![Rural road lane types](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_type_65.png)

Bi-directional rural road: 2 `driving` lanes, `shoulder` lanes outside, `restricted` lane in between (e.g. for a traffic island), `none` lanes at extremes.

![Urban road lane types](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_type_66.png)

Bi-directional urban road: `driving` lanes separated by `median`, plus `walking`, `biking`, `shoulder`, `parking`.

![Motorway exit + entry](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_type_67.png)

Motorway exit/entry: `driving` lanes plus `exit` flowing into `offRamp`, `entry` continuing from `onRamp`.

![Motorway-to-motorway connection](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_type_68.png)

Motorway connecting to another motorway via `connectingRamp` lane(s).

## 5.5 — Lane geometry — `<width>` and `<border>`

A lane's lateral extent is defined either via `<width>` (perpendicular distance to inner edge) or `<border>` (perpendicular distance to reference line). **`<width>` and `<border>` are mutually exclusive within a lane group.** If both are present, applications must use `<width>`.

### 5.5.1 — `<width>`

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `sOffset` | `t_grEqZero` | **required** | m | s-coordinate of start, relative to preceding `<laneSection>` |
| `a` | double | **required** | m | Polynom param a — width at `sOffset` (ds=0) |
| `b` | double | **required** | (dimensionless) | Polynom param b |
| `c` | double | **required** | 1/m | Polynom param c |
| `d` | double | **required** | 1/m² | Polynom param d |

Cubic in `ds`: `width(ds) = a + b·ds + c·ds² + d·ds³`.

Absolute s-position of width sample: `s = s_section + offset_start + ds`.

| Rule | Constraint |
|---|---|
| `road.lane.width.width_defined_whole_section` | Width must be defined for the full section length — must have a `<width>` at `@s="0"` (relative to section) |
| `road.lane.width.elem_asc_order` | `<width>` elements must be in ascending `sOffset` order |
| `road.lane.width.lane_width_validity` | `width(ds)` must be ≥ 0 for all ds in the segment |
| (implicit) | Center lane must NOT have `<width>` |

![Lane width changes per section](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_section_3.png)

### 5.5.2 — `<border>`

The `<border>` element specifies the perpendicular distance from the reference line to the lane's outer edge directly (the alternative form to `<width>`). Same cubic-polynomial structure.

When borders are used:
- Lane width is computed implicitly as `border_n − border_{n-1}` for adjacent lanes
- No `<laneOffset>` may be present (per `road.lanes.lane_offset.no_offset_if_border_defined`)

## 5.6 — Lane sections — multi-section roads

Lane sections split a road into multiple parts whenever the number of lanes changes. Each section has a fixed lane count.

![Road with multiple lane sections](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_section_1.png)

For complex roads where the number of lanes changes asymmetrically (only on one side), `@singleSide="true"` allows lane sections to be defined per side independently:

![Lane sections with singleSide](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_section_2.png)

## 5.7 — Lane linkage

Per [§ 11.5](_sources/opendrive/spec_v1_8_1/11_lanes/11_05_lane_link.html):

> "A `<predecessor>` of a given lane is a lane connected to the start of its lane section in its road reference line direction. A `<successor>` of a given lane is a lane connected to the end of its lane section in road reference line direction. **A lane linkage by a `<predecessor>` and a `<successor>` is independent of the driving direction.**"

![Lane links example — road 10](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_links.png)

### 5.7.1 — `<link>` element (lane-level)

| Property | Value |
|---|---|
| **UML class** | `t_road_lanes_laneSection_lcr_lane_link` |
| **XML tag** | `<link>` (multiplicity 0..1, child of `<lane>`) |

Children: `<predecessor>` (0..*), `<successor>` (0..*).

```xml
<lane id="-1" type="driving">
  <link>
    <predecessor id="-1"/>
    <successor id="-1"/>
  </link>
  <width .../>
</lane>
```

`<predecessor>` / `<successor>` (lane-level) attributes:

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | integer | **required** | ID of the linked lane in the predecessor/successor lane section |

### 5.7.2 — Multiple predecessors / successors

A lane may have multiple predecessors or successors (multiplicity is 0..*) — used when a lane physically splits or merges. Examples:

![Bikeway ending — multiple successors](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_linkage_01.png)

A bikeway ends and bicycles continue on the driving lane.

![Splitting driving lane](_sources/opendrive/spec_v1_8_1/_images/11_lanes/lane_linkage_02.png)

A driving lane splits abruptly into two driving lanes (both with non-zero width).

### 5.7.3 — Linkage rules

| Rule | Constraint |
|---|---|
| `road.lane.link.lanes_across_laneSections` | A lane that continues across multiple lane sections must be linked in both directions |
| `road.lane.link.new_lane_appear` | If a new lane appears beside an existing one, only the **continuing** lane should be connected to the original. Don't connect the appearing lane |
| (semantic) | Lane links should only be used when there's a **physical connection**: both lanes have non-zero width at the contact point AND are semantically connected |

Examples where lane linkage **should** be used:
- Lane continues across lane-section boundary
- Lane changes type on a highway (e.g. `exit` → `offRamp`)
- Parking lane ends → driving lane begins (vehicle can continue)

Examples where lane linkage **should not** be used:
- Parking lane ends → grass strip begins (no semantic continuation)

## 5.8 — Road markings (§ 11.8)

The `<roadMark>` element defines the style of the line at a lane's outer border. The center-lane `<roadMark>` defines the line **separating** left and right lane groups (i.e. the boundary line between opposing-direction traffic on a bidirectional road).

Multiple `<roadMark>` elements can exist per lane to describe different segments along s.

### 5.8.1 — `<roadMark>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_lanes_laneSection_lcr_lane_roadMark` |
| **XML tag** | `<roadMark>` (multiplicity 0..*, child of `<lane>`) |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `sOffset` | `t_grEqZero` | **required** | m | s-coordinate of start, relative to preceding `<laneSection>` |
| `type` | `e_roadMarkType` | **required** | — | Type of road mark — see [§ 5.8.2](#582--erodmarktype-controlled-vocabulary) |
| `color` | `e_roadMarkColor` | **required** | — | Color of road mark — see [§ 5.8.3](#583--erodmarkcolor-controlled-vocabulary) |
| `weight` | `e_roadMarkWeight` | optional | — | Weight: `standard` or `bold` |
| `width` | `t_grZero` | optional | m | Line width |
| `height` | `t_grZero` | optional | m | Thickness above the road surface |
| `material` | string | optional | — | Material name (user-defined; default: `"standard"`) |
| `laneChange` | enum | optional | — | Lane-change permissibility — see [§ 5.8.4](#584--lanechange-permissibility) |

### 5.8.2 — `e_roadMarkType` controlled vocabulary

| Value | Meaning |
|---|---|
| `none` | No marking |
| `solid` | Single solid line |
| `broken` | Single dashed line |
| `solid solid` | Double solid (two parallel solid lines) |
| `solid broken` | Solid (inner, smaller `id`) + dashed (outer) |
| `broken solid` | Dashed (inner) + solid (outer) |
| `broken broken` | Double dashed |
| `botts dots` | Reflective dots |
| `grass` | Grass strip (e.g. central reservation) |
| `curb` | Curb |
| `custom` | User-defined; see [§ 5.8.5](#585--detailed-marking-definition--type-and-line) |
| `edge` | Edge marker |

### 5.8.3 — `e_roadMarkColor` controlled vocabulary

| Value | Meaning |
|---|---|
| `white` | White (default) |
| `yellow` | Yellow |
| `red` | Red |
| `green` | Green |
| `blue` | Blue |
| `orange` | Orange |
| `violet` | Violet |
| `standard` | The country's standard color |

### 5.8.4 — `laneChange` permissibility

| Value | Meaning |
|---|---|
| `none` | Lane change forbidden in either direction |
| `increase` | Lane change permitted from the side with smaller lane id to the side with larger id |
| `decrease` | Lane change permitted from the side with larger lane id to the side with smaller id |
| `both` | Lane change permitted in both directions (default if `@laneChange` is absent) |

### 5.8.5 — Detailed marking definition — `<type>` and `<line>`

For markings that don't fit a single keyword (e.g. patterned lines with non-standard dash/gap proportions), `<roadMark>` admits a child `<type>` element which contains one or more `<line>` children:

| Sub-element | Children | Purpose |
|---|---|---|
| `<roadMark>/<type>` | `<line>+` | Repetitive pattern — defines one period of `<line>` instances |
| `<roadMark>/<explicit>` | `<line>+` | Explicit irregular markings (non-repeating) |
| `<roadMark>/<sway>` | — | Lateral sway pattern as cubic polynomial in s |

Each `<line>` carries:

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `length` | `t_grZero` | **required** | m | Length of one dash |
| `space` | `t_grEqZero` | **required** | m | Length of the gap to the next dash |
| `tOffset` | double | **required** | m | t offset from the `<roadMark>` reference position |
| `sOffset` | double | **required** | m | s offset to start of the first dash |
| `width` | `t_grZero` | optional | m | Line width |
| `rule` | enum | optional | — | `noPassing` / `caution` / `none` |
| `color` | `e_roadMarkColor` | optional | — | Per-line color (overrides `<roadMark>/@color`) |

## 5.9 — Specific lane rules (§ 11.9)

The `<rule>` element on a lane carries arbitrary regulatory text — used when a lane's regulation can't be captured by an existing attribute (e.g. "no commercial vehicles").

| Property | Value |
|---|---|
| **UML class** | `t_road_lanes_laneSection_lr_lane_rule` |
| **XML tag** | `<rule>` (multiplicity 0..*, child of `<lane>`) |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s-coordinate where the rule starts |
| `value` | string | **required** | — | Free-form rule text |

Lane-level `<speed>` (introduced 1.8.0) supplies a per-lane speed-limit override:

| Attribute | Type | Use | Description |
|---|---|---|---|
| `sOffset` | `t_grEqZero` | required | s-coordinate (relative to lane section) of speed-limit start |
| `max` | `t_maxSpeed` | required | Speed limit value (or `"no limit"` / `"undefined"`) |
| `unit` | `e_unitSpeed` | required | `m/s` / `km/h` / `mph` |

Per spec: "Speed limits derived from signals shall always have preference" — `<signal>` elements ([§ 8](#8--signals-chapter-14)) override `<speed>` overrides which override the road-type-level default.

---

# 6 — Junctions (chapter 12)

> Source files cited in this section: [`12_01_introduction.html`](_sources/opendrive/spec_v1_8_1/12_junctions/12_01_introduction.html) through [`12_14_signal_synchronization_groups.html`](_sources/opendrive/spec_v1_8_1/12_junctions/12_14_signal_synchronization_groups.html)

Junctions enable connection of more than two roads. Per [§ 12.1](_sources/opendrive/spec_v1_8_1/12_junctions/12_01_introduction.html), four junction **types** exist:

| Junction type | Drivable lanes overlap? | Crossing traffic? | Changing roads? | Typical use |
|---|---|---|---|---|
| `default` (common) | yes | yes | yes | Ordinary intersections, signalized junctions |
| `direct` | no | no | yes | Entries / exits without conflict |
| `virtual` | no (main road continues unbroken) | varies | yes | Driveways, residential entries |
| `crossing` | yes | yes | **no** | Railway crossings — vehicles do not change road, only cross |

Selection guidance (per [§ 12.1 Table 54](_sources/opendrive/spec_v1_8_1/12_junctions/12_01_introduction.html)):

| Use case | Recommended junction type | Alternative |
|---|---|---|
| Ordinary signalized junction | `default` (common) | n/a |
| Highway entry / exit (no crossing) | `direct` | `default` (not recommended) |
| Slip lane | combination of one common + many direct | many common |
| Driveway to parking lot or residential estate (constant elevation) | `virtual` | `default` |
| Driveway to parking lot (variable elevation) | `default` | n/a |
| Railway crossing | `crossing` | `default` |

UML — Junction class:

![UML — Junction class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_522853C6_A091_462c_9784_E01118BD53AB.png)

Cross-cutting junction rules:

| Rule | Constraint |
|---|---|
| `junctions.no_overlap` | Junctions of any type must not overlap each other |
| `junctions.type_direct_no_conn_road` | A `<connection>` of a `direct` junction must NOT have `@connectingRoad` |
| `junctions.type_default_no_linked_road` | A `<connection>` of a `default` or `virtual` junction must NOT have `@linkedRoad` |
| `junctions.common.junctions_no_pred_succ` | Unlike roads, junctions do not have predecessors or successors |
| `junctions.common.when_to_use` | Junctions clarify ambiguous road linkage. Use them when a road has two or more possible predecessor or successor roads |

Roads may belong to a junction (`<road junction="<junction-id>">`) — these are the **connecting roads** + cross-path roads + boundary roads inside the junction. Outside-junction roads use `<road junction="-1">`.

## 6.1 — `<junction>` element (common, default)

Per [§ 12.2](_sources/opendrive/spec_v1_8_1/12_junctions/12_02_common_junctions.html), a common junction allows overlapping drivable lanes and crossing traffic.

| Property | Value |
|---|---|
| **UML class** | `t_junction_common` |
| **XML tag** | `<junction>` (top-level under `<OpenDRIVE>`, multiplicity 0..*) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique junction ID |
| `name` | string | optional | Free-form name |
| `type` | `e_junction_type` | optional | `default` / `direct` / `virtual` / `crossing`. Default if absent: `default` |

### 6.1.1 — Roads in a junction

Per [§ 12.2](_sources/opendrive/spec_v1_8_1/12_junctions/12_02_common_junctions.html):

![Junction roads — RHT](_sources/opendrive/spec_v1_8_1/_images/12_junctions/junction_1.png)

Two kinds of roads relate to a common junction:

- **Incoming roads** ([§ 12.3](_sources/opendrive/spec_v1_8_1/12_junctions/12_03_incoming_roads.html)) — lead into the junction
- **Connecting roads** ([§ 12.4](_sources/opendrive/spec_v1_8_1/12_junctions/12_04_connecting_roads.html)) — paths through the junction

> "Outgoing roads are not specifically defined as an element or attribute in ASAM OpenDRIVE. Incoming roads serve as outgoing roads. These roads are implicitly defined as outgoing by the connecting roads that lead into them."

### 6.1.2 — `<connection>` element (common junction)

| Property | Value |
|---|---|
| **UML class** | `t_junction_connection_common` |
| **XML tag** | `<connection>` (multiplicity 0..*, child of `<junction>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique within the junction |
| `incomingRoad` | string | required (except virtual) | ID of the incoming road |
| `connectingRoad` | string | required (default only) | ID of the connecting road |
| `contactPoint` | `e_contactPoint` | required (except virtual) | Contact point on the connecting/linked road: `start` or `end` |
| `type` | enum | optional | Connection-specific type (variants per junction type) |

Children of `<connection>`:

- `<predecessor>` (0..1) — for direct/virtual junctions
- `<successor>` (0..1) — for direct/virtual junctions
- `<laneLink>` (0..*) — explicit per-lane mapping (see § 6.2)

### 6.1.3 — `<laneLink>` — explicit per-lane mapping

```xml
<connection id="0" incomingRoad="1" connectingRoad="100" contactPoint="start">
  <laneLink from="-1" to="-1"/>
  <laneLink from="-2" to="-2"/>
</connection>
```

| Attribute | Type | Use | Description |
|---|---|---|---|
| `from` | integer | **required** | Lane ID on the incoming road |
| `to` | integer | **required** | Lane ID on the connecting road |

If a `<connection>` doesn't carry `<laneLink>`s, lane links are computed by ID (incoming lane `n` → connecting lane `n`). Explicit `<laneLink>` is needed when the lane configuration changes (e.g. lane drops) inside the junction.

## 6.2 — Cross paths (§ 12.5)

A `<crossPath>` enumerates pairs of connecting roads inside a common junction whose paths cross — needed for traffic-light-aware routing and for determining yield priorities.

| Attribute | Type | Use | Description |
|---|---|---|---|
| `connectingRoadA` | string | required | ID of one connecting road |
| `connectingRoadB` | string | required | ID of the crossing connecting road |

A common junction may carry many `<crossPath>` elements describing all the crossing-pair relationships.

## 6.3 — Direct junctions (§ 12.6)

Direct junctions model entry/exit ramps where lanes change roads but do not cross any traffic. Per [§ 12.6](_sources/opendrive/spec_v1_8_1/12_junctions/12_06_direct_junctions.html):

| `<junction type="direct">` |
|---|
| `<connection>` does **not** have `@connectingRoad` (lanes link directly between predecessor and successor) |
| Each `<connection>` carries `<predecessor>` and/or `<successor>` directly identifying linked roads |
| `@contactPoint` is required |

The structural difference from common junctions is that direct junctions do **not** have separate connecting-road geometry — the original road's lanes simply transfer to a different parent road at the junction.

## 6.4 — Virtual junctions (§ 12.7)

Virtual junctions model situations where the main road's geometry is **not interrupted** but a side road still connects (e.g. a driveway joining a road mid-segment). Per [§ 12.7](_sources/opendrive/spec_v1_8_1/12_junctions/12_07_virtual_junctions.html):

| `<junction type="virtual">` |
|---|
| `<connection>` does **not** have `@linkedRoad` |
| `@incomingRoad` is omitted |
| The connection point on the main road is given via `@elementS` + `@elementDir` on the `<predecessor>`/`<successor>` (per [§ 4.3.2](#432--predecessor--successor-attributes)) |

## 6.5 — Crossings (§ 12.8)

Crossings are junctions where traffic crosses but cannot change roads — primarily railway crossings.

| `<junction type="crossing">` |
|---|
| Same shape as common junctions (with `<connection>` + `<laneLink>`) |
| Semantically: vehicles on incoming roads pass through but do **not** transfer to the crossing road |

## 6.6 — Junction reference line + junction boundary (§§ 12.9 – 12.10)

A junction can carry an optional **junction reference line** (`<junctionReference>`) and **junction boundary** (`<boundary>`) that describe the junction's footprint as a polygon — independently of the connecting-road geometries. These are used by visualization tools and by elevation-grid evaluation:

| Element | Spec section | Purpose |
|---|---|---|
| `<junctionReference>` | § 12.9 | A reference-line description for the junction's footprint |
| `<boundary>` | § 12.10 | The junction's polygonal footprint as a sequence of `<segment>` definitions |

## 6.7 — Junction elevation grid + CRG surface (§§ 12.11 – 12.12)

Inside a junction, the elevation can vary in 2D (because connecting roads at different orientations would otherwise produce conflicting elevations at the same point). Two mechanisms:

| Element | Purpose |
|---|---|
| `<elevationGrid>` (§ 12.11) | Discrete grid of elevation samples covering the junction footprint |
| `<surface>/<CRG>` (§ 12.12) | OpenCRG surface attached at junction scope (uses `@mode="global"` per [§ 4.6.1](#461--crg-attachment-modes)) |

## 6.8 — Junction groups (§ 12.13)

A `<junctionGroup>` aggregates related junctions — typically a roundabout (modeled as several common junctions for entry/exit + connecting roads in the ring), or a multi-junction interchange.

| Property | Value |
|---|---|
| **XML tag** | `<junctionGroup>` (multiplicity 0..*, top-level under `<OpenDRIVE>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique junction-group ID |
| `name` | string | optional | Free-form name |
| `type` | `e_junctionGroup_type` | **required** | `roundabout` / `unknown` / future-extensible |

Children: `<junctionReference>` (1..*), each pointing at a constituent junction's `id`.

## 6.9 — Signal synchronization groups (§ 12.14)

A `<signalSynchronizationGroup>` groups signals that operate on a coordinated cycle — for example all the traffic lights at one intersection that turn green together for one approach.

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique within the junction |

Children: `<signalReference>` elements pointing at signals (by `@id`) that participate in the synchronized group.

This mechanism complements `<controller>` ([§ 8.5](#85--controllers-146)) — controllers describe the cyclic logic; synchronization groups describe membership.

---

# 7 — Objects (chapter 13)

> Source files cited in this section: [`13_01_introduction.html`](_sources/opendrive/spec_v1_8_1/13_objects/13_01_introduction.html) through [`13_14_object_examples.html`](_sources/opendrive/spec_v1_8_1/13_objects/13_14_object_examples.html)

Objects are items that influence a road by **expanding, delimiting, or supplementing its course** — parking spaces, crosswalks, traffic barriers, buildings, guard rails, poles, trees. Objects do **not** influence the behavior of traffic directly (signals do that — see [§ 8](#8--signals-chapter-14)).

Objects do not change their position. They may be:

- **Stationary** — completely static (buildings, trees)
- **Dynamic** — static *but with movable parts* (windmills, fans in tunnels)

Each object's bounding box is described by:

- **Angular** objects: `width`, `length`, `height`
- **Circular** objects: `radius`, `height`

If a more complex shape is needed, an `<outline>` element supersedes the bounding box.

![Angular and circular object bounding boxes](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_1.png)

UML — Objects class:

![UML — Objects class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_981EF40C_984C_4522_BBD4_7466215BCDE0.png)

## 7.1 — `<objects>` and `<object>`

### 7.1.1 — `<objects>` container

| Property | Value |
|---|---|
| **UML class** | `t_road_objects` |
| **XML tag** | `<objects>` (multiplicity 0..1, child of `<road>`) |

Container for all objects on this road.

### 7.1.2 — `<object>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_objects_object` |
| **XML tag** | `<object>` (multiplicity 0..*) |

Per [§ 13.1 Table 86](_sources/opendrive/spec_v1_8_1/13_objects/13_01_introduction.html), the full `<object>` attribute list:

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `id` | string | **required** | — | Unique ID within the file |
| `name` | string | optional | — | Free-form name |
| `type` | `e_objectType` | optional | — | Object category — see [§ 7.6](#76--object-type-controlled-vocabulary) |
| `subtype` | string | optional | — | User-defined subtype variant |
| `dynamic` | `t_yesNo` | optional | — | Static (`no`, default) or has movable parts (`yes`) |
| `s` | `t_grEqZero` | **required** | m | s-position |
| `t` | double | **required** | m | Lateral offset (positive = left) |
| `zOffset` | double | **required** | m | Vertical offset above local road elevation |
| `orientation` | `e_orientation` | optional | — | Direction applicability: `+` / `-` / `none` |
| `hdg` | double | optional | rad | Rotation around the resulting z-axis |
| `pitch` | double | optional | rad | Tilt around y-axis |
| `roll` | double | optional | rad | Tilt around x-axis after pitch |
| `length` | `t_grZero` | optional | m | Bounding-box length (u-axis) — angular objects |
| `width` | double | optional | m | Bounding-box width (v-axis) — angular objects |
| `height` | `t_grEqZero` | optional | m | Bounding-box height (z) — required for visibility / collision |
| `radius` | `t_grZero` | optional | m | Radius for circular objects |
| `validLength` | `t_grEqZero` | optional | m | Longitudinal extent along s (for objects whose footprint follows the road for a length, e.g. guard rails) |
| `perpToRoad` | `t_bool` | optional | — | If `true`, object is aligned perpendicular to the road surface |
| `invalidated` | boolean | optional | — | Marks a deleted/disabled object (e.g. for change tracking) |
| `temporary` | boolean | optional | — | Distinguishes permanent (default) vs construction-zone temporary objects |

> **Object placement on roads** ([§ 13.1](_sources/opendrive/spec_v1_8_1/13_objects/13_01_introduction.html)): "Objects that are placed on roads using the `<elevationProfile>` element or the `<lateralProfile>` element should be so small that these objects do not cut or float above the road surface significantly, nor cause skewed ASAM OpenCRG surfaces."

![Object placement issues](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_18.png)

## 7.2 — `<repeat>` — Repeated objects

To avoid lengthy XML for repeating fixtures (railing posts, street lamps, fence panels), the `<repeat>` element multiplies one base object along s. Per [§ 13.2](_sources/opendrive/spec_v1_8_1/13_objects/13_02_repeating_objects.html):

| Property | Value |
|---|---|
| **UML class** | `t_road_objects_object_repeat` |
| **XML tag** | `<repeat>` (multiplicity 0..*, child of `<object>`) |

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `s` | `t_grEqZero` | **required** | m | s of first repeat instance |
| `length` | `t_grEqZero` | **required** | m | Total length of the repeat range |
| `distance` | `t_grEqZero` | **required** | m | Spacing between consecutive instances. **`distance=0`** → continuous feature (e.g. wall, guard rail) |
| `tStart` | double | **required** | m | Lateral offset at `s` |
| `tEnd` | double | **required** | m | Lateral offset at `s + length` (linear interpolation) |
| `widthStart` | `t_grEqZero` | **required** | m | Width at `s` |
| `widthEnd` | `t_grEqZero` | **required** | m | Width at `s + length` |
| `heightStart` | `t_grEqZero` | **required** | m | Height at `s` |
| `heightEnd` | `t_grEqZero` | **required** | m | Height at `s + length` |
| `lengthStart` | `t_grEqZero` | optional | m | Per-instance length at `s` |
| `lengthEnd` | `t_grEqZero` | optional | m | Per-instance length at `s + length` |
| `radiusStart` | `t_grEqZero` | optional | m | Per-instance radius at `s` |
| `radiusEnd` | `t_grEqZero` | optional | m | Per-instance radius at `s + length` |
| `zOffsetStart` | double | **required** | m | Vertical offset at `s` |
| `zOffsetEnd` | double | **required** | m | Vertical offset at `s + length` |
| `detachFromReferenceLine` | `t_bool` | optional (1.8.0+) | — | If `true`, start and end positions connected as straight line not following reference line. Default `false` |

Attributes specified in `<repeat>` **override** those of the parent `<object>` for repeat instances; omitted attributes inherit from `<object>`.

Visual examples:

![Large angular object repeated](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_2.png)

![Small angular objects repeated](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_3.png)

![Small circular objects repeated](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_4.png)

## 7.3 — `<outline>` — Polygon-shape objects

Objects whose footprint isn't well-described by an angular or circular bounding box (e.g. traffic islands, irregular parking spaces) use `<outline>` elements. Per [§ 13.3](_sources/opendrive/spec_v1_8_1/13_objects/13_03_object_outline.html):

| Property | Value |
|---|---|
| **`<outlines>` container** | multiplicity 0..1 — wraps multiple `<outline>` definitions |
| **`<outline>` element** | multiplicity 1..* under `<outlines>` |

A single object can have **multiple outlines** — useful for:

- A tree: narrow trunk outline + wider crown outline (so simulation knows a vehicle can drive under)
- A street light: pole outline + light fixture outline
- Traffic islands: separate outlines for vehicle-impassable area vs pedestrian-stayable area

![Traffic island as polygonal object](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_5.png)

### 7.3.1 — `<cornerRoad>` — corner in road reference-line frame (s/t/h)

Per [§ 13.3.1](_sources/opendrive/spec_v1_8_1/13_objects/13_03_object_outline.html). The corner's position is given in s, t, and `dz` (height above the road reference elevation):

| Attribute | Type | Use | Unit |
|---|---|---|---|
| `id` | positiveInteger | optional | — |
| `s` | `t_grEqZero` | **required** | m |
| `t` | double | **required** | m |
| `dz` | double | **required** | m |
| `height` | `t_grEqZero` | optional | m |

### 7.3.2 — `<cornerLocal>` — corner in object's local u/v frame

Per [§ 13.3.2](_sources/opendrive/spec_v1_8_1/13_objects/13_03_object_outline.html). The corner is given in u, v, z relative to the object's anchor point (`s`, `t`, `zOffset`, `hdg`):

| Attribute | Type | Use | Unit |
|---|---|---|---|
| `id` | positiveInteger | optional | — |
| `u` | double | **required** | m |
| `v` | double | **required** | m |
| `z` | double | **required** | m |
| `height` | `t_grEqZero` | optional | m |

The `<outline>` element itself can be filled with a material code (`closed=true`, `fillType=grass/concrete/asphalt/pavement/...`).

## 7.4 — `<skeleton>` — 1D shape inside the bounding box (1.8.0+)

Per [§ 13.4](_sources/opendrive/spec_v1_8_1/13_objects/13_04_object_skeleton.html). When an outline is too coarse but a full mesh isn't needed, a `<skeleton>` polyline traces the object's central axis or characteristic line. Useful for **poles, lamp posts, signs, trees** where the central trunk + radius pattern is more compact than an outline.

| Property | Value |
|---|---|
| **`<skeleton>`** | multiplicity 0..1, child of `<object>`, introduced 1.8.0 |
| **`<polyline>`** | multiplicity 1..*, child of `<skeleton>`, introduced 1.8.0 |

A `<polyline>` contains either ≥2 `<vertexRoad>` elements (with s/t/h coords) or ≥2 `<vertexLocal>` elements (with u/v/z coords). Each vertex carries either `radius` (for circular cross-section) or `width` + `height` (for rectangular cross-section), plus an optional `intersectionPoint` flag indicating where the polyline meets the ground.

Rules:

| Rule | Constraint |
|---|---|
| `road.object.skeleton.polyline_followed_by_vertex` | A `<polyline>` must be followed by ≥2 `<vertexRoad>` elements OR ≥2 `<vertexLocal>` elements (not mixed) |
| `road.object.skeleton.points_inside_box` | All polyline points + their local widths/heights/radii must be inside the bounding box |

## 7.5 — `<material>` — Object material (§ 13.5)

Per [§ 13.5](_sources/opendrive/spec_v1_8_1/13_objects/13_05_object_material.html), an object placed *on* the road may have a different material than the surrounding road surface (e.g. a road patch with different friction).

| Property | Value |
|---|---|
| **UML class** | `t_road_objects_object_material` |
| **XML tag** | `<material>` (multiplicity 0..*, child of `<object>`) |

| Attribute | Type | Use | Introduced | Description |
|---|---|---|---|---|
| `friction` | `t_grEqZero` | optional | — | Friction coefficient (depends on application) |
| `roughness` | `t_grEqZero` | optional | — | Roughness for sound/motion systems |
| `surface` | string | optional | — | Surface material code (depends on application) |
| `roadMarkColor` | `e_roadMarkColor` | optional | 1.8.0 | Color of painted road marking on the object |

Supersedes the `<road>/<material>` element within the parent object's outline.

## 7.6 — Object type controlled vocabulary (`e_objectType`)

Per Annex A. Common values:

| Value | Meaning |
|---|---|
| `none` | Unspecified |
| `obstacle` | Generic obstacle |
| `barrier` | Barrier (jersey, etc.) |
| `building` | Building |
| `crosswalk` | Crosswalk marking (alternative to `<roadMark>`) |
| `gantry` | Overhead structure (e.g. signage gantry) |
| `parkingSpace` | Parking space — has companion `<parkingSpace>` child element ([§ 7.7](#77--parkingspace-access-rules-137)) |
| `patch` | Road-surface patch (e.g. of different material) |
| `pedestrian` | Pedestrian (rare in static maps) |
| `pole` | Vertical pole (sign post, lamp post; usually used with `<repeat>`) |
| `railing` | Railing |
| `roadMark` | Road marking that doesn't fit `<lane>/<roadMark>` |
| `soundBarrier` | Acoustic wall |
| `streetLamp` | Street lamp |
| `trafficIsland` | Traffic island |
| `tree` | Individual tree |
| `vegetation` | Generic vegetation (grass strips, bushes) |
| `wind` | Wind-related (e.g. windsock) |

## 7.7 — `<parkingSpace>` access rules (§ 13.7)

Objects of `@type=parkingSpace` carry an optional `<parkingSpace>` child describing access restrictions.

![Rectangular and rhomboid parking spaces](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_8.png)

| Property | Value |
|---|---|
| **UML class** | `t_road_objects_object_parkingSpace` |
| **XML tag** | `<parkingSpace>` (multiplicity 0..1) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `access` | `e_road_objects_object_parkingSpace_access` | **required** | Access category. Parking spaces tagged with `women` and `handicapped` are still vehicles of type car |
| `restrictions` | string | optional | Free-form text |

Common `access` values:

| Value | Notes |
|---|---|
| `all` | Universal access |
| `car` | Personal cars only |
| `bus` | Bus only |
| `truck` | Truck only |
| `electric` | Electric-vehicle charging slot |
| `women` | Reserved for women (vehicles still type `car`) |
| `handicapped` | Reserved for disabled drivers (vehicles still type `car`) |
| `residents` | Residents only |

Outline of the parking space is described by `<cornerRoad>` or `<cornerLocal>` (per [§ 7.3](#73--outline--polygon-shape-objects)).

## 7.8 — `<markings>` — Object-level markings (§ 13.8)

Per [§ 13.8](_sources/opendrive/spec_v1_8_1/13_objects/13_08_object_marking.html), `<markings>` describes **road markings on objects** — crosswalks, stop lines, parking-space outlines, etc. Distinct from lane-level `<roadMark>` (which decorates lane edges). Anchored either to a side of the bounding box or to outline-corner IDs.

![Crosswalk modeled via object markings](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_9.png)

| Property | Value |
|---|---|
| **`<markings>`** | multiplicity 0..1, child of `<object>` |
| **`<marking>`** | multiplicity 1..*, child of `<markings>` |

`<marking>` attributes:

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `color` | `e_roadMarkColor` | **required** | — | Color (see [§ 5.8.3](#583--erodmarkcolor-controlled-vocabulary)) |
| `side` | `e_sideType` | **required** | — | Side of the bounding box (`front` / `rear` / `left` / `right`) — when bbox-anchored |
| `lineLength` | `t_grZero` | **required** | m | Length of one visible dash |
| `spaceLength` | `t_grEqZero` | **required** | m | Length of the gap between dashes |
| `startOffset` | double | **required** | m | u-offset from start of side where marking begins |
| `stopOffset` | double | **required** | m | u-offset from end of side where marking ends |
| `weight` | `e_roadMarkWeight` | optional | — | `standard` / `bold` |
| `width` | `t_grZero` | optional | m | Line width |
| `zOffset` | double | optional | m | Vertical offset above the surface |

Alternatively, `<marking>` can carry `<cornerReference>` children pointing to `<cornerRoad>`/`<cornerLocal>` outline-corner IDs, drawing a marking line directly between two corners — used for arbitrary-orientation markings.

## 7.9 — `<borders>` — Object border highlights (§ 13.9)

Per [§ 13.9](_sources/opendrive/spec_v1_8_1/13_objects/13_09_object_borders.html). `<borders>` describes a border (typically painted) along an object's outline edge — e.g. the perimeter of a traffic island. Same shape as `<markings>` but anchored to outline-corner sequences.

## 7.10 — `<objectReference>` — multi-road object reference (§ 13.10)

When an object spans multiple roads (e.g. a tunnel structure that crosses a junction), it's defined once on a primary road as a `<object>` and other roads reference it via `<objectReference>`:

| Property | Value |
|---|---|
| **XML tag** | `<objectReference>` (multiplicity 0..*, child of `<objects>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | ID of the referenced object |
| `s` | `t_grEqZero` | **required** | s-position on the referencing road |
| `t` | double | **required** | t-offset on the referencing road |
| `zOffset` | double | optional | Vertical offset |
| `validLength` | `t_grEqZero` | optional | Longitudinal validity along this road |
| `orientation` | `e_orientation` | optional | `+` / `-` / `none` |

## 7.11 — `<tunnel>` and `<bridge>` (§§ 13.11 – 13.12)

Tunnels and bridges are first-class objects. Per [§ 13.11](_sources/opendrive/spec_v1_8_1/13_objects/13_11_tunnels.html) / [§ 13.12](_sources/opendrive/spec_v1_8_1/13_objects/13_12_bridges.html), both are **valid for the complete cross section of a road** unless restricted by a `<validity>` child.

### 7.11.1 — `<tunnel>` element

![Tunnel](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_10.png)

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `id` | string | **required** | — | Unique within file |
| `name` | string | optional | — | Free-form |
| `s` | `t_grEqZero` | **required** | m | s where tunnel starts |
| `length` | `t_grEqZero` | **required** | m | Length in s-direction |
| `type` | `e_tunnelType` | **required** | — | `standard`, `underpass`, etc. |
| `daylight` | `t_zeroOne` | optional | — | Degree of daylight intruding (0..1, app-defined) |
| `lighting` | `t_zeroOne` | optional | — | Degree of artificial lighting (0..1, app-defined) |

`e_tunnelType` values:

| Value | Notes |
|---|---|
| `standard` | Conventional fully-enclosed tunnel |
| `underpass` | Shorter passage open to daylight at top (e.g. a pedestrian underpass) |

### 7.11.2 — `<bridge>` element

![Bridge](_sources/opendrive/spec_v1_8_1/_images/13_objects/object_11.png)

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `id` | string | **required** | — | Unique within file |
| `name` | string | optional | — | Free-form |
| `s` | `t_grEqZero` | **required** | m | s where bridge starts |
| `length` | `t_grEqZero` | **required** | m | Length in s-direction |
| `type` | `e_bridgeType` | **required** | — | `concrete`, `steel`, `wood`, `brick`, `unknown` |

```xml
<objects>
  <bridge s="50.0" length="100.0" name="ExampleBridge" id="1" type="concrete"/>
</objects>
```

### 7.11.3 — `<validity>` lane restriction

Per [§ 13.6](_sources/opendrive/spec_v1_8_1/13_objects/13_06_lane_validity_obj.html), an object's applicability can be restricted to specific lanes:

| Attribute | Type | Use | Description |
|---|---|---|---|
| `fromLane` | integer | **required** | Minimum lane ID |
| `toLane` | integer | **required** | Maximum lane ID |

Multiple `<validity>` elements can restrict to non-contiguous lane sets.

## 7.12 — Object CRG surface (§ 13.13)

Per [§ 13.13](_sources/opendrive/spec_v1_8_1/13_objects/13_13_object_surface.html). An `<object>` may carry its own `<surface>/<CRG>` for high-resolution local surface detail (e.g. a parking-space's actual surface texture). Same machinery as road-level CRG ([§ 4.6](#46--road-crg-surface-106)).

## 7.13 — Object type combinations (§ 13.14)

Per [§ 13.14](_sources/opendrive/spec_v1_8_1/13_objects/13_14_object_examples.html), the spec documents recommended attribute combinations for each `e_objectType` value — e.g. `pole` objects typically use `<repeat>` with constant `radiusStart=radiusEnd`, `streetLamp` objects typically use `<skeleton>` with `intersectionPoint` at the base, `tree` objects often use multiple `<outline>` elements (trunk + crown). The full per-type combination table is in the source HTML.

---

# 8 — Signals (chapter 14)

> Source files cited in this section: [`14_01_introduction.html`](_sources/opendrive/spec_v1_8_1/14_signals/14_01_introduction.html) through [`14_09_signal_positioning.html`](_sources/opendrive/spec_v1_8_1/14_signals/14_09_signal_positioning.html)

Signals are **traffic signs, traffic lights, and specific road markings** that control or regulate traffic behavior. Distinct from objects ([§ 7](#7--objects-chapter-13)) — objects don't directly influence traffic; signals do.

![Signal definitions in OpenDRIVE](_sources/opendrive/spec_v1_8_1/_images/14_signals/Signals_1.png)

Properties:

- **Static signals** (e.g. stop signs) — meaning never changes
- **Dynamic signals** (e.g. traffic lights, variable message signs) — meaning may change at runtime; dynamic content is specified in OpenSCENARIO

Signals are placed **relative to a specific road**, anchored by s- and t-coordinates. Country-specific traffic rules apply — a signal's `@country` attribute determines which national legislation is in effect.

> **Uniqueness**: A signal with `@type` and `@subtype` is only unique in combination with `@country` and `@countryRevision` attributes (per [§ 14.1](_sources/opendrive/spec_v1_8_1/14_signals/14_01_introduction.html)).

Some elements that OpenDRIVE treats as signals (e.g. traffic lights) don't have an "official" `@type`/`@subtype` in any country's catalog. For those, use `@country="OpenDRIVE"` with type/subtype values from the [Signal Reference catalog](#11--signal-reference-catalog) ([§ 11](#11--signal-reference-catalog)).

> **Road marks vs signals**: Road marks that are **not binding to traffic** are defined as `<object>` elements ([§ 7](#7--objects-chapter-13)), not as signals. Signals are reserved for traffic-control elements that regulate behavior.

## 8.1 — `<signal>` element

Per [§ 14.1](_sources/opendrive/spec_v1_8_1/14_signals/14_01_introduction.html). The `<signal>` element lives under `<road>/<signals>`.

| Attribute | Type | Use | Unit | Description |
|---|---|---|---|---|
| `id` | string | **required** | — | Unique within the file |
| `name` | string | optional | — | Free-form name |
| `s` | `t_grEqZero` | **required** | m | Position along reference line |
| `t` | double | **required** | m | Lateral offset (positive = left) |
| `dynamic` | `t_yesNo` | **required** | — | Static (`no`) or dynamic (`yes`) |
| `orientation` | `e_orientation` | **required** | — | Direction applicability: `+` / `-` / `none` |
| `zOffset` | double | **required** | m | Vertical offset above local road elevation |
| `country` | `e_countryCode` | optional | — | ISO 3166-1 alpha-2 country code |
| `countryRevision` | string | optional | — | Year traffic rules became effective |
| `type` | string | **required** | — | Type identifier per country code |
| `subtype` | string | **required** | — | Subtype identifier per country code (or `"-1"` / `"none"`) |
| `value` | double | optional | — | Signal value (e.g. speed limit `50`) |
| `unit` | `e_unit` | optional | — | Unit of `@value` (m/s, km/h, mph, kg, t, m) |
| `height` | `t_grEqZero` | optional | m | Bounding-box height |
| `width` | `t_grEqZero` | optional | m | Bounding-box width |
| `length` | `t_grEqZero` | optional | m | Bounding-box length along u-axis |
| `hOffset` | double | optional | rad | Heading rotation |
| `pitch` | double | optional | rad | Pitch (relative to inertial xy-plane) |
| `roll` | double | optional | rad | Roll (after pitch) |
| `text` | string | optional | — | Additional sign text (e.g. city-limit name `"City\nBadAibling"`) |

Bounding-box dimensions:

![Width and height of a speed-limit signal](_sources/opendrive/spec_v1_8_1/_images/14_signals/Signals_2.png)

Orientation + heading semantics:

![Orientation + hOffset for a signal](_sources/opendrive/spec_v1_8_1/_images/14_signals/Signals_7.png)

> Per spec: "A signal with `@orientation = +` applies to traffic traveling in the positive road reference line direction. The signal with `@hOffset = 0` faces the drivers traveling in a positive direction. Any `@hOffset` given to this signal is applied counter-clockwise from the negative road reference line direction."

## 8.2 — Lane validity for signals (§ 14.2)

By default, a signal applies to **all lanes** of a road for traffic in the direction indicated by `@orientation`. The `<validity>` child element restricts to specific lanes.

> Per [§ 14.2](_sources/opendrive/spec_v1_8_1/14_signals/14_02_lane_validity_signals.html): "**The `@orientation` attribute and `<validity>` element complement each other; they are not interchangeable.** `@orientation` defines the *travel direction* for which the signal is valid. `<validity>` defines the *lanes*."

Example of the distinction: a speed-limit sign with `@orientation="+"` applies to a vehicle even when it overtakes onto an oncoming lane (because direction matches). If `<validity>` is added restricting to right-side lanes only, the signal does NOT apply during the overtake.

`<validity>` attributes:

| Attribute | Type | Use | Description |
|---|---|---|---|
| `fromLane` | integer | **required** | Min lane ID for which signal is valid |
| `toLane` | integer | **required** | Max lane ID for which signal is valid |

Multiple `<validity>` elements allowed for non-contiguous lane sets.

![Lanes with road-mark signals](_sources/opendrive/spec_v1_8_1/_images/14_signals/Signals_3.png)

### 8.2.1 — Validity ↔ orientation consistency rules

| Rule | Constraint |
|---|---|
| `road.signal.validty.right_hand_traffic_lane_ids` | RHT: `@orientation="+"` ⇒ `<validity>` may only span **negative** lane IDs (right side). `@orientation="-"` ⇒ only **positive** lane IDs |
| `road.signal.validty.left_hand_traffic_lane_ids` | LHT: mirrored — `@orientation="-"` ⇒ only negative lane IDs. `@orientation="+"` ⇒ only positive lane IDs |
| (when both sides) | If validity spans both positive AND negative lanes, `@orientation="none"` must be used |
| (ordering) | `@fromLane` must be ≤ `@toLane` |

## 8.3 — `<dependency>` — Signal-controls-signal (§ 14.3)

Per [§ 14.3](_sources/opendrive/spec_v1_8_1/14_signals/14_03_signal_dependency.html), `<dependency>` indicates that one signal controls the validity of another. Common case: a speed-limit sign with a supplementary "trucks only" sign — the supplementary sign carries `<dependency>` referencing the speed limit.

| Property | Value |
|---|---|
| **XML tag** | `<dependency>` (multiplicity 0..*, child of `<signal>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | ID of the controlling signal |
| `type` | string | optional | Free-form text describing the dependency (app-defined) |

![Speed-limit + supplementary "trucks only"](_sources/opendrive/spec_v1_8_1/_images/14_signals/Signals_4.png)

```xml
<signal s="50.0" t="-4.0" id="1" name="SpeedLimit60"
        dynamic="no" orientation="+" zOffset="1.90"
        type="274" country="DE" countryRevision="2013"
        subtype="56" value="60.0" unit="km/h"
        height="0.61" width="0.61">
  <dependency id="2"/>
</signal>
<signal s="50.0" t="-4.0" id="2" name="LorriesOnly"
        dynamic="no" orientation="+" zOffset="1.56"
        type="1048" country="DE" countryRevision="2013"
        subtype="12" height="0.33" width="0.60">
</signal>
```

A signal may have multiple dependencies. Per spec: "The type of dependency is not specifically defined in ASAM OpenDRIVE and may be set in the application."

## 8.4 — `<reference>` — Signal-references-signal (§ 14.4)

Distinguished from `<signalReference>` ([§ 8.5](#85--signalreference--signal-applies-to-multiple-roads-145)) which is for multi-road signal sharing.

`<reference>` indicates that a signal references another signal or object — e.g. a traffic light referencing a stop line:

| Property | Value |
|---|---|
| **XML tag** | `<reference>` (multiplicity 0..*, child of `<signal>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `elementId` | string | **required** | ID of linked element |
| `elementType` | `e_road_signals_signal_reference_elementType` | **required** | `signal` / `object` |
| `type` | string | optional | Free-form linkage type (app-defined) |

```xml
<signal id="5" name="pedestrian_trafficlight" dynamic="yes" ...>
  <reference elementId="7" elementType="signal" type="stopline"/>
</signal>
<signal id="7" name="InvisibleStopLine" dynamic="no" ...>
  <dependency id="5" type="pedestrian_trafficlight"/>
</signal>
```

Note the bidirectionality: the traffic light references the stop line (telling consumers "this is the stop position for this light"); the stop line depends on the traffic light (telling consumers "stop here only when the light is red").

## 8.5 — `<signalReference>` — Signal applies to multiple roads (§ 14.5)

Per [§ 14.5](_sources/opendrive/spec_v1_8_1/14_signals/14_05_multiple_roads.html). When the same physical signal applies to multiple roads (e.g. a traffic light at a junction governs every incoming road), define the signal once on a primary road and reference it from each other road via `<signalReference>`.

| Property | Value |
|---|---|
| **XML tag** | `<signalReference>` (multiplicity 0..*, child of `<signals>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | ID of the referenced signal |
| `s` | `t_grEqZero` | **required** | s on this road where the reference is anchored |
| `t` | double | **required** | t on this road |
| `orientation` | `e_orientation` | **required** | Direction applicability on this road |

A `<signalReference>` may carry its own `<validity>` children to restrict per-road lanes.

## 8.6 — Controllers (§ 14.6)

A controller groups dynamic signals under a common signal program (e.g. all traffic lights at one X-junction phase together). Per [§ 14.6](_sources/opendrive/spec_v1_8_1/14_signals/14_06_controllers.html), the controller holds membership; the **signal cycle** itself lives in OpenSCENARIO (out of OpenDRIVE's scope).

![X-junction with 20 traffic lights mapped into 6 signal groups (controllers 42–47)](_sources/opendrive/spec_v1_8_1/_images/00_images_reused/fig_junction.drawio.svg)

![Signal program defining cycles for two controllers](_sources/opendrive/spec_v1_8_1/_images/14_signals/fig_signal_program.svg)

### 8.6.1 — `<controller>` element

| Property | Value |
|---|---|
| **UML class** | `t_controller` |
| **XML tag** | `<controller>` (multiplicity 0..*, top-level under `<OpenDRIVE>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique ID |
| `name` | string | optional | Free-form |
| `sequence` | nonNegativeInteger | optional | Priority among controllers at the same logical level |

UML class:

![UML — Controller class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_B88092E5_0933_4514_984D_54D2E961692B.png)

### 8.6.2 — `<control>` — controlled signals

| Property | Value |
|---|---|
| **UML class** | `t_controller_control` |
| **XML tag** | `<control>` (multiplicity 1..*, child of `<controller>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `signalId` | string | **required** | ID of the controlled signal |
| `type` | string | optional | Free-form control type (app-defined) |

Rules:

| Rule | Constraint |
|---|---|
| `road.signal.controller.valid_for_signals` | A controller must be valid for one or more signals (i.e. carry at least one `<control>` child) |

Pairs with `<signalSynchronizationGroup>` ([§ 6.9](#69--signal-synchronization-groups--1214)) which captures the spatial grouping inside one junction.

## 8.7 — Signal boards (§ 14.7) — introduced 1.8.0

Signs are not always separate sheets of metal. The `<signal>` element can carry sub-elements describing **signs that share a single physical board**. Per [§ 14.7](_sources/opendrive/spec_v1_8_1/14_signals/14_07_signal_boards.html), three types:

| `<signal>` child | `@type` | Use |
|---|---|---|
| `<staticBoard>` | `staticBoard` | A board with multiple permanent signs |
| `<vmsBoard>` | `vmsBoard` | Variable-message-sign board (dynamic content) |
| `<multiBoard>` | `multiBoard` | A board with both static and dynamic parts |

Within `<staticBoard>` / `<multiBoard>`, individual signs are described as `<sign>` children. A `<sign>` carries the same attribute set as `<signal>` itself (id, type, subtype, country, countryRevision, height, width, length, hOffset, pitch, roll, etc.) — letting one physical fixture carry multiple semantically-distinct signs at known relative positions.

## 8.8 — Signal semantics (§ 14.8)

Per [§ 14.8](_sources/opendrive/spec_v1_8_1/14_signals/14_08_signal_semantics.html). The signal's `(country, year, type, subtype)` quadruple specifies its **visualization** (visualization differs per country). But traffic-participant **behavior** is often country-independent (a stop sign always means stop). To avoid encoding per-country behavior rules in every consumer, OpenDRIVE 1.8 introduces **signal semantics** — a country-agnostic behavioral category attached to each signal.

Semantics are reduced in scope: they only cover behavior that is specified by signals alone. Behavior that depends on lane width, junctions, road marks, etc. stays out.

### 8.8.1 — Semantic categories

Per [§ 14.8 Table 133](_sources/opendrive/spec_v1_8_1/14_signals/14_08_signal_semantics.html), each signal can carry one or more of these semantic-category child elements:

| Element | Description | Example | `<defaultRegulations>` use | `<signal>`/`<sign>` use |
|---|---|---|---|---|
| `<lane>` | Lane regulations | Sign defining cars cannot overtake | not recommended | recommended |
| `<parking>` | Parking regulations | Sign defining no parking | not allowed | recommended |
| `<priority>` | Priority regulations | Stop sign | recommended (default junction priority) | recommended |
| `<prohibited>` | Forbidden traffic-participant types | "No pedestrians" | recommended (default junction priority) | recommended |
| `<routing>` | Routing information (destinations) | "London" | not allowed | recommended |
| `<speed>` | Speed regulations | Speed limit sign | recommended | recommended |
| `<streetname>` | Street name | "High street" | not allowed | recommended |
| `<tourist>` | Tourist information | "Science museum" | not allowed | recommended |
| `<warning>` | Warning to traffic participants | "Deer crossing" | not allowed | recommended |
| `<supplementaryAllows>` | Type of traffic participant for which an exception is made | "Except bicycles" sign | not allowed | recommended |

A complete list of semantic categories with their attribute structures is in [Annex E — Signal semantics categories](_sources/opendrive/spec_v1_8_1/16_annexes/signal_semantics_categories/top_signal_semantics_categories.html) (see [§ 10.5](#105--signal-semantics-categories-annex-e)).

## 8.9 — Signal positioning (§ 14.9, **deprecated**)

Per [§ 14.9](_sources/opendrive/spec_v1_8_1/14_signals/14_09_signal_positioning.html), the older `<positionRoad>` and `<positionInertial>` sub-elements that allowed signal positioning relative to specific anchor points are **deprecated** in 1.8.0. New maps should use the `<signal>` element's standard `s`/`t`/`zOffset`/`hOffset`/`pitch`/`roll` attributes for positioning.

---

# 9 — Railroads (chapter 15)

> Source files cited in this section: [`15_01_introduction.html`](_sources/opendrive/spec_v1_8_1/15_railroads/15_01_introduction.html) · [`15_02_railroad_tracks.html`](_sources/opendrive/spec_v1_8_1/15_railroads/15_02_railroad_tracks.html) · [`15_03_switches.html`](_sources/opendrive/spec_v1_8_1/15_railroads/15_03_switches.html) · [`15_04_stations.html`](_sources/opendrive/spec_v1_8_1/15_railroads/15_04_stations.html)

OpenDRIVE supports modeling **rail-based transport systems** — primarily trams and streetcars. Per [§ 15.1](_sources/opendrive/spec_v1_8_1/15_railroads/15_01_introduction.html):

> "ASAM OpenDRIVE cannot be used for complex railway networks and railway signals. ASAM OpenDRIVE describes rail networks only where roads and railroad tracks meet."

The railroad scope is intentionally narrow: **the goal is intersections between road and rail traffic** (e.g. tram stops, level crossings). Full railway-infrastructure modeling lives in standards like RailML.

## 9.1 — `<railroad>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_railroad` |
| **XML tag** | `<railroad>` (multiplicity 0..1, child of `<road>`) |

Container for railroad definitions on this road. Currently limited to `<switch>` definitions; all other rail concepts (track geometry, signals, stations) reuse general OpenDRIVE elements (`<road>`, `<signal>`, `<station>`).

UML — Railroad class:

![UML — Railroad class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_6B1CED55_51A4_4c21_978B_35F9092CC559.png)

## 9.2 — Railroad tracks (§ 15.2)

Per [§ 15.2](_sources/opendrive/spec_v1_8_1/15_railroads/15_02_railroad_tracks.html), railroad tracks **must always have their own road** — they cannot share a `<road>` with road traffic. Lanes carrying railroad tracks use `@type=tram` or `@type=rail`.

![Road reference lines for roads vs railroads](_sources/opendrive/spec_v1_8_1/_images/15_railroads/railroads_1.png)

Convention difference: a road's reference line typically runs at the road **center** (between lanes); a railroad's reference line runs at the **center of the track pair** (between the two rails of one track), not at the center of the entire railroad envelope.

### 9.2.1 — Railroad rules

| Rule | Constraint |
|---|---|
| `road.railroad.rail_refline_centered` | The road reference line must be in the center of the pair of railroad tracks |
| `road.railroad.one_rail_per_road` | Only one tram or rail lane per road |
| `road.railroad.rail_lane_width_validity` | The lane width must be at least the width of rail-bound vehicles |

## 9.3 — Switches (§ 15.3)

A railroad switch ("turnout") guides rail vehicles into one of two paths. Per [§ 15.3](_sources/opendrive/spec_v1_8_1/15_railroads/15_03_switches.html), two types:

| Type | Notes |
|---|---|
| **Dynamic** | Switches that can be operated during simulation (tracked by signal cycle / scenario) |
| **Static** | Permanently in one position. Two variants: `straight` or `turn` |

![Railroad switches](_sources/opendrive/spec_v1_8_1/_images/15_railroads/railroads_2.png)

Switch 12 + switch 32 are partner switches. Side track 2 connects main tracks 1 and 3.

### 9.3.1 — `<switch>` element

| Property | Value |
|---|---|
| **UML class** | `t_road_railroad_switch` |
| **XML tag** | `<switch>` (multiplicity 0..*, child of `<railroad>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique ID (preferably integer per uint32_t convention) |
| `name` | string | **required** | Unique name |
| `position` | `e_road_railroad_switch_position` | **required** | `dynamic` (operable) or `static` (fixed) |

Children:

- `<mainTrack>` — the through-track. Carries `id` (referenced road id), `s` (position on that road), `dir` (`+`/`-`)
- `<sideTrack>` — the diverging track. Same attributes as mainTrack
- `<partner>` (optional) — the matching switch at the other end of the side track. Carries `name` and `id`

```xml
<railroad>
  <switch name="ExampleSwitch12" id="12" position="dynamic">
    <mainTrack id="1" s="10.0" dir="+"/>
    <sideTrack id="2" s="0.0" dir="+"/>
    <partner name="ExampleSwitch32" id="32"/>
  </switch>
</railroad>
```

> Per [§ 15.3.1](_sources/opendrive/spec_v1_8_1/15_railroads/15_03_switches.html): "A main track represents the main course for rail bound traffic. A main track has the same properties as a side track. The two track types have been implemented as a convenience function to simplify the modeling of tracks entering and coming out of switches."

## 9.4 — Stations (§ 15.4)

Per [§ 15.4](_sources/opendrive/spec_v1_8_1/15_railroads/15_04_stations.html), stations are places on the rail network where passengers enter and leave rail vehicles at platforms. The `<station>` element may also be used for **bus stations**.

![Railroad stations](_sources/opendrive/spec_v1_8_1/_images/15_railroads/railroads_3.png)

### 9.4.1 — `<station>` element

| Property | Value |
|---|---|
| **UML class** | `t_station` |
| **XML tag** | `<station>` (multiplicity 0..*, top-level under `<OpenDRIVE>`) |

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique ID |
| `name` | string | **required** | Unique name |
| `type` | `e_station_type` | optional | Free-form (`small`, `medium`, `large`, etc.) |

UML — Station class:

![UML — Station class](_sources/opendrive/spec_v1_8_1/_images/uml_class_diagrams/EAID_2C45CCE7_B666_43dd_B239_6E71586B04E1.png)

### 9.4.2 — `<platform>` element

A station must contain at least one `<platform>` (per `road.railroad.stations.one_platform_per_station`). A platform may be referenced by multiple roads (i.e. one physical platform serving trains in different directions).

| Attribute | Type | Use | Description |
|---|---|---|---|
| `id` | string | **required** | Unique platform ID |
| `name` | string | **required** | Free-form name |

Children: `<segment>` elements describing the physical extent of the platform along each referencing road.

### 9.4.3 — `<segment>` element

A platform may be split into segments (e.g. a curved platform at a junction; or sections served by different track classes).

| Attribute | Type | Use | Description |
|---|---|---|---|
| `roadId` | string | **required** | ID of the road serving this segment |
| `sStart` | `t_grEqZero` | **required** | s-coord on referenced road where segment begins |
| `sEnd` | `t_grEqZero` | **required** | s-coord on referenced road where segment ends |
| `side` | enum | **required** | `left` / `right` — which side of the road the platform is on |

---

# 10 — Annexes

> Source files cited in this section: [`16_annexes/enumerations/map_uml_enumerations.html`](_sources/opendrive/spec_v1_8_1/16_annexes/enumerations/map_uml_enumerations.html) · [`16_annexes/map_uml_data_types.html`](_sources/opendrive/spec_v1_8_1/16_annexes/map_uml_data_types.html) · [`16_annexes/terms/top_ter_dynamic_signals.html`](_sources/opendrive/spec_v1_8_1/16_annexes/terms/top_ter_dynamic_signals.html) · [`16_annexes/smoothness_of_lanes/top_ter_smoothness_of_lanes.html`](_sources/opendrive/spec_v1_8_1/16_annexes/smoothness_of_lanes/top_ter_smoothness_of_lanes.html) · [`16_annexes/map_rules.html`](_sources/opendrive/spec_v1_8_1/16_annexes/map_rules.html) · [`16_annexes/revision_history/ASAM_OpenDRIVE_revision_history_V1-8-0.html`](_sources/opendrive/spec_v1_8_1/16_annexes/revision_history/ASAM_OpenDRIVE_revision_history_V1-8-0.html)

OpenDRIVE 1.8.1 has 6 annexes. Annexes A, C, D, E, F are **normative**; Annex B is the data-type reference.

## 10.1 — Annex A — Enumerations (normative)

Annex A enumerates every `e_*` enumeration type used elsewhere in the spec. Highlights from each section:

### A.1 — Core enumerations

| Enum | Values |
|---|---|
| `e_unitDistance` | `m` / `km` / `ft` / `mile` |
| `e_unitSpeed` | `m/s` / `km/h` / `mph` |
| `e_unitMass` | `kg` / `t` |
| `e_unitSlope` | `%` |
| `e_dataQuality_RawData_Source` | `cadaster` / `custom` / `sensor` |
| `e_dataQuality_RawData_PostProcessing` | `cleaned` / `fused` / `processed` / `raw` |
| `t_yesNo` | `yes` / `no` |

### A.2 — Junction enumerations

| Enum | Values | Introduced |
|---|---|---|
| `e_junction_type` | `default` / `direct` (1.7.0+) / `virtual` / `crossing` (1.8.0+) | varies |
| `e_road_surface_CRG_purpose` | `elevation` / `friction` | — |
| `e_road_surface_CRG_mode` | `attached` / `attached0` / `genuine` / `global` | — |
| `e_road_surface_CRG_orientation` | `same` / `opposite` | — |

### A.3 — Other major enumerations

`e_roadType`, `e_laneType`, `e_objectType`, `e_bridgeType`, `e_tunnelType`, `e_orientation`, `e_contactPoint`, `e_elementDir`, `e_road_link_elementType`, `e_roadMarkType`, `e_roadMarkColor`, `e_roadMarkWeight`, `e_road_lanes_laneSection_lcr_lane_roadMark_laneChange`, `e_paramPoly3_pRange`, `e_lane_direction`, `e_laneAdvisory`, `e_road_objects_object_parkingSpace_access`, `e_sideType`, `e_trafficRule`, `e_unit`, `e_road_railroad_switch_position`, `e_road_signals_signal_reference_elementType`, `e_road_railroad_switch_main_track_dir`, `e_road_railroad_switch_side_track_dir`, `e_station_type`, `e_junctionGroup_type`, `e_countryCode`, `e_station_platform_segment_side` — full per-section enumerations are reproduced verbatim in the source file.

## 10.2 — Annex B — Data types

Annex B documents the basic data-type vocabulary used by attribute declarations elsewhere:

| Type | Restriction |
|---|---|
| `t_grEqZero` | double in `[0, ∞[` (≥ 0) |
| `t_grZero` | double in `]0, ∞[` (> 0) |
| `t_grEqZeroOrContactPoint` | double in `[0, ∞[` OR string `start` / `end` |
| `t_zeroOne` | double in `[0, 1]` |
| `t_yesNo` | string `yes` / `no` |
| `t_bool` | XSD boolean |
| `t_maxSpeed` | string `no limit` / `undefined`, OR `[0, ∞[` |
| `e_countryCode` | string matching `[A-Z]{2}` (ISO 3166-1 alpha-2) |
| `e_unit` | union of `e_unitDistance`, `e_unitSpeed`, `e_unitMass`, `e_unitSlope` |

## 10.3 — Annex C — Terms for dynamic signals (normative)

Per [Annex C](_sources/opendrive/spec_v1_8_1/16_annexes/terms/top_ter_dynamic_signals.html), the normative vocabulary for dynamic signals (anchor for terminology consistency between OpenDRIVE static content and OpenSCENARIO dynamic content):

| Term | Definition | Specified where |
|---|---|---|
| **Signal controller** | Applies a signal cycle to a signal or signal group | `<controller>` in OpenDRIVE |
| **Signal cycle** | Ordered list of phases for one dynamic signal. Loops at the end. Total cycle duration = sum of phase durations | OpenSCENARIO `TrafficSignalController` |
| **Signal group** | Set of dynamic signals with the same signal cycle. Each dynamic signal belongs to exactly one signal group. Allows the cycle to be specified once for the whole group | `<controller>` in OpenDRIVE (membership) |
| **Signal phase** | Semantic state + duration. Possible phases: "go for 5s", "caution for ∞s", "stop for 20s" | OpenSCENARIO `Phase` |
| **Signal state** | Combination of semantic state (rule imposed: stop / caution / go) + observable state (the visual appearance: red / yellow-blinking / green) | OpenSCENARIO |

> "Two signal cycles are considered the same if they have the same phases in the same order and therefore also have the same duration."

## 10.4 — Annex D — Additional rules (normative)

Per [Annex D — D.1 Smoothness of lanes](_sources/opendrive/spec_v1_8_1/16_annexes/smoothness_of_lanes/top_ter_smoothness_of_lanes.html), the normative cross-cutting rules that don't fit a single chapter.

### D.1 — Drivable lane types

For lane smoothness checking, OpenDRIVE classifies lane types into **drivable** vs non-drivable:

**Drivable** (lanes that vehicles traverse and therefore must be smooth):

`driving`, `entry`, `exit`, `onRamp`, `offRamp`, `connectingRamp`, `slipLane`, `border`, `stop`, `restricted`, `biking` (only when `@advisory` is set).

**Drivable but deprecated** (still considered drivable for legacy maps):

`HOV`, `bidirectional`, `bus`, `mwyEntry`, `mwyExit`, `roadWorks`, `taxi`.

The smoothness requirement applies only to drivable lanes. Pedestrian (`walking`) and pure-pedestrian sidewalks have no smoothness requirement.

### D.1.1 — Touching points

Per Annex D, lane smoothness is determined by checking **touching points** — the start and end positions of each lane at its inner and outer edges. A touching point has `(x, y, z)` position plus `(heading, pitch, roll)`.

![Touching points across road linkage](_sources/opendrive/spec_v1_8_1/_images/Annex/SoL_RoadLinkage.png)

![Touching points within laneSections](_sources/opendrive/spec_v1_8_1/_images/Annex/SoL_LaneSections.png)

![Touching points for connecting roads](_sources/opendrive/spec_v1_8_1/_images/Annex/SoL_JunctionLinkage.png)

![Touching points for multiple lane linkage](_sources/opendrive/spec_v1_8_1/_images/Annex/SoL_Multiple_Successors.png)

The smoothness check ensures matching touching-points across:

- Logical road→road linkage (predecessor/successor)
- Lane-section boundaries within one road
- Connecting roads inside junctions
- Multi-lane linkages (where one lane has multiple successors / predecessors)

OpenDRIVE files that pass the smoothness check guarantee no horizontal gaps, no vertical gaps, and no kinks in the drivable surface — required for vehicle-physics simulation correctness.

## 10.5 — Signal semantics categories (Annex E)

The standalone document referenced from [§ 14.8](#88--signal-semantics-148) is at [`top_signal_semantics_categories.html`](_sources/opendrive/spec_v1_8_1/16_annexes/signal_semantics_categories/top_signal_semantics_categories.html) (which the index labels Annex E in v1.8.0; in 1.9.0 the lettering shifts). It documents the attribute structure of each semantic-category child element (`<lane>`, `<parking>`, `<priority>`, `<prohibited>`, `<routing>`, `<speed>`, `<streetname>`, `<tourist>`, `<warning>`, `<supplementaryAllows>`) used in [§ 8.8.1](#881--semantic-categories).

## 10.6 — Annex E (1.8.0 lettering) / Annex F — Checker rules (normative)

Per [Annex E/F — Checker rules](_sources/opendrive/spec_v1_8_1/16_annexes/map_rules.html), every normative rule in the spec is identified by a globally unique **Rule UID** of the form:

```
<emanating-entity>:<standard>:<version>:<rule-set>.<rule-name>
```

For example: `asam.net:xodr:1.7.0:header.offset.centered_coords`.

| Concept | Description | Example |
|---|---|---|
| Emanating entity | Domain name of the entity that declares the rule UID | `asam.net` |
| Standard | Short identifier of the standard | `xodr` |
| Definition setting | Version where the rule first appeared | `1.7.0` |
| Rule full name | `<rule-set>.<rule-name>` — dot-separated, snake_lower_case | `header.offset.centered_coords` |

Rule sets can be nested arbitrarily (e.g. `road.signal.controller.valid_for_signals`).

UIDs are designed to be queryable via UNIX glob patterns (e.g. `asam.net:xodr:*:road.signal.*`). The full list of normative checker rules is reproduced in the [`map_rules.html`](_sources/opendrive/spec_v1_8_1/16_annexes/map_rules.html) source — the [ASAM Quality Checker Framework](https://github.com/asam-ev/qc-opendrive) implements them as automated checks.

> Third-party rule UID creators should fill all four concepts. If a concept is absent, leave it blank but keep the `:` separators (e.g. `example.com:::rulename` is a valid third-party UID).

Categories (per the source):

| Section | Rule scope |
|---|---|
| E.1 | `defaultRegulations` rules |
| E.2 | `header` rules (`offset.centered_coords`, etc.) |
| E.3 | `road` rules (geometry, type, linkage, lanes, signals) |
| E.4 | `road.lane` rules |
| E.5 | `junction` rules |
| E.6 | `road.object` rules |
| E.7 | `road.signal` rules |
| E.8 | `road.railroad` rules |
| E.9 | `controller` rules |

## 10.7 — Revision history (Annex F)

[Annex F.1 — 1.8.0 revision history](_sources/opendrive/spec_v1_8_1/16_annexes/revision_history/ASAM_OpenDRIVE_revision_history_V1-8-0.html) catalogs the per-version changes. Highlights:

### 1.8.0 (2023) — major release

- New: `<license>` element on `<header>` (SPDX-aware)
- New: `<defaultRegulations>` element on `<header>` (per-country / per-road-type / per-signal-type defaults)
- New: per-lane `<speed>` element (lane-level speed-limit override)
- New: per-lane `@direction`, `@dynamicLaneDirection`, `@dynamicLaneType`, `@advisory`, `@roadWorks` attributes (1.8.0)
- New: `<skeleton>` for objects (polyline shape inside bounding box)
- New: `<staticBoard>`, `<vmsBoard>`, `<multiBoard>` for `<signal>` (multi-sign physical fixtures)
- New: signal semantic categories (`<lane>`, `<parking>`, `<priority>`, `<prohibited>`, `<routing>`, `<speed>`, `<streetname>`, `<tourist>`, `<warning>`, `<supplementaryAllows>`)
- New: `crossing` junction type
- Deprecated: `<poly3>` geometry primitive (use `<paramPoly3>`)
- Deprecated: lane `@type=sidewalk` (use `walking`), `bidirectional` (use `@direction="both"`)
- Deprecated: `<positionRoad>` and `<positionInertial>` signal-positioning sub-elements

### 1.8.1 (2024-11-21) — patch release

- Documentation fixes
- Typographical / clarity corrections to the spec text
- No schema changes vs 1.8.0 (consumers conforming to 1.8.0 schema validate 1.8.1 files identically)

---

# 11 — Signal Reference catalog

> Source files cited in this section: [`signal_reference/00_preface/00_introduction.html`](_sources/opendrive/signal_reference/00_preface/00_introduction.html) · [`signal_reference/01_road_signals/road_signals.html`](_sources/opendrive/signal_reference/01_road_signals/road_signals.html) · [`signal_reference/02_tram_signals/tram_signals.html`](_sources/opendrive/signal_reference/02_tram_signals/tram_signals.html). Plus 104 sign images under [`signal_reference/_images/`](_sources/opendrive/signal_reference/_images/).

The **ASAM OpenDRIVE Signal Reference 1.0.0** is a separate publication that provides a **catalog of `(country, type, subtype)` triples** for signals (traffic lights, signs, road marks). It complements the spec's `<signal>` element ([§ 8.1](#81--signal-element)) by giving readers a lookup of which `@country="OpenDRIVE"` `@type` / `@subtype` values to use for fixtures that don't have an "official" code in any national catalog (most notably traffic lights — which national legislators don't traditionally enumerate as signs).

## 11.1 — Country code semantics

Per the [Signal Reference Introduction](_sources/opendrive/signal_reference/00_preface/00_introduction.html):

> "A signal with the `@type` and `@subtype` attributes is only unique in combination with the `@country` and `@countryRevision` attributes."

The `@country` attribute is an ISO 3166-1 alpha-2 code (`DE` for Germany, `US` for United States, `GB`, `JP`, etc.). A special pseudo-country **`OpenDRIVE`** is reserved for signals that the OpenDRIVE spec catalogs itself (traffic lights, special pedestrian/bicycle indicators).

`@countryRevision` is a year string identifying which legislative revision is in force. Sign codes for the same physical sign can change between revisions:

| Country revision | Sign | Country | Type | Subtype | Unit | Value |
|---|---|---|---|---|---|---|
| 2017 | 50 km/h speed limit | DE | 274 | 50 | km/h | 50 |
| 2013 | 50 km/h speed limit | DE | 274 | 55 | km/h | 50 |
| 2014 | 50 mph speed limit | US | R2 | 1 | mph | 50 |
| 2013 | 3.5 m height limit | DE | 265 | -1 | m | 3.5 |
| 2013 | 10 % slope warning | DE | 110 | -1 | % | 10 |

> "Speed signals in the United States do not have unique `@type` and `@subtype` attributes — the speed value is given in `@value` and `@unit`." This is one of several country-specific quirks the catalog documents.

![Speed limit signal example](_sources/opendrive/signal_reference/_images/01_preface/fig_signal_definition.png)

## 11.2 — Encoding convention

When using **official national signal catalogs**:

- `@type` = primary type code from the national catalog
- `@subtype` = subtype code from the national catalog, or `-1` if the catalog has no subtype distinction

```
[type]-[subtype]    e.g. 274-50, R2-1
```

For free-form text on signs (city limits, place names), the `@text` attribute carries the text:

```xml
<!-- Wilster city limit sign -->
<signal type="310" subtype="-1" country="DE" text="Wilster\nKreis Steinburg" .../>
```

![Wilster city limit example](_sources/opendrive/signal_reference/_images/01_preface/fig_wilster.png)

## 11.3 — Authoritative national catalogs (per the Introduction)

| Country | Reference |
|---|---|
| **Germany (DE)** | [VzKat.de](https://www.vzkat.de/) — most recent German sign catalog |
| Germany — supplementary | HAV (Hinweise für das Anbringen von Verkehrszeichen und Verkehrseinrichtungen) |
| **United States (US)** | [Standard Highway Signs - 2012 Supplement to the 2004 Edition](https://mutcd.fhwa.dot.gov/) (PDF; main source) |
| US — alternate | Standard Highway Signs, 2004 Edition (PDF) |
| US — manual | [Manual on Uniform Traffic Control Devices for Streets and Highways](https://mutcd.fhwa.dot.gov/) (HTML) |
| US — symbol signs | United States Road Symbol Signs (HTML + PDF) |

> **Road marks vs signals**: Per the spec, "Speed limits drawn on the road as road marks are not necessarily signals. In many countries these road marks are not binding and must be accompanied by additional signs." Road-surface speed-limit numerals are typically modeled as `<object>` elements ([§ 7](#7--objects-chapter-13)), not `<signal>` elements.

![Road-mark speed limit](_sources/opendrive/signal_reference/_images/01_preface/fig_road_marks_speed_limit.png)

## 11.4 — `country="OpenDRIVE"` road-signal types (Section 1)

The [Road Signals catalog](_sources/opendrive/signal_reference/01_road_signals/road_signals.html) enumerates the signals with `@country="OpenDRIVE"` — primarily **traffic lights** and **bike/pedestrian signals** that aren't typically catalogued in national sign databases. Selected entries from § 1.2:

| Sign | Type | Subtype | Description |
|---|---|---|---|
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_red_yellow_green.png) | `1000001` | `-` | Standard 3-aspect vehicle traffic light (red/yellow/green) |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_humans.png) | `1000002` | `-` | Pedestrian traffic light (generic) |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_person_red.png) | `1000002` | `10` | Pedestrian — red phase |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_person_green.png) | `1000002` | `20` | Pedestrian — green phase |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_humans_red_red_green.png) | `1000002` | `30` | Pedestrian — variant 3 |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_humans_bicycle.png) | `1000007` | `-` | Combined pedestrian + bicycle signal (generic) |
| `1000007` | `10` / `20` / `30` | red / yellow / green for combined ped+bike | |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_red_yellow.png) | `1000009` | `10` | 2-aspect vehicle light: red+yellow |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_yellow_green.png) | `1000009` | `20` | 2-aspect vehicle light: yellow+green |
| ![](_sources/opendrive/signal_reference/_images/02_road_signals/traffic_lights/fig_traffic_light_red_green.png) | `1000009` | `30` | 2-aspect vehicle light: red+green |
| `1000010` | `10`, `20` | Vehicle arrow signals (left + yellow/green; right + yellow/green) | |
| `1000011` | `10`-`50` | Vehicle arrow signals — directional variants (left, right, top, top-left, top-right) | |
| `1000013` | `-`, `10`-`50` | Bicycle traffic signals — generic + per-aspect variants | |
| `1000014` | `10` | Tram traffic sign | |
| `1000015` | `-` | Pedestrian / bicycle / bus / horse / pedestrian+bicycle warning signs | |

The catalog also includes **arrow direction reference images** (under `_images/02_road_signals/arrows/`) covering all 16+ arrow combinations: green diagonal-left, green-down, green-left, green-left-right, green-right, green-top, green-top-left, green-top-right, green-turn-left, green-turn-right; plus the corresponding red and yellow variants. These provide canonical visual references for the arrow `@subtype` numbering.

## 11.5 — Tram signals (Section 2)

Per [Section 2 — Tram signals](_sources/opendrive/signal_reference/02_tram_signals/tram_signals.html). Tram signals follow a different coding convention — the `@type` is a single letter (`F`, `W`, `A`) rather than a number, mapping to standard German tram-signal categories:

| Type letter | Family |
|---|---|
| `F` | Fahrsignal — driving signals (Fahrt frei = go, Halt = stop, etc.) |
| `W` | Weichen-Signal — switch signals (which way the switch is set) |
| `A` | Anzeigesignal — informational/warning signals |

Selected tram-signal entries:

| Type | Subtype | Meaning |
|---|---|---|
| `F` | `0` | "Halt" (red bar) |
| `F` | `1` | "Fahrt frei" (white vertical) |
| `F` | `2` | Diagonal arrow right |
| `F` | `3` | Diagonal arrow left |
| `F` | `4` | Single white dot |
| `F` | `5` | Full triangle pointing down |
| `W` | `0` | Cross / no switch |
| `W` | `1` | Triangle pointing up |
| `W` | `2` | Triangle pointing right |
| `W` | `3` | Triangle pointing left |
| `W` | `11`-`14` | Triangle variants with horizontal/vertical bars (route lock indicators) |
| `A` | `1` | "T" letter sign |
| `A` | `2B` | Dot in circle |
| `A` | `X` | "A" letter sign |

Full per-symbol images live under [`_sources/opendrive/signal_reference/_images/03_tram_signals/`](_sources/opendrive/signal_reference/_images/03_tram_signals/).

## 11.6 — Practical encoding examples

**Standard 3-aspect traffic light**:

```xml
<signal s="50.0" t="-2.5" id="100" name="Light_E_1"
        dynamic="yes" orientation="+" zOffset="3.0"
        type="1000001" subtype="-1" country="OpenDRIVE"
        height="0.8" width="0.3"/>
```

**German 50 km/h speed limit (post-2017)**:

```xml
<signal s="100.0" t="-3.5" id="101" name="SpeedLimit50"
        dynamic="no" orientation="+" zOffset="2.0"
        type="274" subtype="50" country="DE" countryRevision="2017"
        value="50.0" unit="km/h"
        height="0.6" width="0.6"/>
```

**US 50 mph speed limit**:

```xml
<signal s="100.0" t="3.5" id="102" name="SpeedLimit50"
        dynamic="no" orientation="-" zOffset="2.0"
        type="R2" subtype="1" country="US" countryRevision="2014"
        value="50.0" unit="mph"
        height="0.9" width="0.6"/>
```

**City-limit sign with place name**:

```xml
<signal s="0.0" t="3.5" id="103" name="CityLimit"
        dynamic="no" orientation="+" zOffset="1.8"
        type="310" subtype="-1" country="DE" countryRevision="2017"
        text="Wilster\nKreis Steinburg"
        height="0.8" width="1.5"/>
```

---

# 12 — XSD schemas + sources index

> Source files cited in this section: [`xsd/`](_sources/opendrive/xsd/) (7 XSD files for OpenDRIVE 1.8.1, mirrored from [asam-ev/qc-opendrive](https://github.com/asam-ev/qc-opendrive)).

## 12.1 — XSD schema modules

OpenDRIVE 1.8.1 ships its grammar as a set of seven XML Schema Definition (XSD 1.1) files. The schema uses XSD-1.1-only constructs (`<xs:assert>`, `<xs:alternative>`) — XSD-1.0 validators will reject the schemas. Per the file headers: "© by ASAM e.V., 2024. ASAM OpenDRIVE V1.8.0".

| File | Local mirror | Scope |
|---|---|---|
| `OpenDRIVE_Core.xsd` | [xsd/OpenDRIVE_Core.xsd](_sources/opendrive/xsd/OpenDRIVE_Core.xsd) | Top-level `<OpenDRIVE>` root, `<header>`, `<license>`, `<defaultRegulations>`, common types (`t_yesNo`, `t_grEqZero`, `t_grZero`, `t_zeroOne`, `e_unit*`, `e_orientation`, `e_contactPoint`, `e_elementDir`); `<include>` of all six other modules |
| `OpenDRIVE_Road.xsd` | [xsd/OpenDRIVE_Road.xsd](_sources/opendrive/xsd/OpenDRIVE_Road.xsd) | `t_road`, `t_road_link`, `t_road_type`, `t_road_planView` + 5 geometry primitives (`t_road_planView_geometry_*`), `t_road_elevationProfile`, `t_road_lateralProfile`, surface attachment, `e_roadType`, `e_trafficRule`, `e_paramPoly3_pRange` |
| `OpenDRIVE_Lane.xsd` | [xsd/OpenDRIVE_Lane.xsd](_sources/opendrive/xsd/OpenDRIVE_Lane.xsd) | `t_road_lanes`, `t_road_lanes_laneSection` + left/center/right children, `t_road_lanes_laneOffset`, lane geometry (`<width>`, `<border>`), lane properties (`<material>`, `<speed>`, `<rule>`), `<roadMark>` + child types, `e_laneType`, `e_roadMarkType`, `e_roadMarkColor`, `e_roadMarkWeight` |
| `OpenDRIVE_Junction.xsd` | [xsd/OpenDRIVE_Junction.xsd](_sources/opendrive/xsd/OpenDRIVE_Junction.xsd) | `t_junction_common`, `t_junction_direct`, `t_junction_virtual`, `t_junction_crossing` (selected by XSD-1.1 `<xs:alternative>` discriminator on `@type`), `t_junction_connection`, `<crossPath>`, `<priority>`, `<surface>`, `<boundary>`, `<elevationGrid>`, `<signalSynchronizationGroup>`, `t_junctionGroup`, `e_junction_type`, `e_junctionGroup_type` |
| `OpenDRIVE_Object.xsd` | [xsd/OpenDRIVE_Object.xsd](_sources/opendrive/xsd/OpenDRIVE_Object.xsd) | `t_road_objects`, `t_road_objects_object`, `<repeat>`, `<outline>` + corner subtypes, `<skeleton>` (1.8.0+), `<material>`, `<parkingSpace>`, `<markings>`, `<borders>`, `<objectReference>`, `<tunnel>`, `<bridge>`, `e_objectType`, `e_tunnelType`, `e_bridgeType` |
| `OpenDRIVE_Signal.xsd` | [xsd/OpenDRIVE_Signal.xsd](_sources/opendrive/xsd/OpenDRIVE_Signal.xsd) | `t_road_signals`, `t_road_signals_signal`, `<dependency>`, `<reference>`, `<signalReference>`, `t_controller`, `<staticBoard>`/`<vmsBoard>`/`<multiBoard>` (1.8.0+), signal-semantic categories (`<lane>`, `<parking>`, `<priority>`, `<prohibited>`, `<routing>`, `<speed>`, `<streetname>`, `<tourist>`, `<warning>`, `<supplementaryAllows>`) |
| `OpenDRIVE_Railroad.xsd` | [xsd/OpenDRIVE_Railroad.xsd](_sources/opendrive/xsd/OpenDRIVE_Railroad.xsd) | `t_road_railroad`, `t_road_railroad_switch` + main/side track + partner sub-elements, `t_station`, `<platform>`, `<segment>`, `e_road_railroad_switch_position`, `e_station_type` |

## 12.2 — Constraints expressed at the schema level

The XSD encodes (beyond simple type constraints):

- **Top-level uniqueness keys** (`<xs:key>`) on `<road>/@id`, `<junction>/@id`, `<junctionGroup>/@id`, `<station>/@id`, `<controller>/@id`
- **Foreign-key references** (`<xs:keyref>`) — e.g. `r_junction_connection_incomingRoad` keyref ensures `<junction>/<connection>/@incomingRoad` matches some existing `<road>/@id`
- **Type-driven element selection** (`<xs:alternative test="@type='virtual'" type="t_junction_virtual"/>`) — the XSD-1.1 discriminator that selects `t_junction_common` / `t_junction_direct` / `t_junction_virtual` / `t_junction_crossing` based on `@type`
- **Numeric range restrictions** (`t_grZero`, `t_grEqZero`, `t_zeroOne` simple types)
- **Pattern restrictions** (`e_countryCode = [A-Z]{2}`)

A consumer that runs the XSDs through an XSD-1.1 validator gets these constraints as XML-validation errors before any application-level checking.

## 12.3 — Validators

The official validation toolchain is [`asam-ev/qc-opendrive`](https://github.com/asam-ev/qc-opendrive) — the **ASAM Quality Checker for OpenDRIVE**. It implements the normative checker rules from [Annex E/F](#106--annex-e-180-lettering--annex-f--checker-rules-normative) on top of XSD validation.

The QC toolchain provides:

- XSD validation against the bundled schemas (1.1.0, 1.2.0, 1.3.0, 1.4H, 1.5M, 1.6.1, 1.7.0, 1.8.0, 1.8.1)
- Implementation of all `asam.net:xodr:<version>:<rule>` checker rules
- Per-rule severity classification
- Reports in standardized format

## 12.4 — Sources index

All source material referenced in this document is mirrored under [`_sources/opendrive/`](_sources/opendrive/). Total: **353 files, 35 MB**. Spec version pinned at 1.8.1 (released 2024-11-21).

### 12.4.1 — Specification (`spec_v1_8_1/`)

91 HTML pages mirroring the full OpenDRIVE 1.8.1 specification:

| Chapter | Local mirror | Upstream URL |
|---|---|---|
| Index + Foreword + Introduction | [00_preface/](_sources/opendrive/spec_v1_8_1/00_preface/) + [index.html](_sources/opendrive/spec_v1_8_1/index.html) | [v1.8.1/specification/index.html](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/index.html) |
| 1 Scope | [01_scope/](_sources/opendrive/spec_v1_8_1/01_scope/) | [01_scope.html](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/01_scope/01_scope.html) |
| 2 Normative references | [02_normative_references/](_sources/opendrive/spec_v1_8_1/02_normative_references/) | (upstream) |
| 3 Terms and definitions | [03_terms_and_definitions/](_sources/opendrive/spec_v1_8_1/03_terms_and_definitions/) | (upstream) |
| 4 Abbreviations | [04_abbreviations/](_sources/opendrive/spec_v1_8_1/04_abbreviations/) | (upstream) |
| 5 Backward compatibility | [05_backward_compatibility/](_sources/opendrive/spec_v1_8_1/05_backward_compatibility/) | (upstream) |
| **6 General architecture** | [06_general_architecture/](_sources/opendrive/spec_v1_8_1/06_general_architecture/) — 5 files | Used in [§ 1](#1--architecture--data-model) |
| 7 Additional data | [07_additional_data/](_sources/opendrive/spec_v1_8_1/07_additional_data/) | Used in [§ 1.5](#15--user-extensibility--userdata-and-include) |
| **8 Coordinate systems** | [08_coordinate_systems/](_sources/opendrive/spec_v1_8_1/08_coordinate_systems/) — 5 files | Used in [§ 2](#2--coordinate-systems) |
| **9 Geometries** | [09_geometries/](_sources/opendrive/spec_v1_8_1/09_geometries/) — 7 files | Used in [§ 3](#3--geometry-primitives) |
| **10 Roads** | [10_roads/](_sources/opendrive/spec_v1_8_1/10_roads/) — 6 files | Used in [§ 4](#4--roads-chapter-10) |
| **11 Lanes** | [11_lanes/](_sources/opendrive/spec_v1_8_1/11_lanes/) — 9 files | Used in [§ 5](#5--lanes-chapter-11) |
| **12 Junctions** | [12_junctions/](_sources/opendrive/spec_v1_8_1/12_junctions/) — 14 files | Used in [§ 6](#6--junctions-chapter-12) |
| **13 Objects** | [13_objects/](_sources/opendrive/spec_v1_8_1/13_objects/) — 14 files | Used in [§ 7](#7--objects-chapter-13) |
| **14 Signals** | [14_signals/](_sources/opendrive/spec_v1_8_1/14_signals/) — 9 files | Used in [§ 8](#8--signals-chapter-14) |
| **15 Railroads** | [15_railroads/](_sources/opendrive/spec_v1_8_1/15_railroads/) — 4 files | Used in [§ 9](#9--railroads-chapter-15) |
| **16 Annexes** | [16_annexes/](_sources/opendrive/spec_v1_8_1/16_annexes/) — 6 files (incl. revision history v1.8.0) | Used in [§ 10](#10--annexes) |
| Bibliography + List of figures + List of tables | [bibliography.html](_sources/opendrive/spec_v1_8_1/bibliography.html), [loft/](_sources/opendrive/spec_v1_8_1/loft/) | (upstream) |

### 12.4.2 — Spec images (`spec_v1_8_1/_images/`)

144 spec diagrams across 16 subdirectories: `00_images_reused/`, `00_preface/`, `08_coordinate_systems/`, `09_geometry/`, `10_roads/`, `11_lanes/`, `12_junctions/`, `13_objects/`, `14_signals/`, `15_railroads/`, `Annex/`, `uml_class_diagrams/`. Each chapter section in this document references the relevant images by filename.

### 12.4.3 — Signal Reference (`signal_reference/`)

7 HTML pages + 104 sign images:

| Local mirror | Upstream URL |
|---|---|
| [signal_reference/00_preface/00_foreword.html](_sources/opendrive/signal_reference/00_preface/00_foreword.html), [00_introduction.html](_sources/opendrive/signal_reference/00_preface/00_introduction.html) | [signal-catalog/00_preface/](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Signal_reference/latest/signal-catalog/00_preface/00_introduction.html) |
| [signal_reference/01_road_signals/road_signals.html](_sources/opendrive/signal_reference/01_road_signals/road_signals.html) | [signal-catalog/01_road_signals/](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Signal_reference/latest/signal-catalog/01_road_signals/road_signals.html) |
| [signal_reference/02_tram_signals/tram_signals.html](_sources/opendrive/signal_reference/02_tram_signals/tram_signals.html) | [signal-catalog/02_tram_signals/](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Signal_reference/latest/signal-catalog/02_tram_signals/tram_signals.html) |
| [signal_reference/bibliography.html](_sources/opendrive/signal_reference/bibliography.html), [loft/](_sources/opendrive/signal_reference/loft/) | (upstream) |
| [signal_reference/_images/](_sources/opendrive/signal_reference/_images/) | 104 sign images: 8 preface examples + 28 traffic-light variants + 36 traffic-sign variants + 32 tram-signal variants |

### 12.4.4 — XSD schemas (`xsd/`)

7 schema files, mirrored from [asam-ev/qc-opendrive](https://github.com/asam-ev/qc-opendrive)'s `qc_opendrive/schema/1.8.1/` directory: `OpenDRIVE_Core.xsd`, `OpenDRIVE_Road.xsd`, `OpenDRIVE_Lane.xsd`, `OpenDRIVE_Junction.xsd`, `OpenDRIVE_Object.xsd`, `OpenDRIVE_Signal.xsd`, `OpenDRIVE_Railroad.xsd`. License: ASAM Standard License (free download with email registration; redistribution restrictions apply).

## 12.5 — External references (linked, not mirrored)

- [ASAM OpenDRIVE 1.8.1 Specification (full HTML)](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/index.html)
- [ASAM OpenDRIVE 1.9.0 Specification (latest)](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/latest/specification/index.html)
- [ASAM OpenDRIVE Signal Reference 1.0.0](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Signal_reference/latest/signal-catalog/00_preface/00_introduction.html)
- [ASAM Quality Checker for OpenDRIVE](https://github.com/asam-ev/qc-opendrive) — official validation toolchain
- [ASAM e.V.](https://www.asam.net/) — standardization organization
- [ASAM OpenCRG](https://www.asam.net/standards/detail/opencrg/) — sister standard for road-surface description
- [ASAM OpenSCENARIO](https://www.asam.net/standards/detail/openscenario/) — sister standard for dynamic scenarios on top of OpenDRIVE
- [VzKat.de](https://www.vzkat.de/) — German traffic-sign catalog
- [Manual on Uniform Traffic Control Devices (US MUTCD)](https://mutcd.fhwa.dot.gov/) — US traffic-sign catalog
- [PROJ](https://proj.org/) — coordinate-projection library used by `<geoReference>`
- [EPSG.io](https://epsg.io/) — spatial reference system database




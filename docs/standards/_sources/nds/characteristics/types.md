# Characteristics Types

This package defines the types that are used by characteristics attributes.

## Dependencies

​```zserio
package nds.characteristics.types;

import nds.core.types.*;
import nds.core.location.*;
import nds.core.attributemap.*;
import nds.core.properties.*;
import nds.road.reference.types.*;
import nds.lane.reference.types.*;
​```

## Superelevation Class

The superelevation class describes the average superelevation over all lanes in the same travel direction. These classes are based on the elevation angle towards the curb and towards the middle of the road.

Superelevation can be used to predict useful driving speeds in curves.

The superelevation class does not describe the superelevation of individual lanes. The superelevation of individual lanes is calculated from the geometry of the lane borders, if they are available.

### Rules

#### `characteristics-27tfrn` — Superelevation Class for Single Lanes
Superelevation for single lanes shall not be stored using `SuperElevationClass`. If lane border geometries are available, then superelevation of individual lanes shall be calculated from these geometries.

### Enumeration SuperElevationClass

​```zserio
/** Average superelevation over all lanes in the same travel direction. */
enum uint8 SuperElevationClass
{
    /** The road is flat or almost flat. Superelevation is between 4 degrees towards the curb and 4 degrees towards the middle of the road. */
    FLAT = 0,

    /** Superelevation is more than 4 degrees towards the curb and less than or equal to 6 degrees towards the middle of the road. */
    MORE_THAN_4_TOWARDS_CURB = 1,

    /** Superelevation is more than 6 degrees towards the curb and less than or equal to 8 degrees towards the middle of the road. */
    MORE_THAN_6_TOWARDS_CURB = 2,

    /** Superelevation is more than 8 degrees towards the curb. */
    MORE_THAN_8_TOWARDS_CURB = 3,

    /** Superelevation is more than 4 degrees towards the middle of the road and less than or equal to 6 degrees towards the curb. */
    MORE_THAN_4_TOWARDS_MIDDLE = 4,

    /** Superelevation is more than 6 degrees towards the middle of the road and less than or equal to 8 degrees towards the curb. */
    MORE_THAN_6_TOWARDS_MIDDLE = 5,

    /** Superelevation is more than 8 degrees towards the middle of the road. */
    MORE_THAN_8_TOWARDS_MIDDLE = 6
};
​```

## Road Median

A road median is the area between two parallel lanes or roads if there is no solid barrier between the lanes or roads. The two lanes or roads can have the same travel direction or opposite travel directions.

The digitization direction determines on which side of the road or lane the road median is located. If the attribute is assigned in digitization direction, then the road median is located on the right side of the road or lane. Likewise, if the attribute is assigned against digitization direction, then the road median is located on the left side of the road or lane.

### Structure RoadMedian

​```zserio
/** Area between two roads or lanes if there is no solid barrier. */
struct RoadMedian
{
    /** Width of the road median in decimeters. */
    varuint16 width;

    /** Shape of the road median. */
    RoadMedianShape shape;

    /** Surface of the road median. */
    RoadMedianSurface surface;
};
​```

### Enumeration RoadMedianShape

​```zserio
/** Shape of the road median. */
enum uint8 RoadMedianShape
{
    /** Road median is on one level. */
    FLAT = 0,

    /** Road median contains a berm, for example, a raised bank, terrace, or ridge. */
    BERM = 1,

    /** Road median contains a ditch. */
    DITCH = 2
};
​```

### Enumeration RoadMedianSurface

​```zserio
/** Surface of the road median. */
enum uint8 RoadMedianSurface
{
    /** Surface of the road median is paved. */
    PAVED = 0,

    /** Surface of the road median is not paved. */
    UNPAVED = 1
};
​```

## Multi-digitized Road

If a road has two sides that are separated by a physical divider, it can be digitized as two separate roads. NDS.Live provides the road character `MULTI_DIGITIZED` and `MULTI_DIGITIZED_ROAD_REFERENCE` to flag roads that are multi-digitized and belong together.

All roads that are part of a multi-digitized road are assigned the road character type `MULTI_DIGITIZED` in the `ROAD_TYPE` attribute.

To indicate that two separately digitized roads belong to the same multi-digitized road, the attribute `MULTI_DIGITIZED_ROAD_REFERENCE` can be used as follows:

- At the start or end of a multi-digitized road, `MULTI_DIGITIZED_ROAD_REFERENCE` is assigned to the separately digitized road that is incoming to the corresponding intersection. The multi-digitized road reference points to the counterpart road that is outgoing from the same intersection.
- At complex intersections, `MULTI_DIGITIZED_ROAD_REFERENCE` is assigned to the incoming roads only. The multi-digitized road reference points to the outgoing counterpart of an incoming road, where the counterpart is the road in the opposite travel direction. Outgoing roads do not require references to other parts of a multi-digitized road because they are no starting point of guidance announcements.

The counterpart reference in the multi-digitized road reference is either a direct reference to a road in the same tile or an indirect reference to a road in another tile, using a road location geometry.

### Rules

#### `characteristics-8xrqb5-I` — Multi-digitized Counterpart in Another Tile
If the counterpart of a multi-digitized road is located in another tile, then the indirect reference shall be used, that is, `MultiDigitizedRoadReference.isDirectReference` shall be set to `false`.

### Structure MultiDigitizedRoadReference

​```zserio
/** References the counterpart of a road if two separately digitized roads belong to the same multi-digitized road. */
struct MultiDigitizedRoadReference
{
    /** Indicates if the reference is direct using an ID or indirect, for example, to another tile. */
    bool isDirectReference;

    /** Direct reference to the multi-digitized counterpart in the same tile. */
    RoadReference counterpartReference if isDirectReference;

    /** Indirect reference to the multi-digitized counterpart in an adjacent tile. */
    RoadReferenceIndirect counterpartReferenceIndirect if !isDirectReference;
};
​```

## Multi-digitized Roads Represented as Lane Groups

A multi-digitized road can be represented as lane groups.

NDS.Live provides the attributes `MULTI_DIGITIZED` and `MULTI_DIGITIZED_LANE_GROUP_REFERENCE` to indicate that lane groups representing a multi-digitized road belong together. The main use case is to prevent applications from accidentally making U-turns onto the same road.

All lanes that are part of a lane group representing a multi-digitized road are assigned the road type `MULTI_DIGITIZED` in the lane range attribute `LANE_TYPE`.

The attribute `MULTI_DIGITIZED_LANE_GROUP_REFERENCE` can be used to indicate that lane groups and their counterparts belong to the same multi-digitized road. The multi-digitized lane group reference points to the corresponding counterpart lane group. The attribute is assigned to road lane groups of a multi-digitized road that are directly connected to intersection lane groups, artificial intersection lane groups, fork lane groups, or border lane groups.

The attribute `MULTI_DIGITIZED_LANE_GROUP_REFERENCE` can be assigned to road lane groups that are connected to one of the following:

- Intersection lane groups or artificial intersection lane groups.
- Fork lane groups: If an intersection has a bypass road, the road lane group of the multi-digitized road is connected to a fork lane group.
- Border lane groups: If an intersection is located on the tile border, there is a border lane group between the intersection lane group and the road lane group.

The counterpart reference in the multi-digitized lane group reference is either a direct reference to a lane group in the same tile or an indirect reference to a lane group in another tile, using a road location geometry.

### Rules

#### `characteristics-cnvn2x-I` — Multi-digitized Counterpart of a Lane Group in Another Tile
If the counterpart of a multi-digitized road that is represented by lane groups is located in another tile, then the indirect reference shall be used, that is, `MultiDigitizedLaneGroupReference.isDirectReference` shall be set to `false`.

### Structure MultiDigitizedLaneGroupReference

​```zserio
/** References the counterpart of a lane group if two separately digitized lane groups belong to the same multi-digitized road. */
struct MultiDigitizedLaneGroupReference
{
    /** Indicates if the reference is direct using an ID or indirect, for example, to another tile. */
    bool isDirectReference;

    /** Direct reference to the multi-digitized counterpart in the same tile. */
    LaneGroupId counterpartReference if isDirectReference;

    /** Indirect reference to the multi-digitized counterpart in an adjacent tile. */
    LaneGroupReferenceIndirect counterpartReferenceIndirect if !isDirectReference;
};
​```

## Simple Lane Information

For use cases where the lane model from the Lane module is too detailed, simplified information can be attached to a road.

If the number of lanes is assigned with a directed reference, only the number of lanes in the described direction is stored. If the number of lanes is assigned with an undirected reference, the total number of lanes is stored without indicating how many of them go in which direction.

### Subtype NumLanes

​```zserio
/** Number of drivable lanes on a road. */
subtype varuint16 NumLanes;
​```

## Complex Intersection Type

A complex intersection is composed of multiple roads or lane groups that are handled as one real-world intersection.

All roads or lane groups that belong to the same complex intersection have assigned the road characteristic `COMPLEX_INTERSECTION`. Details about the type of complex intersection can be provided using the road or lane attribute `COMPLEX_INTERSECTION_TYPE`.

In between two complex intersections there usually is at least one road or lane group that does not have the complex intersection road character assigned. This way an application can determine all roads or lane groups that belong to a complex intersection by following the topology up to the first road or lane group that does not have the complex intersection road character assigned.

The following intersection types exist:

- **Standard complex intersection:** A complex intersection between multi-digitized roads as well as a roundabout with multi-digitized roads. Parts of the incoming and outgoing roads are marked as part of the standard complex intersection using validity ranges.
- **Controlled-access intersection:** An interchange that uses grade separation to enable changing between motorways.
- **Combined intersection:** A complex intersection between a motorway and a highway where parts are marked as a controlled-access intersection and other parts are marked as a combined intersection.

A complex intersection that contains parts marked as combined intersection can be used to provide guidance on different levels of detail. For example, an application can use `CONTROLLED_ACCESS_INTERSECTION` on the motorway to provide a single guidance advice across the whole intersection in a guidance overview. Each combined intersection is part of the controlled-access intersection and additionally forms a separate standard complex intersection. The application can provide detailed guidance advice when driving through the separate complex intersection on the highway.

### Enumeration ComplexIntersectionType

​```zserio
/** Complex intersection type. */
enum bit:2 ComplexIntersectionType
{
    /** Standard complex intersection. */
    STANDARD_INTERSECTION,

    /** Controlled-access intersection. */
    CONTROLLED_ACCESS_INTERSECTION,

    /** Complex intersection is both, a standard complex intersection and a controlled-access intersection. */
    COMBINED_INTERSECTION
};
​```

## Road Location Assignment to Roads and Lanes

Road locations can be assigned to roads or lanes using the location ID and indicating whether the road location has the same digitization direction as the road or lane group that it is assigned to. Additionally, it is indicated whether the validity range of the attribute matches the complete road location geometry or only a part of this road location.

The value of `sameDirectionAsSource` is set depending on the digitization direction of the road location and the digitization direction of the feature that the `ROAD_LOCATION_ID` attribute is assigned to:

- **Road location is assigned to a road feature:** If `sameDirectionAsSource` is set to `true`, then the digitization direction of the road location is equal to the digitization direction of the road.
- **Road location is assigned to a complete road lane group or artificial road lane group**, that is, `LaneGroupRangeValidity.completeGroup` is set to `true`: If `sameDirectionAsSource` is set to `true`, then the digitization direction of the road location is equal to the digitization direction of the lane group.
- **Road location is assigned to a part of a road lane group, artificial road lane group, intersection lane group, or artificial intersection lane group**, that is, `LaneGroupRangeValidity.completeGroup` is set to `false`: If `sameDirectionAsSource` is set to `true`, then the digitization direction of the road location is equal to the digitization direction of the lanes defined by the lane group range validity. If the lanes have different digitization directions, multiple `ROAD_LOCATION_ID` attributes are required.
- **Road location is assigned to a complete intersection lane group or artificial intersection lane group and the road location does not include information about the individual lanes inside the intersection**, that is, `LaneGroupRangeValidity.completeGroup` is set to `true`: `sameDirectionAsSource` has no meaning and should always be set to `true`. `startOnLocation` and `endOnLocation` still need to be set to indicate which part of the road location corresponds to the intersection. Note that in this case, there might be overlapping road locations in the intersection lane group.

If a road location spans multiple roads or lane groups, multiple `ROAD_LOCATION_ID` attributes with the same road location ID are assigned, one per feature. In all attributes, `completeLocation` is set to `false`. The value of `sameDirectionAsSource` can differ, depending on the digitization directions of the relevant features.

**Examples:**

- **Example 1: Road Location Assigned to Road** — A road location that is assigned to a complete road. The value of `sameDirectionAsSource` is set to `true` because the road location is digitized in the same direction as the road.
- **Example 2: Road Location Assigned to Lane Group** — A road location that is assigned to a lane group. Because the road location is assigned to all lanes of road lane group 1, `completeGroup` is set to `true`. Therefore, the digitization direction of the lane group is relevant for setting `sameDirectionAsSource`. Because the road location has the same extent as the lane group, `completeLocation` is set to `true` and the lane group range type is set to `COMPLETE`.
- **Example 3: Road Location Assigned to Individual Lanes** — One road location geometry that is used to assign `ROAD_LOCATION_ID` attributes to two different ranges on different lanes of the same road lane group. Both attributes reference the same road location ID but have different values of `sameDirectionAsSource` because they are digitized in opposing direction. `completeLocation` is set to `false` so that the start and end positions on the road locations can be matched to the percentage ranges in the lane group range validity.
- **Example 4: Road Location Spanning Two Lane Groups** — A road location geometry that extends over two road lane groups with opposing digitization directions. Each road lane group has assigned a `ROAD_LOCATION_ID` attribute with the same road location ID but different values of `sameDirectionAsSource`. `completeLocation` is set to `false` because for each attribute a start and end location is required to match it to the start and end of the corresponding lane group.

### Rules

#### `characteristics-mrbzk6` — Digitization Directions and Road Location Attributes
If the digitization direction of the road location geometry matches the digitization direction of the road, lane group, or lanes that the `ROAD_LOCATION_ID` attribute applies to, then `RoadLocationAssignment.sameDirectionAsSource` shall be set to `true`. If the digitization directions differ, then `RoadLocationAssignment.sameDirectionAsSource` shall be set to `false`.

### Structure RoadLocationAssignment

​```zserio
/** Assignment of a road location to roads and lanes. */
struct RoadLocationAssignment
{
    /** Identifier of the road location. */
    RoadLocationId locationId;

    /** Indicates if the road location geometry has the same digitization direction as the feature that the attribute is assigned to. */
    bool sameDirectionAsSource;

    /**
     * Set to `true` if the road location geometry corresponds to the validity range of the corresponding attribute.
     * If only a part of the road location is referenced by the attribute, then start and end on the road location
     * geometry have to be provided.
     */
    bool completeLocation;

    /** Position where the validity range of the attribute starts on the road location. */
    LengthCentimeters startOnLocation if !completeLocation;

    /** Position where the validity range of the attribute ends on the road location. */
    LengthCentimeters endOnLocation if !completeLocation : endOnLocation >= startOnLocation;
};
​```

## Toll

To route through toll roads and inform drivers about toll cost and payment methods, the following toll information can be modeled:

- Indicate at road, lane, or display line level that toll payment is required, including available payment methods, see Toll Roads.
- Provide details about toll stations, including the physical layout and payment information, see Toll Stations.
- Provide toll cost information for possible paths between different toll stations, see Toll Costs.

### Toll Roads

To indicate that toll applies to a road, lane, or display line, a combination of range attributes with attribute properties and conditions is used:

- The `ROAD_TYPE` range attribute set to the road character `TOLL_ROAD` indicates that toll applies.
- The `PROHIBITED_PASSAGE` range attribute plus condition `AUTHORIZATION` with value `FEE_PAID` and `isInclusive = false` is assigned to model the legal restriction.
- Optional: The `TOLL_PAYMENT` attribute property from the Core module provides information about the available payment methods and toll collection providers.

The validity range of the `ROAD_TYPE` attribute is sufficient to model the start and end of the toll range. If physical toll stations are available and details need to be modeled, they can be modeled in addition.

### Toll Stations

Toll station details can be modeled as attributes on roads, lanes, or display lines.

The `STATION` attribute is assigned to the position where the toll station is located. On lane level, this indicates the position of an individual toll booth. Attribute properties from the Core module or the Characteristics module are used to provide detailed information about the available toll payment types and to indicate whether vehicles have to stop at the toll station or toll booth.

In detail, the following attributes and attribute properties are available for toll stations:

- The `ROAD_TYPE` range attribute set to the road character `STATION_PLAZA` indicates the spatial extent of a toll station including the widened areas before or after that station where lanes are often not delineated.
- The `STATION` attribute set to `TOLL_STATION` is assigned to the position where the toll is processed, for example, the toll booth or gantry with video cameras. Optionally, the attribute can be combined with the following attribute properties to provide details:
  - `TOLL_PAYMENT` provides details about the available payment methods, at road level for the complete station and at lane level for each booth individually.
  - `STATION_STOP_TYPE` indicates whether a vehicle needs to stop at a toll booth or is only required to slow down.
  - `STATION_TOLL_BOOTHS` indicates the number of toll booths at a toll station.
  - `STATION_TOLL_TICKET_HANDLING` indicates whether drivers can obtain, pay, or validate a ticket at the station.
  - `STATION_TOLL_DETAILS` provides information about the corresponding toll system, that is, whether the toll amount is a fixed fee or based on the distance traveled on the toll road and whether toll is collected using physical toll booths, an ETC system, or based on GPS.
- Optionally, the `STATION_PLAZA_TYPE` range attribute provides details about the physical layout of a station, that is, the station's processing area or the adjacent widened areas, and whether these areas serve as entry or exit of the toll station, or as both.

### Enumeration StationaryObjectType

​```zserio
/** Stationary object on a lane, for example, a military checkpoint or a toll station. */
enum uint8 StationaryObjectType
{
    /** Official checkpoint, for example, by police, military, or local administration. */
    CHECKPOINT = 0,

    /** Toll station. */
    TOLL_STATION = 1,

    /** Porter, for example, at the entrance of a guarded area. */
    PORTER = 2
};
​```

### Enumeration StationPlazaType

​```zserio
/**
 * Type of a station plaza. Allows to differentiate the different functions of areas within a station plaza,
 * that is, the widened areas before and after the station where cross traffic is expected and the station's
 * processing area where traffic runs along separated lanes, for example, at toll booths or border checkpoints.
 */
enum uint8 StationPlazaType
{
    /** Widened area is used as entry and exit of a station. Traffic flows in both directions. */
    ENTRY_AND_EXIT = 0,

    /** Widened area is used as entry of a station. */
    ENTRY = 1,

    /** Widened area is used as exit of a station. */
    EXIT = 2,

    /** Processing area of a station, for example, toll booth or border checkpoint. */
    PROCESSING = 3
};
​```

### Subtype StationTemporary

​```zserio
/** Indicates that a station is only temporarily in operation. */
subtype Flag StationTemporary;
​```

### Subtype StationTollBooths

​```zserio
/** Number of toll booths at a toll station. */
subtype uint8 StationTollBooths;
​```

### Toll Costs

Toll costs are provided using the toll cost table. The toll cost table is stored in a separate layer and uses globally unique toll station IDs to reference the toll stations. The toll cost table contains entries for pairs of toll stations, that is, the toll between a from-station and a to-station. For each entry, the toll cost table includes the toll cost details and the conditions under which the toll applies.

The toll cost can be different based on the path that is used to get from the from-station to the to-station. Via-stations can be included to provide different toll costs for the different paths. Toll cost can also be independent of the path if a toll station charges a fixed fee that does not depend on the distance traveled on the toll road.

When toll cost tables are provided using tiles, they only include from-stations that are located within the same tile as the toll cost table itself. To-stations can be located in other tiles. If the toll cost table is provided using a global smart layer object, it can include from-stations and to-stations from a larger area.

#### Rules

##### `characteristics-mphr54` — From-Station and To-Station in Multiple Toll Cost Paths
For each entry in the `TollCostTable` that includes via-stations, the first and the last entry of the `viaTollStations` list shall not refer to the toll station IDs that are used in `fromTollStation` and `toTollStation`. The toll station IDs of `fromTollStation` and `toTollStation` are only allowed as intermediate entries in the `viaTollStations` list.

#### Structure TollCostTable

​```zserio
/** Toll cost table. */
struct TollCostTable
{
    /** Provider of the toll cost table. */
    string provider;

    /** List of toll cost entries. */
    TollCostTableEntry entries[];
};
​```

#### Structure TollCostTableEntry

​```zserio
/** Toll cost between from-station and to-station. */
struct TollCostTableEntry
{
    /** From-station, start of toll cost path. */
    TollStationId fromTollStation;

    /** To-station, end of toll cost path. Refers to the same toll station ID as `fromTollStation` if the toll fee is fixed and independent of the path. */
    TollStationId toTollStation;

    /** Via-stations. Can be used if there are multiple paths between from-station and to-station that have different toll costs. */
    optional TollStationId viaTollStations[];

    /** Toll cost details. */
    TollCostDetails tollCostDetails;
};
​```

#### Structure TollCostDetails

​```zserio
/** Toll cost details including conditions and payment method. */
struct TollCostDetails
{
    /** Toll cost. Monetary amount using currency. */
    TollCost cost;

    /** List of conditions for the toll cost, for example, vehicle types. */
    optional ConditionList conditions;

    /** Payment type. Can be used if different toll costs apply for different payment methods. */
    optional TollPaymentMethod paymentMethod;
};
​```

#### Subtype TollStationId

​```zserio
/** Global source ID of a toll station. */
subtype GlobalSourceId TollStationId;
​```

#### Structure TollStationDetails

​```zserio
/** Detailed information about a toll station. */
struct TollStationDetails
{
    /** Type of toll system that is used at the toll station. */
    TollSystemType tollSystem;

    /** Type of toll gate that is available at the toll station. */
    TollGateType tollGateType;
};
​```

#### Enumeration TollSystemType

​```zserio
/** Type of toll system that is used at a toll station. */
enum bit:2 TollSystemType
{
    /** A fixed fee must be paid to use the road. */
    FIXED_FEE,

    /** Toll is calculated based on the distance traveled. */
    DISTANCE_BASED
};
​```

#### Enumeration TollGateType

​```zserio
/** Type of toll gate that is available at a toll station. */
enum bit:6 TollGateType
{
    /** Toll plaza. May include multiple toll booths with barriers and overhead gantries. */
    TOLL_PLAZA,

    /** Toll station is an overhead gantry for electronic toll collection only. */
    OVERHEAD_ETC_ONLY,

    /** Toll is collected based on GPS data. */
    GPS_BASED,

    /** Toll station is purely virtual, there is no physical toll gate. */
    VIRTUAL_GATE
};
​```

#### Structure TollPayment

​```zserio
/** DEPRECATED. Payment that can be made at a toll station. Applies to a single toll booth if assigned to a lane. */
struct TollPayment
{
    /** Type of payment that is accepted at the toll station or toll booth. */
    TollPaymentType type;

    /** Accepted payment providers for the type of payment, for example, a list of accepted credit cards or subscriptions. */
    optional TollPaymentProvider provider[];
};
​```

#### Enumeration TollPaymentType

​```zserio
/** DEPRECATED. Available types of payment for toll stations. */
enum varuint16 TollPaymentType
{
    /**
     * Payment types can change based on dynamic information, for example, to avoid long waiting times in front of
     * particular toll lanes. The actual payment type is shown on a variable sign similar to dynamic speed limits.
     */
    VARIABLE,

    /** Cash can be used including coins and bills. */
    CASH_COINS_AND_BILLS,

    /** Cash can be used, but bills only, for example, a 10 Euro bill. */
    CASH_BILLS_ONLY,

    /** Cash can be used, but coins only, for example, 20 Cents. */
    CASH_COINS_ONLY,

    /** Cash can be used, but the exact amount has to be provided. */
    CASH_EXACT_CHANGE,

    /** Credit cards are accepted. */
    CREDIT_CARD,

    /** Debit cards are accepted. */
    DEBIT_CARD,

    /** Travel cards are accepted. */
    TRAVEL_CARD,

    /** Electronic toll collect either via camera or via transponder. */
    ETC,

    /** Electronic toll collect via transponder. */
    ETC_TRANSPONDER,

    /** Electronic toll collect via camera. */
    ETC_VIDEO_CAMERA,

    /** Toll is collected based on subscription, for example, with an electronic purse. */
    SUBSCRIPTION
};
​```

#### Subtype TollPaymentProvider

​```zserio
/** DEPRECATED. Name or description of the toll payment provider. */
subtype string TollPaymentProvider;
​```

### Enumeration StationStopType

​```zserio
/** Detailed information about the stop type for stations. */
enum bit:4 StationStopType
{
    /** Station can be passed with normal speed. No need to slow down or stop. */
    NO_STOP,

    /** Vehicles are required to slow down at the station. */
    SLOW_DOWN,

    /** Vehicles have to stop, for example, at a barrier. */
    STOP
};
​```

### Enumeration TollTicketHandling

​```zserio
/** Defines the type of ticket handling at a toll station. */
enum bit:4 TollTicketHandling
{
    /** Ticket is obtained at this toll station, for example, pulled from a machine. Transaction at this toll station does not include payment. */
    OBTAIN_TICKET,

    /** Ticket is paid at this toll station, for example, at the last toll station in a distance-based toll scenario. */
    PAY_TICKET,

    /** Ticket is validated at this toll station, for example, by stamping. Transaction at this toll station does not include payment. */
    VALIDATE_TICKET
};
​```

## Divider Type

A divider is an object next to a road or lane that vehicles cannot cross because of its physical properties or because they are legally not allowed to. For example, an application can use the divider type information to decide in an emergency whether an evasion maneuver is possible.

The `DIVIDER_TYPE` attribute can be used to model dividers on the sides of a road only, including dividers between the travel directions of multi-digitized roads.

At road level, a divider is located on the side of the road that corresponds to the direction of the road reference:

- `IN_POSITIVE_DIRECTION`: The divider is located to the right of the road in digitization direction.
- `IN_NEGATIVE_DIRECTION`: The divider is located to the left of the road in digitization direction.
- Undirected or set to `IN_BOTH_DIRECTIONS`: There are equal dividers on both sides of the road.

At lane level, the `DIVIDER_TYPE` attribute can be used to model dividers on the outsides of road lane groups or artificial road lane groups only. Dividers between the lanes of a lane group are exclusively modeled using lane boundaries. The following lane group range validity settings are used for the `DIVIDER_TYPE` attribute:

- `completeGroup` is always set to `false`.
- Individual ranges can be defined for the rightmost lane and the leftmost lane, that is, the first and/or the last entry in the lanes list. `LaneValidityType.NONE` is used for all other lanes.
- The direction value of the first and/or last lane depends on the digitization direction of the corresponding lane center line geometry:
  - `IN_POSITIVE_DIRECTION`: The divider is located to the right of the lane in digitization direction.
  - `IN_NEGATIVE_DIRECTION`: The divider is located to the left of the lane in digitization direction.

For roads and artificial road lane groups, there is also a `MIDDLE_DIVIDER_TYPE` attribute, which indicates that there is a divider between the travel directions of a bidirectional road or lane group. At lane group level, the middle divider cannot be a physical divider.

### Enumeration DividerType

​```zserio
/** Type of divider next to a road or between travel directions of a road. */
enum uint8 DividerType
{
    /** Any kind of physical barrier that prevents a vehicle from crossing the divider. */
    HAS_DIVIDER = 0,

    /** A divider exists, but it is unknown whether it can be crossed physically. */
    UNKNOWN_DIVIDER_TYPE = 1,

    /** Legal divider that can be crossed physically, for example, by emergency vehicles. */
    LEGAL_DIVIDER = 2
};
​```

## Stop Lines and Waiting Lines

Stop lines and waiting lines are transverse markings on a road surface that indicate where an immediate action is required by the operator of a vehicle in compliance with a traffic signal, sign, or similar.

Stop lines indicate at which position a vehicle is required to stop, for example, in front of a traffic light. Stop lines are usually accompanied by stop signs or traffic lights.

Waiting lines indicate a position where vehicles are required to slow down and give way to other traffic. Waiting lines are also called yield lines or give-way lines. Waiting lines are often accompanied by yield signs.

Depending on local regulations, different rules apply how to act at stop lines and waiting lines. Also, the lines can have different shapes, widths, or colors. For example, waiting lines are painted using a shark's teeth pattern in some countries or as double dashed lines in others.

### Subtype StopLine

​```zserio
/** Indicates the existence of a stop line. */
subtype Flag StopLine;
​```

### Subtype WaitingLine

​```zserio
/** Indicates the existence of a waiting line. */
subtype Flag WaitingLine;
​```

## Lane Width State

The lane width state is an indicator for the vehicle that the available width of the lane could be different from the normal lane width:

- If set to `NOT_FULLY_FORMED`, the lane is narrower than the normal lane width because the lane merges into another lane or splits from another lane.
- If set to `OVERLAP_RIGHT`, `OVERLAP_LEFT`, or `OVERLAP_BOTH`, the lane has the normal lane width, but overlaps with one or two other lanes of a different type. The overlap refers to the digitization direction of the lane. For example, `OVERLAP_RIGHT` means that the lane overlaps in positive digitization direction with the adjacent lane on the right. The width of the lane types usually varies, for example, a normal lane can partially overlap with a bicycle suggestion lane, which is narrower than the normal lane. Overlapping lanes are classified as fully formed as long as they do not split or merge with other lanes.

### Enumeration LaneWidthState

​```zserio
/** Lane width state indicating that the available width can differ from the normal lane width. */
enum uint8 LaneWidthState
{
    /** The lane is not fully formed, for example, it is still forming or it is merging. */
    NOT_FULLY_FORMED,

    /** The lane is fully formed but overlaps with the adjacent lane on the right in digitization direction of the lane. */
    OVERLAP_RIGHT,

    /** The lane is fully formed but overlaps with the adjacent lane on the left in digitization direction of the lane. */
    OVERLAP_LEFT,

    /** The lane is fully formed but overlaps with the adjacent lane on the left and the adjacent lane on the right in digitization direction of the lane. */
    OVERLAP_BOTH
};
​```

## Feature Confidence

The feature confidence describes the confidence in the trustworthiness of a feature. This includes, but is not restricted to, confidence in the existence of the feature, confidence in the accuracy of the feature's geometry, or confidence in the correct values of a feature's properties. These types of confidence may all be included in one value.

Attribute properties can describe the confidence in more detail. If a more detailed property is assigned to the attribute, then the attribute's value is valid only for the values set in the property.

For example, if the confidence in the trustworthiness of a lane group's boundary types and geometries is lower than the confidence in the general trustworthiness of a lane group, then two feature confidence attributes are required. The first attribute describes the general trustworthiness of the lane group:

- `FEATURE_CONFIDENCE = 80` (attribute)

The second attribute describes the confidence in the trustworthiness of the lane group's boundary geometries and types which is expressed with an additional attribute property:

- `FEATURE_CONFIDENCE = 50` (attribute)
- `LANE_GROUP_CONFIDENCE_DETAILS` (property):
  - `LaneGroupConfidenceDetails.BOUNDARY_TYPES`
  - `LaneGroupConfidenceDetails.BOUNDARY_GEOMETRIES`

### Subtype FeatureConfidence

​```zserio
/**
 * Describes the confidence in the trustworthiness of a feature. This includes, for example, confidence in the
 * existence of the feature, confidence in the accuracy of the feature's geometry, or confidence in the correct
 * values of a feature's properties.
 */
subtype uint8 FeatureConfidence;
​```

### Bitmask LaneGroupConfidenceDetails

​```zserio
/** Detailed information on the trustworthiness of a lane group's properties. */
bitmask varuint32 LaneGroupConfidenceDetails
{
    /** Confidence in the trustworthiness of the lane group's boundary types. */
    BOUNDARY_TYPES,

    /** Confidence in the trustworthiness of the lane group's boundary geometries. */
    BOUNDARY_GEOMETRIES,

    /** Confidence in the trustworthiness of the lane group's centerline geometries. */
    CENTER_LINE_GEOMETRIES,

    /** Confidence in the trustworthiness of the lane group's lane lengths. */
    LANE_LENGTHS,

    /** Confidence in the trustworthiness of the lane group's lane relations. */
    LANE_RELATIONS,

    /** Confidence in the trustworthiness of the lane group's lane connectivities, that is general split/merge and termination situations. */
    LANE_CONNECTIVITY,

    /** Confidence in the trustworthiness of the lane group's lane traversability information. */
    LANE_TRAVERSABILITY,

    /** Confidence in the trustworthiness of the lane group's split/merge priorities. */
    LANE_SPLIT_MERGE_PRIORITIES
};
​```

## Road Profile and Surface Characteristics

Road profile and surface characteristics describe the physical state of the road surface as derived from vehicle fleet sensor data. The information is used by ADAS functions that rely on predictive data, for example, to reduce speed before a speed bump.

The surface is described using a combination of attributes and attribute properties that describe the following:

- **Surface anomalies**, that is, classified types representing localized irregularities on the road surface such as speed bumps or potholes. Dedicated attribute properties can be used to provide additional details about the physical properties of a surface anomaly, such as the length and height. Other attribute properties specify how a vehicle is impacted by an anomaly, for example, which side of the vehicle is affected and what the intensity of the expected impact will be.
- **Surface waviness**, that is, the longitudinal unevenness or periodic undulation of the road surface.
- **Surface roughness class**, which provides a semantic classification of the overall quality of the road surface profile.

### Rules

#### `characteristics-v8kn3d` — Directional Assignment of Surface Anomalies
The `SURFACE_ANOMALY` attribute shall always be assigned in positive or negative direction to a feature, never undirected or in both directions.

### Enumeration SurfaceAnomalyType

​```zserio
/**
 * Type of surface anomaly on a road or lane. Surface anomalies are localized irregularities on the road surface
 * that can affect vehicle dynamics and comfort. The length of a surface anomaly is encoded in the validity range
 * of the attribute.
 */
enum uint8 SurfaceAnomalyType
{
    /** A raised irregularity of the road surface, for example, a bump or raised asphalt. */
    PROTRUSION,

    /** A depression in the road surface, for example, a pothole or a dip. */
    DEPRESSION,

    /** An upward level change in the road surface, that is, a transition from a lower to a higher surface level. */
    STEP_UP,

    /** A downward level change in the road surface, that is, a transition from a higher to a lower surface level. */
    STEP_DOWN,

    /** An anomaly of the road surface with a high risk that the chassis of a passenger car makes contact with the ground. */
    GROUND_CONTACT_RISK,

    /** An anomaly of the road surface that has a short, sharp impact on vehicle. Fallback category in case the type of anomaly is unknown or not covered by the other types. */
    IMPULSE
};
​```

### Subtype SurfaceAnomalyHeight

​```zserio
/** Height of a surface anomaly in centimeters. */
subtype HeightCentimeters SurfaceAnomalyHeight;
​```

### Subtype SurfaceAnomalyLength

​```zserio
/** Length of a surface anomaly in centimeters. */
subtype LengthCentimeters SurfaceAnomalyLength;
​```

### Enumeration AffectedVehicleSide

​```zserio
/** Side of the vehicle from the driver's perspective that is affected by passing over a surface anomaly. */
enum bit:2 AffectedVehicleSide
{
    /** The left side of the vehicle is affected. */
    LEFT,

    /** The right side of the vehicle is affected. */
    RIGHT,

    /** Both sides of the vehicle are affected. */
    BOTH_SIDES
};
​```

### Subtype SurfaceAnomalyIntensity

​```zserio
/** Intensity of the impact of a surface anomaly expressed as a value from 0 to 100. */
subtype uint8 SurfaceAnomalyIntensity;
​```

### Subtype SurfaceAnomalyCrossingProbability

​```zserio
/** Probability that a vehicle passes over a surface anomaly expressed as a value from 0 to 100. */
subtype uint8 SurfaceAnomalyCrossingProbability;
​```

### Enumeration SurfaceWaviness

​```zserio
/** Waviness of the road surface. Describes the degree of periodic undulations on the road surface. */
enum bit:2 SurfaceWaviness
{
    /** Low degree of road surface waviness. The road surface is visually and dynamically smooth with minimal long-wave undulation. Example: A newly paved road. */
    LOW,

    /** Normal degree of road surface waviness. The road surface has noticeable but moderate long-wave undulation. Example: Older asphalt with gradual settlement. */
    NORMAL,

    /** High degree of road surface waviness. The road surface has pronounced long-wavelength surface waves. Example: Long, repeating undulations on heavy-truck routes. */
    HIGH
};
​```

### Enumeration SurfaceRoughnessClass

​```zserio
/** Classification of the road surface quality based on ISO 8608:1995(E). Describes the overall quality of the road surface profile. */
enum bit:3 SurfaceRoughnessClass
{
    /** Very good road surface quality. */
    VERY_GOOD,

    /** Good road surface quality. */
    GOOD,

    /** Average road surface quality. */
    AVERAGE,

    /** Poor road surface quality. */
    POOR,

    /** Very poor road surface quality. */
    VERY_POOR
};
​```

## Other Types

### Enumeration PavementType

​```zserio
/** Pavement type of a road or lane. */
enum uint8 PavementType
{
    /** Pavement type is unknown. */
    UNKNOWN = 0x00,

    /** Sandy pavement. */
    SANDY = 0x01,

    /** Gravel pavement, such as crushed stones. */
    GRAVEL = 0x02,

    /** Cobblestone pavement. */
    COBBLESTONE = 0x03,

    /** Concrete pavement. */
    CONCRETE = 0x04,

    /** Asphalt pavement. */
    ASPHALT = 0x05,

    /** The road or lane is paved in some way, for example, with concrete or asphalt. */
    PAVED = 0x06,

    /** The road or lane is not paved, for example, it consists of sand or gravel. */
    UNPAVED = 0x07,

    /** The road or lane is paved, but in a poor condition, for example, with large holes. */
    POOR_CONDITION = 0x08,

    /** The road has any other type of pavement. */
    OTHER = 0x09
};
​```

### Enumeration FerryType

​```zserio
/** Type of ferry when a road or lane is part of a ferry connection. */
enum uint8 FerryType
{
    /** The ferry is operated by ship or hovercraft. */
    SHIP_OR_HOVERCRAFT = 0x00,

    /** A car shuttle train, not a ship. */
    TRAIN = 0x01,

    /** A transporter bridge operated by sky cable. */
    SKY_CABLE_RAIL = 0x02
};
​```

### Enumeration GradeType

​```zserio
/** Grade type. Describes whether a road or lane leads up or down or remains level. */
enum uint8 GradeType
{
    /** The road or lane leads up. */
    UP = 0,

    /** The road or lane remains level, its grade does not change. */
    LEVEL = 1,

    /** The road or lane leads down. */
    DOWN = 2
};
​```

### Enumeration RailwayCrossing

​```zserio
/** Railway crossing type. Describes whether a railway crossing is protected by gates. */
enum uint8 RailwayCrossing
{
    /** The railway crossing has gates. */
    RAILROAD_CROSSING_WITH_GATES = 1,

    /** The railway crossing has no gates. */
    RAILROAD_CROSSING_WITHOUT_GATES = 2,

    /** It is unknown whether the railway crossing has gates. */
    RAILROAD_CROSSING_UNKNOWN = 3
};
​```

### Enumeration TrafficCalming

​```zserio
/** Traffic calming type. Describes the type of vertical traffic calming measures, for example, speed bumps. */
enum uint8 TrafficCalming
{
    /** General traffic calming measure. */
    OTHER = 0,

    /** Traffic calming measure is a speed bump. */
    SPEED_BUMP = 1,

    /** Traffic calming measure is a speed hump. */
    SPEED_HUMP = 2,

    /** Traffic calming measure is a speed cushion. */
    SPEED_CUSHION = 3,

    /** Traffic calming measure is a speed table. */
    SPEED_TABLE = 4
};
​```

### Enumeration GnssReliability

​```zserio
/** Indicator of the reliability of the GNSS signal. */
enum bit:3 GnssReliability
{
    /** GNSS reliability is very bad. */
    VERY_BAD,

    /** GNSS reliability is bad. */
    BAD,

    /** GNSS reliability is medium. */
    MEDIUM,

    /** GNSS reliability is good. */
    GOOD,

    /** GNSS reliability is very good. */
    VERY_GOOD
};
​```

### Enumeration MobileNetworkCoverage

​```zserio
/** Indicator for the signal strength of a mobile network. */
enum bit:3 MobileNetworkCoverage
{
    /** No mobile network coverage. */
    NONE,

    /** Mobile network coverage is very bad. */
    VERY_BAD,

    /** Mobile network coverage is bad. */
    BAD,

    /** Mobile network coverage is medium. */
    MEDIUM,

    /** Mobile network coverage is good. */
    GOOD,

    /** Mobile network coverage is very good. */
    VERY_GOOD,

    /** Mobile network coverage is excellent. */
    EXCELLENT
};
​```

### Structure MobileCarrier

​```zserio
/** Information about a mobile network carrier. */
struct MobileCarrier
{
    /** MCC (mobile country code) of the mobile network carrier according to ITU Recommendation E.212. */
    string mcc;

    /** MNC (mobile network code) of the mobile network carrier according to ITU Recommendation E.212. */
    string mnc;

    /** Displayable name of the mobile network carrier. */
    optional string name;
};
​```

### Bitmask MobileCommunicationStandards

​```zserio
/** Supported mobile communication standards. */
bitmask varuint16 MobileCommunicationStandards
{
    /** 2G mobile communication standard. */
    GSM_2G,

    /** 3G mobile communication standard. */
    UMTS_3G,

    /** 4G mobile communication standard. */
    LTE_4G,

    /** 5G mobile communication standard. */
    NR_5G
};
​```

### Subtype MetricRoadWidth

​```zserio
/** Width of the road in centimeters. */
subtype WidthCentimeters MetricRoadWidth;
​```

### Subtype MetricLaneWidth

​```zserio
/** Width of the lane in centimeters. */
subtype WidthCentimeters MetricLaneWidth;
​```

### Constant NARROW_ROAD

​```zserio
/** Constant width for narrow roads, used if the exact value is not known. */
const MetricRoadWidth NARROW_ROAD = 0;
​```

### Subtype FrictionCoefficient

​```zserio
/**
 * Friction coefficient between the tires of the vehicle and the road surface. The type of tire can be specified
 * by grouping the `FRICTION` attribute with the condition `FREQUENTLY_USED_VEHICLE_TYPES`, for example, to
 * distinguish between truck and car tires.
 */
subtype float16 FrictionCoefficient;
​```

### Subtype PedestrianCrossing

​```zserio
/** Road or lane has pedestrian crossings. */
subtype Flag PedestrianCrossing;
​```

### Subtype MovableBridge

​```zserio
/** Indicates that parts of the road or lane are on a movable bridge. */
subtype Flag MovableBridge;
​```

### Subtype HasSidewalk

​```zserio
/** Indicates that there is a sidewalk adjacent to the road or lane. */
subtype Flag HasSidewalk;
​```

### Subtype CompleteCarpoolRoad

​```zserio
/** All lanes of the road are carpool lanes. */
subtype Flag CompleteCarpoolRoad;
​```

### Subtype PartialCarpoolRoad

​```zserio
/** Some lanes of the road are carpool lanes. */
subtype Flag PartialCarpoolRoad;
​```

### Subtype PartialCarpoolAndTollRoad

​```zserio
/** Some lane of the road are high-occupancy toll (HOT) lanes. */
subtype Flag PartialCarpoolAndTollRoad;
​```

### Subtype Stubble

​```zserio
/**
 * Road is a stubble road. Describes that the digital data for a road only contains the information that there is
 * a road without providing further details. This mostly happens when only major roads are digitized. Stubbles
 * are required for giving correct guidance in incomplete route networks.
 */
subtype Flag Stubble;
​```

### Subtype StartOrDestinationRoadOnly

​```zserio
/**
 * Indicates that the road is not suitable for through traffic. This can be due to road conditions or the areas
 * in which the roads are located. Examples are agricultural roads or dead-end streets. An application can use
 * these roads as the start point or end point of a route but must avoid them for through traffic.
 */
subtype Flag StartOrDestinationRoadOnly;
​```

### Subtype HasStreetLights

​```zserio
/** The road or lane is illuminated by street lights. */
subtype Flag HasStreetLights;
​```

### Subtype SharedRoadSurfaceWithPedestrians

​```zserio
/** The road or lane is shared with pedestrians. There is no sidewalk. */
subtype Flag SharedRoadSurfaceWithPedestrians;
​```

### Subtype InBusinessDistrict

​```zserio
/** The road or lane is located in a business district. */
subtype Flag InBusinessDistrict;
​```

### Enumeration IntersectionType

​```zserio
/** Detailed type information of an intersection. */
enum bit:4 IntersectionType
{
    /** Roundabout. */
    ROUNDABOUT,

    /** Mini roundabout. Special type of roundabout that has a fully traversable central island or no central island. */
    MINI_ROUNDABOUT,

    /**
     * Special traffic figure. Relates to constructions with an exit behavior that is similar to the exit behavior
     * of a roundabout. Special traffic figures can look like a closed circular, an elongated, or even a rectangular
     * construct of roads that are not perceived as a roundabout.
     */
    SPECIAL_TRAFFIC_FIGURE
};
​```

### Subtype RoadZLevel

​```zserio
/**
 * Relative z-level of a road or lane. The z-level defines the relative vertical ordering of roads or lanes at
 * the same position. Features with higher values are above features with lower values. Negative values indicate
 * features below the default ground level, for example, underpasses or tunnels.
 */
subtype int8 RoadZLevel;
​```
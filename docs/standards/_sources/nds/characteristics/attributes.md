# Characteristics Attributes

This package defines the attributes that are available in the characteristics layers.

## Dependencies

```zserio
package nds.characteristics.attributes;

import nds.core.types.*;
import nds.core.geometry.*;
import nds.characteristics.types.*;
```

## Characteristics Attributes for Roads

These attributes describe characteristics that correspond to points and ranges on a road, for example, stop lines or the width of the road.

The validities of multiple `ROAD_TYPE` attributes may overlap by using the road form `ANY`. This enables having road characteristics with different validities without splitting the road. The application is responsible for merging overlapping characteristics.

The following figure shows an example of a dual carriageway with a bridge. Some characteristics are valid for the complete length of the road. The `BRIDGE` characteristic is only valid for a small section of the road.

The following figure shows an example of a normal road. Some characteristics are valid for the complete length of the road. The characteristic `INSIDE_CITY_LIMITS` is only valid for a small section in the opposite travel direction because city limit signs are often placed in different locations for the two travel directions.

### Rules

#### `characteristics-29uc6h-I` — Usage of Middle Divider for Roads
The `MIDDLE_DIVIDER_TYPE` attribute shall only be used to indicate that a bidirectional road has a divider between its travel directions. For dividers on the outsides of a road, the `DIVIDER_TYPE` attribute shall be used instead.

#### `characteristics-2a3vk0-I` — Road Stubbles and Routing
Roads with the `STUBBLE` attribute shall not be used for routing.

#### `characteristics-02dxwj` — Overlapping of Road Types
For each road, verify that there is only one `ROAD_TYPE` attribute with `RoadType.form` set to a value other than `ANY` that applies to any given validity range in one direction on that road. Only attributes with `RoadType.form = ANY` may overlap with an attribute with `RoadType.form != ANY` in the same direction.

#### `characteristics-39uji8` — No Conditions for Road Type
The conditions list of an attribute map or attribute set map shall not have any entries for the `ROAD_TYPE` attribute.

### Enumeration `CharacsRoadPositionAttributeType`

```zserio
/** Characteristics that correspond to a point on a road. */
enum varuint16 CharacsRoadPositionAttributeType
{
    /** The road has a stop line. */
    STOP_LINE,

    /** The road has a waiting line. */
    WAITING_LINE,

    /** There is a stationary object on the road, for example, a toll station. */
    STATION,

    /** The road has a crossing for slow road users. */
    SLOW_ROAD_USER_CROSSING
};
```

### Choice `CharacsRoadPositionAttributeValue`

```zserio
choice CharacsRoadPositionAttributeValue(CharacsRoadPositionAttributeType type) on type
{
    case STOP_LINE:
        StopLine stopLine;
    case WAITING_LINE:
        WaitingLine waitingLine;
    case STATION:
        StationaryObjectType stationaryObjectType;
    case SLOW_ROAD_USER_CROSSING:
        Line2D(0) slowRoadUserCrossing;
};
```

### Enumeration `CharacsRoadRangeAttributeType`

```zserio
/** Characteristics that correspond to a range on a road. */
enum varuint16 CharacsRoadRangeAttributeType
{
    /** All lanes of the road are carpool lanes. */
    COMPLETE_CARPOOL_ROAD,

    /** Some lanes of the road are carpool lanes. */
    PARTIAL_CARPOOL_ROAD,

    /** Width of the road in centimeters. */
    PHYSICAL_WIDTH_METRIC,

    /** Surface of the road. */
    TYPE_OF_PAVEMENT,

    /** The road is part of a ferry connection. */
    FERRY_TYPE,

    /** Divider to the right or left of the road. */
    DIVIDER_TYPE,

    /** Describes whether the road leads up or down or remains level. */
    GRADE_TYPE,

    /**
     * Describes that the digital data for the road only contains the information that
     * the road exists without further details. This mostly happens when only major roads
     * are digitized. Such road stubbles are required for giving correct guidance in
     * incomplete route networks.
     */
    STUBBLE,

    /** Type of railway crossing on the road. */
    RAILWAY_CROSSING,

    /** The road has pedestrian crossings. */
    PEDESTRIAN_CROSSING,

    /** Type of vertical traffic calming measure on the road. */
    TRAFFIC_CALMING,

    /** Parts of the road are on a movable bridge. */
    MOVABLE_BRIDGE,

    /** Average superelevation of the road. */
    SUPERELEVATION,

    /** Area between two roads if there is no solid barrier. */
    ROAD_MEDIAN,

    /** There is a sidewalk adjacent to the road. */
    HAS_SIDEWALK,

    /** Friction coefficient between the tires of the vehicle and the road surface. */
    FRICTION,

    /**
     * Type of a station plaza: the station itself or the widened areas before and after
     * the station where lanes are often not delineated.
     */
    STATION_PLAZA_TYPE,

    /** Divider between the different travel directions in the middle of the road. */
    MIDDLE_DIVIDER_TYPE,

    /** Average speed on the road. */
    AVERAGE_SPEED,

    /**
     * Functional road class of the road. The functional road class defines the importance
     * of the road for long distance routes. Higher-class roads are more likely to be used
     * for long distance routes. Lower-class roads are more likely to be used for local
     * routes only. 0 represents the highest functional road class, 7 the lowest one.
     */
    FUNCTIONAL_ROAD_CLASS,

    /**
     * Reflects the real-world priority of the road. The priority road class is used for
     * choosing the display style in the map. It can be used as an additional routing
     * attribute to the functional road class. 0 represents the highest priority road class,
     * 15 the lowest one.
     */
    PRIORITY_ROAD_CLASS,

    /** Type of the road. Describes the road in more detail. */
    ROAD_TYPE,

    /** Indicates which roads belong to the same multi-digitized road. */
    MULTI_DIGITIZED_ROAD_REFERENCE,

    /**
     * Number of drivable lanes on the road. NDS does not define which lane types are
     * drivable. Detailed lane information can be derived from the lane layer.
     */
    NUM_LANES,

    /** Type of the complex intersection that the road is part of. */
    COMPLEX_INTERSECTION_TYPE,

    /** Indicates that the road is only used as start or destination of a route. */
    START_OR_DESTINATION_ROAD_ONLY,

    /** Road location ID corresponding to the road. */
    ROAD_LOCATION_ID,

    /** The road is illuminated by street lights. */
    HAS_STREET_LIGHTS,

    /** The road is shared with pedestrians. There is no sidewalk. */
    SHARED_ROAD_SURFACE_WITH_PEDESTRIANS,

    /** The road is located within a business district. */
    IN_BUSINESS_DISTRICT,

    /** Global source ID of the road. */
    GLOBAL_SOURCE_ID,

    /** Confidence in the trustworthiness of a road feature expressed in percent (0-100%). */
    FEATURE_CONFIDENCE,

    /** Reliability of the GNSS data. */
    GNSS_RELIABILITY,

    /** Some lanes of the road are high-occupancy toll (HOT) lanes. */
    PARTIAL_CARPOOL_AND_TOLL_ROAD,

    /** Indicates the quality of the mobile network coverage on that road. */
    MOBILE_NETWORK_COVERAGE,

    /**
     * Type of surface anomaly on the road, for example, a bump or pothole.
     * Surface anomalies are typically derived from fleet sensor data.
     * The length of the anomaly is encoded as the validity range.
     */
    SURFACE_ANOMALY,

    /** Waviness of the road surface. */
    SURFACE_WAVINESS,

    /** Classification of the road surface quality based on ISO 8608:1995(E). */
    SURFACE_ROUGHNESS_CLASS,

    /**
     * Relative z-level of the road. Defines the relative vertical ordering of roads at
     * the same position, for example, to distinguish bridges from underpasses.
     * Can be used for 2.5D route display and map matching.
     */
    ROAD_Z_LEVEL
};
```

### Choice `CharacsRoadRangeAttributeValue`

```zserio
choice CharacsRoadRangeAttributeValue(CharacsRoadRangeAttributeType type) on type
{
    case COMPLETE_CARPOOL_ROAD:
        CompleteCarpoolRoad completeCarpoolRoad;
    case PARTIAL_CARPOOL_ROAD:
        PartialCarpoolRoad partialCarpoolRoad;
    case PHYSICAL_WIDTH_METRIC:
        MetricRoadWidth metricRoadWidth;
    case TYPE_OF_PAVEMENT:
        PavementType pavementType;
    case FERRY_TYPE:
        FerryType ferryType;
    case DIVIDER_TYPE:
        DividerType dividerType;
    case GRADE_TYPE:
        GradeType gradeType;
    case STUBBLE:
        Stubble stubble;
    case RAILWAY_CROSSING:
        RailwayCrossing railwayCrossing;
    case PEDESTRIAN_CROSSING:
        PedestrianCrossing pedestrianCrossing;
    case TRAFFIC_CALMING:
        TrafficCalming trafficCalming;
    case MOVABLE_BRIDGE:
        MovableBridge movableBridge;
    case SUPERELEVATION:
        SuperElevationClass superElevation;
    case ROAD_MEDIAN:
        RoadMedian roadMedian;
    case HAS_SIDEWALK:
        HasSidewalk hasSidewalk;
    case FRICTION:
        FrictionCoefficient frictionCoefficient;
    case STATION_PLAZA_TYPE:
        StationPlazaType stationPlazaType;
    case MIDDLE_DIVIDER_TYPE:
        DividerType middleDividerType;
    case AVERAGE_SPEED:
        SpeedKmh averageSpeed : averageSpeed > SPEED_UNDEFINED && averageSpeed <= 250;
    case FUNCTIONAL_ROAD_CLASS:
        FunctionalRoadClass functionalRoadClass;
    case PRIORITY_ROAD_CLASS:
        PriorityRoadClass priorityRoadClass;
    case ROAD_TYPE:
        RoadType roadType;
    case MULTI_DIGITIZED_ROAD_REFERENCE:
        MultiDigitizedRoadReference multiDigitizedRoadReference;
    case NUM_LANES:
        NumLanes numLanes;
    case COMPLEX_INTERSECTION_TYPE:
        ComplexIntersectionType complexIntersectionType;
    case START_OR_DESTINATION_ROAD_ONLY:
        StartOrDestinationRoadOnly startOrDestinationRoadOnly;
    case ROAD_LOCATION_ID:
        RoadLocationAssignment roadLocationId;
    case HAS_STREET_LIGHTS:
        HasStreetLights hasStreetLights;
    case SHARED_ROAD_SURFACE_WITH_PEDESTRIANS:
        SharedRoadSurfaceWithPedestrians sharedRoadSurfaceWithPedestrians;
    case IN_BUSINESS_DISTRICT:
        InBusinessDistrict inBusinessDistrict;
    case GLOBAL_SOURCE_ID:
        GlobalSourceId globalSourceId;
    case FEATURE_CONFIDENCE:
        FeatureConfidence featureConfidence : featureConfidence <= 100;
    case GNSS_RELIABILITY:
        GnssReliability gnssReliability;
    case PARTIAL_CARPOOL_AND_TOLL_ROAD:
        PartialCarpoolAndTollRoad partialCarpoolAndTollRoad;
    case MOBILE_NETWORK_COVERAGE:
        MobileNetworkCoverage mobileNetworkCoverage;
    case SURFACE_ANOMALY:
        SurfaceAnomalyType surfaceAnomalyType;
    case SURFACE_WAVINESS:
        SurfaceWaviness surfaceWaviness;
    case SURFACE_ROUGHNESS_CLASS:
        SurfaceRoughnessClass surfaceRoughnessClass;
    case ROAD_Z_LEVEL:
        RoadZLevel roadZLevel;
};
```

## Characteristics Attributes for Transitions

These attributes describe characteristics that correspond to transitions or to complete intersections. The `INTERSECTION_TYPE` attribute defines the type of intersection and is used on transitions of type `TransitionReferenceType.INTERSECTION` only.

### Rules

#### `characteristics-89uc6h` — Usage of INTERSECTION_TYPE
The attribute `INTERSECTION_TYPE` shall only be used on transitions of type `TransitionReferenceType.INTERSECTION`.

### Enumeration `CharacsTransitionAttributeType`

```zserio
/** Characteristics that correspond to an intersection or transition. */
enum varuint16 CharacsTransitionAttributeType
{
    /** Type of intersection. */
    INTERSECTION_TYPE
};
```

### Choice `CharacsTransitionAttributeValue`

```zserio
choice CharacsTransitionAttributeValue(CharacsTransitionAttributeType type) on type
{
    case INTERSECTION_TYPE:
        IntersectionType intersectionType;
};
```

## Characteristics Attributes for Lanes

These attributes describe characteristics that correspond to points and ranges on a lane, for example, stop lines or the width of the lane.

### Rules

#### `characteristics-29k6oa-I` — Shared Priority Road Classification
If `PRIORITY_ROAD_CLASS` is used for routing, then the same classification shall be used for display lines and roads or lanes. The priority road classification shall be consistent across levels, that is, any feature shall have assigned the same priority road class on any level.

#### `characteristics-qpeh0b-I` — Lane Stubbles and Routing
Lanes with the `STUBBLE` attribute shall not be used for routing.

#### `characteristics-xxdn29` — Usage of Middle Divider for Lane Groups
The `MIDDLE_DIVIDER_TYPE` attribute shall only be used to indicate that there is a middle divider between the travel directions of a bidirectional lane group. The lane group type shall be `ArtificialRoadLaneGroup`, `LaneGroupRangeValidity.completeGroup` shall be set to `true`, and `DividerType` shall be set to `UNKNOWN_DIVIDER_TYPE` or `LEGAL_DIVIDER`.

#### `characteristics-ucjzhp` — Usage of Divider Type by Lane Group Type
The `DIVIDER_TYPE` attribute shall only be assigned to road lane groups or artificial road lane groups.

#### `characteristics-spviey` — No Dividers Between Individual Lanes
The `DIVIDER_TYPE` attribute shall only be used for dividers on the sides of a road, not for dividers between the lanes of a lane group.

The attribute shall always be assigned with `LaneGroupRangeValidity.completeGroup` set to `false`. A valid range shall be defined for the first and/or the last entry in the `lanes` list. The corresponding direction value shall be set to the direction that corresponds to the outside of the lane group. For example, `IN_POSITIVE_DIRECTION` means to the right of the lane in digitization direction. All entries for intermediate lanes in the `lanes` list shall have `range.type` set to `NONE`.

#### `characteristics-k7mb8a` — No Conditions for Lane Type
The conditions list of an attribute map or attribute set map shall not have any entries for the `LANE_TYPE` attribute.

#### `characteristics-ed5msf` — Only One Lane Type per Lane
For each lane, verify that there is only one `LANE_TYPE` attribute that applies to any given range on that lane. There shall not be two `LANE_TYPE` attributes that apply to the same validity range or overlap with that validity range.

#### `characteristics-ccr0t1` — Usage of COMPLETE_CARPOOL_ROAD on Complete Lane Groups
The attribute `COMPLETE_CARPOOL_ROAD` shall only be assigned to complete lane groups, not to individual lanes within a lane group.

#### `characteristics-pcr01e` — Usage of PARTIAL_CARPOOL_ROAD on Complete Lane Groups
The attribute `PARTIAL_CARPOOL_ROAD` shall only be assigned to complete lane groups, not to individual lanes within a lane group.

#### `characteristics-pctr01` — Usage of PARTIAL_CARPOOL_AND_TOLL_ROAD on Complete Lane Groups
The attribute `PARTIAL_CARPOOL_AND_TOLL_ROAD` shall only be assigned to complete lane groups, not to individual lanes within a lane group.

### Enumeration `CharacsLanePositionAttributeType`

```zserio
/**
 * Characteristics that correspond to a point on a lane.
 * The characteristics attributes can be assigned to one or more lanes.
 * If the whole road is affected, the attributes are assigned to the complete lane group.
 */
enum varuint16 CharacsLanePositionAttributeType
{
    /** The lane has a stop line. */
    STOP_LINE,

    /** The lane has a waiting line. */
    WAITING_LINE,

    /** The lane has a crossing for slow road users. */
    SLOW_ROAD_USER_CROSSING,

    /** There is a stationary object on the lane, for example, a toll station. */
    STATION
};
```

### Choice `CharacsLanePositionAttributeValue`

```zserio
choice CharacsLanePositionAttributeValue(CharacsLanePositionAttributeType type) on type
{
    case STOP_LINE:
        StopLine stopLine;
    case SLOW_ROAD_USER_CROSSING:
        Line3D(0, 0) slowRoadUserCrossing;
    case WAITING_LINE:
        WaitingLine waitingLine;
    case STATION:
        StationaryObjectType stationaryObjectType;
};
```

### Enumeration `CharacsLaneRangeAttributeType`

```zserio
/**
 * Characteristics that correspond to a range on a lane or road.
 * The characteristics attributes can be assigned to one or more lanes.
 * If the whole road is affected, the attributes are assigned to the complete lane group.
 */
enum varuint16 CharacsLaneRangeAttributeType
{
    /** Lane type characterized by different aspects. */
    LANE_TYPE,

    /**
     * Width of the lane in centimeters, that is, the width between the inner edges
     * of the innermost lane boundary markings.
     */
    PHYSICAL_WIDTH_METRIC,

    /** Surface of the lane. */
    TYPE_OF_PAVEMENT,

    /** Describes whether the lane leads up or down or remains level. */
    GRADE_TYPE,

    /** Type of railway crossing on the lane. */
    RAILWAY_CROSSING,

    /** The lane has pedestrian crossings. */
    PEDESTRIAN_CROSSING,

    /** Divider to the right or left of the road. */
    DIVIDER_TYPE,

    /** Average superelevation of the lane. */
    SUPERELEVATION,

    /** Average speed on the lane. */
    AVERAGE_SPEED,

    /**
     * Functional road class of the road that the lane is part of. The functional road
     * class defines the importance of a road for long distance routes. Higher-class
     * roads are more likely to be used for long distance routes. Lower-class roads are
     * more likely to be used for local routes only. 0 represents the highest functional
     * road class, 7 the lowest one.
     */
    FUNCTIONAL_ROAD_CLASS,

    /**
     * Reflects the real-world priority of the road that the lane is part of.
     * The priority road class is used for choosing the display style in the map.
     * 0 represents the highest priority road class, 15 the lowest one.
     */
    PRIORITY_ROAD_CLASS,

    /**
     * Type of a station plaza: the station itself or the widened areas before and
     * after the station where lanes are often not delineated.
     */
    STATION_PLAZA_TYPE,

    /** Type of vertical traffic calming measure. */
    TRAFFIC_CALMING,

    /** Parts of the lane are on a movable bridge. */
    MOVABLE_BRIDGE,

    /** Area between two lanes if there is no solid barrier. */
    ROAD_MEDIAN,

    /** There is a sidewalk adjacent to the lane. */
    HAS_SIDEWALK,

    /** Friction coefficient between the tires of the vehicle and the road surface. */
    FRICTION,

    /** Areas where the lane is not fully formed or overlaps with other lanes. */
    LANE_WIDTH_STATE,

    /** Type of the complex intersection that the lane is part of. */
    COMPLEX_INTERSECTION_TYPE,

    /** Indicates that the road to which the lane belongs is only used as start or destination of a route. */
    START_OR_DESTINATION_ROAD_ONLY,

    /** Road location ID corresponding to the road that the lane belongs to. */
    ROAD_LOCATION_ID,

    /** The road or lane is illuminated by street lights. */
    HAS_STREET_LIGHTS,

    /** The road or lane is shared with pedestrians. There is no sidewalk. */
    SHARED_ROAD_SURFACE_WITH_PEDESTRIANS,

    /** The road or lane is located within a business district. */
    IN_BUSINESS_DISTRICT,

    /** The road to which the lane belongs is part of a ferry connection. */
    FERRY_TYPE,

    /**
     * Describes that the digital data for the road that the lane belongs to only
     * contains the information that the road exists without further details.
     */
    STUBBLE,

    /** Divider between the different travel directions in the middle of the road. */
    MIDDLE_DIVIDER_TYPE,

    /** Indicates which lane group belongs to the same multi-digitized road. */
    MULTI_DIGITIZED_LANE_GROUP_REFERENCE,

    /** Global source ID of the lane. */
    GLOBAL_SOURCE_ID,

    /** Confidence in the trustworthiness of a lane group expressed in percent (0-100%). */
    FEATURE_CONFIDENCE,

    /** Reliability of the GNSS data. */
    GNSS_RELIABILITY,

    /** Indicates the quality of the mobile network coverage on the lane group or lane. */
    MOBILE_NETWORK_COVERAGE,

    /** All lanes of the road are carpool lanes. */
    COMPLETE_CARPOOL_ROAD,

    /** Some lanes of the road are carpool lanes. */
    PARTIAL_CARPOOL_ROAD,

    /** Some lanes of the road are high-occupancy toll (HOT) lanes. */
    PARTIAL_CARPOOL_AND_TOLL_ROAD,

    /**
     * Type of surface anomaly on the lane, for example, a bump or pothole.
     * Surface anomalies are typically derived from fleet sensor data.
     * The length of the anomaly is encoded as the validity range.
     */
    SURFACE_ANOMALY,

    /** Waviness of the lane's surface. */
    SURFACE_WAVINESS,

    /** Classification of the lane's surface quality based on ISO 8608:1995(E). */
    SURFACE_ROUGHNESS_CLASS,

    /**
     * Relative z-level of the lane group or lane. Defines the relative vertical ordering
     * at the same position, for example, to distinguish bridges from underpasses.
     * Can be used for 2.5D route display and map matching.
     */
    ROAD_Z_LEVEL
};
```

### Choice `CharacsLaneRangeAttributeValue`

```zserio
choice CharacsLaneRangeAttributeValue(CharacsLaneRangeAttributeType type) on type
{
    case LANE_TYPE:
        LaneType laneType;
    case PHYSICAL_WIDTH_METRIC:
        MetricLaneWidth metricLaneWidth;
    case TYPE_OF_PAVEMENT:
        PavementType pavementType;
    case DIVIDER_TYPE:
        DividerType dividerType;
    case GRADE_TYPE:
        GradeType gradeType;
    case RAILWAY_CROSSING:
        RailwayCrossing railwayCrossing;
    case PEDESTRIAN_CROSSING:
        PedestrianCrossing pedestrianCrossing;
    case TRAFFIC_CALMING:
        TrafficCalming trafficCalming;
    case MOVABLE_BRIDGE:
        MovableBridge movableBridge;
    case SUPERELEVATION:
        SuperElevationClass superElevation;
    case ROAD_MEDIAN:
        RoadMedian roadMedian;
    case HAS_SIDEWALK:
        HasSidewalk hasSidewalk;
    case FRICTION:
        FrictionCoefficient frictionCoefficient;
    case STATION_PLAZA_TYPE:
        StationPlazaType stationPlazaType;
    case AVERAGE_SPEED:
        SpeedKmh averageSpeed : averageSpeed > SPEED_UNDEFINED && averageSpeed <= 250;
    case FUNCTIONAL_ROAD_CLASS:
        FunctionalRoadClass functionalRoadClass;
    case PRIORITY_ROAD_CLASS:
        PriorityRoadClass priorityRoadClass;
    case LANE_WIDTH_STATE:
        LaneWidthState laneWidthState;
    case COMPLEX_INTERSECTION_TYPE:
        ComplexIntersectionType complexIntersectionType;
    case START_OR_DESTINATION_ROAD_ONLY:
        StartOrDestinationRoadOnly startOrDestinationRoadOnly;
    case ROAD_LOCATION_ID:
        RoadLocationAssignment roadLocationId;
    case HAS_STREET_LIGHTS:
        HasStreetLights hasStreetLights;
    case SHARED_ROAD_SURFACE_WITH_PEDESTRIANS:
        SharedRoadSurfaceWithPedestrians sharedRoadSurfaceWithPedestrians;
    case IN_BUSINESS_DISTRICT:
        InBusinessDistrict inBusinessDistrict;
    case FERRY_TYPE:
        FerryType ferryType;
    case STUBBLE:
        Stubble stubble;
    case MIDDLE_DIVIDER_TYPE:
        DividerType middleDividerType;
    case MULTI_DIGITIZED_LANE_GROUP_REFERENCE:
        MultiDigitizedLaneGroupReference multiDigitizedLaneGroupReference;
    case GLOBAL_SOURCE_ID:
        GlobalSourceId globalSourceId;
    case FEATURE_CONFIDENCE:
        FeatureConfidence featureConfidence : featureConfidence <= 100;
    case GNSS_RELIABILITY:
        GnssReliability gnssReliability;
    case MOBILE_NETWORK_COVERAGE:
        MobileNetworkCoverage mobileNetworkCoverage;
    case COMPLETE_CARPOOL_ROAD:
        CompleteCarpoolRoad completeCarpoolRoad;
    case PARTIAL_CARPOOL_ROAD:
        PartialCarpoolRoad partialCarpoolRoad;
    case PARTIAL_CARPOOL_AND_TOLL_ROAD:
        PartialCarpoolAndTollRoad partialCarpoolAndTollRoad;
    case SURFACE_ANOMALY:
        SurfaceAnomalyType surfaceAnomalyType;
    case SURFACE_WAVINESS:
        SurfaceWaviness surfaceWaviness;
    case SURFACE_ROUGHNESS_CLASS:
        SurfaceRoughnessClass surfaceRoughnessClass;
    case ROAD_Z_LEVEL:
        RoadZLevel roadZLevel;
};
```

## Characteristics Attributes for Display Lines

### Enumeration `CharacsDisplayLineRangeAttributeType`

```zserio
/** Characteristics that correspond to a range on a display line. */
enum varuint16 CharacsDisplayLineRangeAttributeType
{
    /** Type of the road that the display line represents. Describes the road in more detail. */
    ROAD_TYPE,

    /** Width in centimeters of the road or lane that the display line represents. */
    PHYSICAL_WIDTH_METRIC,

    /** Surface of the road or lane that the display line represents. */
    TYPE_OF_PAVEMENT,

    /** Average speed on the road or lane that the display line represents. */
    AVERAGE_SPEED,

    /**
     * Functional road class of the road that the display line represents.
     * 0 represents the highest functional road class, 7 the lowest one.
     */
    FUNCTIONAL_ROAD_CLASS,

    /**
     * Priority road class of the road that the display line represents.
     * 0 represents the highest priority road class, 15 the lowest one.
     */
    PRIORITY_ROAD_CLASS,

    /**
     * Type of a station plaza on the feature that the display line represents.
     */
    STATION_PLAZA_TYPE,

    /** Parts of the display line are on a movable bridge. */
    MOVABLE_BRIDGE,

    /** There is a sidewalk adjacent to the display line. */
    HAS_SIDEWALK,

    /** Type of the complex intersection that the display line is part of. */
    COMPLEX_INTERSECTION_TYPE,

    /** Road location ID corresponding to the road that the display line represents. */
    ROAD_LOCATION_ID,

    /** The road that the display line represents is illuminated by street lights. */
    HAS_STREET_LIGHTS,

    /** The road or lane that the display line represents is shared with pedestrians. There is no sidewalk. */
    SHARED_ROAD_SURFACE_WITH_PEDESTRIANS,

    /** The road or lane that the display line represents is located within a business district. */
    IN_BUSINESS_DISTRICT,

    /** All lanes of the road that the display line represents are carpool lanes. */
    COMPLETE_CARPOOL_ROAD,

    /** Some lanes of the road that the display line represents are carpool lanes. */
    PARTIAL_CARPOOL_ROAD,

    /** The display line is part of a ferry connection. */
    FERRY_TYPE,

    /** Global source ID of the road that the display line represents. */
    GLOBAL_SOURCE_ID,

    /** Confidence in the trustworthiness of a display line feature expressed in percent (0-100%). */
    FEATURE_CONFIDENCE,

    /** Some lanes of the display line are high-occupancy toll (HOT) lanes. */
    PARTIAL_CARPOOL_AND_TOLL_ROAD,

    /** Indicates the quality of the mobile network coverage on the display line. */
    MOBILE_NETWORK_COVERAGE
};
```

### Choice `CharacsDisplayLineRangeAttributeValue`

```zserio
choice CharacsDisplayLineRangeAttributeValue(CharacsDisplayLineRangeAttributeType type) on type
{
    case PHYSICAL_WIDTH_METRIC:
        MetricLaneWidth metricLaneWidth;
    case TYPE_OF_PAVEMENT:
        PavementType pavementType;
    case MOVABLE_BRIDGE:
        MovableBridge movableBridge;
    case HAS_SIDEWALK:
        HasSidewalk hasSidewalk;
    case STATION_PLAZA_TYPE:
        StationPlazaType stationPlazaType;
    case AVERAGE_SPEED:
        SpeedKmh averageSpeed : averageSpeed > SPEED_UNDEFINED && averageSpeed <= 250;
    case FUNCTIONAL_ROAD_CLASS:
        FunctionalRoadClass functionalRoadClass;
    case PRIORITY_ROAD_CLASS:
        PriorityRoadClass priorityRoadClass;
    case COMPLEX_INTERSECTION_TYPE:
        ComplexIntersectionType complexIntersectionType;
    case ROAD_LOCATION_ID:
        RoadLocationAssignment roadLocationId;
    case HAS_STREET_LIGHTS:
        HasStreetLights hasStreetLights;
    case SHARED_ROAD_SURFACE_WITH_PEDESTRIANS:
        SharedRoadSurfaceWithPedestrians sharedRoadSurfaceWithPedestrians;
    case IN_BUSINESS_DISTRICT:
        InBusinessDistrict inBusinessDistrict;
    case ROAD_TYPE:
        RoadType roadType;
    case COMPLETE_CARPOOL_ROAD:
        CompleteCarpoolRoad completeCarpoolRoad;
    case PARTIAL_CARPOOL_ROAD:
        PartialCarpoolRoad partialCarpoolRoad;
    case FERRY_TYPE:
        FerryType ferryType;
    case GLOBAL_SOURCE_ID:
        GlobalSourceId globalSourceId;
    case FEATURE_CONFIDENCE:
        FeatureConfidence featureConfidence : featureConfidence <= 100;
    case PARTIAL_CARPOOL_AND_TOLL_ROAD:
        PartialCarpoolAndTollRoad partialCarpoolAndTollRoad;
    case MOBILE_NETWORK_COVERAGE:
        MobileNetworkCoverage mobileNetworkCoverage;
};
```

### Enumeration `CharacsDisplayLinePositionAttributeType`

```zserio
/** Characteristics that correspond to a point on a display line. */
enum varuint16 CharacsDisplayLinePositionAttributeType
{
    /** The display line has a stop line. */
    STOP_LINE,

    /** The display line has a waiting line. */
    WAITING_LINE,

    /** There is a stationary object on the display line, for example, a toll station. */
    STATION
};
```

### Choice `CharacsDisplayLinePositionAttributeValue`

```zserio
choice CharacsDisplayLinePositionAttributeValue(CharacsDisplayLinePositionAttributeType type) on type
{
    case STOP_LINE:
        StopLine stopLine;
    case WAITING_LINE:
        WaitingLine waitingLine;
    case STATION:
        StationaryObjectType stationaryObjectType;
};
```
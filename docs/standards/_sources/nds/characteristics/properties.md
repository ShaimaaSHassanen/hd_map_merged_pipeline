# Characteristics Attribute Properties

This package defines attribute properties of characteristics attributes.

## Dependencies

​```zserio
package nds.characteristics.properties;

import nds.core.properties.*;
import nds.core.types.*;
import nds.characteristics.types.*;
​```

Depending on the attribute property type, the Characteristics module uses either attribute property types that are defined in the Core module or attribute property types that are locally defined in the Characteristics module.

## Structure CharacsPropertyType

​```zserio
/** Defines which attribute property type is used. */
struct CharacsPropertyType
{
    /** Type of attribute property. If set to `CORE`, then an attribute property from the Core module is used. */
    PropertyType type;

    /** Attribute property type imported from the Core module. */
    CorePropertyType coreType if type == PropertyType.CORE;
};
​```

## Structure CharacsPropertyValue

​```zserio
/**
 * Value of the attribute property. The values are either locally defined or
 * the attribute property uses a globally defined value from the Core module.
 */
struct CharacsPropertyValue(CharacsPropertyType type)
{
    /** Value of the attribute property if locally defined. */
    PropertyValue(type.type) value if type.type != PropertyType.CORE;

    /** Value of the attribute property if globally defined in the Core module. */
    CorePropertyValue(type.coreType) coreValue if type.type == PropertyType.CORE;
};
​```

## Rules

#### `characteristics-8wfh8p` — Usage of STATION_STOP_TYPE
The property `STATION_STOP_TYPE` shall only be used with the attribute `STATION`.

#### `characteristics-mcfd5f` — Usage of STATION_TEMPORARY
The property `STATION_TEMPORARY` shall only be used with the attribute `STATION`.

#### `characteristics-mf8d5f` — Usage of STATION_TOLL_BOOTHS
The property `STATION_TOLL_BOOTHS` shall only be used with the attribute `STATION`.

#### `characteristics-iofqs5` — Usage of STATION_TOLL_TICKET_HANDLING
The property `STATION_TOLL_TICKET_HANDLING` shall only be used with the attribute `STATION`.

#### `characteristics-is3t65` — Usage of MOBILE_CARRIER
The property `MOBILE_CARRIER` shall only be used with the attribute `MOBILE_NETWORK_COVERAGE`.

#### `characteristics-76s5f5` — Usage of MOBILE_COMMUNICATION_STANDARDS
The property `MOBILE_COMMUNICATION_STANDARDS` shall only be used with the attribute `MOBILE_NETWORK_COVERAGE`.

#### `characteristics-h4xt9b` — Usage of SURFACE_ANOMALY_HEIGHT
The property `SURFACE_ANOMALY_HEIGHT` shall only be used with the attribute `SURFACE_ANOMALY`.

#### `characteristics-j6yr2c` — Usage of SURFACE_ANOMALY_AFFECTED_SIDE
The property `SURFACE_ANOMALY_AFFECTED_SIDE` shall only be used with the attribute `SURFACE_ANOMALY`.

#### `characteristics-q3zs5e` — Usage of SURFACE_ANOMALY_INTENSITY
The property `SURFACE_ANOMALY_INTENSITY` shall only be used with the attribute `SURFACE_ANOMALY`.

#### `characteristics-w9an4g` — Usage of SURFACE_ANOMALY_CROSSING_PROBABILITY
The property `SURFACE_ANOMALY_CROSSING_PROBABILITY` shall only be used with the attribute `SURFACE_ANOMALY`.

#### `characteristics-vdl4hc` — Usage of SURFACE_ANOMALY_LENGTH
The property `SURFACE_ANOMALY_LENGTH` shall only be used with the attribute `SURFACE_ANOMALY`.

## Enumeration PropertyType

​```zserio
/** Type of attribute property. */
enum varuint16 PropertyType
{
    /** Attribute property types from Core module are used. */
    CORE = 0,

    /** REMOVED. Use attribute property `TOLL_PAYMENT` from the Core module instead. */
    @removed TOLL_PAYMENT,

    /** Stop type at a station, for example, whether a vehicle has to slow down or stop. */
    STATION_STOP_TYPE,

    /** Station is temporary, for example, movable toll booths or movable checkpoints. */
    STATION_TEMPORARY,

    /** Number of toll booths at a toll station. */
    STATION_TOLL_BOOTHS,

    /** Unique identifier of a toll station. */
    STATION_TOLL_ID,

    /** Detailed information about the toll station. */
    STATION_TOLL_DETAILS,

    /** Detailed information about the lane group confidence. */
    LANE_GROUP_CONFIDENCE_DETAILS,

    /** Detailed information about the ticket handling at a toll station. */
    STATION_TOLL_TICKET_HANDLING,

    /** Information about a mobile network carrier. */
    MOBILE_CARRIER,

    /** Supported mobile communication standards. */
    MOBILE_COMMUNICATION_STANDARDS,

    /** Height of a surface anomaly in centimeters. */
    SURFACE_ANOMALY_HEIGHT,

    /** Side of the vehicle that is affected by a surface anomaly. */
    SURFACE_ANOMALY_AFFECTED_SIDE,

    /** Intensity of the impact of a surface anomaly (0-100). */
    SURFACE_ANOMALY_INTENSITY,

    /** Probability that a vehicle passes over a surface anomaly (0-100). */
    SURFACE_ANOMALY_CROSSING_PROBABILITY,

    /** Length of a surface anomaly in centimeters. */
    SURFACE_ANOMALY_LENGTH
};
​```

## Choice PropertyValue

​```zserio
choice PropertyValue(PropertyType type) on type
{
    case CORE:
        ;
    case TOLL_PAYMENT:
        TollPayment tollPayment[];
    case STATION_STOP_TYPE:
        StationStopType stationStopType;
    case STATION_TEMPORARY:
        StationTemporary stationTemporary;
    case STATION_TOLL_BOOTHS:
        StationTollBooths stationTollBooths;
    case STATION_TOLL_ID:
        TollStationId stationId;
    case STATION_TOLL_DETAILS:
        TollStationDetails stationDetails;
    case LANE_GROUP_CONFIDENCE_DETAILS:
        LaneGroupConfidenceDetails laneGroupConfidenceDetails;
    case STATION_TOLL_TICKET_HANDLING:
        TollTicketHandling ticketHandling;
    case MOBILE_CARRIER:
        MobileCarrier mobileCarrier;
    case MOBILE_COMMUNICATION_STANDARDS:
        MobileCommunicationStandards mobileCommunicationStandards;
    case SURFACE_ANOMALY_HEIGHT:
        SurfaceAnomalyHeight surfaceAnomalyHeight;
    case SURFACE_ANOMALY_AFFECTED_SIDE:
        AffectedVehicleSide affectedVehicleSide;
    case SURFACE_ANOMALY_INTENSITY:
        SurfaceAnomalyIntensity surfaceAnomalyIntensity : surfaceAnomalyIntensity <= 100;
    case SURFACE_ANOMALY_CROSSING_PROBABILITY:
        SurfaceAnomalyCrossingProbability surfaceAnomalyCrossingProbability : surfaceAnomalyCrossingProbability <= 100;
    case SURFACE_ANOMALY_LENGTH:
        SurfaceAnomalyLength surfaceAnomalyLength;
};
​```
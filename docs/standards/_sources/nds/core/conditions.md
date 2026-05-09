# Core Conditions

This package defines conditions. Conditions are mainly used to constrain the application of attributes to a certain time, weather, or other constraining domain. Conditions are represented as a type and a value. Some conditions are stored in bitmasks.

Conditions are used in attribute maps, attribute sets, or other structures that have a dedicated conditions list, for example, `TollCostDetails`.

## Using the isInclusive Value

Sometimes it is easier to describe a condition by specifying objects or actors that are not affected. For example, it is easier to express that a passage is prohibited for all vehicles that are not passenger cars rather than listing all the vehicles that are prohibited from passing through. This also has the advantage that the condition covers any vehicle types that are not explicitly listed.

The `isInclusive` does exactly that. The value inverts a condition as follows:

- If `isInclusive` is set to `true`, then the statement expressed by the condition value is left unaltered.
- If `isInclusive` is set to `false`, then the statement expressed by the condition is inverted. The condition applies to all objects except the ones defined in the condition.

**Example:** The bit `TRUCK` in the condition `FREQUENTLY_USED_VEHICLE_TYPES` is set:

- If `isInclusive` is set to `true`, the condition applies to all vehicles that are trucks.
- If `isInclusive` is set to `false`, the condition applies to all vehicles that are not trucks.

## Evaluating Conditions

For conditions that are not stored in bitmasks, only one condition value (n = 1) is evaluated before applying the `isInclusive` value.

The truth values of conditions within one conditions list in an attribute map are logically combined with AND after the `isInclusive` value has been applied. The result is the truth value of that conditions list.

**Example:** To determine if the passage on a road is prohibited for a truck, an application needs to evaluate all `PROHIBITED_PASSAGE` attributes until one of the following applies:

- At least one attribute has a conditions list that evaluates to `true` for trucks. The prohibition applies.
- All conditions for all `PROHIBITED_PASSAGE` attributes assigned to the road evaluate to `false`. None of the `PROHIBITED_PASSAGE` attributes are relevant for trucks.

## Using Bitmasks in Conditions

If the conditions that are used in an attribute are modeled using bitmasks, the following is important:

- If a bit is set, the corresponding value is evaluated. The condition applies if that value matches the corresponding vehicle.
- The results of the bit evaluation are connected by a logical OR. If multiple bits are set, the condition applies if at least one of the values matches the corresponding vehicle.
- If a bit is not set, the corresponding value is ignored.

NDS.Live uses the disjunctive normal form of logical expressions to check whether a condition applies to the individual vehicle.

## Dependencies

​```zserio
package nds.core.conditions;

import nds.core.vehicle.*;
import nds.core.types.*;
​```

## Enumeration ConditionTypeCode

​```zserio
/** Condition Type Code. */
enum uint16 ConditionTypeCode
{
    /** Condition specifies a time range in a day from a start time to an end time. */
    TIME_RANGE_OF_DAY,
    /** Condition specifies a time range in a week from a start day and time to an end day end time. */
    TIME_RANGE_OF_WEEK,
    /** Condition specifies a range of days from a start date to an end date. */
    DATE_RANGE_OF_YEAR,
    /** Condition specifies for each day of a week if the attribute is valid. */
    DAYS_OF_WEEK,
    /** Condition specifies for each day of a month if the attribute is valid. */
    DAYS_OF_MONTH,
    /** Condition specifies one day in the year by selecting a month and a day. */
    DAY_OF_YEAR,
    /** Condition specifies one or multiple months of the year. */
    MONTHS_OF_YEAR,
    /** Condition specifies a week in a month. */
    WEEK_IN_MONTH,
    /** Condition specifies a weekday in a month counted in forward or backward direction. */
    WEEKDAY_IN_MONTH,
    /** Condition specifies a calendar weekday according to ISO 8601. */
    CALENDAR_WEEK,
    /** Condition specifies a time duration in years, months, and days. */
    TIME_DURATION,
    /** Condition specifies if a certain restriction applies on odd days only or on even days only. */
    ODD_OR_EVEN_DAYS,
    /** Condition specifies a time domain that is not controlled by dates but by certain events that are hard to grasp, therefore fuzzy. */
    FUZZY_TIME_DOMAIN,
    /** Condition is weather-related. */
    WEATHER,
    /** Condition applies to vehicle types that are presumed to be the most frequently used types in a map. */
    FREQUENTLY_USED_VEHICLE_TYPES,
    /** Condition applies to non-motorized road users or road users with a low-power engine or low maximum speed. */
    SLOW_ROAD_USERS,
    /** Condition applies to trucks, buses, and other big vehicles. */
    BIG_VEHICLES,
    /** Condition applies to vehicle types for public service vehicles. */
    PUBLIC_SERVICE_VEHICLES,
    /** Condition applies to special vehicles for emergency or military. */
    EMERGENCY_MILITARY_DETAILS,
    /** Condition evaluates extra equipment that is necessary on a vehicle. */
    EQUIPMENT,
    /** Condition evaluates the authorization status of a vehicle. */
    AUTHORIZATION,
    /** Condition evaluates vehicle load types. */
    LOAD,
    /** Condition provides a numerical value for the maximum number of axles. */
    NUM_AXLES,
    /** Condition is related to the occupancy of a vehicle. */
    OCCUPANCY,
    /** Condition provides a numerical value for the maximum vehicle length in centimeters. */
    LENGTH_METRIC,
    /** Condition provides a numerical value for the maximum vehicle length in inch. */
    LENGTH_IMPERIAL,
    /** Condition provides a numerical value for the maximum vehicle height in centimeters. */
    VEHICLE_HEIGHT_METRIC,
    /** Condition provides a numerical value for the maximum vehicle height in inch. */
    VEHICLE_HEIGHT_IMPERIAL,
    /** Condition provides a numerical value for the maximum vehicle width in centimeters. */
    VEHICLE_WIDTH_METRIC,
    /** Condition provides a numerical value for the maximum vehicle width in inch. */
    VEHICLE_WIDTH_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg. */
    WEIGHT_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds. */
    WEIGHT_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg per axle. */
    WEIGHT_PER_AXLE_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds per axle. */
    WEIGHT_PER_AXLE_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg per tandem axle. */
    WEIGHT_PER_TANDEM_AXLE_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds per tandem axle. */
    WEIGHT_PER_TANDEM_AXLE_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg per tridem axle. */
    WEIGHT_PER_TRIDEM_AXLE_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds per tridem axle. */
    WEIGHT_PER_TRIDEM_AXLE_IMPERIAL,
    /** Condition specifies a time range of day for each day of the week. */
    TIME_RANGE_OF_WEEKDAYS,
    /** Condition specifies the visibility on the road in predefined ranges of meters. */
    VISIBILITY,
    /** Condition applies based on road or lane surface conditions. */
    SURFACE,
    /** Condition specifies the Euro emission class of a vehicle's engine. */
    EURO_EMISSION_CLASS,
    /** Condition specifies a time duration in hours and minutes. */
    TIME_DURATION_HOURS,
    /** Condition specifies a time range between a start date and time and an end date and time. */
    TIME_RANGE_OF_YEAR,
    /** Condition specifies the exact or maximum number of trailers allowed on a vehicle. */
    NUM_TRAILERS,
    /** Condition specifies the minimum or maximum length of a single trailer in centimeters. */
    TRAILER_LENGTH_METRIC,
    /** Condition specifies the minimum or maximum length of a single trailer in inch. */
    TRAILER_LENGTH_IMPERIAL,
    /** Condition provides a numerical value in cubic centimeters representing engine displacement. */
    ENGINE_DISPLACEMENT,
    /** Condition applies to a specific engine energy type of the vehicle. */
    ENERGY_TYPE,
    /** Condition applies to braked or unbraked trailers. */
    BRAKED_TRAILER,
    /** Condition specifies public buses in more detail. */
    PUBLIC_BUS_TYPE,
    /** Condition specifies the minimum or maximum number of seats in a vehicle. */
    NUM_SEATS,
    /** Condition specifies the maximum number of axles allowed on a trailer. */
    NUM_AXLES_TRAILER,
    /** Condition provides a numerical value in increments of 10 kg for trailers. */
    TRAILER_WEIGHT_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds for trailers. */
    TRAILER_WEIGHT_IMPERIAL,
    /** Condition specifies the maximum noise level of a vehicle in decibels. */
    MAX_VEHICLE_NOISE
};
​```

## Choice ConditionValue

​```zserio
choice ConditionValue(ConditionTypeCode code) on code
{
    case TIME_RANGE_OF_DAY:        TimeRangeOfDay timeRangeOfDay;
    case TIME_RANGE_OF_WEEK:       TimeRangeOfWeek timeRangeOfWeek;
    case DATE_RANGE_OF_YEAR:       DateRangeOfYear dateRangeOfYear;
    case DAYS_OF_WEEK:             DaysOfWeek daysOfWeek;
    case DAYS_OF_MONTH:            DaysOfMonth daysOfMonth;
    case DAY_OF_YEAR:              DayOfYear dayOfYear;
    case MONTHS_OF_YEAR:           MonthsOfYear monthsOfYear;
    case WEEK_IN_MONTH:            WeekInMonth weekInMonth;
    case WEEKDAY_IN_MONTH:         WeekdayInMonth weekdayInMonth;
    case CALENDAR_WEEK:            CalendarWeek calendarWeek;
    case TIME_DURATION:            TimeDuration timeDuration;
    case ODD_OR_EVEN_DAYS:         OddOrEvenDays oddOrEvenDays;
    case FUZZY_TIME_DOMAIN:        FuzzyTimeDomainCondition fuzzyTimeDomain;
    case WEATHER:                  WeatherCondition weather;
    case FREQUENTLY_USED_VEHICLE_TYPES:  FrequentlyUsedVehicleTypesCondition frequentlyUsedVehicles;
    case SLOW_ROAD_USERS:          SlowRoadUsersCondition slowRoadUsers;
    case BIG_VEHICLES:             BigVehiclesCondition bigVehicles;
    case PUBLIC_SERVICE_VEHICLES:  PublicServiceVehiclesCondition publicServiceVehicles;
    case EMERGENCY_MILITARY_DETAILS: EmergencyMilitaryDetailCondition emergencyMilitaryDetails;
    case EQUIPMENT:                EquipmentCondition equipment;
    case AUTHORIZATION:            AuthorizationCondition authorization;
    case LOAD:                     LoadCondition load;
    case NUM_AXLES:                NumAxles numAxles;
    case OCCUPANCY:                Occupancy occupancy;
    case LENGTH_METRIC:            LengthCentimeters vehicleLengthMetric;
    case LENGTH_IMPERIAL:          LengthInch vehicleLengthImperial;
    case VEHICLE_HEIGHT_METRIC:    HeightCentimeters vehicleHeightMetric;
    case VEHICLE_HEIGHT_IMPERIAL:  HeightInch vehicleHeightImperial;
    case VEHICLE_WIDTH_METRIC:     WidthCentimeters vehicleWidthMetric;
    case VEHICLE_WIDTH_IMPERIAL:   WidthInch vehicleWidthImperial;
    case WEIGHT_METRIC:            Weight10Kilogram weightMetric;
    case WEIGHT_IMPERIAL:          Weight10Lbs weightImperial;
    case WEIGHT_PER_AXLE_METRIC:   Weight10Kilogram weightPerAxleMetric;
    case WEIGHT_PER_AXLE_IMPERIAL: Weight10Lbs weightPerAxleImperial;
    case WEIGHT_PER_TANDEM_AXLE_METRIC:   Weight10Kilogram weightPerTandemAxleMetric;
    case WEIGHT_PER_TANDEM_AXLE_IMPERIAL: Weight10Lbs weightPerTandemAxleImperial;
    case WEIGHT_PER_TRIDEM_AXLE_METRIC:   Weight10Kilogram weightPerTridemAxleMetric;
    case WEIGHT_PER_TRIDEM_AXLE_IMPERIAL: Weight10Lbs weightPerTridemAxleImperial;
    case TIME_RANGE_OF_WEEKDAYS:   TimeRangeOfWeekDays timeRangeOfWeekDays;
    case VISIBILITY:               Visibility visibility;
    case SURFACE:                  Surface surface;
    case EURO_EMISSION_CLASS:      EuroEmissionClassCondition euroEmissionClass;
    case TIME_DURATION_HOURS:      TimeDurationHours timeDurationHours;
    case TIME_RANGE_OF_YEAR:       TimeRangeOfYear timeRangeOfYear;
    case NUM_TRAILERS:             NumTrailersCondition numTrailers;
    case TRAILER_LENGTH_METRIC:    TrailerLengthMetricCondition trailerLengthMetric;
    case TRAILER_LENGTH_IMPERIAL:  TrailerLengthImperialCondition trailerLengthImperial;
    case ENGINE_DISPLACEMENT:      EngineDisplacement engineDisplacement;
    case ENERGY_TYPE:              EnergyTypeCondition energyType;
    case BRAKED_TRAILER:           BrakedTrailer brakedTrailer;
    case PUBLIC_BUS_TYPE:          PublicBusTypeCondition publicBusTypes;
    case NUM_SEATS:                NumSeats numSeats;
    case NUM_AXLES_TRAILER:        NumAxlesTrailer numAxlesTrailer;
    case TRAILER_WEIGHT_METRIC:    TrailerWeightMetricCondition trailerWeightMetric;
    case TRAILER_WEIGHT_IMPERIAL:  TrailerWeightImperialCondition trailerWeightImperial;
    case MAX_VEHICLE_NOISE:        VehicleNoiseCondition maxVehicleNoise;
};
​```

## Time-Based Conditions

Time-based conditions define when an attribute is valid. For example, they describe specific dates, time ranges within a day or week, recurring calendar patterns, or durations.

### Time Range of Day

This condition describes a time range in a day from a start time to an end time using hours and minutes. The minimum range that can be defined is 1 minute.

#### Structure TimeRangeOfDay

​```zserio
/** Defines a time range in a day from a start time to an end time using hours and minutes. */
struct TimeRangeOfDay
{
    /** Start time. Included if `isInclusive` is `true`. */
    TimeOfDay startTime;

    /** End time. Excluded if `isInclusive` is `true`. */
    TimeOfDay endTime;

    /** If set to `true`, then the specified time range is valid. */
    bool isInclusive;
};
​```

#### Structure TimeOfDay

​```zserio
/** Defines a point of time in terms of hours and minutes. */
struct TimeOfDay
{
    /** Hours from 0 to 23. */
    uint8 hours : hours <= 23;

    /** Minutes from 0 to 59. */
    uint8 minutes : minutes <= 59;
};
​```

#### Structure TimeRangeOfWeekDays

​```zserio
/** Specifies a time range of day for each day of the week. */
struct TimeRangeOfWeekDays
{
    /** A time range for each week day, in order from Monday to Sunday. */
    TimeRangeOfDay rangeOfWeekDay[7];
};
​```

### Time Range of Week

#### Structure TimeRangeOfWeek

​```zserio
/** Defines a time range in a week using minutes relative to Monday, 0:00. */
struct TimeRangeOfWeek
{
    /** Start time in minutes relative to Monday, 00:00. This time is included. */
    TimeOfWeek startTime;

    /** End time in minutes relative to Monday, 00:00. This time is excluded. */
    TimeOfWeek endTime;
};
​```

#### Subtype TimeOfWeek

​```zserio
/** Measure of time in minutes, relative to Monday, 00:00. */
subtype bit:14 TimeOfWeek;
​```

### Date Range of Year

#### Rules

##### `core-0ah2bi` — isInclusive within DateRangeOfYear
The `isInclusive` values within the substructures shall be set to `true`. For example, `startDay.isInclusive` is always set to `true` within `DateRangeOfYear`.

#### Structure DateRangeOfYear

​```zserio
/** Defines a range of days from a start date to an end date. Minimum range is 1 day. */
struct DateRangeOfYear
{
    /** Start day. This day is included. */
    DayOfYear startDay;

    /** End day. This day is included. */
    DayOfYear endDay;

    /** If set to `true`, then the specified date range is valid. */
    bool isInclusive;
};
​```

### Time Range of Year

#### Rules

##### `core-bjx9ab` — isInclusive within TimeRangeOfYear
The `isInclusive` values within the substructures shall be set to `true`.

#### Structure TimeRangeOfYear

​```zserio
/** Defines a time range between a start date and time and an end date and time. */
struct TimeRangeOfYear
{
    /** Start day. This day is included. */
    DayOfYear startDay;

    /** Start time. This time is included. */
    TimeOfDay startTime;

    /** End day. This day is included. */
    DayOfYear endDay;

    /** End time. This time is excluded. */
    TimeOfDay endTime;

    /** If set to `true`, then the specified time range is valid. */
    bool isInclusive;
};
​```

### Days, Weeks, Months

#### Structure DaysOfWeek

​```zserio
/** Days of week. Specifies for each day of a week if the attribute is valid. */
struct DaysOfWeek
{
    bool isSunday;
    bool isMonday;
    bool isTuesday;
    bool isWednesday;
    bool isThursday;
    bool isFriday;
    bool isSaturday;
    /** If set to `true`, then the specified days of the week are valid. */
    bool isInclusive;
};
​```

#### Structure DaysOfMonth

​```zserio
/** Days of month. Specifies for each day of a month if the attribute is valid. */
struct DaysOfMonth
{
    bool isDay1;  bool isDay2;  bool isDay3;  bool isDay4;  bool isDay5;
    bool isDay6;  bool isDay7;  bool isDay8;  bool isDay9;  bool isDay10;
    bool isDay11; bool isDay12; bool isDay13; bool isDay14; bool isDay15;
    bool isDay16; bool isDay17; bool isDay18; bool isDay19; bool isDay20;
    bool isDay21; bool isDay22; bool isDay23; bool isDay24; bool isDay25;
    bool isDay26; bool isDay27; bool isDay28; bool isDay29; bool isDay30;
    bool isDay31;
    /** If set to `true`, then the specified days of the month are valid. */
    bool isInclusive;
};
​```

#### Structure DayOfYear

​```zserio
/** Day of year. Defines one day in the year by selecting a month and a day. */
struct DayOfYear
{
    /** Defines the year. If set to `YEAR_INFINITY`, then the condition is valid every year. */
    Year year;

    /** Defines the month of the given year. */
    MonthOfYear month;

    /** Defines the day of the given month. */
    DayOfMonth day;

    /** If set to `true`, then the specified days of the month are valid. */
    bool isInclusive;
};
​```

#### Subtype MonthOfYear

​```zserio
/** Defines a month of the year. Valid values are 1 to 12. 0 is used for durations. */
subtype bit:4 MonthOfYear;
​```

#### Subtype DayOfMonth

​```zserio
/** Defines a single day within a month. Valid values are 1 to 31. */
subtype bit:5 DayOfMonth;
​```

#### Structure MonthsOfYear

​```zserio
/** Months of year. Specifies one or multiple months of the year. */
struct MonthsOfYear
{
    bool january;  bool february; bool march;     bool april;
    bool may;      bool june;     bool july;      bool august;
    bool september; bool october; bool november;  bool december;
    /** If set to `true`, then the specified months are valid. */
    bool isInclusive;
};
​```

#### Structure WeekInMonth

​```zserio
/** Week in month. Specifies a week in a month. Each week starts on a Monday. */
struct WeekInMonth
{
    /** If set to `true`, then the weeks are counted backwards. */
    bool countBackwardWeekInMonth;

    /** Ordinal number of the given week in a month. The first week has ordinal number 0. */
    bit:3 nThWeekInMonth;
};
​```

#### Structure WeekdayInMonth

​```zserio
/** Weekday in month. Specifies a weekday in a month counted forward or backward. */
struct WeekdayInMonth
{
    /** Defines a day of the week, starting with Sunday. Valid values are from 0 to 6. */
    bit:4 dayOfWeek : dayOfWeek <= 6;

    /** If set to `true`, then the weekdays are counted backwards. */
    bool countBackwardWeekdayInMonth;

    /** Counts the number of the given weekday in a month. */
    bit:3 nThWeekdayInMonth;
};
​```

#### Structure CalendarWeek

​```zserio
/**
 * Calendar week. Specifies a calendar weekday according to ISO 8601.
 * Each calendar week starts on a Monday. Calendar week one is the week with the year's first Thursday.
 */
struct CalendarWeek
{
    bit:6 week : week > 0 && week <= 53;
};
​```

#### Subtype OddOrEvenDays

​```zserio
/**
 * Odd or even days. Specifies if a certain restriction applies on odd days only or on even days only.
 * If set to `true`, then the condition applies on odd days only. If set to `false`, then the condition applies on even days only.
 */
subtype bool OddOrEvenDays;
​```

### Time Duration

#### Structure TimeDuration

​```zserio
/** Time duration in years, months, and days. */
struct TimeDuration
{
    /** Up to 30 days. If more days are needed, use months. */
    uint8 days : days <= 30;

    /** Up to 12 months, assuming months with 30 days. If more months are needed, use years. */
    uint8 months : months <= 12;

    /** Is valid for this number of years. */
    uint8 years;
};
​```

#### Structure TimeDurationHours

​```zserio
/** Time duration in hours and minutes to describe validities. */
struct TimeDurationHours
{
    /** Time duration in hours. */
    uint8 hours;

    /** Time duration in minutes. */
    uint8 minutes : minutes < 60;
};
​```

### Fuzzy Time Domain

#### Enumeration FuzzyTimeDomain

​```zserio
/** Supported values for the fuzzy time condition. */
enum uint8 FuzzyTimeDomain
{
    /** Period controlled by an external device. */
    EXTERNAL,
    /** Time that marks the beginning of twilight before sunrise. */
    DAWN,
    /** Time that marks the beginning of twilight after sunset. */
    DUSK,
    /** Any school period (date and hour). */
    SCHOOL,
    /** Holiday period. */
    HOLIDAY,
    WINTER, SPRING, SUMMER, AUTUMN,
    /** Time when water rises to its highest level. */
    HIGH_TIDE,
    /** Time when water stops falling. */
    LOW_TIDE,
    /** Water height above average. */
    HIGH_WATER,
    /** Water height below average. */
    LOW_WATER,
    /** Rainy season. */
    WET,
    /** Dry season. */
    DRY,
    PEAK_HOURS, OFF_PEAK_HOURS,
    MORNING, EVENING_RUSH_HOUR, MORNING_RUSH_HOUR,
    /** The opposite of NIGHT. */
    DAY,
    /** Night begins 30 minutes after sunset and ends 30 minutes before sunrise. */
    NIGHT,
    NON_SCHOOL_HOURS, SCHOOL_HOURS, WHEN_CHILDREN_ARE_PRESENT,
    SUNRISE_TILL_SUNSET, SUNSET_TILL_SUNRISE, AFTERNOON,
    EVENT, MARKET_HOURS, UNDEFINED_OCCASION, RACE_DAYS,
    POLLUTION, EVENING, BUSINESS_HOURS, SKI_SEASON,
    TOURIST_SEASON, CHURCH_HOURS, SUMMER_SCHOOL,
    FUNERAL, HUNTING_SEASON, MILITARY_EXERCISE
};
​```

#### Structure FuzzyTimeDomainCondition

​```zserio
/** Values for the fuzzy time condition with inclusive/exclusive indicator. */
struct FuzzyTimeDomainCondition
{
    /** Defines a fuzzy time condition. */
    FuzzyTimeDomain fuzzyTime;

    /** If set to `true`, then the specified fuzzy time value is valid. */
    bool isInclusive;
};
​```

# Core Conditions

This package defines conditions. Conditions are mainly used to constrain the application of attributes to a certain time, weather, or other constraining domain. Conditions are represented as a type and a value. Some conditions are stored in bitmasks.

Conditions are used in attribute maps, attribute sets, or other structures that have a dedicated conditions list, for example, `TollCostDetails`.

## Using the isInclusive Value

Sometimes it is easier to describe a condition by specifying objects or actors that are not affected. For example, it is easier to express that a passage is prohibited for all vehicles that are not passenger cars rather than listing all the vehicles that are prohibited from passing through. This also has the advantage that the condition covers any vehicle types that are not explicitly listed.

The `isInclusive` does exactly that. The value inverts a condition as follows:

- If `isInclusive` is set to `true`, then the statement expressed by the condition value is left unaltered.
- If `isInclusive` is set to `false`, then the statement expressed by the condition is inverted. The condition applies to all objects except the ones defined in the condition.

**Example:** The bit `TRUCK` in the condition `FREQUENTLY_USED_VEHICLE_TYPES` is set:

- If `isInclusive` is set to `true`, the condition applies to all vehicles that are trucks.
- If `isInclusive` is set to `false`, the condition applies to all vehicles that are not trucks.

## Evaluating Conditions

For conditions that are not stored in bitmasks, only one condition value (n = 1) is evaluated before applying the `isInclusive` value.

The truth values of conditions within one conditions list in an attribute map are logically combined with AND after the `isInclusive` value has been applied. The result is the truth value of that conditions list.

**Example:** To determine if the passage on a road is prohibited for a truck, an application needs to evaluate all `PROHIBITED_PASSAGE` attributes until one of the following applies:

- At least one attribute has a conditions list that evaluates to `true` for trucks. The prohibition applies.
- All conditions for all `PROHIBITED_PASSAGE` attributes assigned to the road evaluate to `false`. None of the `PROHIBITED_PASSAGE` attributes are relevant for trucks.

## Using Bitmasks in Conditions

If the conditions that are used in an attribute are modeled using bitmasks, the following is important:

- If a bit is set, the corresponding value is evaluated. The condition applies if that value matches the corresponding vehicle.
- The results of the bit evaluation are connected by a logical OR. If multiple bits are set, the condition applies if at least one of the values matches the corresponding vehicle.
- If a bit is not set, the corresponding value is ignored.

NDS.Live uses the disjunctive normal form of logical expressions to check whether a condition applies to the individual vehicle.

## Dependencies

​```zserio
package nds.core.conditions;

import nds.core.vehicle.*;
import nds.core.types.*;
​```

## Enumeration ConditionTypeCode

​```zserio
/** Condition Type Code. */
enum uint16 ConditionTypeCode
{
    /** Condition specifies a time range in a day from a start time to an end time. */
    TIME_RANGE_OF_DAY,
    /** Condition specifies a time range in a week from a start day and time to an end day end time. */
    TIME_RANGE_OF_WEEK,
    /** Condition specifies a range of days from a start date to an end date. */
    DATE_RANGE_OF_YEAR,
    /** Condition specifies for each day of a week if the attribute is valid. */
    DAYS_OF_WEEK,
    /** Condition specifies for each day of a month if the attribute is valid. */
    DAYS_OF_MONTH,
    /** Condition specifies one day in the year by selecting a month and a day. */
    DAY_OF_YEAR,
    /** Condition specifies one or multiple months of the year. */
    MONTHS_OF_YEAR,
    /** Condition specifies a week in a month. */
    WEEK_IN_MONTH,
    /** Condition specifies a weekday in a month counted in forward or backward direction. */
    WEEKDAY_IN_MONTH,
    /** Condition specifies a calendar weekday according to ISO 8601. */
    CALENDAR_WEEK,
    /** Condition specifies a time duration in years, months, and days. */
    TIME_DURATION,
    /** Condition specifies if a certain restriction applies on odd days only or on even days only. */
    ODD_OR_EVEN_DAYS,
    /** Condition specifies a time domain that is not controlled by dates but by certain events that are hard to grasp, therefore fuzzy. */
    FUZZY_TIME_DOMAIN,
    /** Condition is weather-related. */
    WEATHER,
    /** Condition applies to vehicle types that are presumed to be the most frequently used types in a map. */
    FREQUENTLY_USED_VEHICLE_TYPES,
    /** Condition applies to non-motorized road users or road users with a low-power engine or low maximum speed. */
    SLOW_ROAD_USERS,
    /** Condition applies to trucks, buses, and other big vehicles. */
    BIG_VEHICLES,
    /** Condition applies to vehicle types for public service vehicles. */
    PUBLIC_SERVICE_VEHICLES,
    /** Condition applies to special vehicles for emergency or military. */
    EMERGENCY_MILITARY_DETAILS,
    /** Condition evaluates extra equipment that is necessary on a vehicle. */
    EQUIPMENT,
    /** Condition evaluates the authorization status of a vehicle. */
    AUTHORIZATION,
    /** Condition evaluates vehicle load types. */
    LOAD,
    /** Condition provides a numerical value for the maximum number of axles. */
    NUM_AXLES,
    /** Condition is related to the occupancy of a vehicle. */
    OCCUPANCY,
    /** Condition provides a numerical value for the maximum vehicle length in centimeters. */
    LENGTH_METRIC,
    /** Condition provides a numerical value for the maximum vehicle length in inch. */
    LENGTH_IMPERIAL,
    /** Condition provides a numerical value for the maximum vehicle height in centimeters. */
    VEHICLE_HEIGHT_METRIC,
    /** Condition provides a numerical value for the maximum vehicle height in inch. */
    VEHICLE_HEIGHT_IMPERIAL,
    /** Condition provides a numerical value for the maximum vehicle width in centimeters. */
    VEHICLE_WIDTH_METRIC,
    /** Condition provides a numerical value for the maximum vehicle width in inch. */
    VEHICLE_WIDTH_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg. */
    WEIGHT_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds. */
    WEIGHT_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg per axle. */
    WEIGHT_PER_AXLE_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds per axle. */
    WEIGHT_PER_AXLE_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg per tandem axle. */
    WEIGHT_PER_TANDEM_AXLE_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds per tandem axle. */
    WEIGHT_PER_TANDEM_AXLE_IMPERIAL,
    /** Condition provides a numerical value in increments of 10 kg per tridem axle. */
    WEIGHT_PER_TRIDEM_AXLE_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds per tridem axle. */
    WEIGHT_PER_TRIDEM_AXLE_IMPERIAL,
    /** Condition specifies a time range of day for each day of the week. */
    TIME_RANGE_OF_WEEKDAYS,
    /** Condition specifies the visibility on the road in predefined ranges of meters. */
    VISIBILITY,
    /** Condition applies based on road or lane surface conditions. */
    SURFACE,
    /** Condition specifies the Euro emission class of a vehicle's engine. */
    EURO_EMISSION_CLASS,
    /** Condition specifies a time duration in hours and minutes. */
    TIME_DURATION_HOURS,
    /** Condition specifies a time range between a start date and time and an end date and time. */
    TIME_RANGE_OF_YEAR,
    /** Condition specifies the exact or maximum number of trailers allowed on a vehicle. */
    NUM_TRAILERS,
    /** Condition specifies the minimum or maximum length of a single trailer in centimeters. */
    TRAILER_LENGTH_METRIC,
    /** Condition specifies the minimum or maximum length of a single trailer in inch. */
    TRAILER_LENGTH_IMPERIAL,
    /** Condition provides a numerical value in cubic centimeters representing engine displacement. */
    ENGINE_DISPLACEMENT,
    /** Condition applies to a specific engine energy type of the vehicle. */
    ENERGY_TYPE,
    /** Condition applies to braked or unbraked trailers. */
    BRAKED_TRAILER,
    /** Condition specifies public buses in more detail. */
    PUBLIC_BUS_TYPE,
    /** Condition specifies the minimum or maximum number of seats in a vehicle. */
    NUM_SEATS,
    /** Condition specifies the maximum number of axles allowed on a trailer. */
    NUM_AXLES_TRAILER,
    /** Condition provides a numerical value in increments of 10 kg for trailers. */
    TRAILER_WEIGHT_METRIC,
    /** Condition provides a numerical value in increments of 10 pounds for trailers. */
    TRAILER_WEIGHT_IMPERIAL,
    /** Condition specifies the maximum noise level of a vehicle in decibels. */
    MAX_VEHICLE_NOISE
};
​```

## Choice ConditionValue

​```zserio
choice ConditionValue(ConditionTypeCode code) on code
{
    case TIME_RANGE_OF_DAY:        TimeRangeOfDay timeRangeOfDay;
    case TIME_RANGE_OF_WEEK:       TimeRangeOfWeek timeRangeOfWeek;
    case DATE_RANGE_OF_YEAR:       DateRangeOfYear dateRangeOfYear;
    case DAYS_OF_WEEK:             DaysOfWeek daysOfWeek;
    case DAYS_OF_MONTH:            DaysOfMonth daysOfMonth;
    case DAY_OF_YEAR:              DayOfYear dayOfYear;
    case MONTHS_OF_YEAR:           MonthsOfYear monthsOfYear;
    case WEEK_IN_MONTH:            WeekInMonth weekInMonth;
    case WEEKDAY_IN_MONTH:         WeekdayInMonth weekdayInMonth;
    case CALENDAR_WEEK:            CalendarWeek calendarWeek;
    case TIME_DURATION:            TimeDuration timeDuration;
    case ODD_OR_EVEN_DAYS:         OddOrEvenDays oddOrEvenDays;
    case FUZZY_TIME_DOMAIN:        FuzzyTimeDomainCondition fuzzyTimeDomain;
    case WEATHER:                  WeatherCondition weather;
    case FREQUENTLY_USED_VEHICLE_TYPES:  FrequentlyUsedVehicleTypesCondition frequentlyUsedVehicles;
    case SLOW_ROAD_USERS:          SlowRoadUsersCondition slowRoadUsers;
    case BIG_VEHICLES:             BigVehiclesCondition bigVehicles;
    case PUBLIC_SERVICE_VEHICLES:  PublicServiceVehiclesCondition publicServiceVehicles;
    case EMERGENCY_MILITARY_DETAILS: EmergencyMilitaryDetailCondition emergencyMilitaryDetails;
    case EQUIPMENT:                EquipmentCondition equipment;
    case AUTHORIZATION:            AuthorizationCondition authorization;
    case LOAD:                     LoadCondition load;
    case NUM_AXLES:                NumAxles numAxles;
    case OCCUPANCY:                Occupancy occupancy;
    case LENGTH_METRIC:            LengthCentimeters vehicleLengthMetric;
    case LENGTH_IMPERIAL:          LengthInch vehicleLengthImperial;
    case VEHICLE_HEIGHT_METRIC:    HeightCentimeters vehicleHeightMetric;
    case VEHICLE_HEIGHT_IMPERIAL:  HeightInch vehicleHeightImperial;
    case VEHICLE_WIDTH_METRIC:     WidthCentimeters vehicleWidthMetric;
    case VEHICLE_WIDTH_IMPERIAL:   WidthInch vehicleWidthImperial;
    case WEIGHT_METRIC:            Weight10Kilogram weightMetric;
    case WEIGHT_IMPERIAL:          Weight10Lbs weightImperial;
    case WEIGHT_PER_AXLE_METRIC:   Weight10Kilogram weightPerAxleMetric;
    case WEIGHT_PER_AXLE_IMPERIAL: Weight10Lbs weightPerAxleImperial;
    case WEIGHT_PER_TANDEM_AXLE_METRIC:   Weight10Kilogram weightPerTandemAxleMetric;
    case WEIGHT_PER_TANDEM_AXLE_IMPERIAL: Weight10Lbs weightPerTandemAxleImperial;
    case WEIGHT_PER_TRIDEM_AXLE_METRIC:   Weight10Kilogram weightPerTridemAxleMetric;
    case WEIGHT_PER_TRIDEM_AXLE_IMPERIAL: Weight10Lbs weightPerTridemAxleImperial;
    case TIME_RANGE_OF_WEEKDAYS:   TimeRangeOfWeekDays timeRangeOfWeekDays;
    case VISIBILITY:               Visibility visibility;
    case SURFACE:                  Surface surface;
    case EURO_EMISSION_CLASS:      EuroEmissionClassCondition euroEmissionClass;
    case TIME_DURATION_HOURS:      TimeDurationHours timeDurationHours;
    case TIME_RANGE_OF_YEAR:       TimeRangeOfYear timeRangeOfYear;
    case NUM_TRAILERS:             NumTrailersCondition numTrailers;
    case TRAILER_LENGTH_METRIC:    TrailerLengthMetricCondition trailerLengthMetric;
    case TRAILER_LENGTH_IMPERIAL:  TrailerLengthImperialCondition trailerLengthImperial;
    case ENGINE_DISPLACEMENT:      EngineDisplacement engineDisplacement;
    case ENERGY_TYPE:              EnergyTypeCondition energyType;
    case BRAKED_TRAILER:           BrakedTrailer brakedTrailer;
    case PUBLIC_BUS_TYPE:          PublicBusTypeCondition publicBusTypes;
    case NUM_SEATS:                NumSeats numSeats;
    case NUM_AXLES_TRAILER:        NumAxlesTrailer numAxlesTrailer;
    case TRAILER_WEIGHT_METRIC:    TrailerWeightMetricCondition trailerWeightMetric;
    case TRAILER_WEIGHT_IMPERIAL:  TrailerWeightImperialCondition trailerWeightImperial;
    case MAX_VEHICLE_NOISE:        VehicleNoiseCondition maxVehicleNoise;
};
​```

## Time-Based Conditions

Time-based conditions define when an attribute is valid. For example, they describe specific dates, time ranges within a day or week, recurring calendar patterns, or durations.

### Time Range of Day

This condition describes a time range in a day from a start time to an end time using hours and minutes. The minimum range that can be defined is 1 minute.

#### Structure TimeRangeOfDay

​```zserio
/** Defines a time range in a day from a start time to an end time using hours and minutes. */
struct TimeRangeOfDay
{
    /** Start time. Included if `isInclusive` is `true`. */
    TimeOfDay startTime;

    /** End time. Excluded if `isInclusive` is `true`. */
    TimeOfDay endTime;

    /** If set to `true`, then the specified time range is valid. */
    bool isInclusive;
};
​```

#### Structure TimeOfDay

​```zserio
/** Defines a point of time in terms of hours and minutes. */
struct TimeOfDay
{
    /** Hours from 0 to 23. */
    uint8 hours : hours <= 23;

    /** Minutes from 0 to 59. */
    uint8 minutes : minutes <= 59;
};
​```

#### Structure TimeRangeOfWeekDays

​```zserio
/** Specifies a time range of day for each day of the week. */
struct TimeRangeOfWeekDays
{
    /** A time range for each week day, in order from Monday to Sunday. */
    TimeRangeOfDay rangeOfWeekDay[7];
};
​```

### Time Range of Week

#### Structure TimeRangeOfWeek

​```zserio
/** Defines a time range in a week using minutes relative to Monday, 0:00. */
struct TimeRangeOfWeek
{
    /** Start time in minutes relative to Monday, 00:00. This time is included. */
    TimeOfWeek startTime;

    /** End time in minutes relative to Monday, 00:00. This time is excluded. */
    TimeOfWeek endTime;
};
​```

#### Subtype TimeOfWeek

​```zserio
/** Measure of time in minutes, relative to Monday, 00:00. */
subtype bit:14 TimeOfWeek;
​```

### Date Range of Year

#### Rules

##### `core-0ah2bi` — isInclusive within DateRangeOfYear
The `isInclusive` values within the substructures shall be set to `true`. For example, `startDay.isInclusive` is always set to `true` within `DateRangeOfYear`.

#### Structure DateRangeOfYear

​```zserio
/** Defines a range of days from a start date to an end date. Minimum range is 1 day. */
struct DateRangeOfYear
{
    /** Start day. This day is included. */
    DayOfYear startDay;

    /** End day. This day is included. */
    DayOfYear endDay;

    /** If set to `true`, then the specified date range is valid. */
    bool isInclusive;
};
​```

### Time Range of Year

#### Rules

##### `core-bjx9ab` — isInclusive within TimeRangeOfYear
The `isInclusive` values within the substructures shall be set to `true`.

#### Structure TimeRangeOfYear

​```zserio
/** Defines a time range between a start date and time and an end date and time. */
struct TimeRangeOfYear
{
    /** Start day. This day is included. */
    DayOfYear startDay;

    /** Start time. This time is included. */
    TimeOfDay startTime;

    /** End day. This day is included. */
    DayOfYear endDay;

    /** End time. This time is excluded. */
    TimeOfDay endTime;

    /** If set to `true`, then the specified time range is valid. */
    bool isInclusive;
};
​```

### Days, Weeks, Months

#### Structure DaysOfWeek

​```zserio
/** Days of week. Specifies for each day of a week if the attribute is valid. */
struct DaysOfWeek
{
    bool isSunday;
    bool isMonday;
    bool isTuesday;
    bool isWednesday;
    bool isThursday;
    bool isFriday;
    bool isSaturday;
    /** If set to `true`, then the specified days of the week are valid. */
    bool isInclusive;
};
​```

#### Structure DaysOfMonth

​```zserio
/** Days of month. Specifies for each day of a month if the attribute is valid. */
struct DaysOfMonth
{
    bool isDay1;  bool isDay2;  bool isDay3;  bool isDay4;  bool isDay5;
    bool isDay6;  bool isDay7;  bool isDay8;  bool isDay9;  bool isDay10;
    bool isDay11; bool isDay12; bool isDay13; bool isDay14; bool isDay15;
    bool isDay16; bool isDay17; bool isDay18; bool isDay19; bool isDay20;
    bool isDay21; bool isDay22; bool isDay23; bool isDay24; bool isDay25;
    bool isDay26; bool isDay27; bool isDay28; bool isDay29; bool isDay30;
    bool isDay31;
    /** If set to `true`, then the specified days of the month are valid. */
    bool isInclusive;
};
​```

#### Structure DayOfYear

​```zserio
/** Day of year. Defines one day in the year by selecting a month and a day. */
struct DayOfYear
{
    /** Defines the year. If set to `YEAR_INFINITY`, then the condition is valid every year. */
    Year year;

    /** Defines the month of the given year. */
    MonthOfYear month;

    /** Defines the day of the given month. */
    DayOfMonth day;

    /** If set to `true`, then the specified days of the month are valid. */
    bool isInclusive;
};
​```

#### Subtype MonthOfYear

​```zserio
/** Defines a month of the year. Valid values are 1 to 12. 0 is used for durations. */
subtype bit:4 MonthOfYear;
​```

#### Subtype DayOfMonth

​```zserio
/** Defines a single day within a month. Valid values are 1 to 31. */
subtype bit:5 DayOfMonth;
​```

#### Structure MonthsOfYear

​```zserio
/** Months of year. Specifies one or multiple months of the year. */
struct MonthsOfYear
{
    bool january;  bool february; bool march;     bool april;
    bool may;      bool june;     bool july;      bool august;
    bool september; bool october; bool november;  bool december;
    /** If set to `true`, then the specified months are valid. */
    bool isInclusive;
};
​```

#### Structure WeekInMonth

​```zserio
/** Week in month. Specifies a week in a month. Each week starts on a Monday. */
struct WeekInMonth
{
    /** If set to `true`, then the weeks are counted backwards. */
    bool countBackwardWeekInMonth;

    /** Ordinal number of the given week in a month. The first week has ordinal number 0. */
    bit:3 nThWeekInMonth;
};
​```

#### Structure WeekdayInMonth

​```zserio
/** Weekday in month. Specifies a weekday in a month counted forward or backward. */
struct WeekdayInMonth
{
    /** Defines a day of the week, starting with Sunday. Valid values are from 0 to 6. */
    bit:4 dayOfWeek : dayOfWeek <= 6;

    /** If set to `true`, then the weekdays are counted backwards. */
    bool countBackwardWeekdayInMonth;

    /** Counts the number of the given weekday in a month. */
    bit:3 nThWeekdayInMonth;
};
​```

#### Structure CalendarWeek

​```zserio
/**
 * Calendar week. Specifies a calendar weekday according to ISO 8601.
 * Each calendar week starts on a Monday. Calendar week one is the week with the year's first Thursday.
 */
struct CalendarWeek
{
    bit:6 week : week > 0 && week <= 53;
};
​```

#### Subtype OddOrEvenDays

​```zserio
/**
 * Odd or even days. Specifies if a certain restriction applies on odd days only or on even days only.
 * If set to `true`, then the condition applies on odd days only. If set to `false`, then the condition applies on even days only.
 */
subtype bool OddOrEvenDays;
​```

### Time Duration

#### Structure TimeDuration

​```zserio
/** Time duration in years, months, and days. */
struct TimeDuration
{
    /** Up to 30 days. If more days are needed, use months. */
    uint8 days : days <= 30;

    /** Up to 12 months, assuming months with 30 days. If more months are needed, use years. */
    uint8 months : months <= 12;

    /** Is valid for this number of years. */
    uint8 years;
};
​```

#### Structure TimeDurationHours

​```zserio
/** Time duration in hours and minutes to describe validities. */
struct TimeDurationHours
{
    /** Time duration in hours. */
    uint8 hours;

    /** Time duration in minutes. */
    uint8 minutes : minutes < 60;
};
​```

### Fuzzy Time Domain

#### Enumeration FuzzyTimeDomain

​```zserio
/** Supported values for the fuzzy time condition. */
enum uint8 FuzzyTimeDomain
{
    /** Period controlled by an external device. */
    EXTERNAL,
    /** Time that marks the beginning of twilight before sunrise. */
    DAWN,
    /** Time that marks the beginning of twilight after sunset. */
    DUSK,
    /** Any school period (date and hour). */
    SCHOOL,
    /** Holiday period. */
    HOLIDAY,
    WINTER, SPRING, SUMMER, AUTUMN,
    /** Time when water rises to its highest level. */
    HIGH_TIDE,
    /** Time when water stops falling. */
    LOW_TIDE,
    /** Water height above average. */
    HIGH_WATER,
    /** Water height below average. */
    LOW_WATER,
    /** Rainy season. */
    WET,
    /** Dry season. */
    DRY,
    PEAK_HOURS, OFF_PEAK_HOURS,
    MORNING, EVENING_RUSH_HOUR, MORNING_RUSH_HOUR,
    /** The opposite of NIGHT. */
    DAY,
    /** Night begins 30 minutes after sunset and ends 30 minutes before sunrise. */
    NIGHT,
    NON_SCHOOL_HOURS, SCHOOL_HOURS, WHEN_CHILDREN_ARE_PRESENT,
    SUNRISE_TILL_SUNSET, SUNSET_TILL_SUNRISE, AFTERNOON,
    EVENT, MARKET_HOURS, UNDEFINED_OCCASION, RACE_DAYS,
    POLLUTION, EVENING, BUSINESS_HOURS, SKI_SEASON,
    TOURIST_SEASON, CHURCH_HOURS, SUMMER_SCHOOL,
    FUNERAL, HUNTING_SEASON, MILITARY_EXERCISE
};
​```

#### Structure FuzzyTimeDomainCondition

​```zserio
/** Values for the fuzzy time condition with inclusive/exclusive indicator. */
struct FuzzyTimeDomainCondition
{
    /** Defines a fuzzy time condition. */
    FuzzyTimeDomain fuzzyTime;

    /** If set to `true`, then the specified fuzzy time value is valid. */
    bool isInclusive;
};
​```

## Environmental Conditions

### Structure WeatherCondition

```zserio
/** Weather-related condition. */
struct WeatherCondition
{
    /** Weather. */
    Weather weather;

    /**
      If set to `true`, then the specified weather condition is valid.
      If set to `false`, then the specified weather condition is absent.
    */
    bool isInclusive;
};
```

### Enumeration Weather

```zserio
/** Indicator of the weather condition. */
enum uint8 Weather
{
    SNOW,
    RAIN,
    SUNSHINE,
    FOG,
    THAW,
    STRONG_WIND,
    AVALANCHE,

    /** Value can be assigned to features that are weather independent. */
    INDEPENDENT,
    ICE
};
```

### Enumeration Visibility

```zserio
/**
  Road visibility conditions. Define the visibility on the road in
  predefined ranges of meters.
*/
enum uint8 Visibility
{
    /** Clear visibility. */
    CLEAR,

    /** Visibility is less than 5 meters. */
    LESS_THAN_5M,

    /** Visibility is less than 25 meters. */
    LESS_THAN_25M,

    /** Visibility is less than 50 meters. */
    LESS_THAN_50M,

    /** Visibility is less than 100 meters. */
    LESS_THAN_100M
};
```

### Enumeration Surface

```zserio
/** Road or lane surface conditions. */
enum uint8 Surface
{
    /** Road surface is clear. */
    CLEAR,

    /** Road surface is covered with snow. */
    SNOW_COVERED,

    /** Road surface is covered with a solid layer of ice. */
    ICE,

    /** Road surface is covered with rain. */
    RAIN_COVERED,

    /** Hazardous road surface conditions. */
    HAZARDOUS,

    /** Road surface is flooded. */
    FLOODING,

    /** Risk of aquaplaning. */
    AQUAPLANING,

    /** Hazards because of water on the road surface. */
    SURFACE_WATER_HAZARD,

    /** Road is slippery. */
    SLIPPERY_ROAD,

    /** Road surface is covered with mud. */
    MUD_ON_ROAD,

    /** Road surface is covered with gravel or stone fragments. */
    LOOSE_CHIPPINGS,

    /** Road surface is covered with oil. */
    OIL_ON_ROAD,

    /** Road surface is covered with petrol. */
    PETROL_ON_ROAD,

    /** Road surface is covered with black ice, that is, a thin and transparent layer of ice. */
    BLACK_ICE,

    /** Snow drifts are present on the road. */
    SNOW_DRIFTS,

    /** Icy patches on the road surface. */
    ICY_PATCHES,

    /** Objects on the road surface. */
    OBJECTS_ON_ROAD,

    /** Shed loads on the road surface, that is, one or more vehicles have lost their load. */
    SHED_LOADS,

    /** Fallen trees lie on the road. */
    FALLEN_TREES,

    /** An avalanche is going down or went down and is covering the road. */
    AVALANCHES,

    /** Rocks are falling or have fallen and are covering the road. */
    ROCKS,

    /** A landslide is going down or went down and is covering the road. */
    LANDSLIPS,

    /** Animals are present on the road. */
    ANIMALS_ON_ROAD,

    /** People are present on the road. */
    PEOPLE_ON_ROAD,

    /** Children are present on the road. */
    CHILDREN_ON_ROAD,

    /** Cyclists are present on the road. */
    CYCLISTS_ON_ROAD,

    /** Large animals are present on the road. */
    LARGE_ANIMALS_ON_ROAD,

    /** A herd of animals is present on the road. */
    HERD_OF_ANIMALS_ON_ROAD,

    /** Stone-throwing people are present along the road. */
    STONE_THROWING_PERSONS,

    /** Broken down vehicles are present on the road. */
    BROKEN_DOWN_VEHICLES
};
```

## Vehicle-Specific Conditions

Conditions can be assigned to specific groups of vehicles or vehicles with specific properties or types of equipment.

### Structure FrequentlyUsedVehicleTypesCondition

```zserio
/**
  Frequently used vehicle types. This condition applies to vehicle types that
  are presumed to be the most frequently used types in a map.
*/
struct FrequentlyUsedVehicleTypesCondition
{
    /** Frequently used vehicle types. */
    FrequentlyUsedVehicleTypes vehicleTypes;

    /**
      If set to `true`, then the condition is valid for all specified vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure SlowRoadUsersCondition

```zserio
/**
  Slow road users. This condition applies to non-motorized road users or
  road users with a low-power engine or low maximum speed.
*/
struct SlowRoadUsersCondition
{
    /** Slow road user types. */
    SlowRoadUserTypes slowRoadUsers;

    /**
      If set to `true`, then the condition is valid for all specified vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure BigVehiclesCondition

```zserio
/**
  Big vehicles. This condition applies to trucks, buses, and other big vehicles.
*/
struct BigVehiclesCondition
{
    /** Big vehicle types. */
    BigVehicleTypes bigVehicles;

    /**
      If set to `true`, then the condition is valid for all specified vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure PublicServiceVehiclesCondition

```zserio
/**
  Public service vehicles. This condition applies to vehicle types for
  public service vehicles.
*/
struct PublicServiceVehiclesCondition
{
    /** Public service vehicle types. */
    PublicServiceVehicleTypes vehicles;

    /**
      If set to `true`, then the condition is valid for all specified vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure EmergencyMilitaryDetailCondition

```zserio
/**
  Emergency and military vehicle detail types. This condition applies to
  special vehicles for emergency or military.
*/
struct EmergencyMilitaryDetailCondition
{
    /** Emergency and military vehicle detail types. */
    EmergencyMilitaryDetailTypes vehicles;

    /**
      If set to `true`, then the condition is valid for all specified vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure EquipmentCondition

```zserio
/**
  Equipment. This condition evaluates extra equipment that is necessary on a vehicle.
*/
struct EquipmentCondition
{
    /** Equipment of a vehicle. */
    Equipment equipment;

    /**
      If set to `true`, then the condition is valid for all specified vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure AuthorizationCondition

```zserio
/**
  Authorization. This condition evaluates the authorization status of a vehicle.
  Authorization is useful to express prohibitions.
*/
struct AuthorizationCondition
{
    /** Authorization definition for vehicles. */
    Authorization authorization;

    /**
      If set to `true`, then the condition is valid for all specified authorized vehicle types.
      If set to `false`, then the condition is valid for all vehicles types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure LoadCondition

```zserio
/**
  Vehicle load. This condition evaluates vehicle load types.
*/
struct LoadCondition
{
    /** Load of the vehicle. */
    LoadType load;

    /**
      If set to `true`, then the condition is valid for all specified load types.
      If set to `false`, then the condition is valid for all load types except the specified ones.
    */
    bool isInclusive;
};
```

### Subtype NumAxles

```zserio
/**
  Number of axles. This condition provides a numerical value for the
  maximum number of axles that is allowed.
*/
subtype uint8 NumAxles;
```

### Subtype NumAxlesTrailer

```zserio
/**
  Number of axles per trailer. This condition provides a numerical value for the
  maximum number of axles that is allowed per trailer.
*/
subtype uint8 NumAxlesTrailer;
```

### Structure Occupancy

```zserio
/**
  Occupancy. Specifies conditions related to the occupancy of a vehicle,
  that is, the number of persons in a vehicle.
*/
struct Occupancy
{
    /** Occupancy count of vehicles. */
    OccupancyCount occupancyCount;

    /**
      If set to `true`, then the condition is valid for the specified occupancy count.
      If set to `false`, then the condition is valid for any occupancy count except the specified one.
    */
    bool isInclusive;
};
```

### Enumeration OccupancyCount

```zserio
/** Definition of occupancy count of vehicles. */
enum bit:3 OccupancyCount
{
    /** At least two persons are in the vehicle. */
    TWO_PERSONS,

    /** At least three persons are in the vehicle. */
    THREE_PERSONS,

    /** At least four persons are in the vehicle. */
    FOUR_PERSONS,

    /** At least five persons are in the vehicle. */
    FIVE_PERSONS,

    /** At least six persons are in the vehicle. */
    SIX_PERSONS,

    /** At least seven persons are in the vehicle. */
    SEVEN_PERSONS,

    /** At least eight persons are in the vehicle. */
    EIGHT_PERSONS
};
```

### Subtype EuroEmissionClassCondition

```zserio
/**
  Euro emission class of a vehicle's engine. Set all bits in the mask
  to which the condition applies.
*/
subtype VehicleEuroEmissionClass EuroEmissionClassCondition;
```

#### Rules

**core-3zyb0x — Usage Of NUM_TRAILERS:**

> `NUM_TRAILERS` shall only be used in combination with the condition `EQUIPMENT.TRAILER`.

### Structure NumTrailersCondition

```zserio
/** Condition representing the number of trailers of a vehicle. */
struct NumTrailersCondition
{
    /** Number of trailers. */
    NumTrailers numTrailers;

    /**
      If set to `true`, then the condition is valid for the specified number of trailers and more.
      If set to `false`, then the condition is valid for less trailers than the specified number.
    */
    bool isInclusive;
};
```

### Structure TrailerLengthMetricCondition

```zserio
/** Condition for trailer lengths in centimeters. */
struct TrailerLengthMetricCondition
{
    /**
      Number of the trailer the condition is valid for.
      Counting starts at 0 for the first trailer.
    */
    bit:2 trailerNumber;

    /** Length of the trailer. */
    TrailerLengthMetric length;

    /**
      If set to `true`, then the condition is valid for the minimum length of the respective trailer.
      If set to `false`, then the condition is valid for the maximum length of the respective trailer.
    */
    bool isInclusive;
};
```

### Structure TrailerLengthImperialCondition

```zserio
/** Condition for trailer lengths in inches. */
struct TrailerLengthImperialCondition
{
    /**
      Number of the trailer the condition is valid for.
      Counting starts at 0 for the first trailer.
    */
    bit:2 trailerNumber;

    /** Length of the trailer. */
    TrailerLengthImperial length;

    /**
      If set to `true`, then the condition is valid for the minimum length of the respective trailer.
      If set to `false`, then the condition is valid for the maximum length of the respective trailer.
    */
    bool isInclusive;
};
```

### Structure EnergyTypeCondition

```zserio
/** Condition describing the energy type of the vehicle's engine. */
struct EnergyTypeCondition
{
    /** The energy type of the engine. */
    EnergyType energyType;

    /**
      If set to `true`, then the condition is valid for all specified energy types.
      If set to `false`, then the condition is valid for all energy types except the specified ones.
    */
    bool isInclusive;
};
```

### Subtype BrakedTrailer

```zserio
/**
  Condition for vehicles with braked trailers.
  If set to `true`, then the condition is valid for vehicles equipped with braked trailers.
  If set to `false`, then the condition is valid for vehicles equipped with unbraked trailers.
*/
subtype bool BrakedTrailer;
```

### Structure PublicBusTypeCondition

```zserio
/** Condition describing public bus types in more detail. */
struct PublicBusTypeCondition
{
    /** Type of public bus. */
    PublicBusType type;

    /**
      If set to `true`, then the condition is valid for all specified public bus types.
      If set to `false`, then the condition is valid for all public bus types except the specified ones.
    */
    bool isInclusive;
};
```

### Structure TrailerWeightMetricCondition

```zserio
struct TrailerWeightMetricCondition
{
    /**
      Number of the trailer the condition is valid for.
      Counting starts at 0 for the first trailer.
    */
    bit:2 trailerNumber;

    /** Weight of the trailer. */
    TrailerWeightMetric weight;

    /**
      If set to `true`, then the condition is valid for the minimum weight of the respective trailer.
      If set to `false`, then the condition is valid for the maximum weight of the respective trailer.
    */
    bool isInclusive;
};
```

### Structure TrailerWeightImperialCondition

```zserio
struct TrailerWeightImperialCondition
{
    /**
      Number of the trailer the condition is valid for.
      Counting starts at 0 for the first trailer.
    */
    bit:2 trailerNumber;

    /** Weight of the trailer. */
    TrailerWeightImperial weight;

    /**
      If set to `true`, then the condition is valid for the minimum weight of the respective trailer.
      If set to `false`, then the condition is valid for the maximum weight of the respective trailer.
    */
    bool isInclusive;
};
```

### Structure SeatsCondition

```zserio
struct SeatsCondition
{
    /** Number of seats in the vehicle. */
    NumSeats numSeats;

    /**
      If set to `true`, then the condition is valid for the specified number of seats and more.
      If set to `false`, then the condition is valid for fewer seats than the specified number.
    */
    bool isInclusive;
};
```

### Subtype NumSeats

```zserio
/** Number of seats in a vehicle for conditions. */
subtype uint8 NumSeats;
```

### Structure VehicleNoiseCondition

```zserio
struct VehicleNoiseCondition
{
    /** Vehicle noise in decibels, db(A). */
    VehicleNoise noise;

    /**
      If set to `true`, then the condition is valid for the specified noise level and more.
      If set to `false`, then the condition is valid for less noise than the specified level.
    */
    bool isInclusive;
};
```

### Subtype VehicleNoise

```zserio
/** Vehicle noise in decibels, that is, db(A). */
subtype uint8 VehicleNoise;
```
# ADAS Instantiations

This helper package instantiates templates that are used in the ADAS module. The helper package ensures that template instantiations in the generated code are put in the correct module and do not generate implicit dependencies.

## Dependencies

```zserio
package nds.adas.instantiations;

import nds.road.reference.types.*;
import nds.road.reference.location.*;
import nds.lane.reference.types.*;
import nds.core.attributemap.*;
import nds.adas.attributes.*;
import nds.adas.properties.*;
```

## Attribute Metadata Instantiations

```zserio
instantiate AttributeMetadata<AdasRoadAttributeType, AdasPropertyType> AdasRoadAttributeMetadata;
instantiate AttributeMetadata<AdasTransitionAttributeType, AdasPropertyType> AdasTransitionAttributeMetadata;
instantiate AttributeMetadata<AdasLaneTransitionAttributeType, AdasPropertyType> AdasLaneTransitionAttributeMetadata;
instantiate AttributeMetadata<AdasLaneAttributeType, AdasPropertyType> AdasLaneAttributeMetadata;
```

## Attribute Map List Instantiations

```zserio
instantiate AttributeMapList<RoadReference, Validity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadAttributeMapList;
instantiate AttributeMapList<TransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasTransitionAttributeMapList;
instantiate AttributeMapList<LaneGroupTransitionReference, Validity, AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneTransitionAttributeMapList;
instantiate AttributeMapList<LaneGroupId, LaneGroupRangeValidity, AdasLaneAttributeType, AdasLaneAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneAttributeMapList;
instantiate AttributeMapList<RoadLocationReference, RoadLocationRangeValidity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationAttributeMapList;
instantiate AttributeMapList<RoadLocationTransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationTransitionAttributeMapList;
```

## Attribute Map List Header Instantiations

```zserio
instantiate AttributeMapListHeader<AdasRoadAttributeType> AdasRoadAttributeMapListHeader;
instantiate AttributeMapListHeader<AdasTransitionAttributeType> AdasTransitionAttributeMapListHeader;
instantiate AttributeMapListHeader<AdasLaneTransitionAttributeType> AdasLaneTransitionAttributeMapListHeader;
instantiate AttributeMapListHeader<AdasLaneAttributeType> AdasLaneAttributeMapListHeader;
```

## Attribute Map Instantiations

```zserio
instantiate AttributeMap<RoadReference, Validity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadAttributeMap;
instantiate AttributeMap<TransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasTransitionAttributeMap;
instantiate AttributeMap<LaneGroupTransitionReference, Validity, AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneTransitionAttributeMap;
instantiate AttributeMap<LaneGroupId, LaneGroupRangeValidity, AdasLaneAttributeType, AdasLaneAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneAttributeMap;
instantiate AttributeMap<RoadLocationReference, RoadLocationRangeValidity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationAttributeMap;
instantiate AttributeMap<RoadLocationTransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationTransitionAttributeMap;
```

## Attribute Instantiations

```zserio
instantiate Attribute<AdasRoadAttributeType, AdasRoadAttributeValue> AdasRoadAttribute;
instantiate Attribute<AdasTransitionAttributeType, AdasTransitionAttributeValue> AdasTransitionAttribute;
instantiate Attribute<AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue> AdasLaneTransitionAttribute;
instantiate Attribute<AdasLaneAttributeType, AdasLaneAttributeValue> AdasLaneAttribute;
```

## Property Instantiations

```zserio
instantiate Property<AdasPropertyType, AdasPropertyValue> AdasProperty;
instantiate PropertyList<AdasPropertyType, AdasPropertyValue> AdasPropertyList;
```

## Attribute Set Instantiations

```zserio
instantiate AttributeSet<AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadAttributeSet;
instantiate AttributeSet<AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasTransitionAttributeSet;
instantiate AttributeSet<AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneTransitionAttributeSet;
instantiate AttributeSet<AdasLaneAttributeType, AdasLaneAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneAttributeSet;
```

## Full Attribute Instantiations

```zserio
instantiate FullAttribute<AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadFullAttribute;
instantiate FullAttribute<AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasTransitionFullAttribute;
instantiate FullAttribute<AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneTransitionFullAttribute;
instantiate FullAttribute<AdasLaneAttributeType, AdasLaneAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneFullAttribute;
```

## Attribute Set Map Instantiations

```zserio
instantiate AttributeSetMap<RoadReference, Validity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadAttributeSetMap;
instantiate AttributeSetMap<TransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasTransitionAttributeSetMap;
instantiate AttributeSetMap<LaneGroupTransitionReference, Validity, AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneTransitionAttributeSetMap;
instantiate AttributeSetMap<LaneGroupId, LaneGroupRangeValidity, AdasLaneAttributeType, AdasLaneAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneAttributeSetMap;
instantiate AttributeSetMap<RoadLocationReference, RoadLocationRangeValidity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationAttributeSetMap;
instantiate AttributeSetMap<RoadLocationTransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationTransitionAttributeSetMap;
```

## Attribute Set List Instantiations

```zserio
instantiate AttributeSetList<RoadReference, Validity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadAttributeSetList;
instantiate AttributeSetList<TransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasTransitionAttributeSetList;
instantiate AttributeSetList<LaneGroupTransitionReference, Validity, AdasLaneTransitionAttributeType, AdasLaneTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneTransitionAttributeSetList;
instantiate AttributeSetList<LaneGroupId, LaneGroupRangeValidity, AdasLaneAttributeType, AdasLaneAttributeValue, AdasPropertyType, AdasPropertyValue> AdasLaneAttributeSetList;
instantiate AttributeSetList<RoadLocationReference, RoadLocationRangeValidity, AdasRoadAttributeType, AdasRoadAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationAttributeSetList;
instantiate AttributeSetList<RoadLocationTransitionReference, Validity, AdasTransitionAttributeType, AdasTransitionAttributeValue, AdasPropertyType, AdasPropertyValue> AdasRoadLocationTransitionAttributeSetList;
```
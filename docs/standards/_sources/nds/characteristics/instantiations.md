# Characteristics Instantiations

This helper package instantiates templates that are used in the Characteristics module. The helper package ensures that template instantiations in the generated code are put in the correct module and do not generate implicit dependencies.

## Dependencies

​```zserio
package nds.characteristics.instantiations;

import nds.road.reference.types.*;
import nds.road.reference.location.*;
import nds.lane.reference.types.*;
import nds.display.reference.types.*;
import nds.core.attributemap.*;
import nds.characteristics.attributes.*;
import nds.characteristics.properties.*;
​```

## Attribute Metadata Instantiations

​```zserio
instantiate AttributeMetadata<CharacsRoadRangeAttributeType, CharacsPropertyType> CharacsRoadRangeAttributeMetadata;

instantiate AttributeMetadata<CharacsRoadPositionAttributeType, CharacsPropertyType> CharacsRoadPositionAttributeMetadata;

instantiate AttributeMetadata<CharacsLaneRangeAttributeType, CharacsPropertyType> CharacsLaneRangeAttributeMetadata;

instantiate AttributeMetadata<CharacsLanePositionAttributeType, CharacsPropertyType> CharacsLanePositionAttributeMetadata;

instantiate AttributeMetadata<CharacsDisplayLineRangeAttributeType, CharacsPropertyType> CharacsDisplayLineRangeAttributeMetadata;

instantiate AttributeMetadata<CharacsDisplayLinePositionAttributeType, CharacsPropertyType> CharacsDisplayLinePositionAttributeMetadata;

instantiate AttributeMetadata<CharacsTransitionAttributeType, CharacsPropertyType> CharacsTransitionAttributeMetadata;
​```

## Attribute Map List Instantiations

​```zserio
instantiate AttributeMapList<RoadReference, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadPositionAttributeMapList;

instantiate AttributeMapList<RoadReferenceIndirect, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadPositionAttributeMapList;

instantiate AttributeMapList<RoadReference, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadRangeAttributeMapList;

instantiate AttributeMapList<RoadReferenceIndirect, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadRangeAttributeMapList;

instantiate AttributeMapList<LaneGroupId, LaneGroupRangeValidity,
    CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLaneRangeAttributeMapList;

instantiate AttributeMapList<LaneGroupId, LaneGroupPositionValidity,
    CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLanePositionAttributeMapList;

instantiate AttributeMapList<RoadLocationReference, RoadLocationRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationRangeAttributeMapList;

instantiate AttributeMapList<RoadLocationReference, RoadLocationPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationPositionAttributeMapList;

instantiate AttributeMapList<DisplayLineReference, DisplayLineRangeValidity,
    CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLineRangeAttributeMapList;

instantiate AttributeMapList<DisplayLineReference, DisplayLinePositionValidity,
    CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLinePositionAttributeMapList;

instantiate AttributeMapList<TransitionReference, Validity,
    CharacsTransitionAttributeType, CharacsTransitionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsTransitionAttributeMapList;
​```

## Attribute Map List Header Instantiations

​```zserio
instantiate AttributeMapListHeader<CharacsRoadPositionAttributeType> CharacsRoadPositionAttributeMapListHeader;
instantiate AttributeMapListHeader<CharacsRoadRangeAttributeType> CharacsRoadRangeAttributeMapListHeader;
instantiate AttributeMapListHeader<CharacsLaneRangeAttributeType> CharacsLaneRangeAttributeMapListHeader;
instantiate AttributeMapListHeader<CharacsLanePositionAttributeType> CharacsLanePositionAttributeMapListHeader;
instantiate AttributeMapListHeader<CharacsDisplayLineRangeAttributeType> CharacsDisplayLineRangeAttributeMapListHeader;
instantiate AttributeMapListHeader<CharacsDisplayLinePositionAttributeType> CharacsDisplayLinePositionAttributeMapListHeader;
instantiate AttributeMapListHeader<CharacsTransitionAttributeType> CharacsTransitionAttributeMapListHeader;
​```

## Attribute Map Instantiations

​```zserio
instantiate AttributeMap<RoadReference, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadPositionAttributeMap;

instantiate AttributeMap<RoadReferenceIndirect, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadPositionAttributeMap;

instantiate AttributeMap<RoadReference, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadRangeAttributeMap;

instantiate AttributeMap<RoadReferenceIndirect, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadRangeAttributeMap;

instantiate AttributeMap<LaneGroupId, LaneGroupRangeValidity,
    CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLaneRangeAttributeMap;

instantiate AttributeMap<LaneGroupId, LaneGroupPositionValidity,
    CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLanePositionAttributeMap;

instantiate AttributeMap<RoadLocationReference, RoadLocationRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationRangeAttributeMap;

instantiate AttributeMap<RoadLocationReference, RoadLocationPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationPositionAttributeMap;

instantiate AttributeMap<DisplayLineReference, DisplayLineRangeValidity,
    CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLineRangeAttributeMap;

instantiate AttributeMap<DisplayLineReference, DisplayLinePositionValidity,
    CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLinePositionAttributeMap;

instantiate AttributeMap<TransitionReference, Validity,
    CharacsTransitionAttributeType, CharacsTransitionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsTransitionAttributeMap;
​```

## Attribute Instantiations

​```zserio
instantiate Attribute<CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue> CharacsRoadRangeAttribute;
instantiate Attribute<CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue> CharacsRoadPositionAttribute;
instantiate Attribute<CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue> CharacsLaneRangeAttribute;
instantiate Attribute<CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue> CharacsLanePositionAttribute;
instantiate Attribute<CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue> CharacsDisplayLineRangeAttribute;
instantiate Attribute<CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue> CharacsDisplayLinePositionAttribute;
instantiate Attribute<CharacsTransitionAttributeType, CharacsTransitionAttributeValue> CharacsTransitionAttribute;
​```

## Property Instantiation

​```zserio
instantiate Property<CharacsPropertyType, CharacsPropertyValue> CharacsProperty;
​```

## Attribute Set Instantiations

​```zserio
instantiate AttributeSet<CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadRangeAttributeSet;

instantiate AttributeSet<CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadPositionAttributeSet;

instantiate AttributeSet<CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLaneRangeAttributeSet;

instantiate AttributeSet<CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLanePositionAttributeSet;

instantiate AttributeSet<CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLineRangeAttributeSet;

instantiate AttributeSet<CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLinePositionAttributeSet;

instantiate AttributeSet<CharacsTransitionAttributeType, CharacsTransitionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsTransitionAttributeSet;
​```

## Full Attribute Instantiations

​```zserio
instantiate FullAttribute<CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadRangeFullAttribute;

instantiate FullAttribute<CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadPositionFullAttribute;

instantiate FullAttribute<CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLaneRangeFullAttribute;

instantiate FullAttribute<CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLanePositionFullAttribute;

instantiate FullAttribute<CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLineRangeFullAttribute;

instantiate FullAttribute<CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLinePositionFullAttribute;

instantiate FullAttribute<CharacsTransitionAttributeType, CharacsTransitionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsTransitionFullAttribute;
​```

## Property List Instantiation

​```zserio
instantiate PropertyList<CharacsPropertyType, CharacsPropertyValue> CharacsPropertyList;
​```

## Attribute Set Map Instantiations

​```zserio
instantiate AttributeSetMap<RoadReference, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadRangeAttributeSetMap;

instantiate AttributeSetMap<RoadReferenceIndirect, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadRangeAttributeSetMap;

instantiate AttributeSetMap<RoadReference, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadPositionAttributeSetMap;

instantiate AttributeSetMap<RoadReferenceIndirect, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadPositionAttributeSetMap;

instantiate AttributeSetMap<LaneGroupId, LaneGroupRangeValidity,
    CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLaneRangeAttributeSetMap;

instantiate AttributeSetMap<LaneGroupId, LaneGroupPositionValidity,
    CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLanePositionAttributeSetMap;

instantiate AttributeSetMap<RoadLocationReference, RoadLocationRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationRangeAttributeSetMap;

instantiate AttributeSetMap<RoadLocationReference, RoadLocationPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationPositionAttributeSetMap;

instantiate AttributeSetMap<DisplayLineReference, DisplayLineRangeValidity,
    CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLineRangeAttributeSetMap;

instantiate AttributeSetMap<DisplayLineReference, DisplayLinePositionValidity,
    CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLinePositionAttributeSetMap;

instantiate AttributeSetMap<TransitionReference, Validity,
    CharacsTransitionAttributeType, CharacsTransitionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsTransitionAttributeSetMap;
​```

## Attribute Set List Instantiations

​```zserio
instantiate AttributeSetList<RoadReference, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadPositionAttributeSetList;

instantiate AttributeSetList<RoadReferenceIndirect, RoadPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadPositionAttributeSetList;

instantiate AttributeSetList<RoadReference, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadRangeAttributeSetList;

instantiate AttributeSetList<RoadReferenceIndirect, RoadRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsIndirectRoadRangeAttributeSetList;

instantiate AttributeSetList<LaneGroupId, LaneGroupRangeValidity,
    CharacsLaneRangeAttributeType, CharacsLaneRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLaneRangeAttributeSetList;

instantiate AttributeSetList<LaneGroupId, LaneGroupPositionValidity,
    CharacsLanePositionAttributeType, CharacsLanePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsLanePositionAttributeSetList;

instantiate AttributeSetList<RoadLocationReference, RoadLocationRangeValidity,
    CharacsRoadRangeAttributeType, CharacsRoadRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationRangeAttributeSetList;

instantiate AttributeSetList<RoadLocationReference, RoadLocationPositionValidity,
    CharacsRoadPositionAttributeType, CharacsRoadPositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsRoadLocationPositionAttributeSetList;

instantiate AttributeSetList<DisplayLineReference, DisplayLinePositionValidity,
    CharacsDisplayLinePositionAttributeType, CharacsDisplayLinePositionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLinePositionAttributeSetList;

instantiate AttributeSetList<DisplayLineReference, DisplayLineRangeValidity,
    CharacsDisplayLineRangeAttributeType, CharacsDisplayLineRangeAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsDisplayLineRangeAttributeSetList;

instantiate AttributeSetList<TransitionReference, Validity,
    CharacsTransitionAttributeType, CharacsTransitionAttributeValue,
    CharacsPropertyType, CharacsPropertyValue> CharacsTransitionAttributeSetList;
​```
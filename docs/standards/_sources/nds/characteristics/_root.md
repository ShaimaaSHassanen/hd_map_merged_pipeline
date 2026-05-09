# NDS.Live Characteristics Module

This document is part of the Navigation Data Standard (NDS) and specifies the NDS.Live Characteristics module.

## Introduction

The Characteristics module provides attributes that classify roads or lanes based on physical or typological criteria. The attributes describe many different aspects of roads or lanes, but they have in common that these characteristics are permanent, in the sense that they do not change regularly, although they can change over time, for example, due to constructional changes or changing classifications.

Physical criteria relate to something that you can see in the real world, for example, the number of lanes on a road or the presence of physical objects like a painted stop line. Typological criteria are used to derive driving rules from a defined classification system, for example, the functional road class or the lane type.

Additionally, the Characteristics module provides attributes such as the global source ID that allow to reference roads or lanes, independent of their feature IDs.

Characteristics attributes are assigned to positions or ranges on the corresponding feature. Examples:

- A stop line is assigned to a specific position.
- The physical width of a road is assigned to a range on the road.

The Characteristics module provides attributes that can be assigned to one or both directions of roads, road locations, lanes, and display lines using the corresponding layer.

Some attributes can only be assigned in a specific direction or only in both directions. This is clearly defined using individual rules for such attributes.

## Content of the Characteristics Module

The Characteristics module includes the following files:

| File              | Description                                                |
|-------------------|------------------------------------------------------------|
| attributes.zs     | Provides attributes of the characteristics layer.          |
| instantiations.zs | Provides instantiations of templates used in this module.  |
| layer.zs          | Provides the layer definitions for characteristics.        |
| metadata.zs       | Provides metadata for characteristics.                     |
| properties.zs     | Provides attribute property definitions.                   |
| types.zs          | Provides types for characteristics attributes.             |

## zserio Binary Format

This NDS.Live module uses zserio BIN version 1.*.

## Dependencies

```zserio
package nds.characteristics._module;

import nds.system.types.*;
import nds.characteristics.layer.*;
import nds.characteristics.types.*;
import nds.characteristics.attributes.*;
import nds.characteristics.properties.*;
import nds.characteristics.metadata.*;
import nds.characteristics.instantiations.*;
```

## Definitions

### Constant `NAME`
```zserio
const ModuleName NAME = "CHARACTERISTICS";
```

### Constant `VERSION`
```zserio
const ModuleVersion VERSION = "2026.04";
```

### Constant `MIN_VERSION`
```zserio
const ModuleVersion MIN_VERSION = "2024.03";
```

### Constant `ROAD_CHARACTERISTICS_LAYER`
Extern identifier of the characteristics attribute layer for roads using direct references, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern ROAD_CHARACTERISTICS_LAYER = "characteristics.layer.RoadCharacteristicsLayer";
```

### Constant `ROAD_CHARACTERISTICS_LAYER_INDIRECT`
Extern identifier of the indirect characteristics attribute layer for roads using indirect references, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern ROAD_CHARACTERISTICS_LAYER_INDIRECT = "characteristics.layer.RoadCharacteristicsLayerIndirect";
```

### Constant `LANE_CHARACTERISTICS_LAYER`
Extern identifier of the characteristics attribute layer for lanes, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern LANE_CHARACTERISTICS_LAYER = "characteristics.layer.LaneCharacteristicsLayer";
```

### Constant `ROAD_LOCATION_CHARACTERISTICS_LAYER`
Extern identifier of the characteristics attribute layer for road locations, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern ROAD_LOCATION_CHARACTERISTICS_LAYER = "characteristics.layer.RoadLocationCharacteristicsLayer";
```

### Constant `DISPLAY_LINE_CHARACTERISTICS_LAYER`
Extern identifier of the characteristics attribute layer for display lines using direct references, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern DISPLAY_LINE_CHARACTERISTICS_LAYER = "characteristics.layer.DisplayLineCharacteristicsLayer";
```

### Constant `ROAD_CHARACTERISTICS_LAYER_METADATA`
Extern identifier of the metadata of the characteristics attribute layer for roads using direct references. The layer metadata can be used by `smart.types.DataLayerDefinition.layerMetadata`.
```zserio
const ModuleExtern ROAD_CHARACTERISTICS_LAYER_METADATA = "characteristics.metadata.RoadCharacteristicsLayerMetadata";
```

### Constant `ROAD_CHARACTERISTICS_LAYER_INDIRECT_METADATA`
Extern identifier of the metadata of the characteristics attribute layer for roads using indirect references. The layer metadata can be used by `smart.types.DataLayerDefinition.layerMetadata`.
```zserio
const ModuleExtern ROAD_CHARACTERISTICS_LAYER_INDIRECT_METADATA = "characteristics.layer.RoadCharacteristicsLayerIndirectMetadata";
```

### Constant `LANE_CHARACTERISTICS_LAYER_METADATA`
Extern identifier of the metadata of the characteristics attribute layer for lanes. The layer metadata can be used by `smart.types.DataLayerDefinition.layerMetadata`.
```zserio
const ModuleExtern LANE_CHARACTERISTICS_LAYER_METADATA = "characteristics.metadata.LaneCharacteristicsLayerMetadata";
```

### Constant `ROAD_LOCATION_CHARACTERISTICS_LAYER_METADATA`
Extern identifier of the metadata of the characteristics attribute layer for road locations. The layer metadata can be used by `smart.types.DataLayerDefinition.layerMetadata`.
```zserio
const ModuleExtern ROAD_LOCATION_CHARACTERISTICS_LAYER_METADATA = "characteristics.metadata.RoadLocationCharacteristicsLayerMetadata";
```

### Constant `DISPLAY_LINE_CHARACTERISTICS_LAYER_METADATA`
Extern identifier of the metadata of the characteristics attribute layer for display lines using direct references. The layer metadata can be used by `smart.types.DataLayerDefinition.layerMetadata`.
```zserio
const ModuleExtern DISPLAY_LINE_CHARACTERISTICS_LAYER_METADATA = "characteristics.metadata.DisplayLineCharacteristicsLayerMetadata";
```

### Constant `TOLL_COST_LAYER`
Extern identifier of the toll cost layer, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern TOLL_COST_LAYER = "characteristics.layer.TollCostLayer";
```

### Constant `TOLL_COST_LAYER_METADATA`
Extern identifier of the metadata of the toll cost layer. The layer metadata can be used by `smart.types.DataLayerDefinition.layerMetadata`.
```zserio
const ModuleExtern TOLL_COST_LAYER_METADATA = "characteristics.metadata.TollCostLayerMetadata";
```
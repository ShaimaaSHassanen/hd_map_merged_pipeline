# NDS.Live ADAS Module

This document is part of the Navigation Data Standard (NDS) and specifies the NDS.Live ADAS module.

## Introduction

Advanced driver assistance systems (ADAS) are designed to enhance the safety and convenience of driving by using various sensors and other technologies to monitor the vehicle's surroundings.

The ADAS module provides attributes to support ADAS use cases, for example, slope, curvature, clothoid, gradient, or comfortable speed.

ADAS attributes are valid for positions or ranges on a feature geometry or a dedicated ADAS geometry. The ADAS geometry is independent of the road geometry and can contain different positions than the corresponding feature geometry. For more information, see ADAS Geometry.

The ADAS attributes can be assigned to roads, road locations, lanes, or transitions using the corresponding layer.

## Content of the ADAS Module

The ADAS module includes the following files:

| File              | Description                                              |
|-------------------|----------------------------------------------------------|
| attributes.zs     | Provides ADAS attributes.                                |
| instantiations.zs | Provides instantiations of templates used in this module.|
| layer.zs          | Provides ADAS attribute layers.                          |
| metadata.zs       | Provides metadata for ADAS attribute layers.             |
| properties.zs     | Provides attribute properties for ADAS attributes.       |
| types.zs          | Provides types for ADAS attributes.                      |
| examples.zs       | Provides use cases for ADAS attributes.                  |

## zserio Binary Format

This NDS.Live module uses zserio BIN version 1.*.

## Dependencies

```zserio
package nds.adas._module;

import nds.system.types.*;
import nds.adas.layer.*;
import nds.adas.types.*;
import nds.adas.attributes.*;
import nds.adas.properties.*;
import nds.adas.metadata.*;
import nds.adas.instantiations.*;
import nds.adas.examples.*;
```

## Definitions

### Constant `NAME`
```zserio
const ModuleName NAME = "ADAS";
```

### Constant `VERSION`
```zserio
const ModuleVersion VERSION = "2025.09";
```

### Constant `MIN_VERSION`
```zserio
const ModuleVersion MIN_VERSION = "2024.07";
```

### Constant `ADAS_ROAD_LAYER`
Extern identifier of the ADAS attribute layer for roads, which can be used by `smart.types.DataLayer.layer`.
```zserio
const ModuleExtern ADAS_ROAD_LAYER = "adas.layer.AdasRoadLayer";
```

### Constant `ADAS_CLASSIC_LOCATION_LAYER`
Extern identifier of the ADAS attribute layer for road locations, which can be used by `smart.types.DataLayer
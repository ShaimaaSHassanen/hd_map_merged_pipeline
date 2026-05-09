# Core Grids

This package provides generic data structures to define grids, which can be used for different purposes, for example, occupancy grids for localization.

## Dependencies

```zserio
package nds.core.grid;

import nds.core.geometry.*;
import nds.core.types.*;
```

## Grids

A grid is a set of square cells of a fixed size that are distributed over a specific number of rows and columns. Each cell of a grid has a value of a customizable type.

The cells in a grid are ordered row by row from southwest to northeast: index 0 corresponds to the cell in the southwest corner, index 1 to the cell to its right, and so on. Once the first row is complete, the next index corresponds to the cell north of the cell at index 0.

A grid layer stores grids and maps them to grid IDs. Grid IDs are used by feature layers to reference the corresponding grids. A grid layer only stores grids with one specific cell size.

### Rules

**core-o9cc2u — No Overlapping Grids with Same Type:** Within a grid layer, grids that have the same `GRID_TYPE` shall not overlap.

### Structure template GridLayer

```zserio
/** Stores grids and maps them to grid IDs. */
struct GridLayer<GRID_ID, GRID_TYPE, CELL_VALUE_TYPE>(bool hasIds, bool hasTypes)
{
    /** Coordinate shift used for all grid anchor points. */
    CoordShift coordShiftXY;

    /**
      Cell size of all grids stored in the layer, always denoted with full
      NDS coordinate precision. Because grid cells are square, the length of
      one cell side is sufficient to determine the cell size.
    */
    GridCellSize cellSize;

    /**
      Number of grids stored in the layer. Also acts as implicit index for
      mapping grid IDs to the elements stored in the buffers.
    */
    align(8):
    varsize numElements;

    /** Optional list of grid IDs inside the layer. */
    packed GRID_ID identifier[numElements] if hasIds;

    /** Optional list of grid types mapped to the grids. */
    align(8):
    packed GRID_TYPE types[numElements] if hasTypes;

    /** All the grids stored in this layer. */
    align(8):
    packed Grid<CELL_VALUE_TYPE>(cellSize, coordShiftXY) grids[numElements];
};
```

### Subtype GridType

```zserio
/** Empty prototype declaration for grid types. */
subtype Empty GridType;
```

### Subtype GridId

```zserio
/** Empty prototype declaration for grid IDs. */
subtype Empty GridId;
```

### Subtype NumGridCells

```zserio
/** Number of cells in one dimension of a grid. */
subtype varsize NumGridCells;
```

### Subtype GridCellSize

```zserio
/** Length of one side of the cells in a grid, denoted with full NDS coordinate precision. */
subtype varsize GridCellSize;
```

### Structure template Grid

```zserio
/**
  A grid is defined by its number of rows and columns, the cell size, and the
  anchor position of the grid. Each grid cell has a customizable value type.
*/
struct Grid<VALUE_TYPE>(GridCellSize size, CoordShift shift)
{
    /** Southwest anchor position of the grid. */
    Position2D(shift) southWestCorner;

    /** Number of rows in the grid. */
    NumGridCells numRows;

    /** Number of columns in the grid. */
    NumGridCells numColumns;

    /** Values stored in the grid. Ordered row by row from southwest to northeast. */
    packed VALUE_TYPE grid[numRows * numColumns];

    /** Length of one side of the squared grid cells in NDS coordinate units. */
    function uint32 cellSize()
    {
        return size;
    }

    /** Width of the grid in NDS coordinate units. */
    function uint64 width()
    {
        return numColumns * size;
    }

    /** Height of the grid in NDS coordinate units. */
    function uint64 height()
    {
        return numRows * size;
    }
};
```
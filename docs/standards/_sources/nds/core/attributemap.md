# Core Attribute Templates

This package defines templates for attribute storage structures such as attribute maps. The attributes themselves are defined in one of the attribute modules, for example, ADAS. In the attribute modules, the templates are instantiated with the local attribute definitions.

There are two types of templates:

- Attribute map templates
- Attribute set templates

These two different templates use slightly different representations of attributes:

- In **attribute maps**, the information for an attribute is split into separate information objects: The attribute type code, the attribute value and its properties, as well as the conditions are stored in separate lists.
- In **attribute sets**, full attributes are stored in a single, compound structure. The full attribute definition includes type information, attribute properties, and conditions.

The following attribute template parameters are used in attribute maps and attribute sets:

| Parameter | Description |
| --- | --- |
| `REF` | ReferenceValue |
| `VAL` | Validity |
| `ATTR_T` | AttributeType |
| `ATTR_V` | AttributeValue |
| `PROP_T` | PropertyType |
| `PROP_V` | PropertyValue |

## Dependencies

​```zserio
package nds.core.attributemap;

import nds.core.types.*;
import nds.core.conditions.*;
import nds.core.geometry.*;
​```

## Attribute Map Template

An attribute map is the physical representation of attributes and their assignment to features. Attribute maps are a space-efficient way to store attributes because the same attribute can be assigned to multiple features.

An attribute map contains two logical arrays that consist of multiple lists. The lists in each array have the same size and implicitly share an index. Each array has an iterator that relates the entries in the lists to one entity. Within an array, the entries in different lists at a dedicated value of the iterator belong together. This column-based storage approach allows for good compression because the values in each list are of the same type.

The following iterators are available:

- **Feature iterator:** Combines a feature reference with a validity on the feature and then points to an attribute. To achieve this, the iterator controls the feature references list, the feature validities list, and the value pointers list. The value pointers list stores values of the attribute iterator. By following the entry in the value pointers list, the corresponding entries of the two arrays can be combined.
- **Attribute iterator:** Combines an attribute value with attribute properties and conditions. To achieve this, the attribute iterator controls the attribute values list, the attribute properties list, and the attribute conditions list.

For more information on using attribute maps including examples, see Using NDS.Live > Concepts and Use Cases > Attributes and Conditions.

### Structure template AttributeMap

​```zserio
/** Template for an attribute map, designed as a column store. */
struct AttributeMap<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>(CoordShift coordShift)
{
    /** Attribute type code of the primary attribute of this attribute map. */
    ATTR_T attributeTypeCode;

    /** Feature iterator. */
    align(8):
    FeatureIterator feature;

    /** List of feature references. */
    packed REF featureReferences[feature];

    /** List of validities. */
    align(8):
    packed VAL(coordShift) featureValidities[feature];

    /** Value pointer that refers to an index in the `attributeValues` list. */
    align(8):
    packed AttributeIterator featureValuePtr[feature];

    /** Attribute iterator. */
    AttributeIterator attribute;

    /** List of attribute values. */
    packed Attribute<ATTR_T, ATTR_V>(attributeTypeCode) attributeValues[attribute];

    /** List of attribute properties. */
    align(8):
    packed PropertyList<PROP_T, PROP_V> attributeProperties[attribute];

    /** List of conditions. */
    align(8):
    packed ConditionList attributeConditions[attribute];
};
​```

### Subtype FeatureIterator

​```zserio
/** Iterator for feature lists. Also defines size of arrays. */
subtype varsize FeatureIterator;
​```

### Subtype AttributeIterator

​```zserio
/** Iterator for attribute lists. Also defines size of arrays. */
subtype varsize AttributeIterator;
​```

### Structure template Attribute

​```zserio
/** Template for an attribute to be used in attribute maps. */
struct Attribute<ATTR_T, ATTR_V>(ATTR_T attributeTypeCode)
{
    /** Attribute value based on the attribute type code. */
    ATTR_V(attributeTypeCode) attributeValue;
};
​```

## Attribute Map List

Attribute maps are stored in attribute map lists.

The attribute map list header provides information on which attribute type code is stored in which attribute map and on the conditions that are used. The header can be used to check if all attribute type codes can be read or skipped and to evaluate the conditions before accessing the attribute maps lists.

### Rules

#### `core-5fwres` — Consistent Condition Types in Attribute Map Lists
All condition types used in an attribute map shall also be stored in the header metadata of the attribute map list of that map.

#### `core-ybpb4z` — No Duplicate Attributes for One Feature Validity
One attribute map list shall not contain duplicate attributes that have identical validity on a feature. Two attributes are considered to be duplicates if they have identical entries in the lists `attributeValues`, `attributeProperties`, and `attributeConditions`. Identical validity means the same range or position on a feature, including overlapping ranges. For transitions, the validity can go across multiple features.

### Structure template AttributeMapList

​```zserio
/** Template for a list of attribute maps. */
struct AttributeMapList<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>(CoordShift coordShift)
{
    /** Number of attribute maps in this list. */
    varsize numMaps;

    /** Attribute map list header. */
    AttributeMapListHeader<ATTR_T>(numMaps) header;

    /** List of attribute maps. */
    packed AttributeMap<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>(coordShift) maps[numMaps];
};
​```

### Structure template AttributeMapListHeader

​```zserio
/** Header of an attribute map list, containing the used attribute types and condition types. */
struct AttributeMapListHeader<ATTR_T>(varsize numMaps)
{
    /** List of attribute type codes per attribute map. */
    packed ATTR_T attributeTypeCode[numMaps];

    /** Collection of conditions per attribute map. */
    packed ConditionTypeCodeCollection conditionType[numMaps];
};
​```

### Structure ConditionTypeCodeCollection

​```zserio
/** Collection of condition types used in the attribute map list header. */
struct ConditionTypeCodeCollection
{
    /** List of condition type codes. */
    packed ConditionTypeCode conditionTypeCode[];
};
​```

## Attribute Set Template

An attribute set combines attributes and can be assigned to one or more features using an attribute set map. Attribute sets are useful if certain combinations of attributes with the same values apply to a high number of features. In this case, an attribute set requires less storage space because the feature reference is only stored once.

An attribute set map contains the following:

- **Attribute set:** List of self-contained attributes. The full attribute definitions include type information and attribute value, as well as attribute properties, and conditions, if applicable.
- **Feature iterator:** Defines the validity of the attribute set for a list of features. Feature references and the validity on the features are combined by aligning two arrays that share an index.

For more information on using attribute sets including examples, see Using NDS.Live > Concepts and Use Cases > Attributes and Conditions.

### Rules

#### `core-3h43jr` — No Duplicate Attribute Sets for One Feature Validity
One attribute set list shall not contain duplicate attribute sets that have identical validity on a feature. Two attribute sets are considered to be duplicates if they have identical entries in the fields `numEntries` and `attributes`. Identical validity means the same range or position on a feature, including overlapping ranges. For transitions, the validity can go across multiple features.

### Structure template AttributeSet

​```zserio
/** Set of attributes. */
struct AttributeSet<ATTR_T, ATTR_V, PROP_T, PROP_V>
{
    /** Number of attributes stored in the set. */
    varsize numEntries;

    /** List of full attributes. */
    packed FullAttribute<ATTR_T, ATTR_V, PROP_T, PROP_V> attributes[numEntries];
};
​```

### Structure template FullAttribute

​```zserio
/** A full attribute contains attribute type code, attribute value, attribute properties, and conditions. */
struct FullAttribute<ATTR_T, ATTR_V, PROP_T, PROP_V>
{
    /** Attribute type code. */
    ATTR_T attributeTypeCode;

    /** Attribute value. */
    ATTR_V(attributeTypeCode) attributeValue;

    /** Optional list of attribute properties. */
    optional PropertyList<PROP_T, PROP_V> properties;

    /** Optional list of conditions that apply. */
    optional ConditionList conditions;
};
​```

### Structure template AttributeSetMap

​```zserio
/** An attribute set map connects attribute sets to features. */
struct AttributeSetMap<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>(CoordShift coordShift)
{
    /** Attribute set that contains all attributes. */
    AttributeSet<ATTR_T, ATTR_V, PROP_T, PROP_V> attributeSet;

    /** Feature iterator. The next list block uses same index iterator (like they would be in a row). */
    FeatureIterator feature;

    /** List of feature references. */
    packed REF references[feature];

    /** List of validities. */
    align(8):
    packed VAL(coordShift) validities[feature];
};
​```

### Structure template AttributeSetList

​```zserio
/** Attribute set maps are stored in attribute set lists. */
struct AttributeSetList<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>(CoordShift coordShift)
{
    /** Number of attribute set maps in the list. */
    varsize numAttributeSets;

    /** List of attribute set maps. */
    packed AttributeSetMap<REF, VAL, ATTR_T, ATTR_V, PROP_T, PROP_V>(coordShift) sets[numAttributeSets];
};
​```

## Attributes Properties and Conditions

Attribute properties annotate attributes with supplementary information and conditions constrain the application of attributes to a certain domain.

For details, see Core Attribute Properties and Core Conditions.

### Rules

#### `core-fg5pcb-I` — Conditions in Conditions List Combined by AND
Conditions within one `ConditionList` shall be combined by a logical AND.

#### `core-t9rhig` — Sorting Order of Condition Types
All condition types used in the conditions list shall be sorted in ascending order by their `conditionTypeCode`.

### Structure template PropertyList

​```zserio
/** Template for a list of attribute properties. */
struct PropertyList<PROP_T, PROP_V>
{
    /** Number of attribute properties. */
    uint8 numProperties;

    /** Attribute properties. */
    packed Property<PROP_T, PROP_V> property[numProperties] if numProperties > 0;
};
​```

### Structure template Property

​```zserio
/** Template for an attribute property. */
struct Property<PROP_T, PROP_V>
{
    /** Type code of the attribute property. */
    PROP_T propertyTypeCode;

    /** Value of the attribute property. */
    PROP_V(propertyTypeCode) propertyValue;
};
​```

### Structure ConditionList

​```zserio
/** List of conditions. */
struct ConditionList
{
    /** Number of conditions in the list. */
    uint8 numConditions;

    /** Conditions. */
    packed Condition conditionList[numConditions];
};
​```

### Structure Condition

​```zserio
/** A condition consists of a type and a value. */
struct Condition
{
    /** Condition type code. */
    ConditionTypeCode conditionTypeCode;

    /** Condition value based on the condition type code. */
    ConditionValue(conditionTypeCode) conditionValue;
};
​```

### Structure Validity

​```zserio
/**
 * Empty prototype declaration for validities used in the attribute map template.
 * This value is used in template instantiations that do not use validities and use always the full feature.
 */
struct Validity(CoordShift shift)
{
};
​```

## Attribute Metadata

The attribute metadata describes all types that are used in an attribute map list or attribute set list. It lists attribute type codes, attribute property types, and conditions.

The attribute metadata does not state which of these types are combined with each other. It is simply an indicator of what kind of types are to be expected. Not all of the listed types have to be used in all instances of the attribute map list or attribute set list.

### Rules

#### `core-34wq3g` — Consistent Attribute Metadata
All attribute type codes, attribute property types, and condition types that are used in an attribute map list or attribute set list shall also be stored in the attribute metadata of that list.

### Structure template AttributeMetadata

​```zserio
/** Metadata of an attribute map list or attribute set list. */
struct AttributeMetadata<ATTR_T, PROP_T>
{
    /** Available attribute type codes in the attribute map or attribute set list. */
    packed ATTR_T availableAttributes[];

    /** Available attribute property types in the attribute map or attribute set list. */
    packed PROP_T availableProperties[];

    /** Available conditions in the attribute map or attribute set list. */
    ConditionTypeCodeCollection availableConditions;
};
​```
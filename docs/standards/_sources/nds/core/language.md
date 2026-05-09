# Language Metadata

This package defines all language-related structures in NDS.Live.

## Dependencies

```zserio
package nds.core.language;

import nds.core.types.*;
```

## Language Availability

`AvailableLanguages` provides the available languages in the NDS map.

### Structure AvailableLanguages

```zserio
/** List of supported languages. */
struct AvailableLanguages
{
    /** All available languages that are supported in the NDS map. */
    LanguageMapping availableLanguages[];
};
```

## Languages

`LanguageMapping` provides information about supported languages, including translations of language names. For territories that do not have an official ISO 3166-1 alpha 3 country code, `isoCountryCode` is set to a user-defined country code.

`isTransliterationOf` defines that the language is a transliteration of the language identified by `isoCountryCode`. If the language is no transliteration, the language code `UNDEFINED_LANGUAGE_CODE` is used. If the language code is `UNDEFINED_LANGUAGE_CODE`, the attribute `isTransliterationOf` is set to 0.

To enable the distinction between transliterations, each transliteration has a different language code.

### Rules

**core-00gsta — Territories without ISO Country Code:** For territories that do not have an official ISO 3166-1 alpha 3 country code, `isoCountryCode` shall be set to a user-defined country code.

**core-02gn7q — Non-Transliteration Languages:** If the language is no transliteration, `isoLanguageCode` shall be set to `UNDEFINED_LANGUAGE_CODE`.

**core-02r8uu — Undefined Language Code:** If the language code is `UNDEFINED_LANGUAGE_CODE`, the attribute `isTransliterationOf` shall be set to 0.

**core-04kb04 — Unique Language Code for Transliterations:** Each transliteration shall have a unique language code.

**core-04oh7o — isoCountryCode Conformity:** Each `isoCountryCode` shall conform to ISO-3166-1 alpha 3 code.

**core-08ybvy — isoLanguageCode Conformity:** Each `isoLanguageCode` shall conform to ISO 639-3.

**core-09kkqp — isoScriptCode Conformity:** Each `isoScriptCode` shall conform to ISO 15924.

### Structure LanguageMapping

```zserio
/** Mapping of languages using ISO language codes, includes transliterations. */
struct LanguageMapping
{
    /** Numeric language code. */
    LanguageCode languageCode;

    /**
      ISO country code according to ISO-3166-1 alpha 3 code, with three
      uppercase characters.
    */
    string isoCountryCode;

    /** ISO language code according to ISO 639-3, with three lowercase characters. */
    string isoLanguageCode;

    /**
      ISO script code according to ISO 15924, with first letter in uppercase
      and the remaining letters in lowercase characters. Examples: Latn, Cyrl.
    */
    string isoScriptCode;

    /** Indicates whether the language is a transliteration. */
    LanguageCode isTransliterationOf;

    /** Indicates whether the language is a diacritic transliteration. */
    LanguageCode isDiacriticTransliterationOf;

    /** List of languages with language code and language name. */
    LanguageName languageNames[];
};
```

### Structure LanguageName

```zserio
/** Name of a language in a specific language code. */
struct LanguageName
{
    /** The language code of the language name. */
    LanguageCode languageCode;

    /** The name of the language in the given language code. */
    string languageName;
};
```

## Collection of Character Charts

`CharacterChartCodeColl` provides a collection of UTF-8 character charts. The character charts in `characterChartCode` are encoded by the first UTF-8 character of the chart. Example: Latin-1 is encoded by `0x0080`.

### Structure CharacterChartCodeColl

```zserio
/** Collection of UTF-8 character charts. */
struct CharacterChartCodeColl
{
    /** Code of an available UTF-8 character chart. */
    uint32 characterChartCode[];
};
```
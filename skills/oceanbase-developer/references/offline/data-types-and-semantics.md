# Offline Core: Data Types and Semantics

Use this card to make application-level type decisions while offline. It deliberately avoids exact OceanBase type limits and mode-specific DDL spellings.

## Decision Record per Column

Record:

1. business meaning and valid range;
2. null versus “unknown,” empty, zero, or sentinel semantics;
3. required precision, scale, length, and character behavior;
4. comparison, sorting, and indexing needs;
5. application-language mapping and serialization format;
6. default ownership: database, application, or neither;
7. migration and backward-compatibility requirements.

## Numeric Values

- Use exact numeric semantics for identifiers, counters, and currency-like values that must not accumulate binary floating-point error.
- Choose precision and scale from the full business range, intermediate calculations, and output rounding—not from current samples.
- Define overflow and rounding behavior at the service boundary and test negative, zero, maximum, and fractional values.
- Do not compare a numeric column to a text bind. Align the driver bind type with the column type.

## Text and Binary Values

- Size text from validated business limits and encoding, not average length.
- Decide whether comparisons must be case-sensitive, accent-sensitive, locale-aware, or byte-exact; verify the corresponding OceanBase collation support online.
- Keep machine identifiers separate from human display text when their comparison rules differ.
- Use binary storage for arbitrary bytes; do not rely on text encoding to preserve them.
- Large objects change access and transfer costs. Avoid selecting them when a list or lookup needs only metadata.

## Date, Time, and Time Zone

- Identify whether a value is an absolute instant, a local civil time, a calendar date, or a duration.
- Establish one application/database time-zone policy and make conversion boundaries explicit.
- Preserve sufficient precision for ordering and idempotency requirements.
- Test daylight-saving transitions, day boundaries, leap-day behavior, and driver serialization when relevant.
- Do not infer mode equivalence from similarly named MySQL and Oracle types.

## Null and Defaults

- Use `NOT NULL` only when every valid lifecycle state supplies a value.
- A default covers omitted values, not necessarily an explicitly supplied null; verify exact behavior.
- Avoid overloaded sentinel values such as `0`, empty string, or an artificial date unless the domain explicitly defines them.
- Before tightening nullability, prove and repair existing data, then validate every writer.

## Conversion Boundary

Implicit conversion can alter results, produce errors, or prevent an intended access path. Keep column and bind types aligned, convert at a deliberate boundary, and test values that are invalid, ambiguous, or near limits.

## Requires Version-matched Documentation

Verify exact type names, aliases, limits, character semantics, collation support, time-zone behavior, large-object limits, JSON/vector/spatial types, identity or sequence behavior, and cross-mode conversion rules against the target release.

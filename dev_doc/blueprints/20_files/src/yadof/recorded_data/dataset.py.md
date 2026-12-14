# File blueprint: src/yadof/recorded_data/dataset.py

## Intent

- Expose immutable evidence metadata/provenance and current-task cost
  interpretations without creating another persistence layer.
- Preserve candidate, row, design, lineage, and interpretation identities through
  filtering, transformation, reordering, and consumer joins.

## Functionalities

- Build durable datasets from one tolerant finalized-segment catalog and live
  datasets from one campaign-state snapshot.
- Represent original, pending, failed, committed, and explicitly derived rows with
  immutable JSON-safe metadata and bounded diagnostics.
- Keep committed rawData behind lazy `SegmentReference` loaders; selection, copy,
  filtering, and joins perform no decode.
- Preserve the concrete evidence view type and its additional fields through
  copy, filtering and row selection so program views retain their run scope.
- Give training a private immutable sample loader. One weak sample/schema index
  belongs to a standalone dataset or its campaign. Keys include durable candidate
  identity, segment path/member identity and file stat identity/size/timestamps;
  missing or changed segments cannot hit old entries. Serialize cache misses.
  Keep public `load_rawdata()` as an independent mutable load and keep cost
  interpretation separate from this training cache.
- Weak entries expire with their consumers. A materialized sample owns its schema,
  which keeps canonical static values and one template row alive; the registry
  itself does not pin an extra complete history.
- Derive transient owned rawData rows with deterministic
  parent/operation/parameter/ordinal/content lineage.
- Calculate one objective-schema/fingerprint-bound `CostTable` through one frozen
  interpreter, decoding and releasing at most one row at a time.
- Retain succeeded, failed, not-applicable, and missing statuses; provide the sole
  table adapter that maps non-successful rows to correct-width optimizer `inf`.

## Invariants

- Original `row_id`, `evidence_id`, and durable `candidate_id` are identical.
  `design_key` expresses physical-design equality only and never sample identity.
- Derived rows retain root evidence identity and explicit lineage but never publish
  themselves or enter committed optimizer history.
- Cost joins validate row and root evidence identity rather than position or job
  name; interpretation identity also binds task fingerprint and objective schema.
- Successful costs and normalized variables are finite and have the declared
  objective width; every other status keeps `costs=None` and bounded diagnostics.
- Reinterpretation changes only the cost view. Evidence records, rawData bytes, and
  segment identity remain unchanged.

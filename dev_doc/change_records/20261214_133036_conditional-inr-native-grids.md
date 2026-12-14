# 2026-12-14 13:30 - Train Conditional INR on observed grids and isolate model failures

## Context

Two valid real responses can use different coordinates or point counts. The
common schema gate rejected them before the conditional decoder could use their
physical positions. Some failures outside data validation could still abort
optimization or cause further attempts to use a broken model.

## Change

Conditional INR now accepts per-design sampling vectors while preserving
field identities, rank, dtype, units and other static content. Use recorded
coordinate and value pairs directly with a common physical frame per field.
Weight fields and designs equally. The first selected grid defines ordinary
predictions and cost projection. Viewer comparisons query measured positions.
Bind ordered grids and physical bounds to recovery of a lagged training prefix.
Keep the existing dense representation when designs share a grid.

Guard model setup, data checks, recovery, error estimation, fitting and
assisted selection. On failure retain the first stage, generation and reason.
Use full real search thereafter and finish pending work. A fresh command may
retry. The program helper covers custom model operations. Standalone checks,
real work, recording, completion and process interruption remain independent.

## Impact

The package starter, fitting examples, viewer, user guides, architecture and
blueprints describe the new boundaries. Regression coverage includes CPU
training and selection, recovery, mixed-grid audit, damaged member artifacts,
asynchronous failures, component exceptions and real result retention.
Version 0.9.6 uses the existing Windows MSI build and acceptance workflow.

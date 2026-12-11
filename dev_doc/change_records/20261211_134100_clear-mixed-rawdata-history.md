# 2026-12-11 13:41 - Clear history without recovering a surrogate

## Context

With a checkpoint directory present, clearing two valid records containing one
and two rawData items failed before deletion. Conditional-INR deactivation asked
for normal training status, which tried to rebuild a shared schema from history
even when no background training existed.

## Change

Deactivation reads only the active scheduler's diagnostics and releases cached
state. A per-training completion event lets it wait outside the scheduler lock
until the callback has recorded any failure and closed its task snapshot.
The training future alone could signal completion before those writes finished.
Ordinary training, status checks and checkpoint recovery retain schema validation.

## Impact

Both confirmed history clear modes keep their existing deletion targets, path
checks and campaign lock. Strategy switches also release the old component
without recovering it. Regression tests use recorded samples with different
item counts and a delayed failure writer. The change is independent of how
the Python runtime is installed.

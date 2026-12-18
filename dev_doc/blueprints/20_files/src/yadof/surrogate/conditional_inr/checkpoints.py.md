# File blueprint: src/yadof/surrogate/conditional_inr/checkpoints.py

## Intent
- Own surrogate checkpoint and auxiliary artifact serialization.

## Functionalities
- Compute a semantic state signature over active strategy, method/policy, parameters,
  rawData schema/query tables, train config, and relevant runtime version.
- Stage and atomically rename one complete artifact tree, write the root generation
  convenience pointer, then atomically write a unique namespaced manifest as the
  publication commit record.
- Write `model_aux.npz` with query tables, field ids, sample count, and target scaling.
- Retain target mean/standard-deviation arrays as float64 and rely on the model
  artifact architecture version to reject incompatible bounded-output checkpoints.
- Convert `RawDataSchema` and train config into JSON-safe summaries.

## I/O Format
- Root `generation_*.json` is a convenience pointer, not the recovery commit source.
- Immutable publication artifacts and committed unique manifests live below
  `runs/strategy-<signature>/components/conditional-inr/`.
- Manifests explicitly declare `surrogate_method`, `training_policy`, strategy and
  state signatures, and run/component namespaces.

## Non-Obvious Techniques
- Member model weights are saved by `modeling.py`; this file writes the runtime-level summary and auxiliary arrays.
- Checkpoint summaries should describe rawData-first prediction and never store surrogate-predicted evaluation history as durable truth.
- A failed publication may leave an inactive artifact or an uncommitted root pointer,
  but cannot create a discoverable namespace commit for a partial checkpoint.

## Mutability Profile
- A method/policy/signature mismatch is cold-train behavior, not an invitation to
  guess compatibility.
- The lightweight joint-posterior protocol does not alter this component's current
  signature or checkpoint compatibility. A future separately selected
  conditional-INR posterior adapter must add its own posterior/backend identity to
  the consuming strategy without rewriting these legacy GPSAF artifacts.

Variable-grid manifests include the ordered grid signature and field bounds in
the existing schema identity. A nonempty sample metadata declaration adds its
keys and binds ordered annotations in the grid signature even on a common grid.
Omit both extensions for common-grid models with no declared annotations. The
auxiliary archive retains reference queries and inverse scaling. A matching
committed model with a damaged member fails recovery.

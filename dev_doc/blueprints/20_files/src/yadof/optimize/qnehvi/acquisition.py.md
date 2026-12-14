# File blueprint: src/yadof/optimize/qnehvi/acquisition.py

## Intent

- Expose the public `qnehvi()` family component without owning a generation or
  duplicating BoTorch hypervolume numerics.

## Functionalities

- Validate multi-objective shape, explicit batch/restart/reference/device controls,
  honest finite support policy, unique normalized candidate pools, and unsupported
  pending/outcome inputs.
- Score all singletons, expand the best configured starts greedily, and choose one
  deterministic batch; every value comes from `qnehvi.backend`.
- Return only selected indices, one log acquisition value, and bounded backend/
  support/time/memory diagnostics.

## Failure and invariants

- Keep separate typed signals for support fallback, rejection and incompatible
  configuration. Direct callers receive them. The program selector routes model
  exceptions to its run-scoped real-search fallback.
- Importing the module never imports Torch or BoTorch. It contains no candidate
  generator, rawData projection, evaluator, recorder, or home-grown hypervolume.

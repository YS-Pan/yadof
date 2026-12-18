# File blueprint: src/yadof/optimize/gpsaf/assistance.py

## Intent
- Select one GPSAF generation from injected search and a typed rawData-surrogate
  component without owning real evaluation, training timing, recording, or commit.

## Functionalities
- Receive common generation context/history/problem shape and invoke shared search
  primitives with the injected search settings snapshot.
- Require a runtime-checkable `DeterministicSurrogateComponent` and caller-owned
  `SurrogateTrainingData`; thread that exact value through a pure state-age check,
  readiness, and typed prediction.
- Use the latest compatible trained state only within the configured lag. Missing
  or stale state falls back to real selection without starting or waiting for fit.
- A run with any guarded component error uses the same full-real selection without
  checking a checkpoint. Skip new training requests and finish any request
  already started before the rejection.
- On any derived selection/materialization/prediction failure, discard the
  partial selection and run one fresh complete full-real primitive; failure of that
  real path remains explicit.
- Return `GPSAFGenerationSelection` with population/source/surrogate-use/diagnostics
  and immutable pre-evaluation predicted costs for explicit error observation;
  it cannot evaluate or commit. Caller-owned `GPSAFErrorState` supplies PKT scales.
- Record the requested `infill_selection` policy in diagnostics. Beta phase
  diagnostics distinguish the applied cluster or history-hypervolume selection;
  inactive beta retains the alpha result under its existing readiness gate.
- Expose `surrogate_training_schema_signature` beside the exact content and
  provenance digests so a program can diagnose repeated schema resets.
- Expose explicit start/finish training helpers so the workspace program can start
  evaluation first, start training on prior immutable evidence, and close both
  lifecycles before commit.

## I/O Format
- The selector returns `GPSAFGenerationSelection`; the workspace program converts
  real evaluation output into `OptimizationResult` at commit.

## Non-Obvious Techniques
- Selection has no training/evaluation side effect. The explicit program controls
  the truthful `start evaluation -> start training -> wait/close` ordering. Lag
  policy is a read-only selection gate, not a blocking scheduler call.

## Mutability Profile
- Keep only irreducible alpha/beta/exploration and staggered-component coordination.
- Alpha, beta, gamma, exploration, and infill selection arrive as one immutable
  factory-owned GPSAF
  snapshot; no phase reads ambient algorithm config. `gamma` enters the
  cluster-size replacement probability. Contract errors and failed fit statuses
  disable assistance. Missing state and ordinary lag permit later fitting. Error bootstrap is a separate explicit
  operation, outside the read-only selector.
  Pymoo owns algorithms/operators/survival through `primitives.py`; common
  evaluation/history/types stay in `strategy.py`.

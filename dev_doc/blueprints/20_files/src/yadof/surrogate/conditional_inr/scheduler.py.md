# File blueprint: src/yadof/surrogate/conditional_inr/scheduler.py

## Intent
- Coordinate staggered surrogate training so real simulation jobs can run while submit-side training happens.

## Functionalities
- Start at most one background training task at a time.
- Wait for pending training when the optimizer would otherwise use a too-stale model.
- Enforce `OPTIMIZE_SURROGATE_MAX_TRAINING_LAG`.
- Use one generation as the package-default maximum lag while preserving a
  workspace-configurable non-negative bound.
- Track pending and latest completed training generations.
- Record failure metadata when blocking or background training fails.
- `deactivate_workspace()` waits outside the scheduler lock for the active task's
  completion callback, including failure metadata and snapshot cleanup. It reports
  generations and errors known to this scheduler, releases in-memory state and
  leaves checkpoint files untouched. It must never recover a model or reinterpret
  recorded samples to report deactivation status.

## I/O Format
- Public status is `TrainingScheduleStatus(action, generation_index, pending_generation_index, latest_completed_generation_index, error)`.
- `start_training(generation_index, block=False)` usually returns immediately after scheduling.
- `ensure_fresh_enough(generation_index)` may block and train if the lag limit requires it.

## Non-Obvious Techniques
- Missing first trained state is not fixed by prediction. The optimizer falls back to baseline candidates and schedules training after evaluation submission.
- Background training uses a single-worker executor to avoid concurrent writes;
  keys include active strategy/component identity so retained states never collide.

## Mutability Profile
- Scheduling policy may change, but the one-at-a-time training and lag-limit behavior are the current public contract.

Reset stale errors on a fresh request. Release an owned snapshot on failed
submission. On completion publish the failure to schedule state before optional
failure metadata. The program observes both returned failures and exceptions.

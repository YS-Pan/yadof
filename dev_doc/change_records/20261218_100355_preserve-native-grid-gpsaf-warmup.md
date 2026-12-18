# 2026-12-18 10:03 - Preserve GPSAF warmup across native-grid history growth

## Problem

For unequal grids, the training schema signature included every observation's
coordinates. A workspace that fitted synchronously and reset GPSAF errors on a
schema change repeated both actions after every append. Alpha still predicted
and selected candidates. Beta never saw a prior error batch and skipped its
hypervolume selection. Independently, observation-specific cleaning metadata
could fail strict template validation and disable assistance for the command.

## Change

Conditional INR now hashes the invariant field layout for
`SurrogateTrainingData.schema_signature` on shared and varying grids. Exact
content continues to bind ordered coordinates and observations. GPSAF reports
the schema signature alongside the content digest. A program comparing schema
signatures can keep its run-owned error state and start evaluation before the
next fit. The existing lag bound, first error batch and interpretation reset
still apply.

Both INR factories accept explicit `sample_metadata_keys`. Real evidence keeps
the annotations. Prediction and viewer templates omit them. The declared keys
participate in component identity and checkpoint recovery, and the ordered
grid digest covers annotation values. Empty declarations preserve the previous
checkpoint format. Other components retain exact template validation.

## Verification

The regression workspace uses two objectives, optional annotations, growing
native grids and a program that prefits on schema changes. Synchronization
barriers require both training and evaluation owners to be live in generations
2 through 4. Tests check the residual batch count, beta candidate count, HV
policy, evidence count, recovery compatibility and measured-grid projections.
This exercises the execution path without drawing conclusions about a real
campaign's convergence rate.

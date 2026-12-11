# 2026-12-11 14:33 - Return the worker's saved job files

## Context

The submit host retained the original project in each job directory because
HTCondor only returned rawData, workflow metadata and the solver log. A worker
could save the assigned parameter values and still leave the submit-side project
showing template values.

## Change

Build the explicit output list from the prepared task files and the separately
transferred executable. Preserve relative paths and enumerate nested files before
the run. This confines returned files to the individual job and avoids copying
new simulation scratch. The output transfer phase ends the execution watchdog's
clock. A readable rawData archive can precede a large model, so early collection
also requires the output-transfer completion event.

## Impact

The change applies to newly submitted distributed jobs. Workflows must save and
retain template files at their original paths. Returning those files costs
additional bandwidth. The flat rawData archive, recorded evidence, task sources,
local execution and fast execution retain their existing contracts.

Regression tests use separate submit and execute directories, two assignments,
cleanup-time saves, nested assets, and a delayed transfer. The Windows
`condor_submit -dry-run` check verifies the generated transfer attributes without
sending a job to the pool.

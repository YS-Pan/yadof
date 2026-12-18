# Module blueprint: prepared jobs

## Lifecycle and contents

Jobs are generated below the effective workspace jobs directory and are the only
unit sent to an execute backend. A prepared job contains copied task inputs,
assigned self-contained `parameters_constraints.py`, `workflow.py`, one
package-provided `worker_misc.py` owning the invariant execute lifecycle,
preparation metadata, and empty `rawData/`.

This module describes only local/distributed prepared jobs. Fast logical
evaluations deliberately do not instantiate this lifecycle, copy task files, or
use any path below the jobs directory; their optional scratch has no job semantics.
Task-owned models/adapters/assets may be files or required subdirectories below the
job; package support files themselves are direct files.
Direct task-template children ending case-insensitively with `.aedtresults` or
`.aedt.lock` are AEDT runtime artifacts and are excluded. The suffix rule does not
inspect task-owned subdirectories.

Runtime package worker support adds lifecycle metadata including execute-side
`execute_machine`,
local/Condor logs and submit diagnostics,
`rawData.zip` in distributed mode, and direct restored/locally generated
`rawData/*.npz`. Before recording a successful job, the optional submit-side
processor replaces these files and the flat ZIP with one validated result.
`rawdata_processor.py`, `calc_cost.py`, workspace/global config packages, yadof source,
wheel/package archives, worker bootstraps/configs, and authoritative `cost.json` are
forbidden.

## Hash and provenance

`job_static_hash` is definition-oriented. It covers copied task/support bytes and
the canonical meaning of parameter definitions, but excludes lifecycle metadata,
rawData, temp/cache paths, costs, and per-candidate assigned values. Preparation
metadata records workspace identity, yadof version, effective execution summary, and
optional run/optimization/generation/population indices.

## Distributed transport

HTCondor executes the copied `workflow.py` directly. `workflow.py` imports the
same-directory `worker_misc.py` and calls `run_workflow()` around task-specific
work. The helper generates a flat top-level `rawData.zip` in success and error
paths. The archive contains only member names like `name.npz`; it never contains a
`rawData/` directory. Condor returns the zip, workflow metadata and `batch.log`.
Nonempty `HTCONDOR_RETURN_FILES` selects saved or generated files after cleanup.
The worker stores those in a separate `returned_files.zip`, preserving paths.
The submit host validates and consumes the archive within the individual job.
An unmatched pattern leaves existing copies untouched. Templates, worker support
and sandbox state stay independent. Worker support captures `execute_machine` while running; submit-side
ClassAds and task metadata do not supply or replace that identity. Submit-side
rawData restoration reports missing, corrupt, nested, non-`.npz`, or duplicate members.

## Invariants

- Reserved package support filenames cannot be supplied by the task, even with case
  differences on Windows.
- Top-level AEDT results/lock artifacts never enter a prepared job, while
  same-suffixed nested task assets remain ordinary recursively copied payload.
- Every execute dependency is present in the job or deliberately installed on the
  execute node; jobs do not import yadof.
- Task workflows contain only task-variable operations/cleanup and call package
  worker support for fixed lifecycle behavior.
- The rawData output tree is flat in local, execute, restored, and recorded paths.
- Retries clear stale runtime outputs without changing static task inputs.

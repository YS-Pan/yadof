# Module blueprint: evaluate_manager

## Responsibility

`yadof.evaluate_manager` turns normalized candidates into fast logical evaluations
or prepared jobs, executes them in reusable local workers, prepared local
subprocesses, or HTCondor, and normalizes every outcome into ordered `JobResult`
rows. One population-scoped coordinator publishes bounded owned-evidence groups
before deriving current cost in stable population order. A preparation, execution,
collection, rawData, or cost failure affects only its candidate; valid rawData
remains durable completed evidence even when its current interpretation fails. Recorder
backpressure may delay worker reuse or population completion; recorder failure
stops the campaign before later evaluation.

`prepare_evaluation()` freezes an `EvaluationBatch` without opening runtime
resources. `EvaluationHandle(batch)` creates the explicit `created` state;
`start_evaluation()` or `handle.start()` launches one non-daemon owner thread.
`wait()` returns one cached immutable `EvaluationResult` only after backend cleanup
and evidence-first finalization; repeated waiters share it. `cancel()` is one common
signal interpreted by the selected transport, and `close()` cancels/waits active
work before releasing its generation lease. `evaluate_population()` and
`run_smoke_test()` compose exactly these operations.

`resource_calibration.py` is the shared automation boundary. It reads backend-neutral
resource keys with legacy backend-key fallback, selects compatible smoke or
preceding-generation records, trims high samples, applies generation-zero bootstrap
scaling, and returns one immutable per-job estimate.

## Job preparation

`job_files.py` creates a collision-safe directory, copies only evaluate-side
`job_template/` inputs while excluding runtime artifacts (including current/legacy
worker profile/temp directories) and canonical unassigned parameters, rejects
misplaced `calc_cost.py`, `rawdata_processor.py` or `optimization.py`, and excludes direct
`job_template/` children whose names end case-insensitively with `.aedtresults` or
`.aedt.lock`. The suffix filter is intentionally top-level only. Preparation then
materializes a self-contained assigned parameter snapshot, copies only package
`worker_misc.py` containing the invariant execute lifecycle, creates empty
`rawData/`, computes a definition-oriented static hash, and writes preparation
metadata. It never reads/copies the complete `submit/` tree or transfers a yadof
runtime package/archive/config.

## Local backend

Local dispatch reads parameter definitions once from the frozen generation task
before creating workers. Jobs receive independent assignments from that template,
and static hashing uses its definition signature. Worker preparation never needs
the task import lock while the coordinator retains its batch cost interpreter;
success finalization and later job preparation can therefore overlap. Template
loading failures become durable per-candidate preparation errors; cancellation
still wins before preparation. Worker counts and result ordering are unchanged.

`local_runner.py` directly runs job-local `workflow.py` with bounded concurrency and
per-job timeout, kills the process tree on timeout or cancellation, rejects
`cost.json`, validates
the flat rawData directory even when no direct files exist, merges workflow metadata,
and captures output tails. psutil samples the workflow and recursive simulator
children to record summed peak RSS, accumulated CPU time/average cores, peak process
count, and job-directory disk use. `local_resources.py` reports calibrated per-job
needs and advisory physical-CPU/memory/disk capacities but uses the configured
worker cap without resource clamping. The task workflow calls package worker
support, which records the execute-machine name and the rest of the invariant
lifecycle metadata.

## Fast backend

`fast_runner.py` maintains campaign-owned bounded non-daemon spawn workers so a kernel
may launch external simulator descendants. Each worker handles one candidate at a
time and returns a mapping of unique direct `.npz` basenames to validated in-memory
payloads plus JSON diagnostics. A bounded pipe holds at most one result per worker;
the parent admits each completion to the population coordinator before assigning
more work, and count/byte target commits may expose several ordered results
together. Workers load the task once and construct one versioned evaluation session.
Compatible sessions survive generations; the pool key includes the evaluation
fingerprint, environment, worker cap and timeout. A changed key closes the old pool.
Cost-only changes reuse it. Every call uses the current immutable candidate context.
There is no
`prepare_job()`, job-template copy, assigned parameter file, workflow process, or
fake job path. `fast_resources.py` bounds useful concurrency by population, trusts
the configured cap, and records declared per-worker CPU/memory/scratch disk against
current host capacity only as advisory diagnostics.

The parent owns candidate scratch creation/cleanup, records worker/machine/timing
and process-tree diagnostics, enforces the hard timeout, and uses shared
`process_control.py` to kill timed-out/crashed/cancelled worker trees and reap
remaining descendants at session close. Successful calls and explicitly declared
physical failures retain usable sessions, including simulator descendants. Other
task errors replace the worker; idle crashes are detected before reassignment.
Standalone calls own and close their pool. Campaign shutdown closes pools before
snapshot deletion, after generation handles are closed. Fast worker
plans are stored in evaluation metadata, not emitted once per generation as CLI
progress. No backend exposes a submission callback.

The common cancellation event stops new fast assignments, force-kills active fast
worker trees, and releases Windows process handles; queued fast candidates become
ordered cancelled rows. Local queued candidates short-circuit before prepare/run,
while an active local runner polls the event and kills its workflow tree. These are
transport-specific adapters over the same public handle state.

## Distributed backend

`condor_runner.py` writes Windows direct-workflow submit files. HTCondor returns
`rawData.zip`, individual metadata and `batch.log`. Nonempty `HTCONDOR_RETURN_FILES`
patterns also select post-cleanup task files in a separate `returned_files.zip`.
Worker and submit share a case-insensitive matcher. The runner waits for a
terminal event or a completed output transfer before collecting a result.
It stages validated extra files for replacement inside this job, restores
only unique direct `.npz` members from the rawData archive, validates them,
queries queue/history ClassAds, derives active execution
wall-clock from submit-side event logs, retains the active/last timeout execution
site's machine and slot as source-labeled fallback provenance, and removes terminal
held/timed-out jobs when needed. A per-job timeout becomes locally final even when
bounded `condor_rm` cleanup fails. Normal policy is `run_as_owner=False`,
`load_profile=True`; pool repair is outside the module.

The copied worker lifecycle creates an empty top-level `batch.log` after task cleanup
only when the simulator did not create that file, so the explicit output list remains
present on ordinary workflow success and task-error paths without pre-creating or
interfering with a simulator-owned log.

On handle cancellation, distributed submission stops, an already terminal/output-
ready job is collected normally, and every remaining submission receives bounded
`condor_rm`. Removal failure is retained as unconfirmed-cleanup metadata while the
row remains a diagnosed cancelled terminal result.

Distributed completion callbacks enter the same coordinator used by fast and local;
`RecordingError` is never swallowed as a progress-callback failure, and no backend
contains a persistence branch or publication fallback.

When CLI progress is active, the manager owns one backend-neutral population bar.
An optimization batch labels that output with its zero-based generation index;
the standalone smoke retains its separate phase label. The counts represent
terminal outcomes, including failures, even when candidates run concurrently.
Fast reports after current-cost finalization; local reports each completed future;
distributed receives terminal results through the Condor runner's result callback.
Preparation failures count immediately. Each population index is idempotent, and
the population does not return until its recorder flush has completed.

Distributed support preserves concrete CPU/memory/disk requests, workspace-local
calibration, bounded yadof memory/disk resubmission, automatic/fixed scheduler
execution limits enforced both by Condor and a submit-side yadof watchdog, unlimited
smoke, whole-generation deadlines, final ClassAd data, output restoration, and
Windows slot-user policy. Pending jobs may receive one delayed read-only matchmaking
analysis. The module diagnoses but never repairs HTCondor.

`worker_misc.run_workflow()`, invoked by `workflow.py`, samples the primary
execute-machine identity on the execute node, writes `execute_machine` into
`individual_metadata.json`, and returns that file through normal transport. When a
timeout prevents the transfer, `condor_runner` may record lower-priority
`condor_execute_machine`/slot provenance from that job's own user log. ClassAds do
not override either source, and a never-executed job remains unassigned.

HTCondor ClassAd resource measurements and local process-tree measurements both
publish `resource_cpu_usage_cores`, `resource_memory_usage_mib`, and
`resource_disk_usage_kib`. Condor request formatting and local worker planning call
the same calibration module; only backend-specific enforcement remains separate.

## Recording and cost return

`rawdata_processor.py` loads the optional submit callback once per batch from
the generation snapshot. Its input is a writable mapping of all filenames for
one sample to arrays and parsed metadata. Validate the complete nonempty output,
detach every returned array and encode metadata consistently across modes.
For prepared jobs, stage the new flat NPZ directory and ZIP together on the job
volume, reject linked paths, and roll back the directory if ZIP replacement
fails. A processing error produces a durable per-candidate diagnostic and no
completed sample. The worker, cost, optimizer, history and prediction code have
no processing responsibilities.

`finalizer.py` converts file-backed or memory-backed evidence to owned validated
envelopes, groups admission by the frozen recorder targets, waits for committed
receipts, and only then calculates cost with one frozen generation interpreter in
population order. Execution failures publish diagnostic rows and skip cost. A cost
interpretation failure preserves immutable completed evidence and returns no
authoritative cost; the evaluator adapter supplies `inf` with current objective
width. Result order always matches candidate order, and every dispatch resolves the
population's receipts before return.

## Invariants

- Fast/local/distributed share validation, group publication, receipt, cost,
  ordering, and shape rules;
  only local/distributed share prepared-job composition.
- Standalone smoke is exactly one midpoint job and has no job/generation timeout.
- Fast/local configured worker caps are authoritative and are not reduced by host
  resource observations; effective useful concurrency never exceeds the population.
- Resource retries are bounded fresh clusters for standard memory/disk holds only.
- Public overlap is expressed by evaluation-handle start/wait order; no backend
  fabricates a scheduler submission event.
- Cancellation before start creates no evidence. Started unfinished candidates are
  committed with execution status `cancelled` and not-applicable interpretation.
- A campaign cannot create the next snapshot while a handle on the current snapshot
  remains open.
- Every stateful lookup uses the effective workspace.

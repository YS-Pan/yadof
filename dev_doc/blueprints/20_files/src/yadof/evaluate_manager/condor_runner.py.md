# File blueprint: src/yadof/evaluate_manager/condor_runner.py

## Intent
- Submit prepared jobs to HTCondor, then collect job-local outputs using the shared evaluation result contract.

## Functionalities
- Submit one `job.sub` per prepared `JobSpec`.
- Write Windows HTCondor submit files from the workspace `LoadedConfig` through `evaluate_manager.config` and the adaptive `resource_requests`/`time_limits` helpers.
- Invoke an optional per-result callback exactly when each job reaches its terminal
  collected, timeout, cancellation, or submission-failure result; callback failure is diagnostic
  only and cannot change the result.
- Poll terminal job state or complete returned outputs, collect rawData and metadata, query final `condor_history`/held-job ClassAds for resource and execution-time measurements, and turn failures/timeouts into `JobResult` rows.
- Parse local `condor.log` event timestamps to measure the current active execution
  segment, excluding queued, evicted-idle, and suspended intervals. Enforce each
  normal job's calculated time limit independently of scheduler enforcement.
- Parse each execute segment's machine and optional slot from its event block. For
  timeout results only, preserve the active segment (watchdog/generation deadline)
  or last held segment (`allowed_execute_duration`) as
  `condor_execute_machine`, `condor_slot_name`, and source `condor_user_log`.
- Expose the same timeout-site state machine for already stored `condor_log_tail`
  text so read-only tools can interpret historical active removal, `condor_rm`
  eviction, and terminal-before-collection records without reopening job
  directories or rewriting history. Ordinary eviction back to the queue clears the
  candidate site.
- On a yadof-detected per-job timeout, invoke `condor_rm` with a bounded command
  wait, preserve cleanup failure metadata, finalize timeout locally, and remove the
  job from the local pending set without waiting for queue confirmation.
- On common-handle cancellation, stop new submissions, wake polling through the
  event, collect already terminal/output-ready work normally, and attempt bounded
  removal of every remaining cluster. Preserve remove failure as explicit
  unconfirmed-cleanup metadata on the cancelled row.
- Recognize `allowed_execute_duration` hold codes 46/47 as timeouts, capture their diagnostics, and remove the held job so it cannot be retried.
- Delegate standard memory/disk resource-hold decisions and attempt cleanup to
  `resource_retries.py`, remove the old cluster, and submit a fresh cluster with the
  returned concrete request while preserving retry metadata.
- Isolate per-job collection failures so one bad returned payload cannot fail the whole generation.
- After a representative job remains pending for a bounded delay, run one read-only
  HTCondor matchmaking analysis and print failed requirement details. Do not remove
  or fail jobs merely because no slot currently matches.

## I/O Format
- Input is prepared job specs.
- Output is ordered `JobResult` rows.
- The result callback receives one `JobResult`; its return value is ignored.
- Submit files use `executable = workflow.py`, omit the argument line, and set
  `transfer_executable = True`. The executable is not duplicated in
  `transfer_input_files`; selected task/support inputs are transferred from the job
  folder. No yadof package, wheel, runtime archive, or worker config is transferred.
  The explicit output list contains `rawData.zip`, `individual_metadata.json`,
  and `batch.log`. Nonempty `HTCONDOR_RETURN_FILES` adds `returned_files.zip`.
  Staging checks every member against the same frozen patterns and protected
  names as the worker. Reject traversal, reserved Windows paths, links,
  case-insensitive duplicates and non-stored entries. Stream and verify all
  contents before replacing job-relative files, then remove the extra archive.
  Collection reports `return_files_error` per individual. Timeout, hold and
  workflow diagnostics retain priority. The workspace template stays unchanged.
  The worker lifecycle creates an empty `batch.log` after task cleanup
  when the solver did not produce one, keeping the explicit output present on normal
  success and task-error paths. Calculated `request_cpus`,
  `request_memory`, and `request_disk` values are emitted. Normal jobs emit
  `allowed_execute_duration`; smoke jobs omit it. Condor-native resource retry
  directives are not emitted.
- `environment` is emitted as one quoted HTCondor environment string. Entries must be whitespace-separated inside that quoted string; semicolon-separated entries are not valid for the current submit style.

## Non-Obvious Techniques
- `condor_environment_string()` escapes quotes and rejects newlines. For extra
  files append `YADOF_RETURN_FILES_B64` with URL-safe base64 of the JSON patterns
  so user filenames cannot inject submit-file syntax.
- Transfer-list filenames containing spaces are emitted literally. Windows Condor
  treats surrounding double quotes as filename characters; commas/newlines are
  rejected because they cannot be represented safely in the comma-delimited list.
- The direct executable is the mutable task `workflow.py`, matching the validated
  Windows HTCondor deployment contract. The prepared assigned parameter snapshot is
  self-contained and the only package-provided runtime helper is same-directory
  `worker_misc.py`; worker startup neither receives nor imports yadof. Task and
  third-party dependencies must be job-local or intentionally installed on execute
  nodes.
- The generic environment comes from `the workspace LoadedConfig`; active software-specific entries are contributed through `workspace task/environment settings`. The HFSS extension may deliberately pass more solver cores than `HTCONDOR_REQUEST_CPUS` through `HFSS_CPUCORE_MULTIPLIER`; those are not extra scheduler-reserved cores.
- `condor_resource_usage()` reads a final JSON ClassAd from `condor_history`, then
  falls back to `condor_q` for a still-held job. It records peak `MemoryUsage`,
  execute-directory `DiskUsage`, `RemoteWallClockTime`,
  `CumulativeSuspensionTime`, and related request/CPU values as diagnostics but
  never turns an unavailable history query into a result-collection failure.
- The yadof watchdog follows event `001` (`Job executing`) and the corresponding
  eviction/termination/hold/removal events instead of submission time, so
  matchmaking and input-transfer delay cannot consume a job's execute budget.
  Suspension/unsuspension events pause/resume the clock. Queuing or starting output
  transfer ends execution timing. A later execute event starts a fresh active segment.
- Submit already holds the initial template files. Their existence and a readable
  rawData archive cannot prove that a large model has finished transferring.
  Require a terminal event or the output-transfer completion event with readable
  worker outputs, including when deciding which jobs to collect on cancellation.
  When the transfer completes before a terminal event appears, collection records
  `condor_terminal_reason=output_transferred`. An observed hold takes precedence.
- Execute-site parsing prefers the `SlotName` continuation's suffix after `@`, then
  the execute-event address alias. Worker-returned `execute_machine` remains
  authoritative in visualization; the Condor value is a source-labeled fallback.
  A whole-generation timeout records the site only while an execution segment is
  active, whereas an allowed-duration hold uses the final segment that caused the
  hold. No event `001` means no machine assignment.
- Historical timeout-tail parsing retains event 004 only when its event block says
  `via condor_rm`, retains the site at event 005 for centrally timed-out results,
  and treats event 009/012 as timeout/removal of the active site. An ordinary event
  004 clears the site, distinguishing a job removed while executing from one
  evicted back to the queue before a later deadline.
- `rawData.zip` is the only distributed rawData transport. It is required, readable,
  and may contain only unique direct `.npz` members; directories, nested paths,
  other extensions, and case-insensitive duplicates are errors. Collection restores
  those files directly into submit-side `rawData/`, validates the directory, and
  records restoration errors per job rather than escaping across a generation.
- A resource retry is a new cluster, not a Condor restart inside the old cluster. The
  old held cluster must be removed before attempt outputs are reset, and every retry
  remains inside the original generation-level deadline. Timeout, workflow, submit,
  cleanup, and non-resource hold failures are never resource-retried.
- Non-resource held jobs are removed after their hold ClassAd is captured so a
  completed controller call does not leave a persistent held cluster behind.
- `condor_rm` is cleanup rather than acknowledgement: timeout state is authoritative
  on the submit side, and command failure or timeout cannot return a job to the
  pending set.
- Matchmaking diagnostics use `condor_q -better-analyze:nouserprios` for one pending
  cluster only. They are delayed to avoid adding work to short jobs and summarized
  to the failed requirement, no-match warning, and last match failure.

## Mutability Profile
- HTCondor submit details may change, but evaluation/training overlap remains
  caller-owned through handle start/wait order rather than a runner callback.
- Keep resource policy in `resource_retries.py`; the runner should contain only the
  minimal orchestration needed to query, remove, reset, and resubmit so native
  Condor retry support can replace it cleanly later.
- Keep direct workflow execution and explicit zip-only rawData transfer aligned with
  `admin_tool/admin_doc/htcondor/deployment_contract.md`. Do not insert an intermediary
  launcher unless that administrator contract is intentionally revised.

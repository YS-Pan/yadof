# File blueprint: src/yadof/evaluate_manager/worker_files/worker_misc.py

## Intent

Provide the dependency-free, package-owned invariant lifecycle copied directly into
every prepared job. Task workflows supply only task-varying operation/cleanup
callbacks. The helper owns environment policy, standard paths, job-local
profile/temp paths, atomic lifecycle metadata, execute identity, flat rawData
management, and distributed transfer without importing yadof on an execute node.

## Public behavior

- Environment helpers parse bounded integer/float/bool values.
- `bootstrap_home_dirs()` redirects volatile profile/temp paths below the job.
- `execute_machine_name()` captures the machine name from the running execute-side
  process with platform/environment fallbacks.
- `runtime_identity()` includes `execute_machine` plus user, Python, platform,
  scratch, and selected environment diagnostics without failing when `whoami` is
  unavailable; task extras cannot override framework identity fields.
- `WorkflowContext` supplies the fixed base/rawData/archive/metadata/temp paths and
  captured runtime provenance to task-specific callbacks.
- `run_workflow()` writes running state, prepares rawData, invokes task work,
  packages output on success/error, invokes optional task-specific cleanup, ensures
  a top-level `batch.log` exists (creating an empty placeholder only when the
  simulator did not produce one), writes done/error metadata, removes standard
  worker profile/temp directories, and re-raises the primary failure.
- `write_json()` atomically replaces workflow metadata through a `.tmp` file.
- `prepare_rawdata_dir()` creates/clears the output directory, rejects nested
  directories, and removes a stale transfer zip.
- `raw_data_file_names()` reports sorted direct `.npz` filenames.
- `write_rawdata_transfer_zip()` always publishes the requested zip atomically,
  stores direct `.npz` members with basename-only archive names, and raises after
  publication if any directory or non-`.npz` entry exists.
- For a distributed job with `YADOF_RETURN_FILES_B64`, capture the encoded
  pattern list before callbacks. After cleanup, walk only matching subtrees,
  skipping runtime paths, package support, links and reparse points. Match
  `*` and `?` case-insensitively per component with literal brackets. Include
  descendants of selected directories. Store each selected file once under
  its job-relative path in `returned_files.zip`. Publish an empty archive if
  nothing matches or packaging fails. Preserve primary errors in metadata.
- `RAWDATA_SCHEMA_VERSION` lets the packaged generic workflow write current rawData
  without importing yadof.
- `rawdata_metadata()` supplies invariant schema/name/shape fields while allowing
  task-specific axis and scientific metadata.

## Dependencies and constraints

The file uses Python standard library only and is copied as a plain file beside
`workflow.py`. It must remain executable under the worker Python versions supported
by the package and must not import yadof, submit-side config, recorded data, or cost
logic. Its archive is transport-only; durable archival remains recorded_data's job.

## Invariants

- `rawData/` is flat and contains only direct `.npz` files.
- `rawData.zip` members never contain `rawData/` or any path separator.
- Archive and metadata replacement do not expose partial target files.
- Execute-machine identity is sampled by `run_workflow()` in the workflow process
  on the execute node and returned in `individual_metadata.json`; submit-side
  ClassAds and task metadata cannot supply or override it.
- `batch.log` is ensured after task cleanup so simulator-owned logging can create
  the file normally; a missing simulator log becomes an empty transferable file.
- Helper failures remain visible to workflow/Condor rather than silently omitting
  invalid output.
- Cross-task invariant worker behavior is implemented here, never copied into
  task-owned `workflow.py`.

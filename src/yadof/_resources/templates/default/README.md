# Default Workspace Template Resource

This bundled resource defines the software-neutral default workspace used by
`yadof init`. Its manifest lists the user-owned files published into a workspace;
framework APIs remain installed under `yadof` and are not copied.

The starter task evaluates a generic numeric input with pure Python/NumPy and writes
schema-valid rawData for a generic objective. Its workflow contains only the
task-variable calculation and calls package worker support for invariant lifecycle,
metadata, execute identity, paths, and transport. It selects no simulator, vendor,
model/input filename, adapter, or physical result.

The template's fixed `submit/` root contains the optional `rawdata_processor.py`,
current cost interpretation and the complete optimization composition. The
processor only returns its input. Users supply the task rules and enable
`RAWDATA_PROCESSOR` in `config.py`. The starter `optimization.py` composes GPSAF with
objective-count-selected pymoo GA/NSGA-III and conditional INR. The evaluate-side
`job_template/` retains canonical parameters and workflow only; prepared jobs never
receive submit sources.

An unchanged initialized copy is the only task that `yadof smoke-test` runs without
`--real-task`. Prepared jobs receive package worker support separately; the
workspace template does not contain `worker_misc.py` or other framework runtime
implementations.

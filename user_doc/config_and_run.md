# Configure, smoke, run, and inspect

## Configuration precedence

Effective values are loaded in this order:

1. validated package defaults;
2. uppercase core campaign settings in workspace `config.py`;
3. temporary API/CLI overrides for one invocation.

Unknown uppercase settings and invalid values fail before a batch starts. Loading
never rewrites config. Use `yadof check --workspace PATH` to see the selected mode
and validate paths.

Common core workspace settings include `EVALUATION_MODE`, `RAWDATA_PROCESSOR`, `EVALUATION_TIMEOUT_SEC`,
`LOCAL_EVALUATION_MAX_WORKERS`, `FAST_EVALUATION_MAX_WORKERS`,
`FAST_EVALUATION_SCRATCH_DIR`, `OPTIMIZE_POPULATION_SIZE`, `OPTIMIZE_BATCH_SIZE`,
`OPTIMIZE_INITIAL_POPULATION_SIZE`,
`OPTIMIZE_SMOKE_TEST_ENABLED`, `OPTIMIZE_RANDOM_SEED`,
`OPTIMIZE_ARCHIVE_KEY_DECIMALS`, `OPTIMIZE_SURROGATE_MAX_TRAINING_LAG`, and
HTCondor request/calibration/timeout settings. The registered optional program
inputs `OPTIMIZE_SURROGATE_ALPHA` and `OPTIMIZE_SURROGATE_BETA` default to `1` and
`0`. Alpha must be an integer >= 1 and beta an integer >= 0. They follow the same
defaults/workspace/override precedence and generation snapshot rules as other core
settings. Programs that use them explicitly forward the captured values to
`gpsaf_settings(alpha=..., beta=...)`.

`RAWDATA_PROCESSOR` is a boolean that defaults to `False`. Set it to `True` to
run [submit/rawdata_processor.py](optimization_workflow.md#optional-rawdata-processor)
once for each new successful evaluation, including smoke tests. **This replaces
the job's rawData files and ZIP before recording.** Fast mode processes the same
payload in memory. Changes take effect at a generation boundary and leave
previously recorded data untouched.

A program offering a full surrogate switch must branch before constructing a
model or materializing training data: `(1, 0)` calls `full_real_search()` directly;
`alpha > 1 or beta > 0` enables the program's GPSAF/model lifecycle. Guard initial
fits, error estimation, checkpoint use, prediction, background fitting and joins
with the same condition. Changing these config values does not rewrite arbitrary
user programs or override explicit factory arguments automatically.

Other search, GPSAF, and surrogate model
parameters are explicit keyword arguments in the `submit/optimization.py` program;
they are not core config settings and cannot be changed with a temporary config
override. Task
physics and problem shape stay in fixed `submit/` and evaluate-side
`job_template/` roots. Complete program control flow and component configuration
stay only in `submit/optimization.py`, never in config.

### One-time component setting migration

Old component-specific uppercase names are deliberately unsupported. Move each
value from `config.py` to the corresponding factory call in
`submit/optimization.py`:

| Removed config name | Factory keyword |
| --- | --- |
| `OPTIMIZE_NSGA3_REF_DIR_METHOD` | `pymoo_nsga3(reference_direction_method=...)` |
| `OPTIMIZE_NSGA3_PARTITIONS` | `pymoo_nsga3(reference_direction_partitions=...)` |
| `OPTIMIZE_REFILL_ATTEMPTS` | `pymoo_ga(refill_attempts=...)` / `pymoo_nsga3(refill_attempts=...)` |
| `OPTIMIZE_CROSSOVER_PROBABILITY` | both pymoo factories: `crossover_probability` |
| `OPTIMIZE_MUTATION_PROBABILITY` | both pymoo factories: `mutation_probability` |
| `OPTIMIZE_CROSSOVER_ETA` | both pymoo factories: `crossover_eta` |
| `OPTIMIZE_MUTATION_ETA` | both pymoo factories: `mutation_eta` |
| `OPTIMIZE_DIM_MUT_PER_INDIVIDUAL` | both pymoo factories: `mutated_dimensions_per_individual` |
| `OPTIMIZE_SURROGATE_GAMMA` | `gpsaf_settings(gamma=...)` |
| `OPTIMIZE_SURROGATE_EXPLORATION_FRACTION` | `gpsaf_settings(exploration_fraction=...)` |
| `SURROGATE_CONSTANT_ATOL` | `conditional_inr(constant_atol=...)` |
| `SURROGATE_TARGET_SCALE_FLOOR` | `conditional_inr(target_scale_floor=...)` |
| `SURROGATE_TORCH_DEVICE` | selected surrogate factory: `device=...` |
| `SURROGATE_INR_EPOCHS` | `conditional_inr(epochs=...)` |
| `SURROGATE_INR_ENSEMBLE_SIZE` | `conditional_inr(ensemble_size=...)` |
| `SURROGATE_INR_BATCH_SIZE` | `conditional_inr(batch_size=...)` |
| `SURROGATE_INR_LR` | `conditional_inr(learning_rate=...)` |
| `SURROGATE_INR_WEIGHT_DECAY` | `conditional_inr(weight_decay=...)` |
| `SURROGATE_INR_LOSS_BETA` | `conditional_inr(loss_beta=...)` |
| `SURROGATE_MAX_NONFINITE_FRACTION` | `conditional_inr(max_nonfinite_fraction=...)` |
| `SURROGATE_INR_X_LATENT_DIM` | `conditional_inr(x_latent_dim=...)` |
| `SURROGATE_INR_FIELD_EMB_DIM` | `conditional_inr(field_embedding_dim=...)` |
| `SURROGATE_INR_COORD_FOURIER_FEATURES` | `conditional_inr(coordinate_fourier_features=...)` |
| `SURROGATE_INR_HIDDEN_DIM` | `conditional_inr(hidden_dim=...)` |
| `SURROGATE_INR_HIDDEN_LAYERS` | `conditional_inr(hidden_layers=...)` |
| `SURROGATE_INR_TRAIN_QUERY_CHUNK` | `conditional_inr(train_query_chunk=...)` |
| `SURROGATE_INR_TRAIN_QUERY_SAMPLE_COUNT` | `conditional_inr(train_query_sample_count=...)` |
| `SURROGATE_INR_SAMPLE_BATCH_EVAL` | `conditional_inr(sample_batch_eval=...)` |
| `SURROGATE_INR_QUERY_BATCH_EVAL` | `conditional_inr(query_batch_eval=...)` |
| `SURROGATE_INR_BOOTSTRAP_MEMBERS` | `conditional_inr(bootstrap_members=...)` |
| `SURROGATE_INR_BOOTSTRAP_FRACTION` | `conditional_inr(bootstrap_fraction=...)` |

`OPTIMIZE_POPULATION_SIZE`, `OPTIMIZE_BATCH_SIZE`,
`OPTIMIZE_INITIAL_POPULATION_SIZE`, `OPTIMIZE_RANDOM_SEED`,
`OPTIMIZE_ARCHIVE_KEY_DECIMALS`, and
`OPTIMIZE_SURROGATE_MAX_TRAINING_LAG` remain core campaign settings. The surrogate
viewer selects its own available device automatically; a component `device=` value
controls that component's training and checkpoint recovery.

`OPTIMIZE_POPULATION_SIZE` is the retained search population P.
`OPTIMIZE_BATCH_SIZE` is the number B of new formal evaluations after generation
zero; `OPTIMIZE_INITIAL_POPULATION_SIZE` is the initial design count I. Both new
settings default to `None`, meaning P, and otherwise require a positive integer.
GA, NSGA-III and GPSAF support both B < P and B > P. Reference directions and
survival use P; GPSAF exploration and assisted selection divide B. History keeps
all formal attempts and does not shrink to the retained population. A surviving
individual reuses its original real evidence; retaining it in another generation
does not simulate or record it again. `recorded_data` stores each new real result
once, and `view cost` plots that record once with its original evaluation
generation. Generation regions therefore contain I initial attempts and B later
attempts, rather than P copies of each generation's survivors. Failed/non-finite
attempts remain recorded but may have no plottable cost point.

For example, `yadof run --workspace PATH --population-size 200 --batch-size 20
--initial-population-size 200 --generations 491 --no-smoke-test` requests 10,000
formal evaluations. Starting at generation zero, the budget is I + (G - 1) × B.
The explicit optimization program owns stopping; GA/NSGA-III do not impose an
additional backend convergence or generation limit on that program.
The Python `run_generations()` and `run_one_generation()` APIs accept
`batch_size=` and `initial_population_size=` alongside `population_size=`.
Custom programs can read `step.context.evaluation_size` for the current generation,
`batch_size` for later generations and `initial_population_size` for generation
zero. A committed result must contain exactly that generation's evaluation count.
For paired P/B experiments, declare the same I and seed in every arm so the
initial designs match; changing P alone otherwise changes the default I.

An explicitly selected `posterior_assisted_selector()` component keeps its pool, draw,
chunk, qNEHVI batch/restart/support, and real-exploration controls in
`submit/optimization.py`; there are no matching global config selectors. During a
fail-closed generation its compact metadata names the typed blocker and fallback
reason. During a legally enabled generation it records only bounded support,
projection, applicability, acquisition, timing, and selection diagnostics—never
predicted rawData or predicted costs as durable history.

### Surrogate training data checks

Conditional INR accepts different point counts and coordinates for each design.
For example, a 101-point frequency sweep and a 151-point sweep can train together.
Supply finite one-dimensional coordinate vectors using the rawData axis keys.
Each vector must match its own data dimension. Without a coordinate vector,
position means the zero-based index. Variable grids support up to three axes
per field. Field identities, rank, dtype, units, axis definitions and other
metadata must agree. Targets must be finite and real, and normalized design
parameters must be valid. Other components retain their own input requirements.

For a task that annotates individual measurements during cleaning, declare
the top-level metadata keys in `submit/optimization.py`, for example
`conditional_inr(sample_metadata_keys=("endpoint", "tail_filter"))`. Declare
the same keys in the program identity. Each key may be absent or differ across
samples. Real costs and the training content digest retain the original values.
Predictions omit these annotations, so cost code must support their absence.
Field names, axes, units and other structural definitions remain strict.
With an empty declaration all metadata stays subject to the usual checks.

The network learns from observed coordinate/value pairs. Training neither pads
nor interpolates them. Each field uses a common coordinate frame spanning all its
designs. Designs and fields receive equal loss weight regardless of point count.
Selection and predicted costs use the first selected training sample's grid.
The viewer compares a prediction with a measured response at its own coordinates.

If a data check or model operation fails, the starter uses ordinary GA or
NSGA-III search for the rest of the command. This includes errors in setup,
training, checkpoint recovery, prediction and assisted selection. Further fits
and use of cached models stop. The real evaluation budget and recorded history
stay intact. Progress reports the reason once. Diagnostics keep
`surrogate_disabled_generation`, `surrogate_failure_stage` and
`surrogate_disabled_reason`, plus `surrogate_training_data_error` for input
failures. A fresh run or resume tries again. Insufficient warmup data and
ordinary model lag leave training available.

Surrogate training uses only recorded real rawData rows. By default every independently
initialized ensemble member sees every retained real row; this preserves all measured
design support because ensemble spread is diagnostic and does not steer GPSAF.
`conditional_inr(bootstrap_members=True)` remains an explicit opt-in for seeded
bootstrap rows drawn only from that same evidence. It does not synthesize mixup targets
and does not accept task-owned rawData importance or relative-loss settings.
The `conditional_inr(train_query_sample_count=...)` argument limits the number of
queries per design in a training step. Above that budget, sampling is seeded,
without replacement, and balanced across modeled fields.
The decoder processes up to `train_query_chunk` times the actual batch size
in one call. With 16 designs and the default chunk size of 4096, up to 65,536
observed points fit in one call, even when the curves have different lengths.
Lower `train_query_chunk` to reduce temporary decoder memory. Splitting a batch
across calls preserves the selected points and their loss weights.
Every active field has equal macro loss importance regardless of its
number of scalar positions. If the configured epoch/batch schedule would end before a
budget-smaller-than-field-count rotation gives every field the same number of
appearances, yadof extends that member's effective epoch count just enough to complete
one full rotation cycle and records both configured and effective counts.

On a common grid, Conditional INR centers and scales each query position using
its recorded mean and standard deviation. When a field's grid varies, that
field uses one mean and standard deviation with each design weighted equally.
Both cases use `conditional_inr(target_scale_floor=...)` to protect near-constant targets.
Normalized design
variables are centered from `[0, 1]` to `[-1, 1]` inside the network. The decoder is
linear in this standard-score space, so it can predict beyond the minimum and maximum
already observed instead of saturating at a historical min/max envelope. Predicted
standard scores are always inverse-scaled back to rawData before current task cost is
calculated.

### Recording limits

Advanced history-recorder settings are
`HISTORY_SEGMENT_MAX_CANDIDATES` (default 16),
`HISTORY_SEGMENT_TARGET_BYTES` (16 MiB),
`HISTORY_MAX_CANDIDATE_BYTES` (64 MiB),
`HISTORY_UNPUBLISHED_MAX_CANDIDATES` (default 32),
`HISTORY_UNPUBLISHED_MAX_BYTES` (512 MiB),
and `HISTORY_WRITER_MAX_CONSECUTIVE_FAILURES` (3 attempts for the same pending
segment). Count and byte budgets are independent backpressure limits, not loss
allowances. When either unpublished budget is full, evaluation finalization waits
for the writer to publish enough evidence. Every evaluation/generation boundary
waits until all admitted evidence is durably published. Candidate/group receipts
remain pending after admission and become committed only after atomic segment
publication. Current-cost interpretation starts after that commit. Committed
rawData kept hot for not-yet-interpreted rows is bounded by the same explicit
count/byte limits; excess payload is reloaded from its immutable segment. A record
above the explicit
single-candidate safety limit or a writer that exhausts its retry count stops the
campaign before a later evaluation can begin. Recorder settings are frozen when a
campaign starts even though task-semantic configuration remains hot-reloadable at
generation boundaries.

## Local concurrency and resource calibration

`LOCAL_EVALUATION_MAX_WORKERS` is the user-directed concurrency cap and defaults
to 8. With enough candidates in the current population, yadof uses this value
without lowering it from detected CPU, memory, or disk capacity. Population size
remains the natural bound on simultaneously useful work.

With the default `LOCAL_RESOURCE_AUTODETECT_ENABLED = True`, yadof still observes
physical CPU capacity, available memory, and free disk against calibrated
per-workflow estimates. These values are advisory diagnostics only; they never
rewrite the configured worker cap.

`LOCAL_RESOURCE_SYSTEM_RESERVE_FRACTION` defaults to `0.15`, reserving 15% of
available memory and disk for the operating system and other work. The one-individual
smoke contract is unchanged.

Local execution samples the workflow process and recursive simulator children with
psutil. It records backend-neutral CPU, peak-memory, and disk fields alongside local
diagnostics. HTCondor collection writes the same neutral fields. Both backends call
one calibration implementation: generation zero uses compatible smoke evidence,
later generations use the preceding generation from the same optimizer run, and the
configured upper tail is trimmed before estimates are selected.

When no evidence exists, `HTCONDOR_REQUEST_CPUS`, `HTCONDOR_REQUEST_MEMORY`, and
`HTCONDOR_REQUEST_DISK` act as the shared per-job bootstrap hints. This preserves
existing workspace resource declarations across local and distributed execution.
`HTCONDOR_RESOURCE_BOOTSTRAP_MULTIPLIER` and
`HTCONDOR_RESOURCE_TRIM_TOP_FRACTION` also apply to the shared calibration.

`--progress` prints the effective local worker count, configured cap, advisory
CPU/memory/disk capacities, calibration source, and sample count. A temporary
`local_max_workers` API override changes the cap and is trusted in the same way.
Disabling `LOCAL_RESOURCE_AUTODETECT_ENABLED` suppresses adaptive observation and
calibration; it does not change worker-count authority.

Each local batch uses the generation's frozen parameter definitions and gives
each job its own assigned values. Successful results can be recorded and costed
while later jobs are still being prepared. Individual preparation, simulator,
and timeout failures remain durable failed attempts; they do not prevent the
remaining candidates from completing.

## Fast concurrency, timeout, and scratch

`EVALUATION_MODE = "fast"` selects reusable process-isolated workers on the current
machine. `FAST_EVALUATION_MAX_WORKERS` defaults to 8 and is used without a host-
resource clamp when enough candidates are available. With
`FAST_RESOURCE_AUTODETECT_ENABLED = True`, yadof observes host CPU, available
memory, and free scratch disk divided by:

- `FAST_EVALUATION_CPUS_PER_WORKER` (default 1);
- `FAST_EVALUATION_MEMORY_MIB_PER_WORKER` (default 512);
- `FAST_EVALUATION_SCRATCH_DISK_KIB_PER_WORKER` (default 1024).

`FAST_RESOURCE_SYSTEM_RESERVE_FRACTION` defaults to `0.15`. These values produce
advisory diagnostics; they do not reduce `FAST_EVALUATION_MAX_WORKERS`. The
declarations are independent of HTCondor requests.
`EVALUATION_TIMEOUT_SEC` is the hard candidate timeout; timeout/crash kills the
worker tree and the next queued individual uses a replacement worker. A smoke still
disables the timeout and caps fast at one worker.

`FAST_EVALUATION_SCRATCH_DIR` defaults to `.yadof/fast_scratch`. It may be absolute
or workspace-relative but must not overlap `submit`, `job_template`, `jobs`,
`recorded_data`, checkpoints, logs, or tool output. Candidate subdirectories are temporary. Campaign-owned session directories remain
while compatible workers are idle between generations and are removed on close.
Task/model/adapter or simulation configuration changes invalidate sessions at the
next generation boundary; cost-only source changes retain simulation resources.
See [migration_0_6.md](migration_0_6.md). A cleanup failure is persisted as `scratch_cleanup_error`; inspect it rather
than silently deleting evidence elsewhere. Fast subprocess environment overrides
are applied only inside a worker evaluation and restored before worker reuse.

## Execution authority and cost-based agent judgment

A user may delegate routine execution decisions to the AI agent. Before starting a
real smoke test or optimization, classify the concrete run rather than treating all
simulators alike. Inspect the selected workspace and mode, expected time per
evaluation, population and generation counts, concurrency, timeout behavior,
license or paid-service use, shared-machine or cluster impact, filesystem effects,
and whether the command can finish without interactive input. An explicit user
instruction may always narrow or broaden this default authority for the task.

The agent may proceed without another confirmation when the execution is understood
and bounded, expected to consume modest local time and resources, and has no
material external side effect beyond the selected workspace. Typical examples are:

- one smoke evaluation expected to finish in seconds or minutes on a known working
  local simulator;
- a deliberately bounded optimization using `test_com`, ngspice, or a simple
  Project Chrono model whose estimated evaluation count and total runtime are
  modest;
- focused integration checks whose simulator, license, output paths, and cleanup
  behavior have already been inspected.

Use explicit `--generations` and appropriate population/concurrency settings for an
agent-initiated optimization; do not silently rely on the 50-generation CLI default
when that would make the cost estimate unclear. A standalone smoke has no task
timeout, so a single midpoint evaluation is not automatically safe when the
workflow may hang.

Obtain explicit user authorization before starting an optimization or other run
that is expected to last many hours or days, has unknown or effectively unbounded
cost, consumes a scarce/shared license or cluster materially, incurs paid external
usage, changes external systems, or otherwise exceeds routine workspace-local work.
An HFSS smoke that is understood to take only a few minutes may normally be run by
the agent after `check`; a full HFSS optimization commonly takes days and therefore
requires an explicit user request. Project-specific evidence overrides these
examples: a complex ngspice or Project Chrono task can still require confirmation,
and an unusually small known-safe task may be treated proportionally.

When the user explicitly requests a long optimization, start it as a detached
operating-system process so the agent task does not own its lifetime. On Windows, a
separate hidden PowerShell process is an appropriate launcher. Redirect stdout and
stderr to workspace-owned log files, preserve the one-campaign-per-workspace rule,
and report the exact command, process ID when available, and log paths. After the
launcher succeeds, disconnect and finish the agent task: do not poll, wait for, or
periodically monitor the long run unless the user later asks for monitoring.

## Standalone smoke

```powershell
yadof smoke-test --workspace PATH --mode local
yadof smoke-test --workspace PATH --mode fast --real-task
yadof smoke-test --workspace PATH --mode distributed --real-task
```

A smoke evaluates exactly one midpoint individual with no generation index, no
per-job execution limit, and no submit-side whole-generation deadline. It succeeds
only if at least one finite objective is returned. Before it blocks on the real
workflow, the CLI immediately prints the selected workspace, evaluation mode, jobs
directory, and no-timeout warning. It then prints the returned costs on success or
an actionable error with the jobs directory on failure. Its durable evidence remains
available for diagnostics, views, and compatible resource calibration, but the
unindexed midpoint row is not optimizer history and cannot warm-start generation
zero. A new campaign therefore keeps its global random initialization unless
generation-scoped optimization evidence already exists.

For fast, the same feedback says that there is no durable job directory and prints
the ephemeral scratch root instead. Fast failure diagnostics are durable recorded
history metadata rather than job-local stdout/stderr files.

## Start or resume

```powershell
yadof run --workspace PATH
yadof run --workspace PATH --generations 5
yadof run --workspace PATH --start-generation 5 --generations 5
```

When `--generations` is omitted, the CLI runs 50 generations. Supplying
`--generations N` overrides that invocation. The Python `run_generations()` API
continues to require an explicit generation count.

Progress is enabled by default for `fast`, `local`, and `distributed` runs. Each
generation immediately displays a population progress bar and the numeric counts
of successful individuals, errors, and remaining individuals; it updates whenever
an individual reaches a terminal outcome. Backend scheduling, timeout, and retry
details remain visible alongside it. Fast worker-plan details are retained in
evaluation diagnostics instead of being printed once per generation. Use
`--no-progress` for a quiet invocation, or `--progress` to explicitly retain the
default. Progress settings are temporary and the caller environment is restored
afterward.

The pre-run real-task smoke default comes from
`OPTIMIZE_SMOKE_TEST_ENABLED`. `--smoke-test` and `--no-smoke-test` are opposite,
explicit overrides and take precedence. `--mode`, `--population-size`, and
`--random-seed` are also temporary.

When smoke is skipped, configured memory/disk and job-timeout baselines act as the
synthetic generation-zero calibration. Distributed normal jobs receive a scheduler
`allowed_execute_duration` and the submit side independently watches each active
execution from local Condor event timestamps. At the limit, yadof records timeout,
stops waiting, and attempts bounded `condor_rm` cleanup without requiring it to
succeed. The whole-generation deadline remains separate. Memory/disk holds may be
freshly resubmitted by yadof with bounded, independent doubling. yadof diagnoses
HTCondor but never installs or repairs it.

### Correct the task during a campaign

Task mutability is intentional. At a generation boundary, the user may change:

- `submit/calc_cost.py`, including objective names, meanings, and thresholds,
  while preserving the objective count;
- `job_template/parameters_constraints.py`, including ranges and levels, while
  preserving parameter names, order, and count;
- `config.py`;
- `job_template/workflow.py`, `evaluation.py`, adapters, and task helpers.

An optimization program and its declared helpers are different: their
bytes are frozen once for the complete `yadof run` command. To load a program edit,
let the current command stop at a complete generation, then start a new command at
the exact next generation. The removed 0.4.x factory path is not reloaded or
accepted by the current release.

The corrected task is allowed to define a different optimization problem. Yadof
does not evaluate “scientific equivalence” between the old and new versions. It
trusts the user to decide whether earlier evidence remains useful. Current task
code attempts to reinterpret stored raw variables/rawData; a record is omitted only
when it cannot actually be normalized, loaded, or converted to the current
objective tuple. A source hash may identify that code changed, but it is not a
scientific rejection rule.

The current in-campaign correction contract assumes stable parameter identity,
parameter count, and objective count. Adding, removing, reordering, or renaming
parameters, or changing objective width, requires optimizer-state migration rules
that are not yet supported by this workflow. Use a new workspace/campaign for such
a structural change until that separate feature is implemented.

Use a generation boundary as the coherence point. Yadof takes one immutable task
snapshot of both complete source roots before the first candidate in each
generation. An edit made while that
generation runs cannot affect any of its candidates and is picked up at the next
boundary. You may still split commands when you want an explicit manual inspection
point:

```powershell
yadof run --workspace PATH --start-generation 0 --generations 10
# Edit the workspace task, then:
yadof check --workspace PATH
yadof run --workspace PATH --start-generation 10 --generations 10
```

The run/resume APIs load current configuration and non-program task definitions
once per subsequent generation. A complete task snapshot identity plus separate
interpretation/evaluation/optimization fingerprints is attached to every result.
The strategy signature and source fingerprint are separate: a comment-only edit
need not invalidate compatible state, while a changed backend, algorithm,
controlled parameter, parameter/objective shape, or surrogate policy activates an
isolated namespace. Fingerprints
provide provenance and cache invalidation; they never decide scientific
compatibility or reject a record by themselves.

Before continuing, the user should decide:

- Keep history when old raw variables and rawData are still meaningful under the
  correction.
- Run `yadof history clear --workspace PATH --yes` only when no old evidence should
  influence the corrected problem.
- Use a new workspace when both versions should remain independently reproducible
  or run concurrently.

This is a scientific/user decision rather than a framework inference. Run only one
active optimization campaign per workspace. Separate concurrent campaigns into
different workspaces.

Changing `submit/optimization.py` does not by itself require clearing real evidence.
Source-only edits keep the semantic identity but produce a
new source fingerprint on the next command. An identity change activates a new
strategy namespace and does not reuse the previous program-completion pointer.
For a compatible identity, the new command must use
`--start-generation` equal to the last completed generation plus one. Program
boundaries wait for pending component work, release memory state, retain namespaced
artifacts, and activate a changed semantic identity at the next command boundary.
A non-surrogate program produces no surrogate
state; the viewer reports that no compatible active checkpoints exist.

## Files returned by distributed jobs

Set `HTCONDOR_RETURN_FILES` in the workspace `config.py`. New workspaces include
the following default. Existing workspaces without the setting use the same value.

```python
HTCONDOR_RETURN_FILES = ("*.py",)
```

To inspect each worker's saved project in `jobs/<job>/model.aedt`, use
`HTCONDOR_RETURN_FILES = ("*.py", "*.aedt")` and have the workflow save the
project before cleanup finishes. With the default, the submit host retains the
original model copied from `job_template/`.

- Supply a single pattern, a tuple or a list. Use `()` to disable extra files.
- Patterns start in the job directory. Windows-style `*` and `?` match within
  one path component, ignoring case. Use `r"models\*.aedt"` for a subdirectory.
  A matching directory such as `"reports"` includes all files below it. A broad
  pattern like `"*"` can return large simulator results.
- The worker matches saved and newly created files after cleanup. Overlapping
  patterns return one copy. Missing matches are harmless. Framework files,
  runtime directories, top-level dot entries, caches and links are excluded.
  Use relative paths without drive letters or `..`.
- The submit host checks the separate `returned_files.zip`, restores files at
  their relative paths in this individual's job, then removes that archive.
  Unselected inputs stay unchanged. The workspace template is never overwritten.

On Windows HTCondor runs `workflow.py` directly with `transfer_executable=True`,
`load_profile=True` and `run_as_owner=False`. Input transfer contains the job
files and `worker_misc.py`. Regardless of the patterns, the worker returns
`rawData.zip`, `individual_metadata.json` and `batch.log`. The worker preserves
the simulator log or supplies an empty one. Only flat `.npz` files travel in
`rawData.zip`. Missing or invalid archives produce a per-job diagnostic.

## History and tools

### Windows optimization GUI

The optional desktop launcher `yadof-gui --workspace PATH` opens the yadof
optimization window without a console. Ordinary pip installation also places
`condor_gui.pyw` in that Python environment's `Scripts` directory. Double-click it
to use that installation's `yadof-gui.exe`; it works even when Windows associates
`.pyw` with another Python. No extra installer or source checkout is required.
In a source checkout, double-click
`condor_gui.pyw` at the repository root. This machine's double-click launcher
explicitly selects `D:\.venv\Scripts\pythonw.exe`, the same environment used for
development wheel installation and tests. Windows file associations may initially
invoke another Python; the launcher forwards its arguments to the D-drive
interpreter before importing yadof. The wheel's separate portable launcher at
`yadof/tools/yadof_tools/console/condor_gui.pyw` resolves its installed environment's Scripts entry.
The `yadof-gui` entry point uses the environment in which
that entry point is installed.
Without `--workspace`, `yadof-gui` initially selects `workspace` under the process
working directory. The source-checkout `condor_gui.pyw` instead selects an adjacent
`workspace` directory when one exists, even if Windows starts the process from
another working directory. The window provides three independent actions:

- **选择文件夹…** opens a directory chooser and immediately selects that folder.
  It creates no workspace files and runs no initialization command. Cancelling the
  chooser keeps the current selection. Editing the path directly or passing
  `--workspace PATH` likewise selects a directory without initializing it.
- **初始化 workspace** runs `python -m yadof init PATH` for the currently selected
  directory with the GUI's own Python environment. It does not open a chooser or
  switch directories. Initialization creates the workspace marker and default
  task/configuration files. For an already initialized workspace, `init` validates
  its initialization without changing files or history. Conflicting starter files
  cause an error instead of being overwritten; the selected directory is retained.
- **清空 workspace** performs the confirmed history reset described below.

The selected directory must be initialized before starting a campaign, clearing
data, or using history views. These operations prompt for explicit initialization
when the marker is missing; they do not initialize the directory automatically.

**清空 workspace** shows the selected workspace and its configured deletion paths
and requires a separate confirmation, with **No** selected by default. It removes
all jobs, the entire configured `recorded_data/` directory's contents (including
metadata, surrogate training events, and any extra files placed there), all retained
surrogate checkpoints, and `.yadof/optimization/` resume state. Configuration, task
sources, models in `job_template/`, the workspace marker, and general tool outputs
are preserved. Both GUI reset and CLI `history clear` can clear older results
with different numbers of rawData files. Neither operation needs to load a
surrogate checkpoint or assemble a training dataset. After a GUI reset, the
jobs and recorded-data directories are recreated empty and the start
generation resets to `0` and the progress bar resets after successful cleanup.
Deletion cannot be undone. If deletion fails partway, inspect the reported error
and retry after resolving it; the GUI does not report success or reset the start
generation on failure.

Folder selection, initialization and clearing are disabled while this GUI is
starting/running optimization, initializing a workspace, stopping, generating a
history view, or clearing data. A campaign started elsewhere in the selected workspace also blocks
clearing through the same OS lock, which remains held throughout deletion. Full GUI
clearing rejects configured deletion paths outside the workspace and paths overlapping task sources,
the workspace marker, configuration, or campaign lock. Stop the campaign before
clearing. Unlike this full GUI reset, CLI `history clear` preserves extra files
below `recorded_data/`.

Choose **local**, **fast**, or **HTCondor** in **运行模式**, then set a zero-based start
generation and a positive number of generations and press **开始优化**. The GUI defaults
to local and passes `--mode local|fast|distributed` to the existing `yadof run`
command. Local runs prepared workflows on this machine; fast runs task evaluation
sessions in local worker processes. Neither mode needs HTCondor configuration, checks
the pool, or uses Condor commands when starting or stopping. Selecting HTCondor
uses the distributed backend and reveals its queue and slot controls. The mode
selector is locked while a run or workspace operation is active. The **启用 smoke job**
checkbox is checked by default. Checked adds `--smoke-test`; unchecked adds
`--no-smoke-test`. This choice overrides `OPTIMIZE_SMOKE_TEST_ENABLED` for that
launch without editing the workspace configuration. The **停止优化** button
stops the launched process tree. In HTCondor mode it also runs `condor_rm -all`.
The HTCondor-only **清空队列** button runs `condor_rm -all` without stopping the
optimization process or changing workspace data. It also works before a workspace
is selected. Both actions request removal of all jobs in the current scheduler,
including jobs submitted outside this GUI; HTCondor permits removal by the job
owner or a queue super user. The queue button is disabled until its command
finishes, then reports success/failure and refreshes slot status on success.

The progress bar uses HTCondor's `pending=N/M` progress when available: `M-N` is
the number of jobs no longer pending, and `M` is the current batch size. The label
shows the remaining count and the generation number/index; during the pre-run smoke
job it shows the smoke batch when the distributed runner reports pending progress.
Fast/local evaluation uses yadof's completed outcome count for generations. The bar
resets when a new generation begins.

**仿真总耗时** beside the progress bar measures elapsed time from each accepted
**开始优化** click, including startup, smoke and all generations. **停止优化**
freezes the displayed value when clicked; natural completion or launch/run failure
also stops the timer. Starting again resets it to zero. Durations below 24 hours
use `HH:MM:SS`; from 24 hours onward they use `D+HH:MM:SS`, for example
`1+02:03:04` for one day, two hours, three minutes and four seconds. This display
belongs to the current GUI session and does not accumulate past runs.

The **tools** button opens the `tools` folder inside the yadof installation used
by this GUI in Windows Explorer. It works without a selected workspace and while
optimization is running.
Open **user_tools**, then double-click `aedt_parameters_gui.pyw` to open the
[HFSS/AEDT variable exporter](optimization_workflow.md#double-click-aedt-parameter-exporter).

Open **yadof_tools** for these independent desktop entries:

- `viewcost.pyw`: select a workspace, generate its current-cost PNG and open it.
- `viewtime.pyw`: select a workspace, generate its timing PNG and open it.
- `viewerror.pyw`: select a workspace and inspect its sortable failure table.
- `surrogateviewer.pyw`: open the existing read-only checkpoint viewer.

The history entries accept `--workspace PATH` when launched from a terminal.
Cancelling the directory chooser exits without writing files. Their implementation
files live in separate subdirectories; the entries always use this installation's
Python. The installed CLI command names and arguments remain unchanged. Python
callers use the categorized `yadof.tools.yadof_tools` and
`yadof.tools.user_tools.aedt_parameters` import paths.

In HTCondor mode, the slot table queries `condor_status` when selected and every
10 seconds by default; the interval can be changed in seconds. The refresh interval,
queue controls, pool status and slot table are hidden in local and fast modes. The
table shows Name, Machine, Activity,
任务编号 (JobId), Cpus, Memory(MB), Disk(MB), and CpusUsage. The task number is the
slot's `JobId` ClassAd attribute, such as `152.3`, matching the queue's
`ClusterId.ProcId`. Idle slots and unavailable job IDs show `—`; every status
refresh replaces the displayed number. The table can scroll horizontally.
Disk is converted from Condor's KiB
attribute to MiB for the displayed MB column. Select a slot and press **Drain
选中机器** to choose `graceful`, `quick`, or `fast`, then send the matching
`condor_drain` request to the slot's `Machine` attribute. If HTCondor cannot locate
the StartD by that Machine value, the GUI retries with that same ClassAd's full
`MyAddress`. **取消 Drain 选中机器** sends `condor_drain -cancel` to the same
Machine value, with the same address fallback. Pool authorization and StartD
reachability determine whether either request succeeds.

**viewcost** and **viewtime** invoke the existing cost and time tools, save a PNG
under the workspace's configured tool-output directory, and open it. Install the
optional `yadof[plot]` dependencies for these PNG actions. The
**viewerror** button uses the time tool's failure rows to show the event time,
execute worker, job name, error type, and message. Click any column heading to
sort it; click again to reverse the order. Double-click a row to open that job's
folder under the workspace's configured jobs directory. If the folder has been
removed, the GUI reports that it is unavailable. There is no separate
`view_error` tool. These views do not launch task evaluation.

```powershell
yadof view cost --workspace PATH [--status completed] [-o NAME.png] [--summary-only]
yadof view time --workspace PATH [--status all] [-o NAME.png] [--summary-only]
yadof view all --workspace PATH [--summary-only]
yadof view surrogate [--workspace PATH]
yadof view surrogate summary --workspace PATH [--format text|json]
yadof view surrogate audit --workspace PATH [--sample-percent 10] `
  [--random-seed N] [--metric relative|absolute|both] `
  [--quantity all-costs|cost:NAME|all-rawdata|rawdata:NAME] `
  [--format text|json] [--progress]
yadof view surrogate inspect --workspace PATH `
  [--checkpoint-generation N|latest] `
  (--job-name NAME | --real-generation N --population-index N) `
  --rawdata NAME [--plot-dimension NAME] [--plot-dimension NAME] `
  [--fixed-coordinate NAME=VALUE] [--format text|json] `
  [--output NEW_OR_EMPTY_DIRECTORY]
yadof history clear --workspace PATH --yes
yadof task adapters
yadof task copy-adapter test_com.py --workspace PATH
```

The cost view shows objective history. Its `avg. cost` series is the arithmetic
mean of every objective and shares the left cost axis, preserving the same plotted
height that the former objective-count-scaled combined-cost axis produced. The
right axis shows hypervolume: the shaded band is bounded above by the cumulative
hypervolume of all recorded generations and below by the current generation's
hypervolume, using the fixed normalized-cost reference point `(1, ..., 1)`. Thin,
translucent upper and lower polylines connect the values at each generation plotting
position while the interval remains shaded. Objective
names appear in the Pareto-table header, without a separate redundant
`objectives:` summary line. At the start of one `view cost` command, yadof freezes
the finalized history-segment list and the current parameter/cost definitions. It
then opens each frozen segment once to decode and validate rawData before
recalculating cost, so newly published records or task edits are picked up by the
next command rather than mixed into the active result. The CLI displays cost-history calculation progress on
stderr while leaving the summary on stdout; an interactive progress frame is
overwritten in place and each stage leaves only its final line. The HV legend is
abbreviated as `HV (all & current gen.)`, and dense generation numbers alternate
between two heights. The time view combines elapsed time, failure
rate, execute-machine colors, and error occurrences. Its elapsed-time axis
automatically uses minutes for minute-scale completed evaluations, seconds below a
minute, and milliseconds below a second; its upper limit is proportional to the
completed durations instead of being fixed at one minute. Average-time curves and each
machine's average use completed evaluations only; failed evaluations are excluded
from time averages and remain visible through the failure/error encodings. Each
cost-history row that cannot be plotted is isolated instead of aborting the whole
cost view. This includes malformed, non-numeric, non-finite, empty, overflowed, or
minority objective-width rows. The summary reports the ignored issues, and the PNG
uses every remaining valid row while preserving its original evaluation index.
Optional individual/optimization annotations are omitted when their metadata cannot
be read, and unavailable task objective names fall back to deterministic generic
labels. An unreadable core history or a history with no plottable row remains an
actionable error. Each
error type occupies a left-labeled horizontal band near the top of the plot, with
the label centered on the line. Each machine legend entry includes that machine's
average completed elapsed time; an error marker's fill identifies the execute
machine and its outer ring identifies the error type. The execute machine comes from
`individual_metadata.json` written by package worker support in the execute-side
workflow process whenever that file returns. If timeout prevents its return, yadof
may fall back to the final relevant execution segment in the job-local Condor user
log; this source-labeled value never overrides worker identity. A job that timed out
without ever executing remains `unknown`. Historical records can derive this value
in memory from their stored log tail, without changing recorded evidence.
Failure-rate timing prefers the workflow or scheduler-observed execution start from
either the individual row or its job metadata; the later evidence-recording
timestamp is only a last resort, so segment publication does not artificially
cluster failures at a boundary.

Individual view commands print a summary and create
`cost_YYYYMMDD_HHMMSS.png` or `time_YYYYMMDD_HHMMSS.png` by default.
`-o/--output` overrides the individual view's name or path; relative plot names are
written below `.yadof/tool_output/`. `view all` runs cost and time together, prints
both summaries, and creates both timestamped images. Use `--summary-only` to print
without creating PNGs. Destructive history clear requires interactive confirmation
or `--yes`, validates its exact workspace targets, refuses while the campaign lock
is held, clears only generated segment/event history, the active optimization-state
pointer, surrogate checkpoints, and jobs in that workspace, and recreates the jobs
directory. Other entries below `recorded_data/`
remain untouched.

`view surrogate` is a separate, explicitly launched read-only tool. With no mode,
or with the explicit `gui` mode, it opens the selected workspace (or lets the user
choose one), explores saved surrogate checkpoint predictions and recorded real
evidence, and can calculate an in-memory cross-generation error audit. It accepts
committed checkpoints whose parameter ranges/levels still match the current task;
older INR hyperparameter configurations remain viewable because the artifact's own
persisted train config is used. For each
rawData output it lists every dimension: select zero, one, or two as plot axes and
enter coordinates for the remaining dimensions. Each fixed dimension has both a
checkpoint-grid dropdown and a finite-value entry. Stored values preserve the
checkpoint's original full-grid prediction path. Conditional-INR checkpoints query
their decoder at off-grid values and interpolate the stored per-coordinate target
scaler; coordinate-enabled hierarchical-CAE checkpoints query their task-neutral
all-axis coordinate readout and reject values outside the stored domain. A workspace
view selects one compatible active component namespace and never mixes methods.
PCA/SVD checkpoints appear as one deterministic member: prediction, stored-grid
slice, and audit are supported, while the viewer does not invent ensemble spread or
an off-grid decoder for that model.
The interactive plot then shows a scalar value, a curve, or a
filled two-dimensional color contour without contour lines. Recorded truth is
omitted for off-grid rawData positions because no such evidence exists. Continuous
task parameters remain independently queryable between recorded samples.

Hierarchical coordinate checkpoints are explicitly experimental and
performance-not-accepted. Their full-grid decoder remains authoritative for the
objective bars, audit, optimizer, and posterior; the coordinate path is a read-only
viewer/off-grid capability and does not imply that Gate 0 v5 passed.

The three terminal modes are intended for people and AI agents that need analysis
without a window:

- `summary` does not load a model. It prints checkpoint generations/member counts,
  training policy and semantic signature, completed-result counts by optimization generation, parameter ranges,
  objective names, and rawData dimension spans. `--format json` emits a
  schema-versioned machine-readable object.
- `audit` performs the same checkpoint inference and per-generation sampling as
  the GUI audit. It prints a matrix whose rows are optimization generations and
  columns are checkpoint generations. `--quantity` selects all costs, one named
  cost, all rawData, or one named rawData output; `--metric both` returns both
  aggregate matrices from the single inference pass. JSON represents missing
  finite aggregates as `null`. `--progress` writes status to stderr so stdout
  remains clean for text or JSON capture.
- `inspect` deterministically reproduces one checkpoint/real-result/rawData slice.
  Select the real result by exact `--job-name` or by the complete
  `--real-generation` plus `--population-index` pair. Checkpoint `latest` is the
  default. Plot dimensions and fixed coordinates use exact rawData dimension
  names; omitted plot dimensions select `Freq` when present or the first axis,
  while omitted fixed values select the stored coordinate nearest zero. The
  resolved defaults, stored-grid/off-grid status, parameter values, objective
  comparison, ensemble range, finite error statistics, and any warning are all
  recorded in the result. Off-grid queries have no recorded truth, so `truth` and
  `error_summary` are `null`.

`inspect --format json` inlines coordinates and selected prediction/truth/ensemble
arrays only when the selected plot has at most 4096 scalar values. Larger plots
retain shapes and finite statistics, set `values_omitted=true`, and direct the
caller to explicit evidence export. Non-finite values are always JSON `null`,
never `NaN` or `Infinity`.

Without `--output`, `inspect` creates no PNG, cache, manifest, or other file. With
an explicit new or empty directory it writes `manifest.json`, `data.npz`, and a
pure Matplotlib/Agg `plot.png`; one-dimensional selections also receive
`curve.csv`. The manifest records relative artifact paths, sizes, and SHA-256
digests and is published only after every other artifact succeeds. Existing
non-empty output directories and existing artifact names are never overwritten.

All terminal modes default to the current directory when `--workspace` is omitted.
`summary` and `audit` always write nothing; `inspect` writes only its explicitly
requested output directory. None changes configuration, history, recorded data,
or checkpoints. For a parsed command using `--format json`, a runtime failure
leaves stdout empty and writes one schema-versioned `surrogate_tool_error` object
to stderr with stable `code`, `message`, `details`, and `hints` fields. The
surrogate tool never joins `view all`, starts a workflow, or changes training and
checkpoint artifacts. Install the `viewer` extra before using any of its modes.

## Python APIs

Every stateful public call takes a workspace:

```python
from yadof.evaluate_manager import (
    evaluate_population,
    prepare_evaluation,
    run_smoke_test,
    start_evaluation,
)
from yadof.optimize import run_generations

run_smoke_test("D:/work/study-a", mode="local")
run_generations("D:/work/study-a", 3, start_generation=0)

batch = prepare_evaluation("D:/work/study-a", ((0.25,),), mode="local")
with start_evaluation(batch) as handle:
    finalized = handle.wait()
print(finalized.costs)
```

The explicit handle is useful only when caller code has independent bounded work or
needs cancellation. Preparing a batch performs no evaluation and opens no runtime
resource. `evaluate_population()` remains the concise synchronous form and uses the
same handle internally.

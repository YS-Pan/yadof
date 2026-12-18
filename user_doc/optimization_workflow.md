# Define an optimization task

All paths below are relative to a selected workspace.

## 1. Parameters

`job_template/parameters_constraints.py` returns yadof `Parameter` objects. Keep the
canonical definitions unassigned; job preparation writes a fresh assigned snapshot
for each normalized candidate. Parameter names, ranges, units, constraints, and
count come from this task file, not framework config.

For AEDT projects, extraction is an explicit, backed-up workspace operation:

```powershell
yadof task hfss extract-parameters --workspace D:\work\study-a `
  --project job_template\model.aedt --design MyDesign --yes
```

The command first parses the AEDT file directly, including optimization attributes
stored inline in `VariableProp(...)`. Continuous variables use their Optimetrics
`Min`/`Max` bounds; discrete variables use the values in `Level`. Direct parsing does
not launch AEDT. If direct parsing cannot obtain any parameters, the command falls
back to PyAEDT; `--design` selects the fallback design, `--graphical` permits a
graphical session, and `--verbose` exposes fallback diagnostics. Relative project
paths resolve from the workspace root. When `--project` is omitted, exactly one
`.aedt` file must exist in `job_template/`.

Before replacement, the current parameter file is copied to
`.yadof/tool_output/parameter_history/`. The operation preserves the rest of a
current-format file, including `CONSTRAINTS`, and replaces only `PARAMETERS`. Use
`--yes` for non-interactive confirmation.

### Double-click AEDT parameter exporter

In the installed Yadof GUI, click **tools**, open **user_tools**, then double-click
`aedt_parameters_gui.pyw`. This script uses the Python
runtime belonging to that installation, even when Windows associates `.pyw`
with another Python.

In a source checkout, double-click `aedt_parameters_gui.pyw` to open the Chinese
desktop interface. The launcher uses the sibling `.venv` installation when
available, or the current Python's installed yadof. Install the current wheel
first; the launcher never imports repository `src/` directly. A Python runtime
with Tkinter is required. The installed `.pyw` contains the complete desktop
interface; its `aedt_parameters/` subdirectory shares parsing and atomic
publication with the existing HFSS CLI.

1. Enter the AEDT path or use **浏览...** to select a project.
2. Optionally enter or browse for a backup directory. The installed tools-folder
   launcher defaults to `%LOCALAPPDATA%\Yadof\parameters_backup`, outside the
   installed package. The source-checkout launcher defaults to
   `parameters_backup` beside its root `.pyw`, independent of the working
   directory. Module launch uses the working directory. Clearing the field
   restores the launcher's default when an action starts.
3. **预览变量** reads only Include-checked variables in
   `OptimizationSetup1/Variables` without writing files.
   **备份并生成** reparses the project and writes `parameters_constraints.py`
   beside it. Any existing file is first copied byte for byte to a unique
   timestamped `.py` backup. A backup or parsing failure leaves the output intact.

This project-based export needs no initialized workspace, never launches AEDT or
PyAEDT, and never modifies the project. It generates a fresh current-format module
with `Parameter`, `PARAMETERS`, `get_parameters()` and empty `CONSTRAINTS`.
Previous constraints and custom code remain in the backup; copy back any needed
task-specific constraints. The workspace CLI above instead preserves the existing
current-format module outside `PARAMETERS`.

The desktop exporter reads the exact `OptimizationSetup1` block and its
`Variables` block. The Include checkbox is stored as `i=true`; only those records
are included, using bounds, levels and units from the same records. Global
`VariableProp`/`oa` settings, sensitivity/tuning settings, starting points and other
Optimetrics setups are not variable or unit sources for this exporter. Missing or
multiple target blocks, malformed blocks, an empty Include selection and duplicate
variable records are errors; the existing parameter file is preserved and there
is no wider search or simulator fallback.

Continuous bounds use `Min`/`Max`; discrete `Level` lists retain their values.
Integer intervals become discrete integer values (at most 100000 per variable).
Mixed bound units, symbolic/non-finite bounds and reversed intervals are errors.
Current variable values are not read. When several designs have their own
`OptimizationSetup1`, use a project containing only the target design.
After placing generated parameters in an initialized workspace's
`job_template/`, run `yadof check --workspace PATH` before execution.

## 2. Workflow and adapters

`job_template/workflow.py` consumes assigned raw parameter values and writes flat
`rawData/*.npz`. It must not write authoritative costs. Put only task-varying
simulation logic in this file and call `worker_misc.run_workflow()` for the fixed
execute lifecycle. That package-owned helper collects `execute_machine`, owns the
standard job paths, prepares rawData, atomically writes running/done/error metadata,
records exceptions, and creates `rawData.zip`.

Put task-specific helpers, models, lookup tables, and active adapters below
`job_template/`; prepared jobs copy that payload recursively while package worker
support adds only `worker_misc.py`. Do not put generic lifecycle, transport,
metadata, machine-detection, filesystem, or error-handling implementations in the
workspace. Top-level files or directories whose names end
with `.aedtresults` or `.aedt.lock` (case-insensitive) are treated as AEDT runtime
artifacts and are not copied. This suffix rule applies only to direct children of
`job_template/`; nested task assets are not inspected by it. The assigned parameter
snapshot is self-contained. Distributed jobs execute `workflow.py` directly and do
not receive or import the yadof package.

`run_workflow()` creates top-level `rawData.zip` on both success and error paths.
Its members are direct `.npz` basenames, not an enclosing `rawData/` directory.
Condor returns the zip and the submit host restores it into job-local `rawData/`.
Set [`HTCONDOR_RETURN_FILES`](config_and_run.md#files-returned-by-distributed-jobs)
in `config.py` to return other worker files. The default is `("*.py",)`. To
include project files, use `("*.py", "*.aedt")`. Save the project by the end of
the cleanup callback. The worker's final files return to the corresponding job
directory. The workspace template and other individuals' files remain independent.

List and copy a packaged reference adapter without overwriting user edits:

```powershell
yadof task adapters
yadof task copy-adapter hfss_com.py --workspace D:\work\study-a
```

For Project Chrono, copy `chrono_com.py`, add the task-owned `chrono_worker.py`,
and follow `user_doc/adapters/chrono_com.md`. The adapter uses
`YADOF_PYCHRONO_PYTHON` as an external runtime; it does not make PyChrono a yadof
dependency.

### Fast-compatible shared task kernel

Fast uses the explicit `yadof.fast.session/v1` lifecycle. Declare `YADOF_FAST_API`
and `create_evaluation_session(context)` in `job_template/evaluation.py`. The returned
object provides `evaluate_rawdata(parameters, context)` and `close()`. The framework
loads the module and creates the session once per worker, then reuses it across
candidates and compatible generations. See [migration_0_6.md](migration_0_6.md) for
ownership, invalidation, failure and migration details, and
[workflow_typical_patterns.md](workflow_typical_patterns.md) for a complete example.

The factory receives `session_dir`; each evaluation receives its own `scratch_dir`
and read-only assigned parameters. Rebuild/reset physical state for every candidate.
Return unique direct `.npz` basenames mapped to complete schema-valid memory arrays,
plus optional JSON diagnostics. Neither return value contains objective costs.
Parse any simulator files into memory before returning and bound session resources.

Ordinary `workflow.py` creates one session, evaluates once, writes those same arrays
to its job-local `rawData/`, and closes in `finally`. This keeps one physical kernel
across execution modes. A simulator can retain internal files or a one-shot process;
describe that limitation explicitly. Use local/distributed when durable job-local
intermediates, remote execution, or detailed job recovery are needed.

## 3. rawData and cost

Each flat `.npz` item carries schema-versioned metadata and numerical arrays. The
framework records the output of the optional processing step and derives cost through the current
`submit/calc_cost.py`. Changing a cost policy therefore reinterprets history
without rerunning simulation. Clear history when task semantics or rawData meaning
become incompatible.

Store quantities with different physical or semantic meanings as independent
rawData fields. A scalar should be its own scalar field, and independent sampled
curves should each be their own 1-D field with their shared physical coordinate
axis. Do not concatenate several unrelated 1-D curves into a 2-D `sample × channel`
array merely to reduce the number of files; that invents a channel axis, obscures
field identity, and makes the field-balanced surrogate learn one artificial joined
target. Use a multidimensional field only when its dimensions form one coherent
physical grid or tensor whose joint meaning is part of the intended prediction
contract.

### Optional rawData processor

`yadof init` creates `submit/rawdata_processor.py` with only the following function.

```python
def process_rawdata(rawdata):
    return rawdata
```

Put all task-specific cleaning in this function. Set `RAWDATA_PROCESSOR = True`
in the workspace's `config.py` and run `yadof check --workspace PATH`.
An existing workspace can add this file and setting manually. With the setting
omitted or `False`, the file is optional and the evaluation manager skips it.
Repeating `init` leaves existing workspaces unchanged.

The submit host calls the function once with one successful real evaluation's
entire sample. Keys are direct filenames including `.npz`. Each value is a
dictionary of writable NumPy arrays and a parsed `metadata` dictionary. Return
the complete nonempty mapping. You may update it in place or return a new one.
Keep coordinate arrays, `metadata["shape"]` and each declared axis size consistent
when shortening a curve. Import any submit-side helpers at module level. Keep
module import free of side effects so `check` can validate the entry without
calling it. Keep the processor separate from the optimization program and its
declared helpers.

**Local and HTCondor jobs replace `jobs/<job>/rawData/*.npz` and `rawData.zip`
with the validated output.** Keep a separate copy before enabling processing
if unprocessed measurements are needed. Fast evaluations use memory and create
no job folders. A callback exception, invalid output or replacement failure
produces a diagnosed `rawdata_processing` error for that candidate. The evaluator
skips cost and excludes its sample from training. A missing or invalid entry
prevents evaluation from starting.

Each generation uses a snapshot of the processor. The recorder stores the
processed sample. Cost calculation, history queries, NSGA-III and surrogate
training use that same evidence without rerunning the callback. Predictions
go directly to the current cost function. Changing the processor only affects
future measurements, so decide whether older data still belongs in the study.

### Evaluation and recording

Fast, local, and distributed backends all return `JobResult` to one finalization
coordinator. It validates the input and any processed output, admits bounded groups to the
campaign recorder, and waits for committed publication receipts before calculating
the current objective tuple in population order. A full unpublished budget waits
for publication instead of dropping the new result, and the population tail forces
a final group flush. The next generation cannot start until every receipt resolves.

The public evaluator exposes the same lifecycle explicitly when bounded overlap or
cancellation is needed:

```python
from yadof.evaluate_manager import prepare_evaluation, start_evaluation

batch = prepare_evaluation(
    workspace,
    candidates,
    mode="fast",  # local and distributed use the same handle contract
)
handle = start_evaluation(batch)
try:
    # Do only independent, generation-bounded work here.
    result = handle.wait()
finally:
    handle.close()

optimizer_costs = result.costs
```

`prepare_evaluation()` materializes candidates and freezes effective configuration
but opens no session, snapshot, worker, process, or scheduler resource.
`start_evaluation()` creates one `EvaluationHandle`; `wait(timeout=...)` may be
called repeatedly or from multiple threads and returns the same immutable
`EvaluationResult`. A wait timeout does not cancel work. Result rows are visible
only after rawData ownership, durable publication, and current-cost classification;
their rawData payload fields are empty, so load evidence later through
`EvidenceDataset`.

`cancel()` is best effort and idempotent. Before start it creates no job or durable
record. After start, fast stops active/queued workers, local terminates active
workflow trees and short-circuits queued candidates, and distributed stops
submission/polling and attempts bounded cluster removal. A completion already
observed by the backend remains completed evidence; each unfinished started row is
recorded as `cancelled` with `costs=None`, so `result.costs` supplies the normal
correct-width optimizer infinity. Removal/cleanup failure remains diagnostic.
Recorder failure is still campaign-fatal and is re-raised by every waiter.

Always close a handle, preferably in `finally` or a context manager. A handle that
uses an optimization campaign's current snapshot remains a generation lease even
after completion: the next generation is rejected until it closes. Campaign
shutdown cancels and closes registered handles before the recorder and snapshots.
The existing `evaluate_population()` and `run_smoke_test()` helpers already compose
this same prepare/start/wait/close path.

If valid rawData commits but `calc_cost.py` raises, returns the wrong objective
width, or returns `NaN`/infinity, the immutable record remains completed evidence.
The current optimizer row becomes correct-width `inf`, while the authoritative
record does not store that sentinel. Correct the cost code at a later generation
boundary and yadof can reinterpret the same rawData. An oversized record or a writer
that cannot publish after its configured attempts is different: it raises a
recording error and stops the campaign rather than continuing with incomplete
history.

Because evidence can be committed before a process is lost or a cost callback
hangs, `calculate_cost()` has replay semantics. Keep it deterministic, derive its
answer only from supplied rawData/raw variables and frozen task constants, avoid
irreversible external side effects, and never mutate evidence. Queue admission by
itself is not a durable commit.

A campaign is not required to keep its original task definition forever. If the
user discovers a mistake, they may correct `calc_cost.py`, parameter definitions,
`config.py`, `workflow.py`, `evaluation.py`, or task helpers and continue at a
generation boundary. This intentionally creates a new optimization problem. Yadof
does not attempt to judge whether pre-edit and post-edit problems are scientifically
equivalent and does not override the user's decision. Old records remain candidates
for reinterpretation; records that the current parameter/rawData/cost code cannot
actually process are skipped. The user decides whether keeping that mixture is
reasonable, whether to clear history, or whether the corrected task belongs in a
new workspace.

For this in-campaign correction path, keep parameter names/order/count and objective
count unchanged. Parameter ranges/levels, objective meaning/thresholds, cost code,
and task execution code may change at the boundary. Structural parameter or
objective-width changes need separate optimizer-state support; use a new workspace
and campaign for them for now.

At each generation boundary yadof copies the complete `job_template/` tree and the
current non-program `submit/` task sources below one immutable snapshot root. Every
candidate in that generation—including fast worker task imports—uses that same
snapshot. The explicit `optimization.py` entry and declared helpers instead come
from the one run-frozen program snapshot. Non-program changes made while a
generation is running are therefore visible at the next boundary and cannot split
the current generation; program changes wait for the next command. Interpretation,
evaluation, and optimization fingerprints are recorded separately: only a changed
interpretation fingerprint invalidates cached normalization/current-cost values;
an evaluation-only edit records new provenance without forcing old cost work.

History is stored as immutable standard-ZIP micro-batch segments below
`recorded_data/segments/`. Published segments are never appended or rewritten.
Readers ignore temporary and unrelated files, skip a bad candidate member where
possible, and skip one whole segment when its ZIP directory or manifest is
unreadable.

For programmatic analysis, use the identity-preserving views instead of joining
parallel arrays or dictionaries by job name:

```python
from yadof.recorded_data import get_cost_table, get_evidence_dataset

evidence = get_evidence_dataset(workspace)
costs = get_cost_table(workspace, dataset=evidence)

for joined in evidence.join_costs(costs):
    print(joined.evidence.row_id, joined.cost.status, joined.cost.costs)
```

Original rows use the durable candidate ID as their evidence and row ID. Repeated
physical designs keep different row IDs even when their `design_key` matches.
`select()`, `where()`, `copy()`, and `join_costs()` preserve identity and do not
decode rawData. Committed rawData loads lazily one row at a time; pending rows appear
only in a live `CampaignSession.evidence_dataset()` and have no readable handle.

A `CostTable` belongs to one task interpretation fingerprint and objective schema.
Its statuses distinguish `succeeded`, `failed`, `not_applicable`, and `missing`;
non-successful rows keep `costs=None` and diagnostics. Call
`to_optimizer_costs()` only when a fixed-shape optimizer input is actually needed;
that is the boundary that produces `inf`. Existing `get_historical_results()`,
`calculate_costs()`, and surrogate-training queries keep their compatibility
shapes, but align their data through row identity internally.

Use `derive_evidence_row()` only for an explicit in-memory rawData transform. It
creates an owned transient row with deterministic lineage from the parent,
operation, JSON-safe parameters, ordinal, and transformed content. Derived rows do
not write segments and do not enter committed optimizer history.

The deterministic PCA/SVD component is the first surrogate with a fully explicit
programmatic fit/state/predict path. Materialize by row identity, fit that exact
value, and supply one coherent task snapshot when converting predicted rawData to
current cost:

```python
from yadof.config import load_config
from yadof.recorded_data import get_cost_table, get_evidence_dataset
from yadof.surrogate import materialize_training_data, pca_svd
from yadof.task_snapshot import create_generation_snapshot

evidence = get_evidence_dataset(workspace)
costs = get_cost_table(workspace, dataset=evidence)
training = materialize_training_data(
    evidence,
    costs,
    # row_ids=(...),       # optional strict ordered selection
    # transform_id="v1",  # provenance only; never replaces content identity
)

component = pca_svd(rank=16, ridge_alpha=1e-6, device="cpu")
state = component.fit(workspace, training, generation_index=0)

snapshot = create_generation_snapshot(load_config(workspace))
try:
    prediction = component.predict(state, ((0.25,), (0.75,)), snapshot=snapshot)
finally:
    snapshot.close()

print(prediction.costs, prediction.intervals)
```

`SurrogateTrainingData` may also be built directly from fully materialized NumPy
rows and complete `StructuredRawDataSample` values. It rejects lazy loaders,
masked/object/structured/complex targets, and non-finite parameters or main arrays.
Its `content_digest` changes with dtype, shape, order, duplicates, status/mask, or
numeric content; C/F memory layout, paths, row IDs, and `transform_id` do not alter
that semantic digest. The separate `provenance_digest` binds ordered source IDs,
lineage, statuses, and transform intent. Recovery always requires the exact content
value, so reusing a transform label cannot recover the wrong mathematics.

Training inputs share read-only samples, axes, and metadata. Caller-owned mutable
arrays are isolated when first converted; subsequent training values can reuse
the same immutable samples. Use `sample.as_mapping()` for an independent mutable
copy when implementing a transform. Treat every array and mapping inside a
structured sample as read-only, including its shape and dtype.

Within a campaign, repeated materialization reuses decoded committed rows while
an earlier training value still holds them. Keep the previous `training` value
until the next assignment (`training = surrogate.training_data(...)`) completes
to obtain this reuse. The index holds weak references: releasing all consumers
reclaims the samples, and a later request decodes them again. Standalone dataset
views share within that dataset; a fresh independent catalog query has its own
index. Current costs and normalized parameters are still rebuilt from the selected
task interpretation. This behavior applies equally to fast, local, and distributed
evidence. It adds no disk cache, memory mapping, benchmark setting, or worker API.

For an asynchronous standalone fit, call `start_fit()` and always `wait()`/`close()`
the returned `TrainingHandle` (or use it as a context manager). Wait timeouts do not
cancel. Cancellation is cooperative around the decomposition kernel and before
checkpoint publication; an atomic commit that already won the race remains a
completed state. A campaign-backed handle leases its exact generation snapshot,
normal generation completion waits for it, and abnormal campaign close cancels it.

`SurrogatePrediction` is immutable transient data: complete predicted rawData,
current-snapshot costs, deterministic zero-width intervals, and bounded diagnostics.
Explicit physical failures carry `raw_data=None`, `valid_mask=False`, and all
`+inf` costs/point intervals; no sample is borrowed from another candidate.
Valid rows still require complete rawData and finite costs.
It never calls the recorder/finalizer and is not a real `CostTable` or a posterior
sample. `fit_codec()`/`evaluate_oracle()` remain truth-encoding diagnostics and
cannot be passed where an explicit deployable state is required.

Keep these three decisions separate:

1. The task kernel and optional processor determine the evidence to save. Save a complete compatible
   far-field grid only when the full grid belongs to the intended prediction
   contract; exclude objective-irrelevant numeric fields or regions at this
   boundary rather than expecting a later attention mask.
2. The surrogate builds its training bundle from recorded rawData. Compatible
   varying numeric slots enter its query table; constant slots are preserved in the
   rawData template instead of being learned. Large fields may be sampled by query
   minibatches during individual training steps, but remain part of the full
   modeled field and full-grid prediction contract.
3. Conditional-INR training treats every modeled rawData field equally at the
   field-loss level; task code cannot override that production policy. The
   experimental hierarchical CAE has the same equal-weight behavior when no
   data filter is selected. Its optional versioned frequency filter may
   declaratively downweight a diagnosed chatter/failure field and mask its shared
   latent contribution without dropping other fields in the design. The filter is
   part of strategy/checkpoint identity and cannot be an arbitrary task callback.

Therefore, “include all saved far-field rawData in surrogate training” is a
workflow/rawData requirement. The surrogate models every varying numeric slot in
the evidence that the workflow deliberately saved under its field-balanced policy.

Keep only task-varying rawData interpretation, objective definitions, and thresholds
in `submit/calc_cost.py`. Reusable axis reduction, definition dispatch, worst-curve
aggregation, constraint handling, error fallback, and objective counting belong to
`yadof.job_template` and must be called rather than copied into the task module.

Real evaluation and surrogate prediction share the current cost function.

```text
normalized candidate
  -> assigned task parameters
  -> evaluation rawData
  -> optional submit/rawdata_processor.py
  -> recorded rawData
  -> current calc_cost
  -> objective tuple

surrogate prediction of recorded fields
  -> current calc_cost
  -> objective tuple
```

### Joint posterior component boundary

The installed package exposes a lightweight protocol for surrogate and acquisition
components that need joint rawData function draws. The current template still
composes conditional INR with GPSAF, but a workspace may now explicitly select the
independent `posterior_assisted_selector(..., acquisition=qnehvi(...))` component. Conditional
INR has a separate opt-in posterior adapter and an experimental full-grid
hierarchical CAE component is available. Both currently expose typed fail-closed
readiness, so neither may control exploitation until its architecture is accepted
and its calibration is usable and transferable.

A posterior-capable component creates one persistent, schema-bearing sampler with a
draw count and seed. The sampler fixes every draw's underlying function identity before candidates
are split into chunks. Calling `predict()` for different chunks or in another chunk
order must evaluate those same functions; repeated candidates receive the same
value within one draw. Every candidate/draw reconstructs complete rawData fields.
The stable field selector is exactly `(direct .npz basename including .npz,
resolved values/data main key)`, never optional `metadata.rawdata_name` or mapping
order. Axis arrays, units, metadata, shape, and dtype stay frozen in the schema
template.

`task_rawdata_cost_projector()` holds one `CostInterpreter` open against the selected
generation snapshot. `project_rawdata_sampler()` streams one complete rawData draw
for one candidate chunk through that interpreter and retains only
`[draw,candidate,objective]` costs, a validity mask, and bounded diagnostics. A
finite callback result—including a task helper's indistinguishable
`error_cost=1.0` fallback—is valid. Schema mismatch, callback exception, wrong
objective width, or a non-finite objective is invalid and cannot be treated as a
favorable uncertain sample. Predicted rawData is discarded after projection and
never enters jobs, rawData transport, recorded segments, or history.

Component authors must place the posterior protocol/backend version and every
controlled parameter in the component and consuming strategy's semantic identity.
Finite ensembles report their real distinct support even when draws repeat;
continuous or unknown support reports `unique_support=None`. Importing
`yadof.surrogate`, `yadof.optimize`, or these protocol types does not load Torch,
BoTorch, or another optional numerical backend.

### Conditional-INR compatibility adapter

`conditional_inr_posterior()` explicitly wraps the existing conditional-INR
component for a future posterior consumer. It does not replace
`conditional_inr()` in the package template and does not change GPSAF, mean rawData,
mean costs, min/max intervals, training, viewer behavior, or checkpoint
compatibility. Its persistent sampler selects one ensemble member per seeded draw
and keeps that member fixed across candidate chunks, all rawData fields, and all
derived objectives. Prediction reconstructs only the complete stored grid.

This is a finite empirical ensemble, not a calibrated posterior. Nominal
`unique_support` is the loaded distinct member count (normally three under the
default training configuration); requesting more draws repeats member sources and
adds no information. Diagnostics also report effective distinct sources after
member inference and current-cost projection. A member failure invalidates its
complete candidate draw rather than filling fields from another member. Any future
strategy must explicitly warn, reject, or fall back when that effective support is
below its declared policy.

### Experimental hierarchical CAE and data-filter boundary

`hierarchical_cae()` is an explicit development component, not the starter default.
It freezes direct field selectors, shapes, axes, dtype templates, optional groups,
and rank-3 channel/spatial roles; scalar, 1-D, and 2-D fields use separate codecs.
One parameter-predictor member emits global/optional-group/field-private latents for
all fields, so a persistent posterior draw keeps a coherent member identity across
candidates and fields. Complete fixed-grid rawData remains the authoritative
prediction path and current `calc_cost.py` still produces costs.

The factory has one explicit screening selector, `data_filter_mode`. Its default is
`"none"`, which performs ordinary equal design-by-field macro Smooth L1 and does
not require a filter. The currently available opt-in mode is `"frequency"`:

```python
hierarchical_cae(
    data_filter_mode="frequency",
    frequency_filter=FrequencyFilter(...),
)
```

That filter may use JSON-safe explicit assessments, declarative record-diagnostic
rules, and—only when diagnostics are absent—declared morphology thresholds. The
frequency fallback can classify chatter from the spectral high-frequency energy
ratio, second differences, or derivative reversals; it does not select a physical
frequency-axis band. Yadof core contains no Chrono names or release/contact
thresholds. The selected mode changes only training weights, shared-token
contribution, private residual labels, and the uncalibrated applicability head; it
never deletes a design, filters by cost, smooths stored curves, or rewrites recorded
rawData. Supplying a frequency filter without explicitly selecting
`data_filter_mode="frequency"` is rejected so future filtering modes retain
one unambiguous selection interface.

The applicability API reports each predictor member's uncalibrated `P(smooth)` and
ensemble spread. This is structural/epistemic regime uncertainty with zero
observation noise, not an independent Gaussian error attached to each candidate.
Calibration on independent designs is a separate exact-signature adjunct; the
current v8 evidence failed closed, and any exploitation rule remains future work.

Gate 0 v5 retained this component as an experimental baseline but rejected the
first 1000/2000-design candidate: multiple representation guards failed and the
gated residual did not sufficiently prevent clean-target high-frequency leakage.
Do not treat it as a production recommendation.

A later, separately preregistered v6/v7 framework continuation added an optional
architecture-version-2 coordinate readout and a read-only viewer adapter. Enable it
only with `hierarchical_cae(architecture_version=2, coordinate_readout=True, ...)`.
`predict_field_at_coordinates()` accepts explicit in-domain coordinates for every
declared field axis, using declared linear, log, or periodic encodings. It reuses the
same predictor-member global/group/private state and keeps the gated residual
field-private. Full-grid decoding remains authoritative for rawData, cost, posterior,
audit, and optimization; coordinate queries never modify a checkpoint.

The fixed v6 offline mechanism run covered all 1200 frozen offline-test designs and
proved finite all-axis queries, checkpoint-state preservation, and viewer/evaluation
plumbing. It deliberately had no numeric coordinate or performance threshold, and
its single-seed errors did not reverse v5. The component and viewer support therefore
remain `experimental / performance-not-accepted`. Independent calibration requires
a new pre-access registration bound to an exact experimental state; qNEHVI
exploitation remains unavailable until an architecture passes its performance gate
and that applicability capability is independently calibrated.

### Signature-bound posterior calibration adjunct

The lightweight public surface now includes `PosteriorCalibrationArtifact`,
`FieldSpreadCalibration`, `ApplicabilityCalibration`, and
`CalibratedRawDataPosteriorSampler`. A successful artifact is bound to exact
state/strategy/schema signatures, checkpoint-file hashes, training provenance,
held-out calibration data, frequency-filter configuration, and label/head/loss identity. A finite
calibrated sampler must enumerate each unique member exactly once. Per-field scales
act around the unchanged empirical member mean and preserve one member/draw axis
across candidates, chunks, fields, and objectives. Applicability uses one positive-
slope logit-affine mapping for every member before averaging. Neither path adds
observation noise or fits current cost directly.

This API is fail-closed. A stale/tampered artifact, repeated finite support, failed
gate, or signature mismatch cannot silently reuse coefficients. Failed rawData
calibration exposes only identity scales; failed applicability calibration exposes
no slope or intercept. Every current hierarchical-CAE calibration artifact also
fixes `experimental-performance-not-accepted` and `transferable=False`.

The frozen 082609 v8 run evaluated six 1000/2000-design checkpoint cells on 600
independent calibration designs. All six rawData candidates failed at least one
preregistered rawData/current-cost/acquisition-proxy check. Chrono had only 19 smooth
versus 181 chatter/failure calibration labels, so its design-level two-fold fits
failed the minimum-class-support rule. The resulting artifacts are therefore all
explicitly uncalibrated (or applicability `not-applicable`), and no current artifact
may gate 082611 exploitation. Gate 0 v5 and the component's experimental status are
unchanged.

The private numerical path behind `qnehvi()` uses BoTorch qLogNEHVI. It treats a
finite task cost of `1.0` as valid, rejects an incomplete Monte Carlo draw as a
whole, and retains only compact acquisition diagnostics. The public acquisition
selects a discrete batch with explicit greedy restarts; it still does not own
candidate generation, pending state, outcome constraints, evaluation, or recording.
Those generation responsibilities belong to the workspace program around
`PosteriorAssistedSelector.select_generation()`. Do not expose a qNEHVI backend scorer
as the program's selection operation.

Every objective in that tuple must normally be a dimensionless minimization cost
in `[0, 1]`, independently normalized from its physical metric: `0` is best and `1`
is worst. A `calc_cost.py` must not return values directly in seconds, microseconds,
Hz, MHz, dB, metres, or other task units. Keep those values and units in rawData and
local extraction variables, choose fixed task-owned physical `goal` and `worst`
thresholds, and map them with `yadof.job_template.cost_misc.soft_cost()` or a
defined-cost helper that uses it. Do not derive normalization bounds from the
currently observed history; that would make an unchanged sample's cost depend on
which other evaluations happen to exist.

Treat `goal` and `worst` as algebraic-sigmoid calibration anchors, not hard bounds.
The default `edge_cost=0.1` maps them to costs `0.1` and `0.9`, deliberately
reserving the outer
intervals `(0, 0.1)` and `(0.9, 1)` for values outside the expected physical range.
This matters when conservative thresholds underestimate what the simulator will
produce: two results worse than `worst` still receive different costs and can guide
the optimizer back toward the useful region. Likewise, unexpectedly strong results
better than `goal` remain distinguishable. Do not clip a physical metric to
`[goal, worst]`, and do not rescale the algebraic result merely to force the two
anchors to exact `0` and `1`; either operation would create flat plateaus precisely
where the initial thresholds may be wrong. The normalized extrema are limits approached
by the tails, while `0.1`/`0.9` are the default scientific anchor costs.

Use `error_cost=1.0` for a task-level missing/invalid-data fallback so it remains at
the normalized worst value. A framework execution failure may still return an
all-`inf` row to preserve failure isolation; that sentinel is outside the normal
`calc_cost.py` objective scale. Depart from the `[0, 1]` task-cost contract only
when the user explicitly requests it and the workspace documents the reason.

## 4. Compose the optimization strategy

`submit/optimization.py` is the only complete optimization-program/strategy entry
source. An explicit program opts in with one literal declaration:

```python
from yadof.evaluate_manager import start_evaluation
from yadof.optimize import full_real_search, pymoo_nsga3


YADOF_OPTIMIZATION_PROGRAM = {
    "api": "yadof.optimize.program/v1",
    "entry": "optimization_program",
    "helpers": (),
    "identity": {"program": "real-nsga3", "version": 1},
    "capabilities": ("real-evaluation",),
}


def optimization_program(context):
    search = pymoo_nsga3()
    with context.run_scope() as run:
        for generation_index in run.generations():
            with run.generation(generation_index) as step:
                selected = full_real_search(
                    step.context,
                    search,
                    origin_prefix="workspace-real",
                )
                handle = start_evaluation(
                    step.prepare_evaluation(selected.population)
                )
                try:
                    evaluation = handle.wait()
                finally:
                    handle.close()
                step.commit(
                    step.result(
                        population=selected.population,
                        costs=evaluation.costs,
                        source=selected.source,
                    )
                )
```

The declaration keys are exactly `api`, `entry`, `helpers`, `identity`, and
`capabilities`. The entry must have the exact signature
`optimization_program(context)` and return `None`. Helper paths use canonical
forward-slash relative `.py` paths below `submit/`; absolute/parent/symlink/
duplicate paths and undeclared sibling imports fail closed. Program and helper
top levels may contain only docstrings, imports, definitions, and literal
assignments. Construct components, evaluate, train, and write files only inside
functions.

`identity` and `capabilities`, together with parameter and objective names, define
semantic state compatibility. Update identity whenever algorithm, control-flow,
training, or scientific semantics change. Source bytes have a separate provenance
fingerprint, so comment/path-only edits need not create a new semantic namespace.

One `yadof run` freezes the entry and declared helper bytes once. Each generation
still reloads `calc_cost.py`, parameter definitions, evaluation/workflow code,
config, and their task helpers. A generation must explicitly commit one correctly
shaped result. Its normal exit waits/closes training handles, rejects an unclosed
evaluation handle, flushes durable recording, writes strict generation metadata,
and advances `.yadof/optimization/program-completion.json`. A later command with
the same semantic signature must start at exactly the next incomplete generation;
there is no mid-generation Python-stack resume.

The packaged starter now uses that explicit program contract for GPSAF,
objective-count dispatch, pymoo GA or NSGA-III, and conditional INR. Its important
ordering is visible in ordinary Python:

```python
from yadof.evaluate_manager import start_evaluation
from yadof.optimize import (
    by_objective_count,
    finish_explicit_surrogate_training,
    gpsaf_settings,
    GPSAFErrorState,
    initialize_gpsaf_error,
    pymoo_ga,
    pymoo_nsga3,
    select_gpsaf_generation,
    start_explicit_surrogate_training,
)
from yadof.surrogate import conditional_inr


def optimization_program(context):
    search = by_objective_count(single=pymoo_ga(), multi=pymoo_nsga3())
    surrogate = None
    settings = gpsaf_settings(alpha=3, beta=3, gamma=0.5)
    error_state = GPSAFErrorState()
    with context.run_scope() as run:
        for generation_index in run.generations():
            with run.generation(generation_index) as step:
                training = None
                if not step.context.training_status.error:
                    if surrogate is None:
                        surrogate = step.try_surrogate(conditional_inr)
                    if surrogate is not None:
                        training = step.try_surrogate(
                            surrogate.training_data, step.evidence_dataset(), step.cost_table()
                        )
                        initialize_gpsaf_error(surrogate, step.context, training, error_state)
                selected = select_gpsaf_generation(
                    step.context,
                    search=search,
                    surrogate=surrogate,
                    settings=settings,
                    training_data=training,
                    error_state=error_state,
                )
                evaluation_handle = start_evaluation(
                    step.prepare_evaluation(selected.population)
                )
                diagnostics = dict(selected.diagnostics)
                diagnostics.update(start_explicit_surrogate_training(
                    surrogate, step.context, training
                ))
                try:
                    evaluation = evaluation_handle.wait()
                finally:
                    try:
                        evaluation_handle.close()
                    finally:
                        diagnostics.update(finish_explicit_surrogate_training(
                            surrogate, step.context
                        ))
                error_state.observe(selected, evaluation.costs)
                diagnostics.update(error_state.diagnostics())
                step.commit(step.result(
                    population=selected.population,
                    costs=evaluation.costs,
                    source=selected.source,
                    surrogate_used=selected.surrogate_used,
                    diagnostics=diagnostics,
                ))
```

Add the literal `YADOF_OPTIMIZATION_PROGRAM` declaration shown earlier above this
entry and include the effective GPSAF/surrogate controls in `identity`. Training
data is an immutable Dataset/CostTable-derived value captured before the new real
evaluation starts. Selection performs only a read-only age check and may use the
newest compatible checkpoint within `OPTIMIZE_SURROGATE_MAX_TRAINING_LAG`; it never
starts or waits for training. For PCA/SVD, every checkpoint row is reconstructed
from the current explicit evidence and rehashed before lagged reuse. The evaluation
handle starts first; training on the newly captured prior evidence is then launched
explicitly for a later generation. The program waits and closes both operations
before commit. This normally gives one-generation-lag selection after warmup. There
is no program-level `after_jobs_submitted` callback, so fast, local, and distributed
modes share this same truthful ordering.

Use `conditional_inr().training_data(dataset, costs)` to train directly on
[variable sampling grids](config_and_run.md#surrogate-training-data-checks).
For direct construction of `SurrogateTrainingData`, opt in with
`allow_variable_grids=True` only for components supporting that layout.
Shared-grid components keep the exact schema check by default.

For Conditional INR, `training.schema_signature` describes field compatibility
across generations. It stays stable when the first unequal grid arrives, more
rows arrive, or declared sample annotations change. Use `training.content_digest`
to identify exact fit inputs. The checkpoint's `grid_signature` binds the ordered
grids of the fitted history. Comparing either digest with the growing history
to decide when to prefit would block evaluation and repeatedly discard GPSAF
errors. Keep one `GPSAFErrorState` in the run and follow the [GPSAF warmup
and training sequence](gpsaf.md).

With `step.evidence_dataset()`, a failed training request returns an empty
training value. The first model failure disables further fits, error estimation,
checkpoint use and assisted selection for this command. GPSAF and posterior
selection use full real search. A fit already started is drained, and real results
still commit. Inspect `step.context.training_status.error` for the first reason.

For custom model calls use `step.try_surrogate(operation, *args, **kwargs)`.
It returns the result on success and `None` on an exception or after assistance
has been disabled. Keep real search, evaluation, recording and commit outside
this helper. Standalone materialization, direct construction and calls outside
these guards still report errors to their caller. A user interruption still stops
the program.

Workspace calls are the only entry for component settings. For example, a tuned
source may use
`pymoo_ga(crossover_probability=0.9, mutation_eta=15.0)`,
`gpsaf_settings(alpha=3, beta=3, exploration_fraction=0.15)`, and
`conditional_inr(device="cuda", epochs=64, bootstrap_members=True)`. These
keyword-only values are validated when the program calls the component operation.
A program/helper edit affects only the next `yadof run` command after a complete
boundary; it never
changes the program already frozen for the current command. Removed uppercase algorithm/model
names in `config.py` fail as unknown settings instead of being translated or
ignored.

For a deterministic low-rank baseline, explicitly replace only the surrogate
component. The independent [amplitude/shape GP](amplitude_gp.md) is another
opt-in rawData component selected with `amplitude_gp()`; its successful
development schedule fits current prior evidence before every assisted selection.
Its separate `gp` extra and cost-priority checkpoint rules are documented there.

For the linear PCA/SVD baseline, explicitly select the `pca_svd()`
component. PCA centers each recorded field on its training mean; SVD is
uncentered. Both fit fields independently, map normalized parameters to low-rank
coefficients with ridge regression, reconstruct complete named rawData, and let
the current `calc_cost.py` derive candidate costs:

```python
from yadof.surrogate import pca_svd

surrogate = pca_svd(
    decomposition="pca",
    rank=16,
    ridge_alpha=1e-6,
    device="cpu",
)
```

Use this component in the explicit GPSAF program above; that program still owns
Dataset/CostTable materialization, evaluation, fit scheduling, and commit. This is
opt-in diagnostic machinery, not the starter default or a production
recommendation. It is deterministic and reports zero-width cost intervals; it
does not expose a posterior, applicability probability, or qNEHVI readiness. The
same component offers `fit_codec()` plus `evaluate_oracle()` for offline
reconstruction diagnostics. That oracle is explicitly marked `diagnostic_only`
because it encodes known validation rawData; never use its output for candidate
selection or report it as deployable prediction quality. Torch is loaded only
when this component is validated or fitted and comes from the `surrogate` extra.
GPSAF uses the same explicit materialization/state path internally and unwraps the
typed prediction only at its compatibility boundary; it does not restore an
implicit PCA/SVD history scan.

For a real multi-objective NSGA-III-only campaign with no GPSAF or surrogate, use
the first explicit `full_real_search()` program in this section with
`pymoo_nsga3()`. It directly starts the evaluation handle and commits the real
result; no complete strategy object is needed.

The real-only strategy, GPSAF, and posterior full-real fallback now share the same
explicit search primitives. Advanced program code can import `prepare_search()`,
`search_candidates()`, `bind_surrogate_prediction()`, `select_candidates()`,
`advance_search()`, `compose_real_population()`, and `full_real_search()` together
with the frozen `SearchCandidate`, `CandidatePool`, `PredictedCostRows`,
`CandidateSelection`, and opaque `SearchState` values. Workspace programs call the
generation-local primitives or retained selection operations directly.

Each operation leaves its input state unchanged and returns a next state, so a
program may retain or deterministically fork a same-generation branch. The state is
bound to the exact strategy, generation, problem, interpretation snapshot, seeds,
and duplicate policy. It intentionally cannot be pickled or resumed mid-stack;
campaign restart reconstructs state from committed real history at the next
generation boundary. Candidate IDs, rounded duplicate keys, and durable evidence
IDs are separate. A `CandidateSelection` is only a real-evaluation handoff—nothing
is recorded until the common evaluator/finalizer commits real evidence.

Deterministic `PredictedCostRows` accepts finite current-cost means aligned to
one exact pool, or explicit failed rows with `valid_mask=False` and all `+inf`
costs. It is not interchangeable with the real-history `CostTable`, the
rawData-owning `SurrogatePrediction`, or posterior `JointObjectiveSamples`.
Configured ask/refill exhaustion raises `InsufficientCandidatePoolError`; derived
GPSAF/posterior paths may discard the entire partial choice and run a fresh complete
real search, while failure of that real path remains explicit. A
`SurrogateContractError` in assisted selection disables the model for this run.
GPSAF `gamma` controls the cluster-size replacement probability. The default
`gpsaf_settings(infill_selection="hypervolume")` selects a completed beta batch by
predicted coverage relative to supplied real history. Explicit `"cluster"`
retains the original PKT/gamma selection. See
[GPSAF mechanisms and adaptations](gpsaf.md) for the paper contract, error
bootstrap, coverage policy, true-generation state replay and required explicit
error-state calls.

For an explicit structural posterior-assisted composition, set
`OPTIMIZE_POPULATION_SIZE = 10` and make every control visible in the program
source:

```python
from yadof.optimize import posterior_assisted_selector, pymoo_nsga3, qnehvi
from yadof.surrogate import conditional_inr_posterior

surrogate = conditional_inr_posterior()
selector = posterior_assisted_selector(
    search=pymoo_nsga3(),
    surrogate=surrogate,
    acquisition=qnehvi(
        batch_size=8,
        greedy_restarts=4,
        minimum_unique_support=3,
        low_support_policy="fallback",
    ),
    candidate_pool_size=256,
    posterior_draws=3,
    candidate_chunk_size=16,
    exploration_fraction=0.2,
)

# Inside run.generation(...):
training = surrogate.training_data(step.evidence_dataset(), step.cost_table())
selected = selector.select_generation(
    step.context,
    training_data=training,
)
```

The surrounding program uses the same explicit evaluation-handle, training, and
commit sequence shown for GPSAF. `select_generation()` is only a typed
generation-local selection operation; it does not evaluate, train, record, loop,
or commit.

This exact example is intentionally real-search-only today: the conditional-INR
posterior reports `experimental-performance-not-accepted`, `uncalibrated`, and
`transferable=False`, so the typed gate prevents acquisition use. The fallback
still proposes a complete pymoo population, sends every point through common real
evaluation/finalization/recording, and schedules component training only after the
evaluation handle has started, using the immutable evidence selected before that
evaluation. Backend or projection exceptions disable the model for the run.
With `low_support_policy="reject"` the acquisition raises a support error.
The program selector handles it by disabling assistance and using real search.

The qNEHVI batch must equal population size minus
`ceil(batch_size * exploration_fraction)`, with at least one real exploration
point and at least one exploitation point. The candidate pool, posterior draws,
chunk size, batch/restarts, reference point, support rule, exploration fraction,
objective names, and component identities all enter the semantic strategy
signature. Pending points and stochastic outcome constraints are not v1
capabilities and are rejected rather than ignored.

An applicability-aware future composition must receive an explicit typed calibrated
probability capability and a `calibrated_applicability_gate()` whose threshold,
boundary width, policy version, calibration-policy SHA-256, and boundary/low
exploration ordering were sealed before test access. Values below the sealed
threshold cannot enter exploitation. Some low-probability or boundary points may
still enter the explicit real exploration quota and always use the public real
evaluator. Training loss, cost, member min/max, or enlarged ensemble variance can
never satisfy this gate.

### Current integrated release status

The v10 integrated decision separates mechanism availability from scientific
release:

- Phase A permits frozen-evidence offline work and checkpoint/viewer checks.
  Diagnostic shadow ranking needs its own frozen plan, cannot change selection or
  submit extra evaluations, and is not currently activated.
- Phase B exposes the explicit composition above, but today's typed capability
  must report `typed-exploitation-capability-blocked` and evaluate a complete real
  search population. Missing baseline or state permits later training. Model
  and acquisition exceptions during program selection disable assistance for
  the command. Recording and finalization remain outside this guard.
- Phase C is blocked: the combination is not a recommended opt-in and cannot
  replace the GPSAF plus conditional-INR template default.

Formal re-entry requires a new versioned architecture candidate; passed
1000/2000-design representation, worst-field, frequency/regime, coordinate, and
resource gates; exact-state transferable rawData calibration; calibrated
applicability policy where applicable; all seven frozen comparison arms (including
hierarchical-CAE + GPSAF); pre-access posterior/optimization/engineering thresholds;
final installed-wheel and fallback/viewer/checkpoint/recorder checks; and explicit
campaign authority. Only a complete same-budget run that jointly passes every
scientific and engineering decision can become a recommended opt-in. Changing the
default still needs a later explicit user decision.

That composition requires at least two objectives and never silently falls back to
GA. There are no `OPTIMIZE_METHOD`, `SURROGATE_METHOD`, or search-backend selector
settings and no complete-method registry. Source hashes are provenance; a
deterministic semantic strategy signature governs derived-state compatibility.

Only one strategy is active per workspace. A semantic change waits for pending
component work, releases active in-memory state, and activates a retained
strategy/component namespace. Recorded real evidence and inactive checkpoints stay
on disk. Returning to a compatible old strategy may recover its state; switching
strategies never requires `history clear`.

The conditional-INR program materializes completed real evidence before starting
the next evaluation, starts that evaluation handle, then explicitly launches
training from the immutable prior-evidence value. This order is identical for
fast, local, and distributed evaluation and does not pretend that a backend
submission event exists in every mode. The package default permits the model used
for selection to lag by at most one generation; when necessary, selection waits
for pending training rather than using an older model. Set
`OPTIMIZE_SURROGATE_MAX_TRAINING_LAG` to a
non-negative integer only when the task's evaluation/training timing justifies a
different throughput-versus-freshness tradeoff. Query minibatches rotate through
one seeded ordering per rawData field so scarce coordinates are covered before
they repeat. Every ensemble member sees all retained real rows by default, with
independent initialization supplying diversity without discarding design support.
If `conditional_inr(bootstrap_members=True)` is selected, bootstrap is still
deferred until at least two real samples per input variable are available.

## 5. Validate and smoke

```powershell
yadof check --workspace D:\work\study-a
yadof smoke-test --workspace D:\work\study-a
yadof smoke-test --workspace D:\work\study-a --mode fast --real-task
```

An edited/external task requires `--real-task` for the standalone smoke command.
This acknowledges that it may launch expensive software. Use `--mode distributed`
to submit exactly one unlimited smoke job. Pool deployment and Windows slot-user
configuration remain administrator responsibilities.
Use `--mode fast` only after `check` confirms the explicit kernel. Fast smoke still
runs exactly one worker and has no timeout or durable job directory.

## 6. Optimize and inspect

`yadof check` statically parses the submit-side optimization source. It validates
the literal declaration, exact entry signature, declared helper paths, and
import-safe top-level shape. It does not execute the entry, construct
components, train, predict, evaluate candidates, import the workflow, or write an
active pointer.

```powershell
yadof run --workspace D:\work\study-a
yadof run --workspace D:\work\study-a --generations 10
yadof run --workspace D:\work\study-a --start-generation 10 --generations 5
yadof view cost --workspace D:\work\study-a -o costs.png
yadof view time --workspace D:\work\study-a
yadof view all --workspace D:\work\study-a
```

The first command uses the CLI default of 50 generations. Use `--generations` for a
different count.

The two individual view commands create timestamped PNGs below
`.yadof/tool_output/` by default. `view time` includes failure rate, execute-machine
colors, machine-specific average-time labels, left-labeled error-type bands, and an
elapsed-time axis that automatically changes between minutes, seconds, and
milliseconds to keep fast evaluations readable.
`view all` prints both summaries and creates both images. Use `--summary-only` when
only terminal output is wanted. Worker-reported machine identity is preferred; a
timed-out distributed job may use its source-labeled Condor user-log machine when
worker metadata could not return, while a job that never executed remains
`unknown`. Existing timeout records use their stored Condor log tail for the same
read-only display fallback; history is not rewritten.

Individual prepare/run/timeout/rawData failures and current-cost interpretation
failures remain distinct diagnostic/status rows. The optimizer boundary receives
correct-width `inf`, but only real evidence is recorded; a cost failure does not
persist its sentinel, and a missing/pending row does not become history. A history
publication failure stops the campaign before another generation and is never an
ordinary candidate `inf`. `--fail-on-all-infinite` stops after the first generation
with no finite objective.


The experimental [retrieval response component](retrieval_response.md) implements
the same explicit deterministic fit/state/predict lifecycle. It learns joint
neighbor-response corrections from own-prior rawData and provides no posterior.

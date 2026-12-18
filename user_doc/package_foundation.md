# Installation and workspaces

## AI agent prerequisite

yadof is intended to be used through an AI coding agent. Install an agent before
authoring a task, then open the selected writable workspace in that agent. OpenAI
Codex is recommended because the author used it for development and verification.
The agent should begin with `yadof docs show user README.md` and follow the
version-matched reading order before it edits anything.

## Install

The Windows x64 MSI release installs the GUI, CLI and a self-contained private
Python prefix named `yadof_env`. It defaults to
`%LOCALAPPDATA%\Programs\Yadof`; its desktop and Start menu shortcuts open the GUI.
The CLI is `<installation>\yadof_env\Scripts\yadof.exe`, and the interpreter is
`<installation>\yadof_env\Scripts\python.exe`. No Python installation or environment
activation is required. Keep writable workspaces outside the installation folder.

The MSI includes framework numerical, surrogate and viewer dependencies, but
excludes HTCondor, frp, PyAEDT and other solver dependencies. It isolates Python
packages from system and user environments and leaves existing solver runtimes
and Python file associations alone. Distributed tasks still use their separately
provisioned worker environments. Administrator build and deployment details are in
the source checkout's `admin_tool/windows_installer/README.md`.

Install a built wheel into the Python environment used by submit and local worker
processes. Add extras only for features you use:

```powershell
python -m pip install .\dist\yadof-0.10.0-py3-none-any.whl
python -m pip install ".\dist\yadof-0.10.0-py3-none-any.whl[surrogate,plot]"
python -m pip install ".\dist\yadof-0.10.0-py3-none-any.whl[qnehvi]"
python -m pip install ".\dist\yadof-0.10.0-py3-none-any.whl[viewer]"
```

On Windows, the same pip installation automatically places `condor_gui.pyw` in
the Python environment's `Scripts` directory, beside `yadof-gui.exe`. Double-click
the `.pyw` file to open the GUI with this installation's code. For example, an
environment at `D:\.venv` gets `D:\.venv\Scripts\condor_gui.pyw`. The launcher calls
the neighboring executable, so a Windows `.pyw` association with another Python
does not select another yadof installation. No extra setup step is required.
Reinstalling updates the launcher; uninstalling removes it with the package.
The launcher depends on its installed directory layout; create a shortcut to it
if you want to launch it from elsewhere. The optimization console title shows
the installed yadof version, and its Windows controls use Microsoft YaHei.
To locate the normal environment's
Scripts directory, run `python -c "import sysconfig; print(sysconfig.get_path('scripts'))"`.

The default template's declared `submit/optimization.py` program composes
conditional INR. `init` and `check` validate that source statically without
importing Torch or executing the program. Install the `surrogate` extra (or
`viewer`, which includes Torch) before `run` executes that component. The
core-only wheel can operate an existing workspace whose explicit program selects
no surrogate component; a selected missing backend fails when its operation is
validated, without eager import from package parent modules.

The opt-in `pca_svd()` baseline uses the same `surrogate` extra. Importing its
factory remains lightweight; selecting, validating, or fitting it requires Torch.
It does not require scikit-learn and does not add a posterior capability.

The independent opt-in `amplitude_gp()` component uses the `gp` extra
(SciPy, scikit-learn and threadpoolctl). It predicts complete named rawData
with deterministic amplitude/shape Gaussian processes and does not require Torch.
See [amplitude_gp.md](amplitude_gp.md) for its settings, evidence limits,
current-cost semantics and explicit checkpoint/training lifecycle.

The separate `qnehvi` extra supplies the optional BoTorch numerical backend for the
opt-in `qnehvi()` acquisition and `posterior_assisted_selector()` component. It is not a
package default. It declares Torch directly and BoTorch 0.18.x; that BoTorch series
requires Python 3.11 or newer even though core yadof continues to support Python
3.10. Ordinary real search, GPSAF, conditional INR, and `import yadof.optimize` do
not import BoTorch. The currently shipped posterior components are deliberately
blocked from qNEHVI exploitation because their architecture/calibration evidence
is not accepted or transferable; an explicit posterior-assisted composition still
runs through its audited real-search fallback.

The backend-neutral search candidate, pool, predicted-cost, selection, and opaque
state values are also lightweight. Concrete pymoo algorithms, operators,
`Individual`, ask/tell, and survival remain private and load only when a search
operation runs; no public state can be serialized as a pymoo continuation.

The integrated v10 release decision keeps this feature experimental. Offline
checkpoint/viewer validation is allowed, and the explicit composition remains a
useful fail-closed structural surface, but it is neither a recommended opt-in nor
a scientific optimizer result. The package template still selects GPSAF plus
conditional INR. Installing the `qnehvi` extra does not open the typed gate and
does not authorize a performance campaign.

`yadof --version` and `yadof version` report the same package version. Distributed
jobs do **not** carry the yadof package, wheel, source tree, or runtime archive.
HTCondor executes job-local `workflow.py` directly. The assigned parameter snapshot
is self-contained and the package copies only `worker_misc.py` beside the workflow.
That helper owns behavior invariant across tasks: standard paths, execute identity,
lifecycle/error metadata, rawData preparation, and flat output transport. Python,
NumPy, adapters' third-party dependencies, PyAEDT, and simulator software still
belong to the worker environment.

The packaged Project Chrono adapter is also copied task code, but it launches the
absolute interpreter configured by `YADOF_PYCHRONO_PYTHON`. The yadof environment
does not import PyChrono, and the separately provisioned PyChrono environment does
not install or import yadof. See `user_doc/adapters/chrono_com.md` before authoring
that task boundary.

The `viewer` extra installs the Torch and Matplotlib dependencies needed by
`yadof view surrogate`. Tkinter must also be available when using its default
desktop GUI; the `summary` and `audit` text modes do not open Tkinter. The viewer is
submit-side, read-only inspection software and is never copied into distributed
jobs.

The current package version is `0.10.0`. Recorded history uses immutable
standard-ZIP segments and immutable metadata event files.

The core wheel also exposes `yadof.recorded_data.EvidenceDataset` and `CostTable`.
These are immutable in-memory/lazy views over the existing segment layout, not a
database, DataFrame dependency, or second history format. Original rows reuse the
durable candidate identity; cost interpretations are separate task/schema-bound
rows joined by identity. Filtering or reordering a dataset does not decode rawData,
and transformed/derived rows remain transient unless the user separately performs a
normal real evaluation and recording workflow.

The core wheel also exports `EvaluationBatch`, `EvaluationHandle`,
`EvaluationHandleState`, and `EvaluationResult` from `yadof.evaluate_manager`.
`prepare_evaluation()` is resource-free; `start_evaluation()` owns one
generation-bounded fast/local/distributed lifecycle, and terminal rows are exposed
only after durable evidence finalization. Started cancellation records unfinished
candidates as diagnosed `cancelled` execution rows, while cancellation before start
creates no evidence. The synchronous population and smoke APIs use this same path.

`yadof.surrogate` also exports `SurrogateTrainingData`,
`materialize_training_data()`, `TrainingHandle`, `TrainingHandleState`, and
`SurrogatePrediction` without importing Torch. These are the explicit data,
fit-lifecycle, and transient prediction contracts used first by `pca_svd()`.
Selecting or fitting the actual PCA/SVD model still requires the `surrogate` extra.

The reference development machine used Windows 11 Pro 25H2, ANSYS Electronics
Desktop 2024 R1, CPython 3.13.11, PyAEDT 0.24.1, NumPy 2.2.6, pymoo 0.6.2, and
psutil 7.2.2, and HTCondor 25.4.0. psutil is a core dependency because local
resource planning measures the workflow and simulator process tree. This is a
reproducibility snapshot rather than a minimum-version contract; the wheel metadata
remains authoritative for Python and dependency requirements.

## Independent benchmark package

`yadof-benchmark` is a separate distribution developed beside yadof. It depends
on public yadof behavior; yadof does not import benchmark orchestration or include
concrete baselines. Its wheel owns the API, console command, baseline resources,
packaged presets and canonical strategies, and version-matched documents.

```powershell
$workspace = (yadof-benchmark init .\benchmarks\comparison |
  ConvertFrom-Json).workspace
yadof-benchmark presets
yadof-benchmark baselines
yadof-benchmark plan --workspace $workspace
```

No-argument initialization selects the portable two-cell synthetic preset. The
explicit complete preset is a three-baseline x two-strategy x three-seed matrix
at population 200 and 25 generations with a 7200-second cell timeout. Its
mechanical `--budget-profile smoke` keeps all identities and policies while
setting generations to one. `init --blank` is the explicit authoring path.

One benchmark workspace owns one `benchmark.py` and one execution. Another
execution uses another initialized workspace. There is no `runs/`, run ID,
resume path, numbered attempt hierarchy, or copied code-driver snapshot. The
installed package records its and yadof's versions once in `runtime.json` before
cell work.

Strategies may declare `slow_surrogate=True`. Comparisons default to one seed,
population 200, and 50 generations; a comparison containing a slow surrogate
defaults to 15 generations. Explicit values override defaults. Individual
simulation errors are retained without invalidating a cell when the planned
attempt count is complete and finite, contract-valid metric evidence remains.
Short `cNNNN` filesystem IDs coexist with a full baseline/strategy/seed display
label in plans, state, terminal output, inspect, errors, results, and reports.

Measured `run` may launch task software and remains subject to
`config_and_run.md`. On Windows an AI agent must launch through host execution
under the signed-in human account; a sandbox-owned detached process cannot display
a console in the user's session. Use
`inspect --workspace PATH` as the read-only first view.

## Initialize and inspect

```powershell
yadof init .\work\study-a
yadof check --workspace .\work\study-a
```

Initialization publishes a generic pure-Python template and `.yadof/workspace.json`
without overwriting existing destinations. Repeating init on the same complete,
initialized workspace is non-mutating. It does not repair user files or run a
workflow. `check` is read-only: it validates marker/config/task/rawData structure and
discovers backend executables, but never installs or configures software.

## Workspace layout

The source directory `src/yadof/workspace/` implements yadof's workspace creation
and validation; it is not a task workspace. Create a separate writable directory
with `yadof init`. Place task workflow code in `job_template/workflow.py`,
submit-side rawData processing, optimization and cost code in `submit/`, and models or other assets
needed by execute-side workflows under `job_template/`.

```text
study-a/
  .yadof/workspace.json
  config.py
  submit/                       fixed submit-side source root
    rawdata_processor.py         optional pass-through, enabled by RAWDATA_PROCESSOR
    calc_cost.py
    optimization.py
  job_template/
    parameters_constraints.py
    workflow.py
    evaluation.py                optional; required by fast mode
    optional adapters and assets
  jobs/                         generated
  recorded_data/                generated recorded-data root
    segments/<run>/<generation>/segment_*.zip
    metadata/<event-type>/event_*.json
  .yadof/campaign.lock          OS-backed active-campaign lock file
  .yadof/fast_scratch/          ephemeral fast candidate scratch; normally empty
  .yadof/surrogate/checkpoints/ generated
  .yadof/optimization/active.json generated active strategy pointer
  .yadof/logs/                  generated
  .yadof/tool_output/           generated
  visualization_outputs/       optional task-owned scripts and exported artifacts
```

Relative configured paths resolve from the selected workspace. Two workspaces can
be used consecutively or concurrently in one process without sharing task modules,
records, surrogate state, or output paths. Installed package resources are read-only
inputs and are never used as a runtime-data location.

One workspace is one active optimization campaign/write domain. Yadof takes a
non-stale OS file lock before evaluation and a second campaign fails before it can
start. If two optimizations must run at
the same time, initialize or copy their task definitions into different workspaces;
each workspace then has independent history, locks, recording, checkpoints, and
task changes. Read-only inspection may share a workspace only where the selected
command explicitly supports it, and destructive history clearing must never run
against an active campaign; `history clear` checks the same lock and refuses.

The workspace is user-owned and may contain additional directories beyond this
example layout. Use them for task-specific helper scripts, debugging evidence,
experiment notes, exported animations, images, reports, or other outputs. Choose
names that do not collide with `.yadof/`, `submit/`, `job_template/`, `jobs/`,
`recorded_data/`, or configured framework paths. Yadof ignores such extra
directories unless task/config code explicitly references them. They are not
automatically copied into prepared jobs; place execute-side assets below
`job_template/` (or have task code copy them deliberately) when a worker needs
them.

Prepared distributed jobs contain the task payload, assigned
`parameters_constraints.py`, and `worker_misc.py`. Direct `job_template/` children
ending with `.aedtresults` or `.aedt.lock` are excluded as AEDT runtime artifacts;
the suffix rule does not inspect nested task directories. A distributed workflow
must not import yadof; import only same-directory task files, the Python standard
library, and dependencies deliberately installed on execute nodes.

`submit/` is fixed and is not configurable through `config.py`. Its complete tree
is available only on the submit host and is never copied into a prepared job or an
HTCondor transfer list. `calc_cost.py` owns current rawData interpretation;
`optimization.py` must declare a literal `YADOF_OPTIMIZATION_PROGRAM`. Programs may
name an exact set of submit-local `.py` helpers in that declaration. The removed
0.4.x `build_optimization()` entry is rejected; see
[migration_0_5.md](migration_0_5.md). Canonical unassigned parameters remain only
in `job_template/parameters_constraints.py`.

Workspace `job_template/workflow.py` and `submit/calc_cost.py` contain only
behavior that can change with the optimization task. They call copied `worker_misc`
or installed
`yadof.job_template` helpers for every cross-task invariant.

Fast mode is the third explicit backend beside local and distributed. It requires
task-owned `evaluation.py:create_evaluation_session()` and its versioned session, runs it in reusable crash-isolated
processes on the submit machine, and creates no durable `jobs/<candidate>/`
directory. A simulator may use the configured fast scratch root, but each candidate
scratch is temporary, isolated, and cleaned; it is not evidence or a recovery point.
The parent validates and owns returned memory rawData in the same backend-neutral
coordinator used by local and distributed execution. It hands bounded evidence
groups to the campaign recorder, waits for committed receipts, and only then runs
current cost in stable population order. When publication cannot keep up, recorder
admission waits for capacity; the population boundary waits for all evidence to
become durable before later evaluation begins. A cost failure preserves already
committed completed evidence for replay and returns transient optimizer `inf`; a
hard record-limit or storage failure stops the campaign visibly instead of
continuing with missing history.

The generic template contains no simulator, vendor, concrete model, or fixed
objective. Use `yadof task adapters` and `yadof task copy-adapter NAME --workspace
PATH` to copy only a selected packaged adapter into user-owned task files.


The optional `retrieval_response()` component requires `yadof[retrieval]`.
See [its component guide](retrieval_response.md) for fixed CPU runtime,
settings, recovery and experimental evidence limits.

# Module blueprint: tests

## Scope

Maintained generic pytest modules live only in `tests/` and, for final acceptance,
import the wheel force-installed into the sibling `.venv`. Tests create neutral
temporary workspaces. Default tests require no live pool, simulator, concrete model,
license, machine identity, or credential.

The independent benchmark distribution owns focused structural tests under
`yadof-benchmark/tests/`. They consume an installed yadof distribution and use
temporary code-first workspaces, self-describing baselines, complete strategy
files, fake commands, and public result fixtures. They do not launch simulators or
claim performance evidence.

Coverage requires:

- no-argument initialization materializes portable, complete/blank are explicit,
  wheel resources have relative SHA-256 provenance, and roots contain no `runs/`;
- complete expands deterministically to 18 cells at 200 x 25 and its smoke profile
  preserves all non-budget identity/policy fields while setting generations to one;
- standard and slow-surrogate omitted budgets resolve to 200x50 and 200x15,
  respectively, with one default seed;
- explicit budgets and arbitrary explicit seed lists remain unchanged;
- cells use `cNNNN` paths and artifact filenames remain short while semantic
  labels cover collision, special-character, long-path, propagation, and legacy
  fallback behavior;
- initialization records installed versions and process account once, with no
  driver/workflow/strategy snapshot tree;
- cell and workflow postprocessing outputs are direct and have no attempt layer;
- complete attempted budgets with individual failed/non-finite simulations remain
  valid when finite contract-valid metrics exist;
- missing attempts and all other hard validity failures remain non-successful;
- FIFO publication/storage boundaries, separated cell/simulator concurrency,
  physical-core multiplier resolution, authoritative fast/local configured caps
  under lower advisory CPU/memory/disk observations,
  actual-yadof progress parsing, TTY/non-TTY ownership, timeout descendant cleanup,
  continue-after-timeout, and required visualizations retain focused fault tests;
- the literal `yadof.optimize.program/v1` protocol discriminator is accepted and
  a lookalike unsupported API is rejected, proving it is not incidental release prose;
- inspect is bounded/read-only and has no resume command;
- Windows detach runs the installed `run --workspace` command, defaults visible,
  keeps the visible console open after the command exits, returns
  PID/workspace/log/inspect, and never claims to switch process identity; hidden
  detach remains direct and automatic;
- public API/CLI and distribution entry points contain no run ID or resume surface.

Installed-wheel acceptance uses a fresh pytest base temp and does not substitute
for separately authorized real adapter smoke or performance work.

## Required coverage

- package metadata, wheel/sdist members, console entry point, clean external install,
  and read-only site-packages operation;
- GUI local/fast/HTCondor mode selection, backend CLI overrides, Condor-only control
  visibility and polling, and local stop without scheduler commands;
- initialization no-overwrite behavior, marker/check diagnostics, explicit paths,
  config precedence, normalized `[0, 1]` starter cost behavior, and two-workspace
  task/module isolation;
- parameter assignment, job static hash, task payload exclusions, minimal worker
  support, worker-owned lifecycle/execute metadata/flat transport, task/framework
  code-boundary templates, top-level-only AEDT results/lock exclusion, and absence
  of any yadof runtime archive/config in jobs;
- direct `workflow.py` HTCondor submit shape, default and disabled file selection,
  per-individual return of saved models and generated files, Windows wildcard
  matching, rejection of unsafe archives, transfer completion before collection, Windows
  slot-user values, resource/time policy, matchmaking diagnostics, bounded retries,
  and per-job mocked failures;
- shared cross-backend resource calibration, local process-tree measurements,
  default-eight local cap, CPU/memory/disk capacity limits, reserve policy, disabled
  autodetection, and population bounds;
- explicit fast task validation; pure-memory and real-subprocess kernels; no
  durable job folders; fast-specific resource planning; parallel overlap and
  out-of-order completion; worker crash/timeout isolation, descendant cleanup, and
  replacement; scratch cleanup; memory NPZ persistence; fast/local shared-kernel
  equivalence; and two-workspace worker/history isolation;
- explicit `rawData.zip` output transfer, flat zip members, rejection of nested
  rawData, local validation, reusable cost/rawData helpers, dynamic cost, and
  persistence atomicity, including bounded slow-tail algebraic costs and task
  fallback `1.0`;
- rawData processor opt-in, identity template and existing-workspace compatibility,
  per-generation refresh, callback failure isolation, file and ZIP rollback,
  and consistent cost, training and multi-objective search in all modes using
  simulated HTCondor return for transport coverage;
- backend-neutral finalization; immutable segments; exact unpublished count/byte
  budgets; float32/float64 large-candidate singleton publication; full-budget
  backpressure, same-batch retry, fatal writer propagation, and shutdown durability;
  grouped committed receipts, out-of-order completion with deterministic
  interpretation/result order, cost exception/width/non-finite replay, process loss
  after commit versus enqueue-only loss, bounded committed-owned payloads, and
  fast/local/distributed recorder-fatal equivalence;
  OS campaign-lock
  exclusivity; corrupt candidate/segment tolerance; task-snapshot hot reload and
  fingerprint invalidation; no old-segment reopen; 5,000-row hot-finalizer and
  synthetic 100,000-row catalog scale;
- evidence-dataset identity and duplicate-design separation; stable
  filter/copy/reorder and ID-based cost joins; lazy one-row rawData decoding;
  deterministic derived lineage/non-entry; exact succeeded/failed/not-applicable/
  missing interpretation statuses; task hot reload; live pending/commit/recovery;
  corrupt candidate/segment isolation; and compatibility query, optimizer-history,
  multi-objective, and surrogate-training alignment;
- optimizer start/resume/shape/failure behavior, durable unindexed smoke exclusion
  from optimizer warm start, generation-zero global random initialization,
  surrogate rawData-first training, checkpoint compatibility, intervals, and
  workspace-keyed scheduling;
- independent axis lengths and physical coordinates, implicit axes, unchanged
  dense grids, field/design weights, packed decoder batch capacity and
  loss/input/parameter gradient agreement with per-design decoding under full
  and sampled budgets, real CPU training, lagged checkpoint
  recovery, measured-coordinate viewer errors and damaged member recovery,
  optional annotation isolation, stable layout across growing histories,
  concurrent evaluation and training with a synchronization barrier, accumulated
  GPSAF errors and executed beta hypervolume selection after warmup,
  model setup, training handle, prediction and posterior exceptions,
  mixed-schema and non-finite training rejection before selection and after
  evaluation, real-only continuation with preserved budgets, pending training
  cleanup, posterior fallback, fresh resume checks and strict standalone errors;
- PCA/SVD centered-versus-uncentered per-field mathematics, rank clamp and
  mean-only cases, schema/dtype round trips, validation-oracle labeling,
  parameter-only ridge prediction, zero-width cost intervals, no posterior,
  atomic exact-state recovery, and lazy Torch imports;
- explicit surrogate materialization across raw/filtered/reordered/duplicated and
  derived identity views; content-versus-provenance digest boundaries, layout/
  dtype/shape/status/mask/non-finite rejection; sync/async timeout/cancel/failure/
  publication races, generation cleanup/deactivation/input release; typed hot-cost
  prediction and recorder non-entry; and PCA/SVD viewer discovery/predict/plot/audit
  with incompatible-manifest isolation;
- joint rawData posterior protocol through a neutral sample-backed backend with at
  least two candidates, different-shaped named fields, and two objectives: stable
  seed/draw/source identity, repeated candidates, empty populations, candidate
  permutation and chunk size/order invariance, exact basename/main-key selectors,
  schema rejection, streamed/materialized projector equivalence, finite task
  fallback validity, typed invalid outcomes, recorder non-entry, semantic identity,
  and optional-backend lazy imports;
- conditional-INR posterior adapter coverage for draw counts below/equal/above the
  ensemble size, seeded permutation cycles, exact selected-member full-grid and
  derived-cost parity, duplicate/permutation/chunk invariance, nominal/effective
  support, member-failure isolation without field splicing, bounded diagnostics,
  unchanged legacy identity/API, and direct projection into the Gate 2 backend;
- hierarchical-CAE coverage for mixed scalar/1-D/2-D and explicit rank-3 layouts,
  schema/dtype/axis round trips, stable non-overlapping groups, no-policy ordinary
  behavior, explicit/diagnostic/shape assessment priority, design-by-field cap and
  weights, shared-token masks, clean residual gates, independent anti-noise arms,
  applicability/semantic identity, tiny staged training, atomic recovery, complete
  rawData prediction, coherent member draws, all-axis linear/log/periodic coordinate
  encoding, stored-grid consistency, in-domain off-grid queries, checkpoint recovery,
  viewer dispatch, and query-state immutability. Source-benchmark tests separately
  freeze Gate 0 v2--v5 integrity and failed performance decision, plus the v6 pre-access
  experimental plan and v7 descriptive result without backfilled thresholds;
- fake sample-backed qLogNEHVI coverage against BoTorch's own qLogEHVI zero-noise
  fixed-baseline limit: minimization negated exactly once, reference point, q=1/q=2,
  deterministic seed, aligned correlated draws, whole-draw invalid rejection,
  finite `1.0`, finite-support warn/reject, empty/duplicate/backend-missing cases,
  mature-backend spy ownership, compact memory/timing diagnostics, and lazy parent
  imports;
- posterior-assisted coverage for public composition/identity, multi-objective-
  only and pending/outcome rejection, baseline filtering/duplicates/finite `1.0`,
  deterministic greedy backend delegation, empty/duplicate pools, finite support
  warn/fallback/reject, typed current blockers, variance-only rejection, calibrated
  applicability exclusion plus low/boundary real exploration, sampler/readiness
  signature binding, no predicted rawData retention, common real-evaluator handoff,
  full-real backend fallback, standalone support rejection, program assistance
  shutdown and recorder-failure propagation.
  This validates framework behavior, not acquisition or optimizer performance;
- CLI/docs, integrated cost/time views including grouped `view all`,
  strict project-only AEDT preview/export, exact OptimizationSetup1 Include/range
  selection, exclusion of other setups/global properties and no-fallback errors,
  independent optimization/sensitivity/
  tuning attributes, finite numeric ranges and integer/discrete levels, Unicode
  paths and BOMs, exact old-byte backups and collision handling, backup/publication
  failure preservation, and desktop chooser/manual-entry/default-backup behavior
  when a Tk display is available,
  installed tools-folder AEDT launcher discovery, owning-runtime selection,
  cross-Python argument/exit forwarding, missing-runtime refusal and user-owned
  default backup selection,
  installed `.pyw` publication through ordinary wheel/pip installation, exact
  argument and exit-code forwarding, venv/global/user-site layouts, refusal to
  fall back to another environment, and execution through a different Python in
  Unicode/space paths without source-checkout dependencies,
  independent GUI directory selection without commands or files, cancellation,
  explicit installed CLI initialization of the current Unicode path without a
  chooser, empty-path rejection, uninitialized run/clear/view rejection without
  automatic setup, idempotency/history preservation,
  conflict/launch/CLI failure handling, default-No full-reset confirmation,
  initialization/startup/running/stopping/view/clear exclusion, reset success/failure controls,
  configured deletion paths, campaign-lock ownership through deletion and failure,
  both clear modes with mixed rawData counts, pending failure metadata at reset,
  external-path refusal, nested junction isolation and preservation of task sources,
  independent queue removal via `condor_rm -all` without workspace/process mutation,
  duplicate-request blocking and success/error control recovery, and slot `JobId`
  association/string preservation/missing-value handling across refreshes,
  installed tools-directory opening without a workspace and its failure reporting,
  GUI elapsed timing across start/stop/restart, successful/failed exit and launch
  failure, plus second/minute/hour/day formatting boundaries without real waiting,
  the 50-generation run default, default-on run progress with an explicit quiet
  override, per-generation successful/error/remaining outcome counts, streamed
  distributed result notification, flushed pre-execution standalone-smoke feedback,
  cost-view isolation/reporting for unusable history rows and optional annotations,
  streamed candidate progress and its final total,
  left-axis average cost, all-individual/current-generation hypervolume values,
  generation grouping, renderable image output, useful summaries, lazy optional
  viewer registration,
  execute-machine/error encodings, worker-over-Condor machine precedence,
  active/held/removed/terminated historical timeout log fallback,
  evicted/never-executed timeout behavior,
  tools/adapters, and artifact exclusion of examples/runtime data;
- ngspice adapter discovery/copying, parameter staging, owned batch-control
  generation, real/complex ASCII rawfile parsing, explicit component conversion,
  and schema-versioned rawData export without requiring a live simulator;
- packaged PyChrono adapter conformance through fake external interpreters:
  explicit absolute runtime resolution, paths with spaces, versioned JSON/NPZ,
  cleaned Python environment, Windows child-only Conda DLL search entries with
  inherited-PATH retention, bounded diagnostics, invalid/escaping/missing output,
  handled error versus crash, timeout descendant cleanup, and concurrent scratch
  isolation without Miniforge or PyChrono, plus a Windows physical scratch longer
  than the traditional process current-directory limit launched through a cleaned
  short alias;
- lazy `view surrogate` GUI/summary/audit/inspect registration and help, viewer
  wheel/sdist/dev_doc/report/inspection/renderer/error membership, deterministic
  text/JSON summary and audit
  encoding, checkpoint discovery, 0D/1D/2D rawData slice extraction from
  higher-rank data, arbitrary fixed-coordinate controls, method-specific
  stored-grid/off-grid surrogate-query compatibility, exact single-case selectors,
  bounded finite inspection JSON, collision-free headless artifacts, stable JSON
  runtime failures, hierarchical checkpoint
  discovery/dispatch, aggregate selection, sampling, and cancellation
  when optional dependencies are installed.

The categorized desktop-entry suite verifies all four installed `.pyw` gateways,
owning-runtime lookup and forwarding, workspace selection/cancellation, worker
calculation versus Tk presentation, and visible error completion. Existing
controller/table, cost/time, surrogate and AEDT tests consume the relocated APIs.
Installer runtime-reuse coverage proves current launchers replace old ones while
the hash-verified source prefix stays untouched.

## Test placement

Task-specific tests that assert a concrete model/design, physical objective,
frequency band, exact active parameter set, or expected simulator result stay with a
reference/disposable workspace or, when they verify the declared frozen comparison
contract, below `yadof-benchmark/`. Neutral fake adapters and synthetic
0D/1D/2D/3D rawData remain package fixtures.

Tests should prefer observable behavior, durable data, public boundaries, and
failure semantics. Do not add repository-layout meta-tests, scans that merely prove
an old token or path is absent, duplicate import-alias checks, or assertions over
exact font sizes, DPI, colors, legend coordinates, line widths, and other incidental
presentation constants. A rendering smoke may prove that valid data produces a
non-empty artifact without freezing its pixel dimensions.

`test_evaluation_handle.py` is the direct lifecycle suite. It covers no-resource
cancel-before-start, committed identity before visibility, repeated/multi-threaded
wait, wait timeout, repeated close, generation blocking, caller-exception cleanup,
session-driven local cancellation, fast active/queued cleanup with Windows PID
release, fake-Condor removal, recorder-fatal waiter wakeup, and sync-facade parity.

`test_explicit_surrogate_fit.py` is the first explicit surrogate lifecycle suite.
It keeps materialization, digest/provenance, fit-handle races, generation ownership,
typed prediction, recorder non-entry, and deterministic viewer behavior independent
from conditional-INR and hierarchical-CAE migration tests.

`test_explicit_search_primitives.py` freezes the backend-neutral search contract:
seeded GA/NSGA-III and GPSAF ordering, input-state immutability/forking, non-pickle
continuation, candidate/design/evidence identity separation, wrong-root rejection,
bounded exhaustion, typed prediction separation, pymoo ask/tell/survival ownership,
warm-start/later offspring, and unchanged GPSAF gamma selection semantics.

`test_resident_fast_sessions.py` checks module/session reuse, A/B/A independence,
physical-failure recovery, cost-only reload, model/config invalidation, legacy
protocol rejection, idle-crash replacement and campaign cleanup.
`test_pychrono_resident_contract.py` uses deterministic fake physical resources to
check external-runtime reuse, bounded native diagnostics, timeout/crash/contract
classification, replacement and long Windows scratch without external junctions.
The evaluation-handle tests cover active cancellation through the same pool.

`test_gpsaf_hypervolume.py` checks omitted settings against explicit hypervolume
selection and checks the default coverage policy against small
geometric examples, real-history conditioning, marginal batch selection, finite
penalties and invalid fallback, unchanged prediction requests, exploration quota,
candidate/prediction binding and inactive-beta behavior. Physical optimization
performance remains separate recorded research evidence.

## Acceptance

Build a wheel, force-reinstall without editable/PYTHONPATH shortcuts, verify
`yadof.__file__` is under the venv site-packages, run focused tests during iteration,
then the complete suite. Real simulator/HTCondor smoke is an integration step, not
part of generic pytest; whether an agent may start it autonomously follows the user
documentation's concrete cost/risk policy.

Administrator Python-binding tests live with the cluster tool. They use temporary
registry keys, staged native configurations, competing apply processes and injected
lifecycle failures. Installer acceptance verifies all four administrator tabs,
the installation-relative interpreter default and its native binding plan from the
installed payload.

For benchmark-runner changes, run its focused unit suite with a fresh absolute
`--basetemp` and disabled pytest cache, then use an external temporary study to
exercise the no-write `plan` from the repository root. Do not launch a measured
study as generic acceptance.


Retrieval-response coverage includes explicit defaults/lazy imports, strict input
bounds, complete schema/static metadata, identity-based neighbor exclusion,
held-out probe isolation, exact context-code/tensor recovery, cost reinterpretation,
corrupt payload/path rejection, failed-row exclusion, cancellation and CPU RNG
restoration. Default-prototype parity is separate task-owned numerical acceptance.
The 36-cell surrogate-complete preset must retain uniform budgets and identical
non-budget smoke inputs; this does not alter complete's 18-cell contract.

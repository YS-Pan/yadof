# 2026-12-10 06:43 - GUI execution modes and 0.9.0 release

## Context

The desktop controller always showed HTCondor pool controls and queried the pool
when it opened. Its run command did not select a backend, so the workspace
configuration determined execution even though the window appeared Condor-specific.
Users needed a direct local and fast path without scheduler setup.

## Change

- Added a GUI selector for local, fast, and HTCondor (distributed), defaulting to
  local. Each run passes the selected backend as the existing CLI `--mode` override.
- Hidden the refresh interval, queue actions, pool status, and slot table for local
  and fast. Pool queries begin only when HTCondor is selected. Local and fast stop
  the launched process tree without running `condor_rm -all`; the distributed queue
  and drain entry remains available.
- Updated GUI tests, user/developer documentation, and the package's single version
  source for 0.9.0. The repository's existing release workflow remains the publisher.

## Rationale

The existing CLI and evaluation backends already own execution, finalization, and
recording. Explicit mode selection lets the GUI use those paths without adding an
alternate evaluator or changing workspace configuration.

## Impact

The installed `yadof-gui` entry, the portable `condor_gui.pyw` launcher, and the
HTCondor controls remain available. The default GUI mode is now local, and the
selected mode applies only to that run. Workspace task files and historical evidence
are unchanged.

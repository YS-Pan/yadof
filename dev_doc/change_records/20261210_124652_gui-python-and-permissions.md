# 2026-12-10 12:46 - Configure worker Python and permissions in the installed GUI

## Context

Execute nodes previously needed a separately deployed yadof_job.exe dispatcher to
select a private Python. The user requested an independent GUI tab that configures
Python binding and permissions using the installed Yadof distribution.

## Change

- Add the Python and permissions tab with an installation-relative default,
  interpreter inspection, a default temporary directory and an independent apply
  action. Full cluster application also carries the Python settings.
- Register a dedicated native Windows script verb and configure STARTER to use it.
  Existing Open commands keep their original values. A machine without a Python
  file type receives a dedicated type. Configuration removes references to the old
  dispatcher.
- Grant Users runtime RX and work-directory Modify with inherited rights, plus
  necessary parent-directory Traverse. Merge default TEMP/TMP with native job
  environment settings and retain explicit submit-file precedence.
- Stage registry changes and ACL targets, serialize apply operations across
  processes, and restore previous registry values, existing directory permissions,
  configuration files and lifecycle state after failure. New work directories and
  data remain available.
- Keep Python-only application independent of saved network, role, resource and
  timeout settings. Reuse state serialization instead of overriding the saved role.
- Advance the package to 0.9.1 so the updated MSI can upgrade installed 0.9.0.
  Installer acceptance exercises the installed tab and interpreter selection.

## Validation

Focused regressions cover old-state defaults, native configuration staging, isolated
registry creation and rollback, lifecycle failures, concurrent application, and GUI
dispatch with unfinished network fields. A real Windows ACL check verifies
inheritance, modification rights and restoration. Lifecycle subprocesses use the
Windows module search path and UTF-8 output for portable ACL snapshots.
External-install acceptance supplies the regular test environment's dependencies
to nested venvs. Acceptance uses the installed wheel and an isolated MSI identity
with paths containing spaces and Chinese characters.

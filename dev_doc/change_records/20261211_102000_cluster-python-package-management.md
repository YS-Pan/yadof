# 2026-12-11 10:20 - Manage packages in the private Windows runtime

## Context

Cluster administrators need to install solver packages into the Python bundled
with their Windows installation. Job binding can use an external interpreter,
so the package management target must be shown and selected independently.

## Change

- Add optional exact-version package installation and removal to **Python 与权限**.
  Pip always runs in the MSI's private prefix. Version-qualified removal verifies
  the installed version before changing it. Concurrent package operations in
  that prefix share a lock.
- Include a hash-pinned pip wheel in the offline MSI and verify installation and
  removal using an offline test wheel through the staged package manager.
- Prefer `R:/Temp` for a newly defaulted scratch directory when R: is a local
  fixed disk or RAM disk. Keep the ProgramData fallback and honor saved paths.
- Treat positive CPU, memory and disk declarations as administrator-selected
  scheduling values and accept declarations above measured host capacity.
- Show the installed framework version in desktop window titles. Advance the
  release to `0.9.2`.
- Use Microsoft YaHei for Windows desktop controls and embedded viewer plots.

## Validation

Focused tests cover package target isolation, exact pins, argument validation,
Tk dispatch, and default drive selection. MSI acceptance uses an isolated
product identity and exercises package management in its installed runtime.

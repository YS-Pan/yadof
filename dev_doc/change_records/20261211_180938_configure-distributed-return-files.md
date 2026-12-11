# 2026-12-11 18:09 - Select extra files after distributed execution

## Context

Saved simulation models let users verify individual parameters. Returning every
prepared file also transfers large unused inputs, misses generated files and
requires every input to survive the workflow.

## Change

Add `HTCONDOR_RETURN_FILES` to the workspace config and package schema. New and
existing workspaces default to `("*.py",)`. Users can include `*.aedt`, nested
patterns and directories, or disable extras with an empty sequence. The submit
host sends a frozen pattern list to the copied worker. It matches files after
cleanup, then returns one separate archive even if the selection matched nothing.
Collection checks and stages its contents before replacing per-job copies.

## Impact

This supersedes the prepared-file list in `f19733a` while retaining its wait for
output transfer. The flat rawData archive, metadata, simulator log, workspace
template, local and fast execution contracts stay unchanged. Selected outputs
consume temporary disk on both hosts. Resource retries clear stale archives.

Installed-wheel tests cover selection, optional matches, errors and unsafe paths.
Windows HTCondor dry-run parsing and two separate worker directories exercised
different saved model values, delayed transfer, nested files and recorded costs.

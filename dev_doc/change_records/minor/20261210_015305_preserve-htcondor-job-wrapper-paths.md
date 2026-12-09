# 2026-12-10 01:53 - Preserve HTCondor job wrapper paths

## Context

The installed 0.8.0 cluster configuration tool rejected paths containing
`yadof_job.exe` in both `USER_JOB_WRAPPER` and `STARTER.USER_JOB_WRAPPER`. The
checkout already handled that absolute path form. A valid wrapper path with
a space before a `yadof_` name still triggered the legacy reference check.

## Change

- Preserve literal wrapper paths in both global and scoped settings. Keep the
  check for macro dependencies that would break after legacy metadata is removed.
- Read backslash continuations with their assignments so multiline wrapper
  values and daemon attribute lists retain their meaning during migration.
- Report the configuration file, starting line, setting, and legacy reference
  when an expression needs an administrator edit.

## Validation

The 23 administrator configuration tests and the launcher smoke test passed.
Native HTCondor and FRP validators accepted a staged worker configuration built
from both active config sources with test STCP settings. Both effective wrapper
paths matched the originals, and the active config files matched their prior bytes.

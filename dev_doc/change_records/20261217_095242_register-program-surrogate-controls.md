# 2026-12-17 09:52 - Register optional alpha/beta program controls

## Context

The user requested config.py controls for switching their Maxwell workspace between
pure NSGA-III and its GPSAF/surrogate flow. The old alpha/beta names were rejected
by the core registry, and their custom program performed initial fitting before
checking the existing GPSAF training flag.

## Change

- Register `OPTIMIZE_SURROGATE_ALPHA` and `OPTIMIZE_SURROGATE_BETA` with defaults
  1 and 0, positive/nonnegative integer validation, source provenance, ordinary
  overrides and generation reload.
- Keep algorithm/model implementations bound to explicit immutable factory
  settings. A consuming workspace program owns the complete mode branch; `(1, 0)`
  bypasses all model work and uses full real search, while either enabled control
  selects its assisted lifecycle.
- Cover defaults, file/override precedence, immutable prior values, reload and
  invalid values. Update user guidance and the configuration-migration contract's
  explicit user exception.

## Impact

The registry accepts these two names again. Other removed component settings stay
rejected. Existing programs with explicit factory arguments retain their behavior;
registration alone does not rewrite them. The selected user workspace separately
reads the new fields and keeps motion-limit cleaning confined to Speed/Efficiency.
No simulation, optimizer campaign or model fit is part of package validation.

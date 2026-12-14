# 2026-12-14 09:24 - Continue real search after invalid surrogate input

Individually usable real evaluations can have different rawData schemas.
Combining those rows for training could abort the program before its normal
selection fallback. Program evidence views now share a run-local status with
the generation context. Schema and numeric input rejections keep the existing
checks, return no training rows and record the first reason and generation.

GPSAF and posterior selectors use their existing full-real search after a
rejection. Error estimation, checkpoint use and new fits stop for the command.
The explicit training helpers still finish a request started before rejection.
A new command checks the selected rows again. Standalone validation, explicit
identity errors and fatal publication failures retain their original boundaries.
The project overview now distinguishes publication failure from candidate errors.

Regression tests cover mixed dtypes across generations, invalid targets after
evaluation, budgets, durable history, resume, pending work, posterior selection
and strict calls. The 0.9.5 release updates installation examples and release
notes and uses the existing Windows MSI build and isolated acceptance workflow.

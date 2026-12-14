# File blueprint: src/yadof/optimize/strategy.py

## Intent

- Define backend-neutral population, history, generation-context, result, and
  semantic-signature values used by explicit programs and components.

## Functionalities

- Build deterministic JSON semantic identity/signature from selected component
  identity plus parameter/objective names.
- Adapt current session history by joining evidence and costs on row identity, then
  retain only successful committed original rows with a generation index and expose
  candidate/row/design/interpretation IDs alongside the compatible
  `job_name/x/costs` fields. Carry optimization, generation and population indices
  so replay preserves real-generation boundaries. Unindexed smoke evidence remains durable outside this
  optimizer-history adapter.

## Invariants

- No concrete pymoo or Torch type crosses this boundary.
- Generation contexts share the run's training status. It governs assistance
  and cleanup independently of real history and semantic strategy identity.
- `population_size` is retained P. `batch_size` and `initial_population_size`
  resolve optional config B/I against P; `evaluation_size` selects I at generation
  zero and B thereafter. No caller needs to infer evaluation count from P.
- Program source is frozen once by `program.py`. Package config/registries never
  select a competing complete method.
- Surrogate predictions cannot become accepted results without real evaluation.
- Pending, failed, or derived rows and non-successful cost interpretations cannot
  become committed optimizer history.
- Standalone and pre-run smoke rows cannot warm-start generation zero merely because
  their midpoint evidence was durably recorded.

from __future__ import annotations

from dataclasses import dataclass
import json
from types import MappingProxyType
from typing import Mapping

from ...surrogate.training import (
    DeterministicSurrogateComponent,
    SurrogateTrainingData,
    assess_surrogate_selection_freshness,
)
from ..primitives import full_real_search
from ..strategy import GenerationContext, run_training_status
from .phases import surrogate_population
from .settings import GPSAFSettings
from .errors import GPSAFErrorState


@dataclass(frozen=True, slots=True)
class GPSAFGenerationSelection:
    """One generation-local GPSAF selection awaiting real evaluation."""

    population: tuple[tuple[float, ...], ...]
    source: str
    surrogate_used: bool
    diagnostics: Mapping[str, object]
    predicted_costs: tuple[tuple[float, ...] | None, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "population",
            tuple(tuple(float(value) for value in row) for row in self.population),
        )
        object.__setattr__(self, "source", str(self.source))
        object.__setattr__(self, "surrogate_used", bool(self.surrogate_used))
        object.__setattr__(
            self,
            "diagnostics",
            MappingProxyType(dict(self.diagnostics)),
        )


def _surrogate_requested(settings: GPSAFSettings) -> bool:
    return settings.alpha > 1 or settings.beta > 0


def select_gpsaf_generation(
    generation: GenerationContext,
    *,
    search,
    surrogate: DeterministicSurrogateComponent,
    settings: GPSAFSettings,
    training_data: SurrogateTrainingData,
    error_state: GPSAFErrorState | None = None,
) -> GPSAFGenerationSelection:
    """Select real candidates without owning evaluation, training, or commit."""

    search.validate(generation.config, generation.problem)
    status = run_training_status(generation)
    size = generation.population_size
    seed = generation.random_seed
    history = generation.history
    errors = error_state if error_state is not None else GPSAFErrorState()
    diagnostics: dict[str, object] = {
        "surrogate_alpha": settings.alpha,
        "surrogate_beta": settings.beta,
        "surrogate_gamma": settings.gamma,
        "exploration_fraction": settings.exploration_fraction,
        "infill_selection": settings.infill_selection,
    }
    population = None
    if not _surrogate_requested(settings):
        diagnostics["surrogate_mode"] = "disabled_by_gpsaf_parameters"
    elif not status.error:
        stage = "validation"
        try:
            if not isinstance(training_data, SurrogateTrainingData):
                raise TypeError("GPSAF selection requires explicit SurrogateTrainingData")
            if not isinstance(surrogate, DeterministicSurrogateComponent):
                raise TypeError("GPSAF selection requires a DeterministicSurrogateComponent")
            surrogate.validate(generation.config, generation.problem)
            identity = dict(surrogate.semantic_identity(generation.config, generation.problem))
            json.dumps(identity, allow_nan=False)
            error_scales = errors.for_interpretation(generation.snapshot.interpretation_fingerprint)
            diagnostics.update(
                surrogate_component=identity,
                surrogate_training_schema_signature=training_data.schema_signature,
                surrogate_training_content_digest=training_data.content_digest,
                surrogate_training_provenance_digest=training_data.provenance_digest,
                surrogate_training_row_ids=training_data.row_ids,
                **errors.diagnostics(),
            )
            if not history:
                diagnostics["surrogate_mode"] = "warmup_no_history"
            else:
                stage = "freshness"
                freshness = assess_surrogate_selection_freshness(surrogate, generation, training_data)
                diagnostics.update(freshness.diagnostics())
                if freshness.error or freshness.action == "failed":
                    status.disable(generation.generation_index, stage, freshness.error)
                elif not freshness.ready:
                    diagnostics.update(
                        surrogate_error="no_fresh_trained_surrogate",
                        surrogate_mode="waiting_for_explicit_training",
                    )
                else:
                    stage = "selection"
                    population, info = surrogate_population(
                        history, generation_context=generation, search=search,
                        surrogate=surrogate, generation_index=generation.generation_index,
                        population_size=size, seed=seed, settings=settings,
                        training_data=training_data, error_scales=error_scales,
                    )
                    diagnostics.update(info)
        except Exception as exc:
            status.disable(generation.generation_index, stage, exc)
    if status.error:
        population = None
        diagnostics.pop("_prediction_rows", None)
        diagnostics["surrogate_mode"] = (
            "disabled_invalid_training_data" if status.failure_stage == "training_data"
            else "disabled_surrogate_failure"
        )
        diagnostics["surrogate_error"] = status.error

    surrogate_used = population is not None
    if surrogate_used:
        source = "gpsaf_surrogate"
    else:
        selected = full_real_search(
            generation,
            search,
            population_size=size,
            algorithm_seed=seed,
            random_seed=seed + generation.generation_index * 1009,
            origin_prefix="gpsaf",
        )
        population = selected.population
        source = selected.source
        diagnostics.update(dict(selected.state.diagnostics))
        diagnostics.update(dict(selected.diagnostics))

    predicted_costs = diagnostics.pop("_prediction_rows", ())
    return GPSAFGenerationSelection(
        population=population,
        source=source,
        surrogate_used=surrogate_used,
        diagnostics=diagnostics,
        predicted_costs=predicted_costs,
    )


def start_explicit_surrogate_training(
    surrogate: DeterministicSurrogateComponent,
    context: GenerationContext,
    training_data: SurrogateTrainingData,
    *,
    enabled: bool = True,
) -> dict[str, object]:
    """Launch training after evaluation start from immutable prior evidence."""

    run_status = run_training_status(context)
    if not enabled or run_status.error:
        return {"surrogate_training_start": "disabled"}
    try:
        if not isinstance(surrogate, DeterministicSurrogateComponent):
            raise TypeError("training requires a DeterministicSurrogateComponent")
        if not isinstance(training_data, SurrogateTrainingData):
            raise TypeError("training requires explicit SurrogateTrainingData")
        run_status.finish_required = True
        status = surrogate.start_training(context, training_data)
        action, error = _training_outcome(context, run_status, "training_start", status)
        pending = status.pending_generation_index
        return {
            "surrogate_training_start": action,
            "surrogate_training_pending_generation": None if pending is None else int(pending),
            "surrogate_training_start_error": error,
        }
    except Exception as exc:
        run_status.disable(context.generation_index, "training_start", exc)
        return {
            "surrogate_training_start": "failed",
            "surrogate_training_start_error": run_status.error,
        }


def _training_outcome(context, run_status, stage, status):
    action, error = str(status.action), str(status.error or "")[:512]
    if error or action in {"failed", "error", "cancelled", "canceled"}:
        run_status.disable(context.generation_index, stage, error or action)
    return action, error


def finish_explicit_surrogate_training(
    surrogate: DeterministicSurrogateComponent,
    context: GenerationContext,
    *,
    enabled: bool = True,
) -> dict[str, object]:
    """Join the explicit training request before the generation commits."""

    run_status = run_training_status(context)
    if not enabled or (run_status.error and not run_status.finish_required):
        return {"surrogate_training_finish": "disabled"}
    try:
        status = surrogate.finish_training(context)
        action, error = _training_outcome(context, run_status, "training_finish", status)
        return {"surrogate_training_finish": action, "surrogate_training_finish_error": error}
    except Exception as exc:
        run_status.disable(context.generation_index, "training_finish", exc)
        return {
            "surrogate_training_finish": "failed",
            "surrogate_training_finish_error": run_status.error,
        }
    finally:
        run_status.finish_required = False


__all__ = [
    "GPSAFGenerationSelection",
    "finish_explicit_surrogate_training",
    "select_gpsaf_generation",
    "start_explicit_surrogate_training",
]

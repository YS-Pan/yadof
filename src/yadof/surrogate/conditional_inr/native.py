"""Build conditional-INR queries without resampling any observed field."""

from __future__ import annotations

import numpy as np

from ...job_template.rawdata_contract import resolve_main_array_key
from .grids import QueryRow, coordinates, physical_axes, variable_grid_signature
from .types import NativeTargets, RawArraySlot, RawDataSchema, TargetScaler


def same_grid(left, right):
    return len(left) == len(right) and all(
        np.array_equal(a, b) for a, b in zip(left, right)
    )


def _field_statistics(values, floor):
    # Integrate first within a design, then across designs. A densely sampled
    # response must not move the center or dominate the scale merely by its size.
    center = float(np.mean([np.mean(row) for row in values]))
    variance = float(np.mean([np.mean(np.square(row - center)) for row in values]))
    return center, max(float(np.sqrt(variance)), floor)


def native_training_data(samples, templates, *, constant_atol, scale_floor, sample_metadata_keys=()):
    """Return None for the existing common-grid path, including legacy bundles."""
    if len(samples) < 2 or any(
        "metadata" not in item or not ("values" in item or "data" in item)
        for sample in samples for item in sample
    ):
        return None
    grids = [tuple(physical_axes(item) for item in sample) for sample in samples]
    changed = [
        any(not same_grid(first, row[i]) for row in grids[1:])
        for i, first in enumerate(grids[0])
    ]
    if not any(changed):
        return None
    signature = variable_grid_signature(
        samples, tuple(map(str, range(len(templates)))), sample_metadata_keys=sample_metadata_keys,
    )
    slots = []
    means, scales = [], []
    query_parts = [[] for _ in samples]
    offset = 0
    for i, template in enumerate(templates):
        key = resolve_main_array_key(template)
        source = np.asarray(template[key])
        values = [np.asarray(sample[i][key], dtype=np.float64).ravel() for sample in samples]
        if not all(np.isfinite(row).all() for row in values):
            raise ValueError("native-grid training requires finite targets")
        if changed[i]:
            if source.ndim > 3:
                raise ValueError("variable sampling requires at most three coordinate axes")
            if max(row.max() for row in values) - min(row.min() for row in values) <= constant_atol:
                continue
            mean, scale = _field_statistics(values, scale_floor)
        else:
            matrix = np.stack(values)
            if np.max(np.abs(matrix - matrix[:1])) <= constant_atol:
                continue
            mean = matrix.mean(axis=0)
            scale = np.maximum(matrix.std(axis=0), scale_floor)
        bounds = tuple(
            (float(min(row[i][d].min() for row in grids)),
             float(max(row[i][d].max() for row in grids)))
            for d in range(min(source.ndim, 3))
        )
        field_id = len(slots)
        slots.append(RawArraySlot(
            i, key, source.shape, str(source.dtype), offset, offset + source.size,
            field_id, bounds,
        ))
        offset += source.size
        means.append(np.broadcast_to(mean, source.size))
        scales.append(np.broadcast_to(scale, source.size))
        for parts, row, grid in zip(query_parts, values, grids):
            parts.append(QueryRow(
                coordinates(grid[i], bounds),
                np.full(row.size, field_id, dtype=np.int64),
                np.asarray((row - mean) / scale, dtype=np.float32),
            ))
    if not slots:
        return None, np.empty((len(samples), 0))
    rows = tuple(
        QueryRow(
            np.concatenate([part.coordinates for part in parts]),
            np.concatenate([part.field_ids for part in parts]),
            np.concatenate([part.targets for part in parts]),
        )
        for parts in query_parts
    )
    # The first real grid defines the prediction/real-cost interface only.
    schema = RawDataSchema(
        templates, tuple(slots), offset, rows[0].coordinates, rows[0].field_ids, signature,
        sample_metadata_keys=sample_metadata_keys,
    )
    scaler = TargetScaler(np.concatenate(means), np.concatenate(scales))
    return schema, NativeTargets(rows, scaler)

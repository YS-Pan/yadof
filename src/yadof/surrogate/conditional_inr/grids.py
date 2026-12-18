"""Sampling coordinates and compatibility for conditional-INR evidence (NumPy only)."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Mapping

import numpy as np

from ...job_template.rawdata_contract import parse_metadata, resolve_main_array_key
from ...job_template.rawdata_template import RawDataTemplateError, _field_descriptor


@dataclass(frozen=True)
class QueryRow:
    """The actual observations of one design, in field-major order."""

    coordinates: np.ndarray
    field_ids: np.ndarray
    targets: np.ndarray


def axis_key(metadata, dim):
    descriptors = metadata.get("axes", ())
    axis = descriptors[dim] if dim < len(descriptors) else {}
    names = metadata.get("axis_names", ())
    name = names[dim] if dim < len(names) else axis.get("name", dim)
    return axis.get("values_key") or f"axis_{name}"


def physical_axes(payload: Mapping[str, object]) -> tuple[np.ndarray, ...]:
    """Undeclared coordinates use their zero-based sample indices."""
    main = resolve_main_array_key(payload)
    shape = np.shape(payload[main])
    metadata = parse_metadata(payload["metadata"])
    axes = []
    for dim, size in enumerate(shape):
        key = axis_key(metadata, dim)
        if key not in payload:
            axes.append(np.arange(size, dtype=np.float64))
            continue
        array = np.asarray(payload[key])
        if (
            key in (main, "metadata")
            or array.shape != (size,)
            or array.dtype.kind not in "iuf"
            or not np.all(np.isfinite(array))
        ):
            raise RawDataTemplateError(f"invalid numeric sampling axis {key!r}")
        axes.append(np.asarray(array, dtype=np.float64))
    return tuple(axes)


def prediction_payload(payload, sample_metadata_keys):
    """Never project a real observation's annotations onto a prediction."""
    if not sample_metadata_keys:
        return payload
    metadata = parse_metadata(payload["metadata"])
    for key in sample_metadata_keys:
        metadata.pop(key, None)
    return {**payload, "metadata": metadata}


def _layout(filename, payload, sample_metadata_keys):
    """Split the invariant descriptor from explicitly declared annotations."""
    key = resolve_main_array_key(payload)
    descriptor = _field_descriptor(filename, key, payload)
    static = descriptor["template_values"]
    metadata = static["metadata"]["metadata"]
    annotations = {key: metadata.pop(key) for key in sample_metadata_keys if key in metadata}
    rank = len(descriptor["main"]["shape"])
    metadata["shape"] = descriptor["main"]["shape"] = [None] * rank
    for dim in range(rank):
        coord_key = axis_key(metadata, dim)
        if coord_key in payload:
            static[coord_key] = {"axis_dtype": np.asarray(payload[coord_key]).dtype.str}
        if "axes" in metadata:
            metadata["axes"][dim]["size"] = None
    return descriptor, annotations


def grid_layout_signature(sample, sample_metadata_keys) -> str:
    """Compatibility of fields across batches, including the first unequal grid."""
    layout = [
        _layout(item.filename, item.payload, sample_metadata_keys)[0]
        for item in sample.items
    ]
    digest = hashlib.sha256(b"conditional-inr/field-layout/v1")
    digest.update(
        json.dumps([sample_metadata_keys, layout], sort_keys=True, allow_nan=False).encode()
    )
    return digest.hexdigest()


def variable_grid_signature(samples, filenames, *, sample_metadata_keys=()) -> str:
    """Validate every invariant and bind the ordered physical grids to the digest."""
    digest = hashlib.sha256(b"conditional-inr/native-grids/v1")
    first = None
    for sample in samples:
        layout = []
        for filename, payload in zip(filenames, sample, strict=True):
            axes = physical_axes(payload)
            if any(axis.size == 0 for axis in axes):
                raise RawDataTemplateError("sampling axes must be nonempty")
            descriptor, annotations = _layout(filename, payload, sample_metadata_keys)
            layout.append(descriptor)
            if sample_metadata_keys:
                digest.update(json.dumps(annotations, sort_keys=True, allow_nan=False).encode())
                digest.update(b"\0")
            for axis in axes:
                digest.update(axis.size.to_bytes(8, "little"))
                digest.update(np.ascontiguousarray(axis, dtype="<f8"))
        if first is None:
            first = layout
            digest.update(json.dumps(layout, sort_keys=True, allow_nan=False).encode())
        elif layout != first:
            raise RawDataTemplateError(
                "rawData does not match the shape/dtype/axis/metadata template "
                "after accounting for sampling coordinates"
            )
    return digest.hexdigest()


def coordinates(axes, bounds):
    """Encode physical positions in one common frame for the entire field."""
    shape = tuple(axis.size for axis in axes)
    result = np.zeros((*shape, 3), dtype=np.float32)
    for dim, (low, high) in enumerate(bounds):
        if high > low:
            values = 2.0 * (axes[dim] - low) / (high - low) - 1.0
            result[..., dim] = values.reshape((-1,) + (1,) * (len(shape) - dim - 1))
    return result.reshape(-1, 3)

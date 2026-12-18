"""Run the workspace processor once on a real result, before evidence admission."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import inspect
from pathlib import Path
import shutil
import tempfile

import numpy as np

from ..config import RAWDATA_PROCESSOR_FILE
from ..job_template.rawdata_contract import (
    NamedRawDataItem,
    metadata_from_item,
    validate_named_rawdata_items,
)
from ..recorded_data.rawdata import npz_arrays
from ..task_loader import load_task_module
from ..workspace import WorkspaceContext
from .config import RAW_DATA_DIR_NAME, RAW_DATA_TRANSFER_ZIP_NAME
from .worker_files.worker_misc import is_link_or_reparse_point, write_rawdata_transfer_zip


RawDataProcessor = Callable[
    [dict[str, dict[str, object]]], Mapping[str, Mapping[str, object]]
]


def load_rawdata_processor(workspace: WorkspaceContext) -> RawDataProcessor:
    """Resolve the submit-side entry without running it or retaining an import lock."""
    path = workspace.submit_dir / RAWDATA_PROCESSOR_FILE
    module = load_task_module(workspace, path.stem, source_root=workspace.submit_dir)
    callback = getattr(module, "process_rawdata", None)
    if (
        Path(module.__file__).resolve() != path.resolve()
        or not callable(callback)
        or inspect.iscoroutinefunction(callback)
        or inspect.isgeneratorfunction(callback)
        or inspect.isasyncgenfunction(callback)
    ):
        raise TypeError(f"{path} must define a synchronous process_rawdata(rawdata)")
    try:
        inspect.signature(callback).bind({})
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{path} must accept process_rawdata(rawdata)") from exc
    return callback


def process_result(
    processor: RawDataProcessor,
    items: tuple[NamedRawDataItem, ...],
    *,
    job_dir: Path | None,
    jobs_dir: Path,
) -> tuple[NamedRawDataItem, ...]:
    """Give the task writable sample data and detach every array it returns."""
    sample = {
        item.filename: {
            key: metadata_from_item(item.payload) if key == "metadata" else np.asarray(value)
            for key, value in item.payload.items()
        }
        for item in items
    }
    processed = validate_named_rawdata_items(processor(sample))
    # Canonical NPZ arrays also catch unserializable metadata and object dtypes
    # here, before one invalid sample can reach the asynchronous segment writer.
    owned = tuple(_own_output(item) for item in processed)
    if job_dir is not None:
        if job_dir.parent.resolve() != jobs_dir.resolve() or is_link_or_reparse_point(job_dir):
            raise ValueError("rawData processing requires a direct job directory")
        _replace_job_data(job_dir, items, owned)
    return owned


def _own_output(item: NamedRawDataItem) -> NamedRawDataItem:
    for key in item.payload:
        # These names collide with NumPy keyword arguments or ZIP member names.
        if not isinstance(key, str) or "\x00" in key or key in {"file", "allow_pickle"}:
            raise ValueError(f"invalid NPZ field name in {item.filename}: {key!r}")
    return NamedRawDataItem(
        item.filename, {key: value.copy() for key, value in npz_arrays(item).items()}
    )


def _replace_job_data(
    job_dir: Path,
    original: tuple[NamedRawDataItem, ...],
    processed: tuple[NamedRawDataItem, ...],
) -> None:
    """Stage a complete flat directory and matching archive on the job volume."""
    target = job_dir / RAW_DATA_DIR_NAME
    archive = job_dir / RAW_DATA_TRANSFER_ZIP_NAME
    if is_link_or_reparse_point(target) or is_link_or_reparse_point(archive):
        raise ValueError("refusing to replace a linked rawData directory or archive")
    entries = tuple(target.iterdir())
    if (
        {path.name for path in entries} != {item.filename for item in original}
        or any(is_link_or_reparse_point(path) or not path.is_file() for path in entries)
    ):
        raise ValueError("rawData directory must contain only the collected direct NPZ files")

    stage = Path(tempfile.mkdtemp(prefix=".rawdata-", dir=job_dir))
    updated = stage / RAW_DATA_DIR_NAME
    updated_archive = stage / RAW_DATA_TRANSFER_ZIP_NAME
    previous = stage / "previous"
    committed = False
    try:
        updated.mkdir()
        for item in processed:
            with (updated / item.filename).open("xb") as stream:
                np.savez_compressed(stream, **item.payload)
        if {p.name for p in updated.iterdir()} != {i.filename for i in processed}:
            raise ValueError("processed filenames cannot be represented in the job directory")
        write_rawdata_transfer_zip(updated, updated_archive)
        target.replace(previous)
        try:
            updated.replace(target)
            updated_archive.replace(archive)
            committed = True
        except BaseException:
            if not updated.exists():
                target.replace(updated)
            previous.replace(target)
            raise
    finally:
        # Keep the original files recoverable if the rollback itself fails.
        if committed or not previous.exists():
            shutil.rmtree(stage, ignore_errors=True)

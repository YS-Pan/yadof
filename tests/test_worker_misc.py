from __future__ import annotations

import base64
import json
import zipfile

import numpy as np
import pytest

from yadof.evaluate_manager.worker_files import worker_misc


def test_run_workflow_owns_execute_metadata_and_transport(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(worker_misc, "__file__", str(tmp_path / "worker_misc.py"))
    monkeypatch.setattr(worker_misc.platform, "node", lambda: "execute-node-a")

    def evaluate(context):
        values = np.asarray([1.0, 2.0])
        np.savez(
            context.raw_data_dir / "response.npz",
            values=values,
            metadata=json.dumps(
                worker_misc.rawdata_metadata("response", values.shape),
            ),
        )
        return 17

    result = worker_misc.run_workflow(
        evaluate,
        metadata={"task_name": "synthetic"},
    )

    assert result == 17
    metadata = json.loads(
        (tmp_path / "individual_metadata.json").read_text(encoding="utf-8")
    )
    assert metadata["status"] == "done"
    assert metadata["execute_machine"] == "execute-node-a"
    assert metadata["task_name"] == "synthetic"
    assert metadata["raw_data_files"] == ["response.npz"]
    assert not (tmp_path / "_home").exists()
    assert not (tmp_path / "_appdata").exists()
    assert not (tmp_path / "_localappdata").exists()
    assert not (tmp_path / "_tmp").exists()
    assert not (tmp_path / "returned_files.zip").exists()
    with zipfile.ZipFile(tmp_path / "rawData.zip") as archive:
        assert archive.namelist() == ["response.npz"]


def test_run_workflow_records_task_failure_and_runs_cleanup(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(worker_misc, "__file__", str(tmp_path / "worker_misc.py"))
    cleanup_calls = []

    def evaluate(context):
        del context
        raise RuntimeError("task failed")

    def cleanup(context):
        cleanup_calls.append(context.base_dir)

    with pytest.raises(RuntimeError, match="task failed"):
        worker_misc.run_workflow(evaluate, cleanup=cleanup)

    metadata = json.loads(
        (tmp_path / "individual_metadata.json").read_text(encoding="utf-8")
    )
    assert cleanup_calls == [tmp_path]
    assert metadata["status"] == "error"
    assert metadata["error_type"] == "RuntimeError"
    assert metadata["error_message"] == "task failed"
    assert (tmp_path / "rawData.zip").is_file()


@pytest.mark.parametrize(("pattern", "expected"), [
    ("*.py", ["demo.PY"]),
    ("*.aedt", []),
    ("*", ["demo.PY", "model.bin", "subdir/helper.py"]),
])
def test_extra_files_are_optional_and_separate_on_workflow_failure(
    tmp_path, monkeypatch, pattern, expected,
) -> None:
    monkeypatch.setattr(worker_misc, "__file__", str(tmp_path / "worker_misc.py"))
    payload = base64.urlsafe_b64encode(json.dumps([pattern]).encode()).decode()
    monkeypatch.setenv("YADOF_RETURN_FILES_B64", payload)
    for name in ("worker_misc.py", "model.bin", "demo.PY", ".job.ad", "_condor_stdout"):
        (tmp_path / name).touch()
    (tmp_path / "subdir").mkdir()
    (tmp_path / "subdir/helper.py").touch()

    def fail(context):
        (context.raw_data_dir / "response.npz").touch()
        raise RuntimeError("task failed")

    with pytest.raises(RuntimeError, match="task failed"):
        worker_misc.run_workflow(fail)
    with zipfile.ZipFile(tmp_path / "returned_files.zip") as archive:
        assert archive.namelist() == expected
    with zipfile.ZipFile(tmp_path / "rawData.zip") as archive:
        assert archive.namelist() == ["response.npz"]


def test_return_packaging_failure_keeps_primary_error_and_explicit_outputs(
    tmp_path, monkeypatch,
):
    monkeypatch.setattr(worker_misc, "__file__", str(tmp_path / "worker_misc.py"))
    monkeypatch.setenv("YADOF_RETURN_FILES_B64", base64.urlsafe_b64encode(b'["*.py"]').decode())
    (tmp_path / "script.py").touch()
    write = zipfile.ZipFile.write

    def fail_on_script(archive, path, **kwargs):
        if path.name == "script.py":
            raise PermissionError("script locked")
        return write(archive, path, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "write", fail_on_script)

    def fail(context):
        (context.raw_data_dir / "response.npz").touch()
        raise RuntimeError("task failed first")

    with pytest.raises(RuntimeError, match="task failed first"):
        worker_misc.run_workflow(fail)
    metadata = json.loads((tmp_path / "individual_metadata.json").read_text(encoding="utf-8"))
    assert metadata["error_message"] == "task failed first"
    assert metadata["secondary_errors"] == ["return file packaging failed: script locked"]
    with zipfile.ZipFile(tmp_path / "returned_files.zip") as archive:
        assert archive.namelist() == []
    with zipfile.ZipFile(tmp_path / "rawData.zip") as archive:
        assert archive.namelist() == ["response.npz"]


def test_runtime_identity_cannot_override_execute_machine(tmp_path) -> None:
    with pytest.raises(ValueError, match="execute_machine"):
        worker_misc.runtime_identity(
            tmp_path,
            extra={"execute_machine": "submit-side-value"},
        )

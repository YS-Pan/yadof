"""One submit-side transformation must reach every real-data consumer."""
from __future__ import annotations

import json
import math
from pathlib import Path
import zipfile

import numpy as np
import pytest

from yadof.cli.smoke import assess_smoke_task
from yadof.config import ConfigError, load_config
from yadof.evaluate_manager import prepare_evaluation, start_evaluation
from yadof.evaluate_manager import condor_runner
from yadof.evaluate_manager.finalizer import finalize_result
from yadof.evaluate_manager.job_result import raw_data_paths, result_from_metadata
from yadof.evaluate_manager.types import JobResult
from yadof.job_template import NamedRawDataItem
from yadof.job_template.cost_misc import soft_cost
from yadof.optimize import run_generations
from yadof.recorded_data import CampaignSession
from yadof.recorded_data import api as recorded
from yadof.surrogate import conditional_inr
from yadof.workspace.check import check_workspace
from yadof.workspace.init import init_workspace


PROCESSOR = "submit/rawdata_processor.py"
INCREMENT = """def process_rawdata(rawdata):
    rawdata["response.npz"]["values"] += 0.25
    return rawdata
"""


def _workspace(root, code=INCREMENT):
    init_workspace(root)
    (root / "config.py").write_text(
        "RAWDATA_PROCESSOR = True\nFAST_EVALUATION_MAX_WORKERS = 1\n"
        "FAST_RESOURCE_AUTODETECT_ENABLED = False\n", encoding="utf-8"
    )
    (root / PROCESSOR).write_text(code, encoding="utf-8")
    return root


def _evaluate(root, mode, population=((0.5,),)):
    handle = start_evaluation(prepare_evaluation(root, population, mode=mode))
    try:
        return handle.wait(60)
    finally:
        handle.close()


def test_template_is_only_a_disabled_identity_and_older_workspaces_still_load(tmp_path):
    root = tmp_path / "starter"
    init_workspace(root)
    source = root / PROCESSOR
    assert source.read_text(encoding="utf-8").strip() == (
        "def process_rawdata(rawdata):\n    return rawdata"
    )
    assert not load_config(root).RAWDATA_PROCESSOR
    assert "rawdata_processor" not in (root / "submit/optimization.py").read_text(encoding="utf-8")
    assert "rawdata_processor" not in (root / "submit/calc_cost.py").read_text(encoding="utf-8")
    source.write_text("raise AssertionError('disabled')", encoding="utf-8")
    assert check_workspace(root).ok
    assert _evaluate(root, "local").costs[0] == pytest.approx((0.1,))
    source.unlink()
    (root / "config.py").write_text("", encoding="utf-8")
    assert not init_workspace(root).created
    assert not source.exists() and check_workspace(root).ok
    assert assess_smoke_task(root).is_unchanged_generic_starter
    with pytest.raises(ConfigError, match="rawdata_processor.py"):
        load_config(root, overrides={"RAWDATA_PROCESSOR": True})
    with pytest.raises(ConfigError, match="RAWDATA_PROCESSOR must be bool"):
        load_config(root, overrides={"RAWDATA_PROCESSOR": "True"})


def test_enabled_processor_is_checked_before_work_and_must_stay_on_submit(tmp_path):
    root = _workspace(tmp_path / "bad", "def process_rawdata(a, b): pass")
    report = check_workspace(root)
    assert not report.ok and "process_rawdata" in report.format()
    with pytest.raises(TypeError, match="process_rawdata"):
        _evaluate(root, "local")
    assert not list((root / "jobs").glob("*"))
    (root / PROCESSOR).write_text(
        "def process_rawdata(data): raise AssertionError('check must not call me')",
        encoding="utf-8",
    )
    assert check_workspace(root).ok
    program = root / "submit/optimization.py"
    program.write_text(program.read_text(encoding="utf-8").replace(
        '"helpers": (),', '"helpers": ("rawdata_processor.py",),'
    ), encoding="utf-8")
    report = check_workspace(root)
    assert not report.ok and "remove rawdata_processor.py" in report.format()
    (root / "job_template/rawdata_processor.py").write_text("", encoding="utf-8")
    with pytest.raises(ConfigError, match="submit-only"):
        load_config(root)


@pytest.mark.parametrize("mode", ["fast", "local", "distributed"])
def test_processed_sample_is_shared_by_job_archive_cost_history_and_training(tmp_path, monkeypatch, mode):
    root = _workspace(tmp_path / mode)

    def fake_condor(_workspace, jobs, *, on_result, **kwargs):
        # Exercise real archive restoration and the completion callback. Returning
        # the same result again must not cause a second processing pass.
        job, = jobs
        with zipfile.ZipFile(job.directory / "rawData.zip", "w") as archive:
            with archive.open("response.npz", "w") as out:
                np.savez(out, values=np.asarray(0.), metadata=json.dumps(
                    {"schema_version": 1, "rawdata_name": "response", "shape": []}
                ))
        assert condor_runner.restore_rawdata_transfer_zip(job.directory) is None
        result = result_from_metadata(job, {"status": "done"}, raw_data_paths(job.directory))
        on_result(result)
        return (result,)

    monkeypatch.setattr(condor_runner, "run_condor_jobs", fake_condor)
    result = _evaluate(root, mode)
    row, = result.rows
    assert row.status == "done", row.metadata
    assert row.metadata["publication_receipt_state"] == "committed"
    assert len(row.metadata["rawdata_processor_sha256"]) == 64
    expected = soft_cost(0.25, goal=0.0, worst=1.0, error_cost=1.0)
    assert row.costs == pytest.approx((expected,))
    if mode == "fast":
        assert row.job_dir is None and not (root / "jobs").exists()
    else:
        assert not (row.job_dir / "rawdata_processor.py").exists()
        npz = row.job_dir / "rawData/response.npz"
        with np.load(npz, allow_pickle=False) as data:
            assert data["values"].item() == 0.25
        with zipfile.ZipFile(row.job_dir / "rawData.zip") as archive:
            assert archive.read("response.npz") == npz.read_bytes()
        assert not list(row.job_dir.glob(".rawdata-*"))

    (root / PROCESSOR).write_text("raise AssertionError('history replay')", encoding="utf-8")
    assert recorded.get_historical_results(root)[0][2] == pytest.approx((expected,))
    dataset = recorded.get_evidence_dataset(root)
    training = conditional_inr().training_data(dataset, recorded.get_cost_table(root, dataset=dataset))
    assert training.raw_data[0].items[0].payload["values"].item() == 0.25
    assert recorded.get_surrogate_training_data(root)["raw_data"][0][0]["values"].item() == 0.25


@pytest.mark.parametrize("bad", [
    "raise RuntimeError('failed processor')",
    "raise SystemExit(2)",
    "return None",
    "return {}",
    "return {'../outside.npz': item}",
    "item['metadata']['shape'] = [2]",
    "item['metadata']['bad'] = object()",
    "item['bad'] = object()",
    "item['file'] = 1",
])
def test_invalid_output_is_a_durable_candidate_error_and_preserves_job(tmp_path, bad):
    root = _workspace(tmp_path / "bad", f"""def process_rawdata(data):
    item = data["response.npz"]
    item["values"] += 0.25
    if item["values"] == 0.25:
        {bad}
    return data
""")
    result = _evaluate(root, "local", ((0.5,), (0.,)))
    failed, good = result.rows
    assert failed.status == "error" and math.isinf(result.costs[0][0])
    assert failed.metadata["failure_stage"] == "rawdata_processing"
    assert failed.metadata["interpretation_state"] == "not_applicable"
    assert good.status == "done"
    assert len(recorded.get_rawdata_samples(root, status="completed")) == 1
    assert not recorded.get_rawdata_samples(root, status="error")[0][1]
    assert sorted(r["status"] for r in recorded.list_records(root)) == ["completed", "error"]
    npz = failed.job_dir / "rawData/response.npz"
    with np.load(npz, allow_pickle=False) as data:
        assert data["values"].item() == 0.0
    with zipfile.ZipFile(failed.job_dir / "rawData.zip") as archive:
        assert archive.read("response.npz") == npz.read_bytes()
    assert not (failed.job_dir / "outside.npz").exists()


def test_archive_replacement_failure_rolls_back_job_files(tmp_path, monkeypatch):
    root = _workspace(tmp_path / "rollback")
    replace = Path.replace

    def fail_archive(path, target):
        if path.name == "rawData.zip" and path.parent.name.startswith(".rawdata-"):
            raise PermissionError("archive locked")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", fail_archive)
    row, = _evaluate(root, "local").rows
    assert row.status == "error" and "archive locked" in row.metadata["error_message"]
    with zipfile.ZipFile(row.job_dir / "rawData.zip") as archive:
        assert archive.read("response.npz") == (row.job_dir / "rawData/response.npz").read_bytes()
    assert not recorded.get_job_names(root, status="completed")


def test_processor_refreshes_between_snapshots_without_reprocessing_history(tmp_path):
    root = _workspace(tmp_path / "reload")
    config = load_config(root)
    session = CampaignSession(config)
    try:
        first = session.begin_generation(config)
        (root / PROCESSOR).write_text(INCREMENT.replace("0.25", "0.75"), encoding="utf-8")
        payload = {"values": np.asarray(0.), "metadata": {
            "schema_version": 1, "rawdata_name": "response", "shape": [],
        }}

        def complete(snapshot, name):
            return finalize_result(session, snapshot, JobResult(
                job_name=name, job_dir=None, status="done", unnormalized_variables=(0.,),
                normalized_variables=(0.5,), raw_data_items=(NamedRawDataItem("response.npz", payload),),
            ))

        before = complete(first, "first")
        second = session.begin_generation(load_config(root))
        after = complete(second, "second")
        assert first.interpretation_fingerprint == second.interpretation_fingerprint
        assert first.evaluation_fingerprint != second.evaluation_fingerprint
        assert before.costs[0] < after.costs[0]
        assert payload["values"].item() == 0.
    finally:
        session.close()
    assert {name: data[0]["values"].item() for name, data in recorded.get_rawdata_samples(root)} == {
        "first": 0.25, "second": 0.75,
    }


def test_unmodified_optimization_receives_trimmed_fields_and_matching_objectives(tmp_path):
    root = _workspace(tmp_path / "curves", """
def process_rawdata(rawdata):
    for item in rawdata.values():
        assert item["values"][-1] == 0.0
        item["values"] = item["values"][:-1]
        item["time"] = item["time"][:-1]
        n = len(item["values"])
        item["metadata"]["shape"] = [n]
        item["metadata"]["axes"][0]["size"] = n
    return rawdata
""")
    with (root / "config.py").open("a", encoding="utf-8") as config:
        config.write(
            'EVALUATION_MODE = "fast"\nOPTIMIZE_POPULATION_SIZE = 4\n'
            'OPTIMIZE_SMOKE_TEST_ENABLED = False\nOPTIMIZE_RANDOM_SEED = 10\n'
        )
    (root / "job_template/evaluation.py").write_text("""
import numpy as np
YADOF_FAST_API = "yadof.fast.session/v1"

class Session:
    def evaluate_rawdata(self, parameters, context):
        x = (parameters["input_value"] + 1.0) / 2.0
        n = 4 + context["generation_index"]
        return {name + ".npz": {
            "values": np.append(np.linspace(0, end, n - 1), 0.0),
            "time": np.arange(n) * 0.1,
            "metadata": {
                "schema_version": 1, "rawdata_name": name, "shape": [n],
                "axes": [{"index": 0, "name": "time", "size": n, "values_key": "time"}],
            },
        } for name, end in (("speed", 0.1 + 0.8*x), ("efficiency", 0.9 - 0.8*x))}

    def close(self):
        pass

def create_evaluation_session(context):
    return Session()
""", encoding="utf-8")
    (root / "submit/calc_cost.py").write_text("""
from yadof.job_template.cost_misc import soft_cost
from yadof.job_template.rawdata_contract import load_rawdata_views

def get_objective_names():
    return ("cost_speed", "cost_efficiency")

def calculate_cost(sample_rawdata, raw_variables=None):
    views = {v.name: v for v in load_rawdata_views(sample_rawdata)}
    return tuple(soft_cost(float(views[name].data[-1]), goal=0., worst=1.)
                 for name in ("speed", "efficiency"))
""", encoding="utf-8")
    results = run_generations(root, 3)
    assert results[-1].surrogate_used
    assert all(0.1 < cost < 0.9 for step in results for costs in step.costs for cost in costs)
    dataset = recorded.get_evidence_dataset(root)
    training = conditional_inr().training_data(dataset, recorded.get_cost_table(root, dataset=dataset))
    assert len(training.raw_data) == 12
    lengths = set()
    for sample in training.raw_data:
        speed, efficiency = (item.payload for item in sample.items)
        assert speed["values"][-1] + efficiency["values"][-1] == pytest.approx(1.)
        for field in (speed, efficiency):
            assert field["values"][0] == 0.0
            assert field["time"].shape == field["values"].shape
            lengths.add(len(field["values"]))
    assert lengths == {3, 4, 5}

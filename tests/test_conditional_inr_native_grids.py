"""Unaligned real query positions must remain paired with their own response."""
from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import threading

import numpy as np
import pytest

from yadof.job_template.rawdata_contract import parse_metadata
from yadof.job_template.rawdata_template import RawDataTemplateError
from yadof.optimize import run_generations
from yadof.recorded_data import api as recorded
from yadof.surrogate import SurrogateTrainingData, conditional_inr, conditional_inr_posterior, pca_svd
from yadof.surrogate.conditional_inr import runtime
from yadof.surrogate.conditional_inr.types import NativeTargets
from yadof.workspace.init import init_workspace


def _curve(axis, values, unit="GHz"):
    return {
        "values": np.asarray(values, dtype=float),
        "axis_0": np.asarray(axis, dtype=float),
        "metadata": {
            "schema_version": 1, "rawdata_name": "response", "shape": [len(axis)],
            "axes": [{"index": 0, "size": len(axis), "name": "frequency",
                      "unit": unit, "values_key": "axis_0"}],
        },
    }


def _training(left, right, **kwargs):
    return SurrogateTrainingData(
        ("x",), ((0.1,), (0.9,)),
        ({"response.npz": left}, {"response.npz": right}), **kwargs,
    )


def test_native_training_keeps_actual_coordinates_and_balances_designs():
    left = _curve([2, 4], [0, 2])
    right = _curve([1, 2, 5], [6, 9, 12])
    with pytest.raises(RawDataTemplateError):
        _training(left, right)
    data = _training(left, right, allow_variable_grids=True)
    schema, native = runtime._flatten_raw_samples(tuple(s.cost_items() for s in data.raw_data))
    assert isinstance(native, NativeTargets)
    assert len(schema.modeled_slots) == 1 and schema.flat_dim == 2
    assert [row.targets.size for row in native.rows] == [2, 3]
    np.testing.assert_allclose(native.rows[0].coordinates[:, 0], [-0.5, 0.5])
    np.testing.assert_allclose(native.rows[1].coordinates[:, 0], [-1, -0.5, 1])
    np.testing.assert_allclose(native.scaler.mean, [5, 5])
    for row, sample in zip(native.rows, [left, right]):
        np.testing.assert_allclose(
            row.targets * native.scaler.scale[0] + native.scaler.mean[0],
            sample["values"], atol=1e-6,
        )
    changed = _training(left, _curve([1, 3, 5], [6, 9, 12]), allow_variable_grids=True)
    assert changed.schema_signature == data.schema_signature
    assert changed.content_digest != data.content_digest
    assert not data.raw_data[1].items[0].payload["axis_0"].flags.writeable


def test_grid_history_growth_preserves_layout_but_binds_every_observation():
    first = _curve([1, 2], [4, 5])
    shared = _curve([1, 2], [6, 7])
    longer = _curve([1, 2, 3], [7, 8, 9])

    def history(*curves):
        return SurrogateTrainingData(
            ("x",), ((0.2,),) * len(curves),
            tuple({"response.npz": curve} for curve in curves), allow_variable_grids=True,
        )

    batches = [
        history(first, shared), history(first, shared, longer),
        history(first, shared, longer, shared), history(first, longer, shared, shared),
    ]
    assert len({batch.schema_signature for batch in batches}) == 1
    assert len({batch.content_digest for batch in batches}) == len(batches)
    changed = history(_curve([1, 2], [4, 5], unit="MHz"))
    assert changed.schema_signature != batches[0].schema_signature


@pytest.mark.parametrize("axis", ([1, 2], [1, 2, 3]))
def test_sample_annotations_stay_in_evidence_and_out_of_predictions(axis):
    left = _curve([1, 2], [4, 5])
    right = _curve(axis, np.arange(len(axis)))
    left["metadata"]["endpoint"] = {"index": 1}
    with pytest.raises(RawDataTemplateError):
        _training(left, right, allow_variable_grids=True)
    options = dict(allow_variable_grids=True, sample_metadata_keys=("endpoint",))
    data = _training(left, right, **options)
    left["metadata"]["endpoint"]["index"] = 0
    revised = _training(left, right, **options)
    assert revised.schema_signature == data.schema_signature
    assert revised.content_digest != data.content_digest
    samples = tuple(s.cost_items() for s in data.raw_data)
    schema, _ = runtime._flatten_raw_samples(samples, sample_metadata_keys=data.sample_metadata_keys)
    assert parse_metadata(samples[0][0]["metadata"])["endpoint"]["index"] == 1
    prediction, = runtime._raw_samples_from_flat(schema, np.zeros((1, schema.flat_dim)))
    assert "endpoint" not in parse_metadata(prediction[0]["metadata"])
    right["metadata"]["axes"][0]["unit"] = "MHz"
    with pytest.raises(RawDataTemplateError):
        _training(left, right, **options)


def test_only_task_annotations_can_be_declared_as_sample_metadata():
    keys = ["tail", "endpoint"]
    component = conditional_inr(sample_metadata_keys=keys)
    keys.clear()
    assert component.settings.sample_metadata_keys == ("endpoint", "tail")
    assert component.semantic_identity(None, None)["controlled_parameters"]["sample_metadata_keys"] == [
        "endpoint", "tail",
    ]
    for invalid in ("tag", ("",), ("tag", "tag"), ("axes",), ("shape",), ("rawdata_name",)):
        with pytest.raises(ValueError, match="sample_metadata_keys"):
            conditional_inr_posterior(sample_metadata_keys=invalid)
    with pytest.raises(ValueError, match="allow_variable_grids"):
        SurrogateTrainingData(("x",), (), (), sample_metadata_keys=("tag",))


def test_equal_counts_different_coordinates_and_strict_other_metadata():
    left = _curve([1, 3], [3, 4])
    right = _curve([1, 2], [4, 5])
    _training(left, right, allow_variable_grids=True)
    _, targets = runtime._flatten_raw_samples(((left,), (right,)))
    assert isinstance(targets, NativeTargets)
    np.testing.assert_allclose(targets.rows[1].coordinates[:, 0], [-1, 0])
    for invalid in (
        _curve([1, 2], [4, 5], unit="MHz"),
        _curve([1, np.nan], [4, 5]),
        dict(right, values=right["values"].astype(np.float32)),
        dict(right, unrelated=np.asarray(1.0)),
    ):
        with pytest.raises(RawDataTemplateError):
            _training(left, invalid, allow_variable_grids=True)


def test_native_training_grid_can_change_both_dimensions():
    def surface(x, y):
        shape = (len(x), len(y))
        return {
            "values": np.add.outer(x, y), "x": np.asarray(x), "y": np.asarray(y),
            "metadata": {
                "schema_version": 1, "rawdata_name": "response", "shape": list(shape),
                "axes": [{"index": i, "size": shape[i], "values_key": key}
                         for i, key in enumerate(("x", "y"))],
            },
        }
    first = surface([0., 1.], [0., 1., 2.])
    second = surface([1., .5, 0., -1.], [0., 2.])
    data = _training(first, second, allow_variable_grids=True)
    schema, targets = runtime._flatten_raw_samples(tuple(s.cost_items() for s in data.raw_data))
    assert [row.targets.size for row in targets.rows] == [6, 8]
    assert schema.modeled_slots[0].shape == (2, 3)
    np.testing.assert_allclose(targets.rows[1].coordinates[:3], [[1,-1,0], [1,1,0], [.5,-1,0]])


def native_workspace(root: Path):
    init_workspace(root)
    (root / "config.py").write_text(
        'EVALUATION_MODE = "fast"\nOPTIMIZE_POPULATION_SIZE = 4\nOPTIMIZE_RANDOM_SEED = 101\n'
        "OPTIMIZE_SMOKE_TEST_ENABLED = False\nFAST_RESOURCE_AUTODETECT_ENABLED = False\n"
        "FAST_EVALUATION_MAX_WORKERS = 1\n", encoding="utf-8",
    )
    program = root / "submit/optimization.py"
    program.write_text(program.read_text(encoding="utf-8").replace(
        "conditional_inr()",
        'conditional_inr(device="cpu", epochs=2, ensemble_size=1, batch_size=3, '
        'bootstrap_members=True, train_query_chunk=2, train_query_sample_count=4, '
        'x_latent_dim=8, field_embedding_dim=4, coordinate_fourier_features=4, '
        'hidden_dim=16, hidden_layers=1)'
    ), encoding="utf-8")
    (root / "job_template/evaluation.py").write_text('''
import json
import numpy as np
YADOF_FAST_API = "yadof.fast.session/v1"

class Session:
    def evaluate_rawdata(self, parameters, context):
        x = float(parameters["input_value"])
        n = 3 + int(context["generation_index"])
        axis = np.linspace(0., 1., n) ** (1.0 + 0.1*x)
        return {"response.npz": {
            "values": x*x + axis, "axis_0": axis,
            "metadata": json.dumps({
                "schema_version": 1, "shape": [n], "rawdata_name": "response",
                "axes": [{"name": "time", "index": 0, "size": n, "unit": "s", "values_key": "axis_0"}],
            }),
        }}
    def close(self):
        pass

def create_evaluation_session(context):
    return Session()
''', encoding="utf-8")
    cost = root / "submit/calc_cost.py"
    cost.write_text(cost.read_text(encoding="utf-8").replace(
        'value = np.asarray(views["response"].data, dtype=float)',
        'value = np.asarray(views["response"].data, dtype=float).mean()'
    ), encoding="utf-8")
    return root


def test_schema_gated_fit_overlaps_evaluation_and_reaches_beta_hv(tmp_path, monkeypatch):
    """A program that prefits a new schema must not refit before every selection."""
    from yadof.evaluate_manager import api as evaluation_api
    from yadof.tools.yadof_tools.surrogate_viewer.backend import SurrogateWorkspace

    root = native_workspace(tmp_path / "gated")
    program = root / "submit/optimization.py"
    source = program.read_text(encoding="utf-8").replace(
        'conditional_inr(device=', 'conditional_inr(sample_metadata_keys=("endpoint",), device=',
    ).replace('gpsaf_settings(infill_selection=', 'gpsaf_settings(beta=1, infill_selection=')
    source = source.replace('"beta": 3,', '"beta": 1, "sample_metadata_keys": ("endpoint",),')
    source = source.replace('    with context.run_scope()', '''    previous_schema = None
    with context.run_scope()''').replace(
        '                training = None', '''                training = None
                prefitted = False''',
    ).replace('                        initialize_gpsaf_error(', '''                        if training.sample_count and previous_schema != training.schema_signature:
                            previous_schema = training.schema_signature
                            error_state = GPSAFErrorState()
                            surrogate.start_training(step.context, training)
                            surrogate.finish_training(step.context)
                            prefitted = True
                        initialize_gpsaf_error(''').replace(
        'enabled=training_enabled,', 'enabled=training_enabled and not prefitted,',
    )
    program.write_text(source, encoding="utf-8")
    evaluator = root / "job_template/evaluation.py"
    evaluator.write_text(evaluator.read_text(encoding="utf-8").replace(
        '"shape": [n],', '"shape": [n], **({"endpoint": n - 1} if n % 2 else {}),',
    ), encoding="utf-8")
    cost = root / "submit/calc_cost.py"
    cost.write_text(cost.read_text(encoding="utf-8").replace(
        '("cost_response",)', '("cost_response", "cost_other")',
    ).replace('    return (\n        soft_cost(', '''    return (
        soft_cost(1.0 - float(value.item()), goal=0.0, worst=1.0),
        soft_cost('''), encoding="utf-8")

    # Neither owner can pass this point alone. No wall-clock speed assumption.
    barriers = {i: threading.Barrier(2, timeout=20) for i in (2, 3, 4)}
    evaluate = evaluation_api._execute_evaluation_batch
    train = runtime.train_with_config
    fitted = {}

    def concurrent_evaluation(batch, cancel_event):
        if batch.generation_index in barriers:
            barriers[batch.generation_index].wait()
        return evaluate(batch, cancel_event)

    def concurrent_training(config, *, generation_index, **kwargs):
        if generation_index in barriers:
            barriers[generation_index].wait()
        fitted[generation_index] = kwargs["settings"]
        return train(config, generation_index=generation_index, **kwargs)

    monkeypatch.setattr(evaluation_api, "_execute_evaluation_batch", concurrent_evaluation)
    monkeypatch.setattr(runtime, "train_with_config", concurrent_training)
    results = run_generations(root, 5)
    assisted = [r.diagnostics for r in results[1:]]
    assert all(r.surrogate_used for r in results[1:])
    assert len({d["surrogate_training_schema_signature"] for d in assisted}) == 1
    assert len({d["surrogate_training_content_digest"] for d in assisted}) == 4
    assert [d["gpsaf_error_batches"] for d in assisted] == [1, 2, 3, 4]
    assert assisted[0]["beta_error_ready"] is False
    for d in assisted[1:]:
        assert d["surrogate_training_start"] == "started"
        assert d["surrogate_training_lag"] == 1
        assert d["beta_error_ready"] and d["beta_iterations"] == 1
        assert d["beta_candidate_count"] == 3
        assert d["beta_selection"] == "history-hypervolume-greedy"
        assert tuple(d["coverage_reference_point"]) == (1.0, 1.0)
    assert len(recorded.get_evidence_dataset(root)) == 20
    runtime.reset_workspace_state(root)
    assert runtime.latest_state_generation(root, _settings=fitted[4]) == 4
    strict = replace(fitted[4], sample_metadata_keys=())
    assert runtime.latest_state_generation(root, _settings=strict) is None
    viewer = SurrogateWorkspace(root)
    last = viewer.real_results[-1]
    comparison = viewer.predict_one(4, last.normalized_values, true_job_name=last.job_name)
    assert "endpoint" in parse_metadata(comparison.true_sample[0]["metadata"])
    assert "endpoint" not in parse_metadata(comparison.predicted_sample[0]["metadata"])


def test_native_grid_starter_fit_selection_checkpoint_and_resume(tmp_path):
    root = native_workspace(tmp_path / "native")
    results = run_generations(root, 4)
    assert all("surrogate_disabled_reason" not in r.diagnostics for r in results)
    assert results[-1].surrogate_used
    assert all(len(r.costs) == 4 for r in results)
    dataset = recorded.get_evidence_dataset(root)
    costs = recorded.get_cost_table(root, dataset=dataset)
    assert len(dataset) == 16 and all(costs.valid_mask)
    data = conditional_inr().training_data(dataset, costs)
    assert [s.items[0].payload["values"].size for s in data.raw_data] == [3]*4+[4]*4+[5]*4+[6]*4
    with pytest.raises(RawDataTemplateError):
        pca_svd().training_data(dataset, costs)
    pointer = root / ".yadof/surrogate/checkpoints/generation_0003.json"
    state = json.loads(pointer.read_text(encoding="utf-8"))
    assert state["train_history"]["observed_query_count"] == 4 * (3 + 4 + 5)
    assert state["schema"]["grid_signature"]
    runtime.reset_workspace_state(root)
    resumed, = run_generations(root, 1, start_generation=4)
    assert resumed.surrogate_used
    assert len(recorded.get_evidence_dataset(root)) == 20

    from yadof.tools.yadof_tools.surrogate_viewer.backend import SurrogateWorkspace
    viewer = SurrogateWorkspace(root)
    last = viewer.real_results[-1]
    comparison = viewer.predict_one(3, last.normalized_values, true_job_name=last.job_name)
    assert comparison.predicted_sample[0]["values"].shape == (7,)
    from yadof.tools.yadof_tools.surrogate_viewer.inspection import build_case_inspection
    case = build_case_inspection(
        viewer, checkpoint_generation=3, job_name=last.job_name, rawdata_name="response"
    )
    axis = case.payload["query"]["plot_dimensions"][0]
    assert axis["coordinate_count"] == len(axis["coordinates"]) == 7
    np.testing.assert_array_equal(axis["coordinates"], comparison.true_sample[0]["axis_0"])
    audit = viewer.calculate_error_audit()
    assert audit.raw_absolute_counts[:, -1, 0].tolist() == [12, 16, 20, 24, 28]


def test_broken_latest_member_disables_surrogate_instead_of_using_older_fit(tmp_path):
    root = native_workspace(tmp_path / "broken")
    run_generations(root, 4)
    checkpoints = root / ".yadof/surrogate/checkpoints"
    manifest = json.loads((checkpoints / "generation_0003.json").read_text(encoding="utf-8"))
    (checkpoints / manifest["artifact_dir"] / "member_000.pt").write_bytes(b"broken")
    runtime.reset_workspace_state(root)
    results = run_generations(root, 2, start_generation=4)
    assert all(not step.surrogate_used for step in results)
    assert all(step.diagnostics["surrogate_disabled_generation"] == 4 for step in results)
    assert all(step.diagnostics["surrogate_training_start"] == "disabled" for step in results)
    assert len(recorded.get_evidence_dataset(root)) == 24


def test_bootstrap_and_loss_weight_are_per_design_not_per_point():
    import torch
    from yadof.surrogate.conditional_inr.modeling import INRTrainConfig, _native_batch_loss
    from yadof.surrogate.conditional_inr.grids import QueryRow

    class Zeros:
        def encode_x(self, x):
            return x

        def decode(self, latent, coords, fields):
            return torch.zeros(fields.shape)

    def row(n, value):
        return QueryRow(np.zeros((n, 3), np.float32), np.zeros(n, np.int64),
                        np.full(n, value, np.float32))
    loss = _native_batch_loss(
        Zeros(), torch.zeros(2, 1), [row(1, 0), row(100, 2)],
        cfg=INRTrainConfig(loss_beta=1.0, train_query_chunk=4, train_query_sample_count=200),
        seed=1, step=0,
    )
    assert loss.item() == pytest.approx(0.75)

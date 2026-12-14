"""Unaligned real query positions must remain paired with their own response."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from yadof.job_template.rawdata_template import RawDataTemplateError
from yadof.optimize import run_generations
from yadof.recorded_data import api as recorded
from yadof.surrogate import SurrogateTrainingData, conditional_inr, pca_svd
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
    assert changed.content_digest != data.content_digest
    assert not data.raw_data[1].items[0].payload["axis_0"].flags.writeable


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

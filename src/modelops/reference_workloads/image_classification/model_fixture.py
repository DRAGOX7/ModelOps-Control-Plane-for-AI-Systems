from __future__ import annotations

from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

from modelops.reference_workloads.image_classification.contract import (
    IMAGE_MODEL_INPUT_NAME,
    IMAGE_MODEL_OUTPUT_NAME,
)


def generate_fixture_model(output_path: Path) -> Path:
    """Create a deterministic two-class ONNX model for architecture validation."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    input_tensor = helper.make_tensor_value_info(
        IMAGE_MODEL_INPUT_NAME,
        TensorProto.FLOAT,
        ["batch", 3, 64, 64],
    )
    output_tensor = helper.make_tensor_value_info(
        IMAGE_MODEL_OUTPUT_NAME,
        TensorProto.FLOAT,
        ["batch", 2],
    )
    weights = numpy_helper.from_array(
        np.array(
            [
                [1.0, 0.0],
                [0.0, 0.0],
                [0.0, 1.0],
            ],
            dtype=np.float32,
        ),
        name="weights",
    )
    bias = numpy_helper.from_array(np.array([0.0, 0.0], dtype=np.float32), name="bias")
    reduce_mean = helper.make_node(
        "ReduceMean",
        inputs=[IMAGE_MODEL_INPUT_NAME],
        outputs=["channel_means"],
        axes=[2, 3],
        keepdims=0,
    )
    matmul = helper.make_node(
        "MatMul",
        inputs=["channel_means", "weights"],
        outputs=["linear_output"],
    )
    add = helper.make_node(
        "Add",
        inputs=["linear_output", "bias"],
        outputs=[IMAGE_MODEL_OUTPUT_NAME],
    )
    graph = helper.make_graph(
        [reduce_mean, matmul, add],
        "deterministic_image_classifier",
        [input_tensor],
        [output_tensor],
        [weights, bias],
    )
    model = helper.make_model(
        graph,
        producer_name="modelops-reference-workload",
        opset_imports=[helper.make_opsetid("", 11)],
    )
    model.ir_version = 7
    onnx.checker.check_model(model)
    output_path.write_bytes(model.SerializeToString())
    return output_path

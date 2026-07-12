from __future__ import annotations

from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

from modelops.reference_workloads.text_classification.contract import (
    DEFAULT_VOCAB,
    TEXT_MODEL_ATTENTION_MASK,
    TEXT_MODEL_INPUT_IDS,
    TEXT_MODEL_OUTPUT_NAME,
)


def generate_fixture_model(output_path: Path) -> Path:
    """Create a deterministic keyword-scoring two-class ONNX model."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    input_ids = helper.make_tensor_value_info(
        TEXT_MODEL_INPUT_IDS, TensorProto.INT64, ["batch", "sequence"]
    )
    attention_mask = helper.make_tensor_value_info(
        TEXT_MODEL_ATTENTION_MASK, TensorProto.INT64, ["batch", "sequence"]
    )
    output = helper.make_tensor_value_info(TEXT_MODEL_OUTPUT_NAME, TensorProto.FLOAT, ["batch", 2])
    scores = np.zeros(len(DEFAULT_VOCAB), dtype=np.float32)
    for token in ("love", "great", "good", "excellent", "like"):
        scores[DEFAULT_VOCAB[token]] = 1.0
    for token in ("hate", "bad", "terrible", "awful"):
        scores[DEFAULT_VOCAB[token]] = -1.0
    score_tensor = numpy_helper.from_array(scores, name="token_scores")
    nodes = [
        helper.make_node("Gather", ["token_scores", TEXT_MODEL_INPUT_IDS], ["token_values"]),
        helper.make_node("Cast", [TEXT_MODEL_ATTENTION_MASK], ["mask_float"], to=TensorProto.FLOAT),
        helper.make_node("Mul", ["token_values", "mask_float"], ["masked_values"]),
        helper.make_node("ReduceSum", ["masked_values"], ["score"], axes=[1], keepdims=0),
        helper.make_node("Neg", ["score"], ["negative_score"]),
        helper.make_node("Unsqueeze", ["negative_score"], ["negative_column"], axes=[1]),
        helper.make_node("Unsqueeze", ["score"], ["positive_column"], axes=[1]),
        helper.make_node(
            "Concat", ["negative_column", "positive_column"], [TEXT_MODEL_OUTPUT_NAME], axis=1
        ),
    ]
    graph = helper.make_graph(
        nodes,
        "deterministic_text_classifier",
        [input_ids, attention_mask],
        [output],
        [score_tensor],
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

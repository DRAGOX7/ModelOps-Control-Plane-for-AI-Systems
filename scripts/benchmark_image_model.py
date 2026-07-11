from __future__ import annotations

import argparse
import statistics
import time
from pathlib import Path

import numpy as np

from modelops.reference_workloads.image_classification.adapter import ImageClassificationAdapter


def benchmark(
    model_path: Path, labels_path: Path, iterations: int
) -> dict[str, float | int | None]:
    import psutil

    adapter = ImageClassificationAdapter(
        model_path=model_path,
        profile="real",
        labels_path=labels_path,
    )
    input_tensor = np.zeros((1, 3, 224, 224), dtype=np.float32)
    cold_started = time.perf_counter()
    adapter.load_model()
    cold_load_ms = (time.perf_counter() - cold_started) * 1000
    latencies: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        adapter.predict(input_tensor)
        latencies.append((time.perf_counter() - started) * 1000)
    total_seconds = sum(latencies) / 1000
    process_memory_mb = psutil.Process().memory_info().rss / (1024 * 1024)
    return {
        "iterations": iterations,
        "cold_load_ms": cold_load_ms,
        "warm_p50_ms": statistics.median(latencies),
        "warm_p95_ms": float(np.percentile(latencies, 95)),
        "throughput_requests_per_second": iterations / total_seconds if total_seconds else None,
        "process_memory_mb": process_memory_mb,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark a supplied DenseNet121 ONNX artifact.")
    parser.add_argument(
        "--model-path", type=Path, default=Path("artifacts/models/densenet121.onnx")
    )
    parser.add_argument(
        "--labels-path", type=Path, default=Path("artifacts/models/imagenet_classes.json")
    )
    parser.add_argument("--iterations", type=int, default=20)
    args = parser.parse_args()
    if args.iterations <= 0:
        parser.error("--iterations must be greater than zero")
    if not args.model_path.is_file() or not args.labels_path.is_file():
        parser.error("A real model and labels artifact are required for benchmarking")
    for name, value in benchmark(args.model_path, args.labels_path, args.iterations).items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Fixed, non-sensitive corpus for deterministic RAG tests and demos."""

from modelops.retrieval.contracts import RetrievedDocument

FIXTURE_CORPUS: tuple[RetrievedDocument, ...] = (
    RetrievedDocument(
        document_id="doc-modelops",
        chunk_id="doc-modelops-1",
        text=(
            "ModelOps manages model lifecycle, promotion, rollback, serving, "
            "monitoring, and governance."
        ),
        score=0.0,
        rank=1,
        source_uri="fixture://modelops/overview",
        metadata={"topic": "modelops"},
    ),
    RetrievedDocument(
        document_id="doc-mlflow",
        chunk_id="doc-mlflow-1",
        text=(
            "MLflow supports experiment tracking, model registry, artifacts, "
            "and lifecycle management."
        ),
        score=0.0,
        rank=2,
        source_uri="fixture://modelops/mlflow",
        metadata={"topic": "mlflow"},
    ),
    RetrievedDocument(
        document_id="doc-dvc",
        chunk_id="doc-dvc-1",
        text="DVC versions data and reproducible pipeline stages.",
        score=0.0,
        rank=3,
        source_uri="fixture://modelops/dvc",
        metadata={"topic": "dvc"},
    ),
)

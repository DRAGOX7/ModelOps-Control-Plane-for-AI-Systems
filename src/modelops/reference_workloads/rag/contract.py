"""Stable identifiers and bounds for the deterministic RAG workload."""

RAG_WORKLOAD_NAME = "deterministic_rag"
RAG_ADAPTER_NAME = "deterministic_grounded_generation"
RAG_PROMPT_ID = "deterministic-rag-grounded-answer"
RAG_PROMPT_VERSION = "1.0.0"
RAG_MODEL_NAME = "deterministic-rag"
RAG_MODEL_ALIAS = "reference"
RAG_MAX_QUESTION_CHARACTERS = 4000
RAG_DEFAULT_TOP_K = 2
RAG_MAX_TOP_K = 5
RAG_MAX_CONTEXT_CHARACTERS = 8000

RAG_CAPABILITIES = {
    "single_generation": True,
    "json_batch": False,
    "file_batch": False,
    "retrieval": True,
    "citations": True,
    "streaming": False,
    "tool_calling": False,
    "structured_output": False,
    "drift_monitoring": True,
}

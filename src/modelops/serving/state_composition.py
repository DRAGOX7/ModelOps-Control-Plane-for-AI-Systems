"""Explicit selection of local or PostgreSQL-backed operational state."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from modelops.core.config import Settings
from modelops.deployment.contracts import ReleaseRepository
from modelops.deployment.repository import (
    PostgresReleaseRepository,
    SQLiteReleaseRepository,
    initialize_release_schema,
)
from modelops.jobs.store import SQLiteJobStore
from modelops.persistence.artifacts import LocalJobArtifactStore, MinioJobArtifactStore
from modelops.persistence.contracts import (
    CoordinationRepository,
    JobArtifactStore,
    JobRepository,
    PromotionDecisionRepository,
)
from modelops.persistence.postgres import (
    PostgresConnectionPool,
    PostgresCoordinationRepository,
    PostgresJobRepository,
    PostgresPromotionDecisionRepository,
    initialize_schema,
)
from modelops.persistence.sqlite import SQLiteCoordinationRepository
from modelops.promotion.store import PromotionDecisionStore
from modelops.security.repository import (
    IdentityRepository,
    PostgresIdentityRepository,
    SQLiteIdentityRepository,
    initialize_identity_schema,
)


@dataclass
class StateComponents:
    job_repository: JobRepository
    promotion_repository: PromotionDecisionRepository
    coordination: CoordinationRepository
    artifact_store: JobArtifactStore
    identity_repository: IdentityRepository
    release_repository: ReleaseRepository
    distributed: bool
    pool: PostgresConnectionPool | None = None

    def close(self) -> None:
        if self.pool is not None:
            self.pool.close()

    def readiness_details(self) -> dict[str, object]:
        database_ready = self.coordination.healthcheck()
        return {
            "state_backend": "postgres" if self.distributed else "sqlite",
            "database_ready": database_ready,
            "schema_ready": database_ready,
            "coordination_ready": database_ready,
            "artifact_store_ready": self.artifact_store.healthcheck(),
            "identity_ready": self.identity_repository.healthcheck(),
        }


_components: StateComponents | None = None
_lock = Lock()


def create_state_components(settings: Settings) -> StateComponents:
    if settings.modelops_state_backend == "postgres":
        pool = PostgresConnectionPool(
            settings.modelops_state_database_url or "",
            min_size=settings.modelops_state_pool_min_size,
            max_size=settings.modelops_state_pool_max_size,
            acquire_timeout=settings.modelops_state_pool_acquire_timeout_seconds,
        )
        initialize_schema(pool)
        initialize_release_schema(pool)
        initialize_identity_schema(pool)
        return StateComponents(
            job_repository=PostgresJobRepository(pool),
            promotion_repository=PostgresPromotionDecisionRepository(pool),
            coordination=PostgresCoordinationRepository(pool),
            artifact_store=MinioJobArtifactStore(
                endpoint_url=settings.mlflow_s3_endpoint_url,
                bucket=settings.modelops_artifact_bucket,
                access_key=settings.aws_access_key_id,
                secret_key=settings.aws_secret_access_key,
                region=settings.aws_default_region,
                max_download_bytes=settings.modelops_artifact_max_bytes,
            ),
            identity_repository=PostgresIdentityRepository(pool),
            release_repository=PostgresReleaseRepository(pool),
            distributed=True,
            pool=pool,
        )

    job_path = Path(settings.modelops_job_store_path)
    return StateComponents(
        job_repository=SQLiteJobStore(job_path),
        promotion_repository=PromotionDecisionStore(settings.modelops_promotion_store_path),
        coordination=SQLiteCoordinationRepository(job_path),
        artifact_store=LocalJobArtifactStore(job_path.parent / "artifacts"),
        identity_repository=SQLiteIdentityRepository(job_path),
        release_repository=SQLiteReleaseRepository(settings.modelops_release_store_path),
        distributed=False,
    )


def get_state_components() -> StateComponents:
    global _components
    with _lock:
        if _components is None:
            from modelops.core.config import get_settings

            _components = create_state_components(get_settings())
        return _components


def reset_state_components() -> None:
    global _components
    with _lock:
        if _components is not None:
            _components.close()
        _components = None

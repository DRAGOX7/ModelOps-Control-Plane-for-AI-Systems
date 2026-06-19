from fastapi import FastAPI

from modelops.core.config import get_settings
from modelops.core.logging import configure_logging
from modelops.serving.routes import router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="ModelOps Control Plane inference and lifecycle API.",
    )

    app.include_router(router)

    return app


app = create_app()

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from prometheus_client import make_asgi_app

from modelops.core.config import get_settings
from modelops.core.logging import configure_logging
from modelops.serving.errors import validation_exception_handler
from modelops.serving.routes import router
from modelops.serving.v1_routes import router as v1_router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="ModelOps Control Plane inference and lifecycle API.",
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,
    )

    app.include_router(router)
    app.include_router(v1_router)
    app.mount("/metrics", make_asgi_app())

    return app


app = create_app()

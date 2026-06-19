from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class MetadataResponse(BaseModel):
    app_name: str
    environment: str
    model_name: str
    model_alias: str

import pandera.pandas as pa
from pandera.typing import Series


class BreastCancerSchema(pa.DataFrameModel):
    mean_radius: Series[float] = pa.Field(alias="mean radius", ge=0)
    mean_texture: Series[float] = pa.Field(alias="mean texture", ge=0)
    mean_perimeter: Series[float] = pa.Field(alias="mean perimeter", ge=0)
    mean_area: Series[float] = pa.Field(alias="mean area", ge=0)
    mean_smoothness: Series[float] = pa.Field(alias="mean smoothness", ge=0)
    target: Series[int] = pa.Field(isin=[0, 1])

    class Config:
        strict = False
        coerce = True

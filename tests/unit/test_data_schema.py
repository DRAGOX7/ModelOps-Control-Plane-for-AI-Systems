import pandas as pd

from modelops.data.schemas import BreastCancerSchema


def test_breast_cancer_schema_accepts_valid_minimal_dataframe() -> None:
    dataframe = pd.DataFrame(
        {
            "mean radius": [10.0, 20.0],
            "mean texture": [15.0, 25.0],
            "mean perimeter": [70.0, 120.0],
            "mean area": [300.0, 900.0],
            "mean smoothness": [0.1, 0.2],
            "target": [0, 1],
        }
    )

    validated = BreastCancerSchema.validate(dataframe)

    assert len(validated) == 2

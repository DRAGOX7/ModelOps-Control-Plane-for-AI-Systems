import json
from pathlib import Path

import pandas as pd
import pandera.pandas as pa

from modelops.data.schemas import BreastCancerSchema

RAW_DATA_PATH = Path("data/raw/breast_cancer.csv")
VALIDATION_REPORT_PATH = Path("reports/data_validation/breast_cancer_validation.json")


def validate_dataset(
    input_path: Path = RAW_DATA_PATH,
    report_path: Path = VALIDATION_REPORT_PATH,
) -> dict[str, object]:
    dataframe = pd.read_csv(input_path)

    try:
        BreastCancerSchema.validate(dataframe, lazy=True)
        validation_passed = True
        errors: list[dict[str, object]] = []
    except pa.errors.SchemaErrors as exc:
        validation_passed = False
        errors = exc.failure_cases.to_dict(orient="records")

    report = {
        "input_path": str(input_path),
        "row_count": int(len(dataframe)),
        "column_count": int(len(dataframe.columns)),
        "target_distribution": dataframe["target"].value_counts().to_dict(),
        "validation_passed": validation_passed,
        "errors": errors,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    if not validation_passed:
        raise ValueError(f"Data validation failed. See report: {report_path}")

    return report


def main() -> None:
    report = validate_dataset()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

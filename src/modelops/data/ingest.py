from pathlib import Path

import pandas as pd
from sklearn.datasets import load_breast_cancer

RAW_DATA_PATH = Path("data/raw/breast_cancer.csv")


def ingest_breast_cancer_dataset(output_path: Path = RAW_DATA_PATH) -> Path:
    dataset = load_breast_cancer(as_frame=True)

    features = dataset.data
    target = dataset.target.rename("target")

    dataframe = pd.concat([features, target], axis=1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(output_path, index=False)

    return output_path


def main() -> None:
    output_path = ingest_breast_cancer_dataset()
    print(f"Wrote raw dataset to {output_path}")


if __name__ == "__main__":
    main()

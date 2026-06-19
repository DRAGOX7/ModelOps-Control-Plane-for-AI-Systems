from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

RAW_DATA_PATH = Path("data/raw/breast_cancer.csv")
TRAIN_PATH = Path("data/processed/train.csv")
VAL_PATH = Path("data/processed/val.csv")
TEST_PATH = Path("data/processed/test.csv")

RANDOM_STATE = 42
TEST_SIZE = 0.2
VAL_SIZE_FROM_TRAIN = 0.25


def split_dataset(
    input_path: Path = RAW_DATA_PATH,
    train_path: Path = TRAIN_PATH,
    val_path: Path = VAL_PATH,
    test_path: Path = TEST_PATH,
) -> tuple[Path, Path, Path]:
    dataframe = pd.read_csv(input_path)

    train_val_df, test_df = train_test_split(
        dataframe,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=dataframe["target"],
    )

    train_df, val_df = train_test_split(
        train_val_df,
        test_size=VAL_SIZE_FROM_TRAIN,
        random_state=RANDOM_STATE,
        stratify=train_val_df["target"],
    )

    train_path.parent.mkdir(parents=True, exist_ok=True)

    train_df.to_csv(train_path, index=False)
    val_df.to_csv(val_path, index=False)
    test_df.to_csv(test_path, index=False)

    return train_path, val_path, test_path


def main() -> None:
    train_path, val_path, test_path = split_dataset()
    print(f"Wrote train split to {train_path}")
    print(f"Wrote validation split to {val_path}")
    print(f"Wrote test split to {test_path}")


if __name__ == "__main__":
    main()

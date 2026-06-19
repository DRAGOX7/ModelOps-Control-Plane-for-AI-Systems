from pathlib import Path

import pandas as pd

from modelops.data.split import split_dataset


def test_split_dataset_creates_train_val_test_files(tmp_path: Path) -> None:
    input_path = tmp_path / "input.csv"
    train_path = tmp_path / "train.csv"
    val_path = tmp_path / "val.csv"
    test_path = tmp_path / "test.csv"

    dataframe = pd.DataFrame(
        {
            "feature": list(range(100)),
            "target": [0, 1] * 50,
        }
    )
    dataframe.to_csv(input_path, index=False)

    split_dataset(
        input_path=input_path,
        train_path=train_path,
        val_path=val_path,
        test_path=test_path,
    )

    assert train_path.exists()
    assert val_path.exists()
    assert test_path.exists()

    train_df = pd.read_csv(train_path)
    val_df = pd.read_csv(val_path)
    test_df = pd.read_csv(test_path)

    assert len(train_df) == 60
    assert len(val_df) == 20
    assert len(test_df) == 20

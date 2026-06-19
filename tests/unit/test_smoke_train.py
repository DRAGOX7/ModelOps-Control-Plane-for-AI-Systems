from modelops.training.smoke_train import main


def test_smoke_train_entrypoint_is_importable() -> None:
    assert callable(main)

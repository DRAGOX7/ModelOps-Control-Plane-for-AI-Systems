from unittest.mock import patch

from modelops.serving.model_loader import (
    clear_model_cache,
    get_champion_model_uri,
    load_champion_model,
    reload_champion_model,
)


def test_get_champion_model_uri_uses_configured_model_name_and_alias() -> None:
    assert get_champion_model_uri() == "models:/baseline-classifier@champion"


def test_load_champion_model_uses_cache() -> None:
    clear_model_cache()

    with patch("modelops.serving.model_loader.mlflow.pyfunc.load_model") as mock_load_model:
        mock_load_model.return_value = object()

        first_model = load_champion_model()
        second_model = load_champion_model()

    assert first_model is second_model
    assert mock_load_model.call_count == 1


def test_reload_champion_model_clears_cache_before_loading() -> None:
    clear_model_cache()

    with patch("modelops.serving.model_loader.mlflow.pyfunc.load_model") as mock_load_model:
        first_model = object()
        second_model = object()
        mock_load_model.side_effect = [first_model, second_model]

        cached_model = load_champion_model()
        reloaded_model = reload_champion_model()

    assert cached_model is first_model
    assert reloaded_model is second_model
    assert mock_load_model.call_count == 2

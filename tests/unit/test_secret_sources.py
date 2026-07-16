from __future__ import annotations

import os
from pathlib import Path
from typing import Any, cast

import pytest

from modelops.core.config import Settings
from modelops.security.secrets import SecretConfigurationError, SecretService
from modelops.security.secrets.files import FileSecretSource


def build_settings(**overrides: Any) -> Settings:
    settings_factory = cast(Any, Settings)
    return cast(Settings, settings_factory(_env_file=None, **overrides))


def test_environment_secret_is_used_when_no_file_is_configured() -> None:
    service = SecretService()

    assert (
        service.resolve(
            "EXAMPLE_SECRET",
            direct_env_name="EXAMPLE_SECRET",
            file_env_name="EXAMPLE_SECRET_FILE",
            file_path=None,
            direct_value="environment-value",
            direct_explicit=True,
        )
        == "environment-value"
    )


def test_file_secret_has_precedence_when_direct_source_is_not_explicit(tmp_path: Path) -> None:
    path = tmp_path / "secret"
    path.write_text("file-value\n", encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)

    service = SecretService()
    assert (
        service.resolve(
            "EXAMPLE_SECRET",
            direct_env_name="EXAMPLE_SECRET",
            file_env_name="EXAMPLE_SECRET_FILE",
            file_path=str(path),
            direct_value="development-default",
            direct_explicit=False,
        )
        == "file-value"
    )


def test_conflicting_secret_sources_fail_without_exposing_values(tmp_path: Path) -> None:
    path = tmp_path / "secret"
    path.write_text("file-secret\n", encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)

    with pytest.raises(ValueError) as exc_info:
        build_settings(
            modelops_api_key="direct-secret",
            modelops_api_key_file=str(path),
        )

    message = str(exc_info.value)
    assert "MODELOPS_API_KEY_FILE" in message
    assert "MODELOPS_API_KEY" in message
    assert "direct-secret" not in message
    assert "file-secret" not in message


def test_settings_resolve_api_key_from_file(tmp_path: Path) -> None:
    path = tmp_path / "api-key"
    path.write_text("file-api-key\n", encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)

    settings = build_settings(modelops_api_key_file=str(path))

    assert settings.modelops_api_key == "file-api-key"


def test_blank_secret_file_is_rejected_without_value_leak(tmp_path: Path) -> None:
    path = tmp_path / "blank"
    path.write_text("   \n", encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)

    with pytest.raises(SecretConfigurationError, match="blank") as exc_info:
        FileSecretSource().read(str(path))

    assert "secret-value" not in str(exc_info.value)


def test_symlink_secret_file_is_rejected(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_text("value", encoding="utf-8")
    link = tmp_path / "link"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable in this test environment")

    with pytest.raises(SecretConfigurationError, match="symlinks"):
        FileSecretSource().read(str(link))


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits are not Windows ACLs")
def test_group_or_world_readable_secret_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "permissive"
    path.write_text("value", encoding="utf-8")
    path.chmod(0o644)

    with pytest.raises(SecretConfigurationError, match="permissions"):
        FileSecretSource().read(str(path))

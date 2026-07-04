from pathlib import Path

SCRIPT_PATH = Path("scripts/restore-drill.ps1")


def test_restore_drill_verifies_checksum_before_docker_changes() -> None:
    script = SCRIPT_PATH.read_text(encoding="utf-8")

    verify_index = script.index("python -m modelops.backup.artifacts verify")
    compose_up_index = script.index("docker compose -p $projectName -f $composePath up")

    assert verify_index < compose_up_index


def test_restore_drill_cleans_up_after_success_or_failure_by_default() -> None:
    script = SCRIPT_PATH.read_text(encoding="utf-8")

    assert "finally {" in script
    assert "docker compose -p $projectName -f $composePath down -v --remove-orphans" in script
    assert "Remove-Item -LiteralPath $drillRoot -Recurse -Force" in script


def test_restore_drill_keep_environment_skips_cleanup() -> None:
    script = SCRIPT_PATH.read_text(encoding="utf-8")

    assert "$cleanupRequired = -not $KeepEnvironment" in script
    assert "Keeping restore drill environment for debugging" in script


def test_restore_drill_never_references_original_project_volumes() -> None:
    script = SCRIPT_PATH.read_text(encoding="utf-8")

    assert "modelops_postgres_data" not in script
    assert "modelops_minio_data" not in script
    assert "postgres_data:" in script
    assert "minio_data:" in script

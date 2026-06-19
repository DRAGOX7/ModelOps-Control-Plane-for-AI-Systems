import typer

from modelops.core.config import get_settings

app = typer.Typer(help="ModelOps Control Plane CLI")


@app.command()
def info() -> None:
    settings = get_settings()
    typer.echo(f"App: {settings.app_name}")
    typer.echo(f"Environment: {settings.app_env}")
    typer.echo(f"MLflow URI: {settings.mlflow_tracking_uri}")


if __name__ == "__main__":
    app()

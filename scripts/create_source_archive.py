"""Create a tracked-files-only source archive from Git."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="0.4.0")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path(f"modelops-control-plane-v{args.version}-source.tar.gz")
    if not output.is_absolute():
        output = (ROOT / output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    prefix = f"modelops-control-plane-v{args.version}/"
    command = [
        "git",
        "archive",
        "--format=tar.gz",
        f"--prefix={prefix}",
        "-o",
        str(output),
        "HEAD",
    ]
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Unable to create source archive: {exc}")
        return 1
    print(f"Wrote tracked source archive to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

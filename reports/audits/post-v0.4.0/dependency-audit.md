# Dependency Audit

## Declarations reviewed

`pyproject.toml`, `requirements.txt`, build metadata, Dockerfiles, generated
template metadata, CI/release installation commands, and the pip-audit gate
were reviewed.

## Result

The documented full install had an inconsistency with the clean CI resolver:
`requirements.txt` pinned vulnerable GitPython and pyasn1 versions. Commit
`68ffff1` originally pinned GitPython and pyasn1; the follow-up security fix
pins `GitPython==3.1.52` and retains `pyasn1==0.6.4`.

The requirements-file scan now reports no known vulnerabilities and one
explicitly ignored finding. The only exception remains `CVE-2025-69872`; no new
exception, wildcard ignore, or non-blocking audit behavior was introduced.

Bandit completed with zero findings. Successful CI artifact evidence includes
pip-audit, Bandit, Gitleaks, Trivy, and SBOM output. The local active virtual
environment still contains older packages from prior development activity, so
the requirements-file scan is the accurate source validation for this change.

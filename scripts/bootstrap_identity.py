"""Bootstrap or administer local identity credentials without exposing secrets by default."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from modelops.audit.logger import write_audit_event
from modelops.security.identities import PrincipalType
from modelops.security.service import IdentityService, safe_credential_metadata
from modelops.serving.state_composition import get_state_components, reset_state_components


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--principal-name", default="ModelOps administrator")
    parser.add_argument("--role", default="administrator")
    parser.add_argument("--output-key-once", action="store_true")
    parser.add_argument("--output-file", type=Path)
    parser.add_argument("--rotate", metavar="CREDENTIAL_ID")
    parser.add_argument("--revoke", metavar="CREDENTIAL_ID")
    parser.add_argument("--list", action="store_true")
    return parser


def _write_key_once(key: str, output_file: Path | None) -> None:
    if output_file is None:
        print(key)
        return
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(key, encoding="utf-8")
    try:
        output_file.chmod(0o600)
    except OSError:
        pass
    print(f"Credential written once to {output_file}")


def main() -> int:
    args = build_parser().parse_args()
    service = IdentityService(get_state_components().identity_repository)
    try:
        if args.list:
            principals = service.repository.list_principals(offset=0, limit=200)
            print(
                json.dumps(
                    [
                        {
                            "principal_id": principal.principal_id,
                            "display_name": principal.display_name,
                            "principal_type": principal.principal_type.value,
                            "enabled": principal.enabled,
                            "roles": [
                                assignment.role_id
                                for assignment in service.repository.list_role_assignments(
                                    principal.principal_id
                                )
                            ],
                        }
                        for principal in principals
                    ],
                    indent=2,
                )
            )
            return 0

        if args.revoke:
            record = service.revoke_credential(args.revoke)
            print(json.dumps(safe_credential_metadata(record), indent=2))
            return 0

        if args.rotate:
            generated = service.rotate_credential(args.rotate)
            if args.output_key_once:
                _write_key_once(generated.plaintext_key, args.output_file)
            else:
                print(json.dumps(safe_credential_metadata(generated.record), indent=2))
            write_audit_event(
                event_type="CREDENTIAL_ROTATED",
                actor_key_label="bootstrap-script",
                status="succeeded",
                metadata={"credential_id": generated.record.credential_id},
            )
            return 0

        principal = service.create_principal(
            display_name=args.principal_name,
            principal_type=PrincipalType.HUMAN,
            created_by="bootstrap-script",
        )
        service.assign_role(
            principal_id=principal.principal_id,
            role_id=args.role,
            scopes=(),
            actor_principal_id="bootstrap-script",
        )
        generated = service.issue_credential(
            principal.principal_id,
            description="bootstrap credential",
        )
        if args.output_key_once:
            _write_key_once(generated.plaintext_key, args.output_file)
        else:
            print("Identity created. Use --output-key-once to display the credential exactly once.")
        write_audit_event(
            event_type="PRINCIPAL_CREATED",
            actor_key_label="bootstrap-script",
            status="succeeded",
            metadata={"principal_id": principal.principal_id, "bootstrap": True},
        )
        return 0
    finally:
        reset_state_components()


if __name__ == "__main__":
    raise SystemExit(main())

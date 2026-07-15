# Model Registry Lifecycle

The legacy registry routes support direct staging promotion, champion promotion,
rollback, and reload. The policy-controlled routes add a guarded workflow on top
of the same MLflow registry:

```text
candidate -> staging -> champion
```

Use the automated policy workflow when evidence, stale-decision protection,
manual approval, and rollback-aware execution are required. Use
`/v1/models/versions` and `/v1/models/aliases` for read-only registry state.
Model versions are never deleted by the policy engine.

See [automated promotion policies](automated-promotion-policies.md) for the
decision and execution contract.

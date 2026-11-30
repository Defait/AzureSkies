# Layers communicate through contracts, not remote state

Status: accepted (2026-11-30)

A layer receives what it needs about earlier layers as a typed, schema-checked contract file. It does not read their state or search Azure by naming convention during plan. This lets a hand-written platform contract replace our platform layers entirely, which is how spoke-only works, and it keeps workload identities away from platform state.

## Consequences

The pipeline has to publish and fetch contract files, and a contract can go stale if someone changes Azure by hand. Upstream repositories keep their own internal lookups between their stacks.

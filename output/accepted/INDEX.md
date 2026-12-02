# Accepted tasks: three examples of the 46

Each folder is one accepted task in the Harbor / Terminal-Bench format, with its `verdict.md`.
Accepted means 1-3 of 5 agent runs passed (terminus-2 + glm-5.3-flash, reasoning high).

| Folder | Task id | Family | Mechanism | Accepted version | Agent runs | Cost (ledger) |
|---|---|---|---|---|---|---|
| `alias-freeze-transform` | aws-w1-l5-t02 | compilers_parsers | semantics_changing_transform | v3 | ✓✗✗✗✗ | $9.05 |
| `elevator-group-reconfig-quorum` | aws-w5-l2-b-t03 | distributed_concurrency | reconfig_quorum_early_switch | v2 | ✓✓✗✗✓ | $17.65 |
| `reconcile-ledger-resource-bound` | aws-iter2-t09 | performance_resources | memory_bound | v2 | ✓✗✗✓✓ | $7.85 |

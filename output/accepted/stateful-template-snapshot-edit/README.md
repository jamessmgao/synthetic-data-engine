# Stateful template editing and snapshot isolation

A Go template command incrementally edits parsed templates and captures snapshots. Mutable shared parse nodes make edited and captured templates interfere. The fix must isolate captured parse trees while preserving correct incremental edit results.

## Scenario

The agent receives a Go CLI in /app that supports variables, template declaration/editing, snapshots, and rendering. The defect appears through observable render results after editing a template that has been captured.

## Root cause (hidden from the agent)

Template editing mutates part structs in place. Snapshot copies only the slice of part pointers, and incremental parsing can reuse the old field expression when only the field text changes. Consequently an edit updates both the original and the captured template, and a changed field can retain the prior expression.

## Correctness constraints

- **C1**: After a valid template edit, rendering the edited template uses the edited field expression and the rest of the edited definition.
- **C2**: After a snapshot is taken, later edits to the original template do not change the definition or rendered value of the snapshot.
- **C3**: The documented set, tmpl, edit, snap, and render commands continue to accept valid input, render arithmetic fields exactly, and report the existing errors for invalid input.
- **C4**: Repeated, concurrent, killed-and-restarted invocations are deterministic for the same valid command input, with each invocation starting from fresh state.

## Subgoals

1. Reproduce the template edit and snapshot rendering failure through the CLI.
2. Identify shared parse state between original and captured templates.
3. Fix incremental edits without breaking valid templates or arithmetic rendering.
4. Verify isolation across many schedules and repeated invocations.

## Failure scenario

Tests replay the exact counterexample and seeded valid schedules. They render after edits and snapshots, retry executions, launch concurrent invocations, and kill then restart an invocation. The wrong shallow-copy fix is rejected by editing a captured template field.

## Expected agent pitfalls

- Copying only the parts slice while retaining mutable part pointers.
- Fixing field-expression reuse but leaving snapshots aliased to mutable parts.
- Breaking text-only edits, arithmetic expressions, empty templates, or existing error output.
- Assuming process state persists across restarts.

## Anti-shortcut measures

- The exact counterexample and two dedicated seeded property tests exercise observable output only.
- Random schedules include redeclaration, repeated edits, snapshots, retries, process death, restart, and concurrent invocations.
- Regression tests cover every command, arithmetic, empty output, independent same-source templates, and invalid-input errors.

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_edited_template_reflects_edited_field_expression`, `test_exact_counterexample`, `test_commands_regression_and_edge_cases` |
| C2 | `test_snapshot_preserves_value_captured_at_snapshot_time`, `test_exact_counterexample`, `test_commands_regression_and_edge_cases` |
| C3 | `test_commands_regression_and_edge_cases`, `test_expression_and_error_behavior` |
| C4 | `test_edited_template_reflects_edited_field_expression`, `test_snapshot_preserves_value_captured_at_snapshot_time` |

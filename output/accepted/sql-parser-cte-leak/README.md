# SQL Parser CTE Binding Leak on Error Recovery

A Go SQL parser leaks CTE bindings from malformed WITH statements into subsequent standalone SELECT statements, causing them to read leaked CTE data instead of catalog tables.

## Scenario

A minimal SQL planner that parses CREATE TABLE, INSERT, SELECT, and WITH statements from a file and executes them sequentially. When a WITH statement is malformed (e.g., ends with a semicolon before the main SELECT), the parser reports the error but leaves the CTE binding in its internal scope, so a later SELECT referencing a table with the same name resolves to the leaked CTE instead of the catalog table.

## Root cause (hidden from the agent)

The parser's panic-mode error recovery (recoverToSemicolon) does not reset the CTE map after a failed statement; the reset only happens after successful parses. Additionally, there is no scope isolation mechanism, so CTE bindings from one statement can be resolved by a different statement's table references.

## Correctness constraints

- **C1**: Every malformed statement is reported as a parse error.
- **C2**: A standalone SELECT after a malformed statement reads catalog tables, not statement-local CTE bindings left by the malformed statement.
- **C3**: A valid WITH statement still shadows a same-named catalog table only for the statement that contains the WITH.

## Subgoals

1. Identify that CTE bindings persist across statement boundaries after error recovery
2. Add scope isolation so CTE bindings are reset at the start of each statement
3. Ensure valid WITH shadowing still works within its own statement
4. Verify all malformed statements still produce parse errors

## Failure scenario

The counterexample creates catalog tables base and recent, then runs a malformed WITH recent AS (SELECT ...) followed by SELECT * FROM recent. The malformed WITH reports a parse error but leaves the CTE binding, so the subsequent SELECT returns CTE data (row from base) instead of catalog data (rows from recent).

## Expected agent pitfalls

- Disabling CTE resolution entirely fixes the leak but breaks valid WITH shadowing
- Resetting CTEs only after successful parses misses the error-recovery path
- Forgetting to add scope ID tracking, which is needed to distinguish CTE bindings belonging to different statements

## Anti-shortcut measures

- Test that valid WITH still shadows catalog tables within its own statement
- Test multiple malformed WITHs in sequence to catch partial resets
- Test with varied data values across seeds to prevent hard-coded outputs

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_invariant_1_parse_errors` |
| C2 | `test_invariant_2_no_cte_leak` |
| C3 | `test_invariant_3_with_shadowing` |

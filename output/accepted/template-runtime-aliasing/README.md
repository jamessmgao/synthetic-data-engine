# Fix aliasing side effects in template runtime

A small Python interpreter for a template language reuses expression results incorrectly. The fix must distinguish ordinary reevaluation from intentional once evaluation while preserving the language and JSON interface.

## Scenario

The agent receives a Python service in /app that parses and evaluates a small template language and prints emits and tap events as JSON. The current runtime produces stale values and missing events for repeated template expansions and loop iterations.

## Root cause (hidden from the agent)

Machine.eval_expr caches every expression result by AST object identity. Template expansions share body AST nodes, and repeat iterations reuse the same body nodes, so ordinary expressions and taps are not reevaluated. The parser also fails to deep-copy template bodies.

## Correctness constraints

- **C1**: Each template expansion emits its own argument and records its own tap event.
- **C2**: Each repeat iteration reevaluates ordinary tap expressions against the current environment.
- **C3**: A once expression preserves its value on every later use and records its underlying tap at most once.
- **C4**: Arithmetic, comparisons, branching, strings, templates, repeats, error reporting, and the emits/events JSON output continue to behave as documented by the runtime interface.

## Subgoals

1. Identify why repeated executions observe stale expression values.
2. Restore evaluation for ordinary expressions and side-effecting taps in every expansion and iteration.
3. Preserve intentional once-expression memoization without suppressing ordinary taps.
4. Verify randomized schedules, retries, concurrent invocations, forced process restarts, and language regressions.

## Failure scenario

The exact counterexample expands one template with two arguments, runs a repeat with changing variables, and runs a repeat containing once. The defective runtime returns 3,3,1,1,1,7,7,7 with only three tap events instead of 3,4,1,2,3,7,7,7 with six tap events.

## Expected agent pitfalls

- Removing all expression memoization fixes templates and repeats but breaks once semantics.
- Copying template bodies without changing evaluation caching leaves repeat behavior wrong.
- Caching by a non-identity key can conflate distinct expressions or evaluate side effects while probing.
- Handling only the visible template case misses changing repeat environments and nested expressions.

## Anti-shortcut measures

- Randomized template and repeat programs check independent arguments and fresh tap events.
- Randomized once programs check value preservation and at-most-one underlying tap.
- The exact combined counterexample rejects fixes that address only one construct.
- Regression tests preserve arithmetic, branching, strings, zero repeats, errors, and JSON output.
- Retries, concurrent invocations, and forced kills/restarts check deterministic interface behavior.

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_template_expansions_are_independent`, `test_counterexample_replay`, `test_language_regression_and_edge_cases` |
| C2 | `test_repeat_iterations_reevaluate_current_environment`, `test_counterexample_replay`, `test_language_regression_and_edge_cases` |
| C3 | `test_once_preserves_value_and_taps_at_most_once`, `test_counterexample_replay`, `test_language_regression_and_edge_cases` |
| C4 | `test_language_regression_and_edge_cases` |

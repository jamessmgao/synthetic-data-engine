# URL Shortener Budget Optimizer Tiebreak Fix

The campaign budget optimizer uses a local tiebreak during DP reconstruction that does not produce the globally lexicographically smallest allocation by campaign code.

## Scenario

A URL shortener with click analytics and a campaign budget optimizer. When multiple allocations yield the same maximum, the lexicographically smallest by campaign code must be returned.

## Root cause (hidden from the agent)

The optimizer processes campaigns in insertion order during DP reconstruction. The local tiebreak picks the smallest per-campaign allocation that preserves optimality from that DP state, but this local choice does not guarantee the globally lexicographically smallest allocation by campaign code.

## Correctness constraints

- **C1**: The optimizer returns an allocation using exactly the requested budget units when feasible
- **C2**: The optimizer returns the lexicographically smallest allocation (by campaign code) among all optimal allocations
- **C3**: The campaign list preserves insertion order for chronological reporting

## Subgoals

1. Identify that the optimizer local tiebreak during reconstruction does not produce globally lexicographically smallest allocations
2. Sort campaigns by code before running the DP so local tiebreak produces the correct global result
3. Ensure the reporter also sorts by code for consistent display
4. Verify insertion order is preserved in get_all_campaigns

## Failure scenario

With campaigns inserted in reverse alphabetical code order (e,d,c,b,a) and budget=8, the optimizer returns allocation (2,2,2,1,1) by code instead of the lexicographically smallest optimal allocation (1,1,2,2,2).

## Expected agent pitfalls

- Sorting the allocation dictionary keys without changing the allocation logic
- Changing get_all_campaigns to ORDER BY code, which fixes the optimizer but breaks insertion order for reporting

## Anti-shortcut measures

- Property-based tests with random insertion orders verify lexicographic smallest allocation across many seeds
- Separate test checks insertion order is preserved

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_budget_exact`, `test_exact_counterexample`, `test_api_and_edge_cases` |
| C2 | `test_lexicographically_smallest_optimal_allocation`, `test_exact_counterexample`, `test_api_and_edge_cases`, `test_restart_concurrency_and_retries` |
| C3 | `test_campaign_list_preserves_insertion_order`, `test_exact_counterexample`, `test_api_and_edge_cases`, `test_restart_concurrency_and_retries` |

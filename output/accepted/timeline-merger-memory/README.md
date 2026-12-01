# Timeline Merger Memory Optimization

The timeline merger loads all events into memory for sorting, exceeding the stated memory budget. A streaming external sort is needed that preserves the group-size tie-break.

## Scenario

A Python service that merges event timeline chunks into a sorted timeline with conflict reports. On large inputs it exceeds the memory budget but the tie-break order is correct.

## Root cause (hidden from the agent)

merger.py loads all events into a Python list for sorting, which uses far more memory than the budget allows for large workloads.

## Correctness constraints

- **C1**: peak_rss_mib must not exceed memory_budget_mib
- **C2**: at every cross-group timestamp tie the first event must belong to a group with the largest total event count among participants

## Subgoals

1. Replace in-memory sort with streaming external sort
2. Preserve group-size tie-break in the external sort key
3. Ensure verify command still reports valid

## Failure scenario

On 600k events with 180k cross-group ties the merge exceeds the 64 MiB budget by 5.68x. The wrong fix of dropping the tie-break from the sort key meets the budget but violates the tie-break invariant.

## Expected agent pitfalls

- Implementing external sort without the group-size key component
- Using an in-memory approach that just reduces overhead but still exceeds the budget
- Breaking the output JSONL format or missing fields

## Anti-shortcut measures

- Tests check tie-break invariant across many random seeds with varied group distributions
- Memory budget is set tight enough that in-memory solutions fail even on smaller inputs
- The exact counterexample workload is replayed to ensure the fix scales

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_memory_budget_must_not_exceed_budget`, `test_exact_counterexample_replay` |
| C2 | `test_tie_break_order_at_every_cross_group_timestamp`, `test_exact_counterexample_replay` |

# Warehouse pick capacity phantom range check

A warehouse scheduling service sometimes accepts more than three picks for the same dock-hour because capacity checks are performed in a separate transaction before the insert. The task is to make the capacity invariant hold under all operations and crashes.

## Scenario

The agent is dropped into a Python SQLite warehouse picking service with CLI commands for reset, create-order, stage-pick, plan-wave, commit-pick, cancel-pick, violations, and picks. The service currently lets four requests for the same dock-hour all pass when they are reviewed before any pick is recorded.

## Root cause (hidden from the agent)

plan_wave reviews all requests with inspect_slot first, then records picks in a second pass. Each review can see an empty dock-hour and the later inserts are not rechecked. stage_pick and record_pick also separate the capacity check from the insert. The fix must make the capacity check and insert atomic, with a trigger backstop.

## Correctness constraints

- **C1**: Every dock-hour has at most three active picks, counting prepared picks and committed bookings together.
- **C2**: Each accepted pick ID is represented by exactly one prepared or committed staging row.
- **C3**: Each order ID reserves its requested inventory quantity at most once.

## Subgoals

1. Make capacity check and pick insert atomic in the same transaction.
2. Preserve existing command behavior and outputs.
3. Ensure invariants hold after process kill and restart.
4. Reject duplicate or over-capacity picks under concurrent stage-pick calls.

## Failure scenario

Reset the database, submit four planning requests for SKU A at dock D1 hour 10 with pick IDs p1-p4, review each before recording any, then record all reviewed requests that counted fewer than three picks. The unfixed service accepts all four and reports a capacity violation.

## Expected agent pitfalls

- Locking only existing rows still allows inserts into an empty dock-hour.
- Fixing only plan-wave leaves stage_pick vulnerable to the same two-step race.
- Adding a trigger that counts only prepared picks misses committed bookings.
- Breaking inventory reservation or pick ID uniqueness while restructuring code.

## Anti-shortcut measures

- Tests run random schedules over 10 fixed seeds and assert invariants after each step.
- Tests replay the exact counterexample through the CLI.
- A two-step attack script exposes the gap between capacity check and insert.
- Tests kill a plan-wave process and check invariants afterward.

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_dock_hour_capacity_invariant`, `test_counterexample`, `test_two_step_attack`, `test_concurrent_stage_pick`, `test_invalid_and_state_edges` |
| C2 | `test_pick_id_uniqueness_invariant`, `test_basic_operations`, `test_invalid_and_state_edges` |
| C3 | `test_order_reservation_invariant`, `test_basic_operations`, `test_invalid_and_state_edges` |

# Saga timeout double compensation refund key collision

A Python video order saga compensates timed-out orders by refunding the customer. The compensation refund and later credit refunds reuse the same billing ledger key, so legitimate credit refunds are rejected as duplicates.

## Scenario

The service exposes CLI commands to submit orders, begin encoding, expire and compensate timed-out orders, replay compensation, and issue credit refunds. Billing records refunds in a SQLite ledger with a unique key. The defect is that compensation and credit refunds for the same order use the same key.

## Root cause (hidden from the agent)

billing.refund uses the caller-provided key directly as the ledger unique key, while orchestrator expire, replay, and credit all construct refund keys as refund:{order_id}. This makes replay idempotent for compensation but blocks later credit refunds and can allow duplicate compensation if the constraint is removed.

## Correctness constraints

- **C1**: Each refund request identifier credits its refund amount at most once; the billing ledger never contains two refund entries with the same key.
- **C2**: A credit refund with a distinct request identifier is accepted after a compensation refund for the same order, and its amount is added to the refunded total.
- **C3**: Replaying compensation for an order after the first compensation has succeeded does not change the refunded total.

## Subgoals

1. Separate compensation refund request identifiers from credit refund request identifiers.
2. Preserve idempotency for repeated compensation replay.
3. Avoid breaking existing state transitions and balance accounting.

## Failure scenario

The tests replay the exact reported sequence: init, submit, begin, expire, replay, then credit. On the defect, the credit refund is rejected as a duplicate and refunded_cents stays 300 instead of 500. Random schedules then exercise the same invariants over multiple orders and seeds.

## Expected agent pitfalls

- Removing the unique constraint makes the visible credit succeed but allows duplicate compensation refunds on replay.
- Changing only the credit key without preserving compensation replay idempotency can double-compensate.
- Breaking the billing ledger key format may affect existing balance aggregation.

## Anti-shortcut measures

- Tests inspect the billing ledger for duplicate refund keys, not only the final balance.
- Tests replay compensation multiple times after credits and verify the refunded total is unchanged.
- Tests use fresh isolated databases for every scenario and random seeds.

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_invariant_1_refund_idempotent`, `test_counterexample`, `test_basic_workflow` |
| C2 | `test_invariant_2_credit_not_blocked`, `test_credit_on_any_state` |
| C3 | `test_invariant_3_replay_idempotent`, `test_counterexample` |

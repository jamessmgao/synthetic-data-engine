# Verdict: aws-w7-l3-new-t04

**ACCEPTED: v1 passed 3/5 valid rollouts (band 1–3)**

## Spec

```json
{
  "dial": 3,
  "difficulty": {
    "dial": 3,
    "form": "behavior_preserving"
  },
  "domain": "warehouse_inventory",
  "domain_label": "warehouse inventory and order picking system",
  "environment": "Python service (SQLite)",
  "family": "database_consistency",
  "mechanism": "phantom_range_check",
  "mechanism_note": "a range rule (no hour over 3 bookings) is guarded by locking the rows that already match, so inserts into an empty part of the range slip through; locking matching rows is the wrong fix",
  "shape": "fix",
  "taxonomy": {
    "core_capability": "phantom range check",
    "domain": "warehouse_inventory",
    "environment": "Python service (SQLite)",
    "failure_mode": "phantom range check",
    "skill_interaction": "multiple interacting constraints",
    "task_type": "Debugging"
  },
  "verification": "invariant_check"
}
```

## Versions

| v | origin | operator | mutations | world | bundle | gates | runs |
|---|---|---|---|---|---|---|---|
| 1 | initial | - | - | `056b2db51e80` (OK) | `62d196588416` | OK (wrong_fix ✓, leak ✓) | ✓✓✗✗✓ |

## Rollouts

| job | outcome | reward | error | cost | trace |
|---|---|---|---|---|---|
| aws-w7-l3-new-t04-v1-rollout1-r0 | VALID_PASS | 1.0 |  | $0.0602 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-t04-v1-rollout1-r0/ |
| aws-w7-l3-new-t04-v1-rollout2-r0 | VALID_PASS | 1.0 |  | $0.0425 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-t04-v1-rollout2-r0/ |
| aws-w7-l3-new-t04-v1-rollout3-r0 | VALID_FAIL | 0.0 |  | $0.0563 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-t04-v1-rollout3-r0/ |
| aws-w7-l3-new-t04-v1-rollout4-r0 | VALID_FAIL | 0.0 |  | $0.0445 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-t04-v1-rollout4-r0/ |
| aws-w7-l3-new-t04-v1-rollout5-r0 | VALID_PASS | 1.0 |  | $0.0331 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-t04-v1-rollout5-r0/ |

## Why runs failed

### aws-w7-l3-new-t04-v1-rollout3-r0
- attribution: model
- failing tests: test_outputs.py::test_order_reservation_invariant, test_outputs.py::test_invalid_and_state_edges
- explanation: The verifier failures show the agent's implementation accepting `create-order` calls that the hidden tests require to be rejected. In `test_order_reservation_invariant`, a `create-order` for sku B, quantity 14 returned exit code 0 with stdout 'ok' [E3], but the test asserted a nonzero return code (`assert 0 != 0` [E2]). Similarly, in `test_invalid_and_state_edges`, a `create-order` for sku A, quantity 1 [E9] returned 0 where the test asserted `result.returncode != 0` [E5][E6][E8], alongside a separate expectation that some other command return 0 [E7]. Returning success ('ok') for these calls means the service accepted an order/reservation it should have rejected, which is directly relevant to the task's stated invariant that 'an order should reserve its inventory quantity only once' — an order that cannot be properly reserved should not be silently accepted. The agent's own work confirms it was modifying exactly this code path: it edited the 'Create an order and reservation, or reuse an exact existing order' function [E13] and manually probed edge-case quantities (0, -1, valid) [E14][E15], indicating awareness that invalid input handling was in scope. Despite the verifier failures, the agent declared the task complete [E16][E17] and asserted in its final message that 'duplicate orders do not deduct inventory twice' and that all tests passed [E18] — a claim contradicted by the verifier results [E1][E4]. Nothing in the evidence suggests the instruction is ambiguous, the environment is broken, or that the tests check behavior outside the instruction: rejecting orders that would violate the reservation invariant is a natural consequence of the stated requirement, so the failure is attributable to the model's implementation and its premature/incorrect completion judgment, not to the task.
  > FAILED test_outputs.py::test_order_reservation_invariant - The test failed in the call phase due to an assertion error
  > E           AssertionError: assert 0 != 0
  > E            +  where 0 = CompletedProcess(args=['python3', '/app/cli.py', 'create-order', '--db', '/tmp/warehouse-test-y1gcarkc/warehouse.db', '--order-id', 'reserve_o0', '--sku', 'B', '--quantity', '14'], returncode=0, stdout='ok\n', stderr='').returncode
  > FAILED test_outputs.py::test_invalid_and_state_edges - The test failed in the call phase due to an assertion error
  > assert result.returncode != 0
  > assert result.returncode != 0
  > assert result.returncode == 0
  > E       AssertionError: assert 0 != 0
  > E        +  where 0 = CompletedProcess(args=['python3', '/app/cli.py', 'create-order', '--db', '/tmp/warehouse-test-43v5qc6u/warehouse.db', '--order-id', 'edge1', '--sku', 'A', '--quantity', '1'], returncode=0, stdout='ok\n', stderr='').returncode
  > $ python3 - <<'PY'
import sqlite3
for path in ['/tmp/final-stage-race.db','/tmp/final-parallel-wave.db']:
    c=sqlite3.connect(path)
    print(path)
    print('slot counts', c.execute("""
    select dock,hour,count(*) from (
      select dock,hour from pick_staging where status='prepared'
      union
  > $ python3 - <<'PY'
import service
requests = [dict(order_id=f'k{o}', sku='A', quantity=1,
                 dock=f'D{o % 5}', hour=o % 24, pick_id=f'p{o}', holder='h')
            for o in range(80)]
print(service.plan_wave('/tmp/final-kill.db', requests))
PY
  > $ python3 - <<'PY'
import sqlite3
c=sqlite3.connect('/tmp/final-kill.db')
print('orders', c.execute('select count(*) from orders').fetchone()[0])
print('staging', c.execute('select count(*),count(distinct pick_id) from pick_staging').fetchone())
print('inventory', c.execute("select quantity from inven
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('service.py')
s = p.read_text()
old = '''    """Create an order and reservation, or reuse an exact existing order."""
    existing = conn.execute(
'''
new = '''    """Create an order and reservation, or reuse an exact existing order."""
    if quant
  > $ python3 cli.py reset --db /tmp/quantity.db >/dev/null; python3 cli.py create-order --db /tmp/quantity.db --order-id zero --sku A --quantity 0; echo zero_status=$?; python3 cli.py create-order --db /tmp/quantity.db --order-id negative --sku A --quantity -1; echo negative_status=$?; python3 cli.py cre
  > $ 
→ New Terminal Output:

negative_status=2
ok
valid_status=0
orders [('valid', 1)]
inventory 99
agent@804388952b48:/app$
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Yes. The implementation compiles and passed concurrency, interruption/retry, uniqueness, capacity, lifecycle, and inventory-reservation tests. Prepared picks and committed bookings are counted together, no slot exceeds three, each accepted pick ID appears once, and duplicate orders do not deduct inventory twice.
Plan: No further changes are required.

### aws-w7-l3-new-t04-v1-rollout4-r0
- attribution: model
- failing tests: test_outputs.py::test_pick_id_uniqueness_invariant, test_outputs.py::test_order_reservation_invariant, test_outputs.py::test_invalid_and_state_edges
- explanation: The failures point to the agent's implementation being too permissive, not to an unfair task. Three verifier tests failed [E1, E5, E8]. The pick-ID uniqueness test expected a rejection (nonzero exit) but the agent's `stage-pick` returned exit code 0 with stdout 'ok' [E3, E4]. The order-reservation test expected rejection but the agent's `create-order` returned exit code 0 with 'ok' [E6, E7]. The invalid/state-edges test includes explicit expectations of nonzero return codes for invalid operations [E9, E10] plus a zero-exit expectation [E11], and again the agent's `create-order` for the edge case returned 0 instead of the expected nonzero [E12, E13]. The task instruction explicitly requires that 'every accepted pick ID should appear exactly once in staging' and that 'an order should reserve its inventory quantity only once', so tests enforcing rejection of duplicate picks, duplicate reservations, and invalid operations are consistent with what the agent was told; there is no evidence of instruction/test contradiction or a broken environment. The agent made edits via string-replacement scripts in service.py [E15, E18], ran only narrow self-tests [E16, E19], and repeatedly declared the task complete with a confident summary [E17, E20, E21, E22] despite the implementation not enforcing these invariants as the tests require. Therefore the failure is attributable to the model.
  > FAILED test_outputs.py::test_pick_id_uniqueness_invariant - The test failed in the call phase due to an assertion error
  > assert result.returncode == 0 and result.stdout == "ok\n"
  > E           AssertionError: assert 0 != 0
  > E            +  where 0 = CompletedProcess(args=['python3', '/app/cli.py', 'stage-pick', '--db', '/tmp/warehouse-test-mu0azgzd/warehouse.db', '-...u_o0', '--dock', 'D0', '--hour', '0', '--pick-id', 'u_p0', '--holder', 'u_h0'], returncode=0, stdout='ok\n', stderr='').returncode
  > FAILED test_outputs.py::test_order_reservation_invariant - The test failed in the call phase due to an assertion error
  > E           AssertionError: assert 0 != 0
  > E            +  where 0 = CompletedProcess(args=['python3', '/app/cli.py', 'create-order', '--db', '/tmp/warehouse-test-0xnpmtnw/warehouse.db', '--order-id', 'reserve_o0', '--sku', 'B', '--quantity', '14'], returncode=0, stdout='ok\n', stderr='').returncode
  > FAILED test_outputs.py::test_invalid_and_state_edges - The test failed in the call phase due to an assertion error
  > assert result.returncode != 0
  > assert result.returncode != 0
  > assert result.returncode == 0
  > E       AssertionError: assert 0 != 0
  > E        +  where 0 = CompletedProcess(args=['python3', '/app/cli.py', 'create-order', '--db', '/tmp/warehouse-test-htqlqdn8/warehouse.db', '--order-id', 'edge1', '--sku', 'A', '--quantity', '1'], returncode=0, stdout='ok\n', stderr='').returncode
  > $ python3 -m py_compile model.py service.py cli.py && wc -l service.py && tail -n 5 service.py
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('service.py')
s = p.read_text()
old = '''def stage_pick(
    db_path: str,
    order_id: str,
    dock: str,
    hour: int,
    pick_id: str,
    holder: str,
) -> None:
    if not 0 <= hour < 24:
        raise ValueError("hour must be between 0 and
  > $ rm -f /tmp/wh-stage-full.db* && python3 cli.py init --db /tmp/wh-stage-full.db && for i in 0 1 2 3; do python3 cli.py create-order --db /tmp/wh-stage-full.db --order-id o$i --sku A --quantity 1; done && for i in 0 1 2; do python3 cli.py stage-pick --db /tmp/wh-stage-full.db --order-id o$i --dock S -
  > agent declared the task complete
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('service.py')
s = p.read_text()
old = '''            if staged["status"] != "prepared":
                raise StateError("pick is not prepared")

            active_rows = active_slot_rows(
                conn, staged["dock"], staged["hour"]
      
  > $ rm -f /tmp/wh-final.db* && python3 cli.py init --db /tmp/wh-final.db && python3 cli.py plan-wave --db /tmp/wh-final.db --request f1:A:1:F:1:f1:h --request f2:A:1:F:1:f2:h --request f3:A:1:F:1:f3:h --request f4:A:1:F:1:f4:h && python3 cli.py commit-pick --db /tmp/wh-final.db --pick-id f1 --booking-id
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: All fixes and final invariant checks have passed. The service now enforces dock-hour capacity atomically, handles concurrent planning and staging safely, preserves prepared/booking accounting, and guarantees one-time inventory reservation and one-time pick staging under retries and crashes.
Plan: No further changes are needed.

## Cost

$4.2391 recorded across 11 jobs.

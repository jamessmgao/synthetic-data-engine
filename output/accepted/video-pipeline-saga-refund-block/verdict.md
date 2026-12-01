# Verdict: aws-w7-l3-new-b-t01

**ACCEPTED: v1 passed 2/5 valid rollouts (band 1–3)**

## Spec

```json
{
  "dial": 3,
  "difficulty": {
    "dial": 3,
    "form": "behavior_preserving"
  },
  "domain": "video_pipeline",
  "domain_label": "video transcoding pipeline",
  "environment": "Python service",
  "family": "cross_component_stateful",
  "mechanism": "saga_timeout_double_compensation",
  "mechanism_note": "a step times out after succeeding; the orchestrator compensates and recovery replay compensates again; a per-order idempotency key blocks legitimate partial refunds",
  "shape": "fix",
  "taxonomy": {
    "core_capability": "saga timeout double compensation",
    "domain": "video_pipeline",
    "environment": "Python service",
    "failure_mode": "saga timeout double compensation",
    "skill_interaction": "multiple interacting constraints",
    "task_type": "Debugging"
  },
  "verification": "integration"
}
```

## Versions

| v | origin | operator | mutations | world | bundle | gates | runs |
|---|---|---|---|---|---|---|---|
| 1 | initial | - | - | `8e656dd98394` (OK) | `ac3a238caf9b` | OK (wrong_fix ✓, leak ✓) | ✗✓✓✗✗ |

## Rollouts

| job | outcome | reward | error | cost | trace |
|---|---|---|---|---|---|
| aws-w7-l3-new-b-t01-v1-rollout1-r0 | VALID_FAIL | 0.0 |  | $0.0097 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-b-t01-v1-rollout1-r0/ |
| aws-w7-l3-new-b-t01-v1-rollout2-r0 | VALID_PASS | 1.0 |  | $0.0172 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-b-t01-v1-rollout2-r0/ |
| aws-w7-l3-new-b-t01-v1-rollout3-r0 | VALID_PASS | 1.0 |  | $0.0288 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-b-t01-v1-rollout3-r0/ |
| aws-w7-l3-new-b-t01-v1-rollout4-r0 | VALID_FAIL | 0.0 |  | $0.0158 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-b-t01-v1-rollout4-r0/ |
| aws-w7-l3-new-b-t01-v1-rollout5-r0 | VALID_FAIL | 0.0 |  | $0.0168 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w7-l3-new-b-t01-v1-rollout5-r0/ |

## Why runs failed

### aws-w7-l3-new-b-t01-v1-rollout1-r0
- attribution: model
- failing tests: test_outputs.py::test_invariant_2_credit_not_blocked, test_outputs.py::test_credit_on_any_state
- explanation: The failure should be attributed to the model, not the task.

**What the tests demand matches the instruction.** The task explicitly states: "Once fixed, a credit refund after compensation must succeed and be added to the refunded total... and no refund request identifier may credit its amount more than once" (Task instruction). The failing verifier assertions check exactly this: credit after compensation should succeed and the refunded total should match expectations [E1][E2][E3][E4], and a credit operation on the current state should succeed [E8][E9][E10]. There is no evidence the tests check anything the instruction never asked for, nor that the instruction is ambiguous or contradictory here — the instruction itself directly states the required behavior.

**The failure is a real behavioral bug.** The verifier shows the implementation returns `{'ok': False, 'duplicate': True}` for a credit that should succeed: "Seed 0: second credit should succeed: {'ok': False, 'duplicate': True}" [E5], and `{'duplicate': True, 'ok': False}` for another credit assertion [E11][E13]. In other words, the model's code is incorrectly treating a legitimate credit-after-compensation as a duplicate, which is precisely the defect the task asked to fix.

**The agent's own verification did not cover the failing scenario.** The agent explored the code [E14][E15][E16][E17], applied a targeted string-replacement patch to `orchestrator.py` changing the `credit` signature and refund-key logic [E18], and ran a single hand-rolled end-to-end scenario with its own seeds/orders [E19]. The agent then declared completion twice [E20][E21] based on that one manual scenario, claiming "a subsequent credit added 50, a duplicate credit was rejected" [E22]. But the verifier's tests — which use their own seeds and sequences [E3][E5] — show the model's dedup logic still blocks credits that follow compensation [E5][E13]. The agent's manual test differed from the tested scenario (e.g., a *second* credit after compensation, per [E5]), so the agent validated the wrong case and declared success prematurely.

**No environmental failure is evidenced.** There is no evidence of a broken environment, missing spec dependencies, or contradictory test expectations — the only recorded failures are assertion failures in the verifier caused by the implementation's own `ok: False, duplicate: True` responses [E5][E13].

Therefore the evidence supports attribution to the model: the code it shipped incorrectly blocks credit refunds after compensation, contrary to both the instruction and the tests.
  > FAILED test_outputs.py::test_invariant_2_credit_not_blocked - The test failed in the call phase due to an assertion error
  > assert r.get("ok")
  > assert cr.get("ok") is True, f"Seed {seed}: credit after compensation should succeed: {cr}"
  > assert bal.get("refunded_cents") == expected, f"Seed {seed}: expected {expected}, got {bal}"
  > E               AssertionError: Seed 0: second credit should succeed: {'ok': False, 'duplicate': True}
  > E               assert False is True
  > E                +  where False = <built-in method get of dict object at 0x7f3e0fe9a2c0>('ok')
  > FAILED test_outputs.py::test_credit_on_any_state - The test failed in the call phase due to an assertion error
  > assert cr1.get("ok") is True
  > assert bal.get("refunded_cents") == 100
  > E           AssertionError: assert False is True
  > E            +  where False = <built-in method get of dict object at 0x7f3e0fdf93c0>('ok')
  > E            +    where <built-in method get of dict object at 0x7f3e0fdf93c0> = {'duplicate': True, 'ok': False}.get
  > $ sed -n '105,170p' billing.py
  > $ sed -n '1,220p' orchestrator.py
  > $ cat worker.py
  > $ grep -RInE 'FAIL|CRASH|KILL|TEST|BILLING_DB|ORCHESTRATOR_DB|WORKER_DB' /app /tmp 2>/dev/null | head -200
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('orchestrator.py')
s = p.read_text()
s = s.replace(
    'def credit(order_id, amount_cents, now):\n    conn = connect()\n',
    'def credit(order_id, amount_cents, now, key=None):\n    conn = connect()\n',
)
s = s.replace(
    '    refund_key = f"re
  > $ rm -rf /tmp/saga-fix-test && mkdir -p /tmp/saga-fix-test && export BILLING_DB=/tmp/saga-fix-test/billing.db WORKER_DB=/tmp/saga-fix-test/worker.db ORCHESTRATOR_DB=/tmp/saga-fix-test/orchestrator.db && python3 orchestrator.py init && python3 orchestrator.py submit --order o1 --amount 300 --now 1 && p
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Confirmed. The implementation compiles and the end-to-end workflow passed: compensation refunded 100 of 300, replay did not duplicate it, a subsequent credit added 50, a duplicate credit was rejected, and the final refunded total was 150. Stable identifiers and SQLite’s atomic ledger/balance transaction preserve correctness across retries, process crashes, and restarts.
Plan: Submit the verified solution for grading.

### aws-w7-l3-new-b-t01-v1-rollout4-r0
- attribution: model
- failing tests: test_outputs.py::test_invariant_2_credit_not_blocked, test_outputs.py::test_credit_on_any_state
- explanation: The failures indicate an implementation bug in the agent's fix, not an unfair task.

What failed: Both verifier tests failed because a credit refund was rejected as a duplicate. In test_invariant_2_credit_not_blocked, the assertion that a credit after compensation should succeed failed [E1, E3], with the error message showing "Seed 0: second credit should succeed: {'ok': False, 'duplicate': True}" [E5, E6]. In test_credit_on_any_state, an identical failure pattern appears: the first credit request's ok check failed and the returned dict was {'duplicate': True, 'ok': False} [E8, E9, E11, E13], and the refunded total assertion (bal.get("refunded_cents") == 100) failed [E10].

Why this matches the instruction: The instruction explicitly requires that "a credit refund after compensation must succeed and be added to the refunded total" and that "no refund request identifier may credit its amount more than once" — i.e., idempotency is per request identifier, not per order. The tests check exactly this: a credit following compensation must succeed [E3], the refunded total must include it [E4, E10], and a second credit with a distinct identifier must not be wrongly blocked [E5, E9]. There is no evidence of ambiguity, a broken environment, or tests checking unrequested behavior.

Why it is a model fault: The agent's own debugging output shows the credit ledger entry was keyed only by order — "key": "credit:order1" [E19] — rather than by a per-request identifier. A key derived solely from the order means any second credit on the same order collides and is treated as a duplicate, which is precisely what the verifier observed [E5, E13]. The agent's local validation exercised only a single credit scenario [E18, E19]; there is no evidence the agent ever tested a second, distinct credit request, yet the final message claims "repeated credits are duplicate-safe" [E22] — a claim unsupported by the shown runs. The code compiled [E15] and the agent's one-credit happy path worked locally (refunded total 383 [E19]), but the agent declared the task complete [E20, E21] without verifying the per-identifier idempotency semantics the instruction required.

Therefore the attribution is model: the fix implemented order-level idempotency instead of the required request-identifier-level idempotency, causing legitimate subsequent credits to be rejected as duplicates.
  > FAILED test_outputs.py::test_invariant_2_credit_not_blocked - The test failed in the call phase due to an assertion error
  > assert r.get("ok")
  > assert cr.get("ok") is True, f"Seed {seed}: credit after compensation should succeed: {cr}"
  > assert bal.get("refunded_cents") == expected, f"Seed {seed}: expected {expected}, got {bal}"
  > E               AssertionError: Seed 0: second credit should succeed: {'ok': False, 'duplicate': True}
  > E               assert False is True
  > E                +  where False = <built-in method get of dict object at 0x7fef22c75800>('ok')
  > FAILED test_outputs.py::test_credit_on_any_state - The test failed in the call phase due to an assertion error
  > assert cr1.get("ok") is True
  > assert bal.get("refunded_cents") == 100
  > E           AssertionError: assert False is True
  > E            +  where False = <built-in method get of dict object at 0x7fef226e7c00>('ok')
  > E            +    where <built-in method get of dict object at 0x7fef226e7c00> = {'duplicate': True, 'ok': False}.get
  > $ sed -n '44,150p' billing.py
  > $ python3 -m py_compile billing.py orchestrator.py worker.py
  > $ export ORCHESTRATOR_DB=/tmp/current-orchestrator.db BILLING_DB=/tmp/current-billing.db WORKER_DB=/tmp/current-worker.db; rm -f /tmp/current-*.db*; python3 orchestrator.py init; python3 orchestrator.py submit --order order1 --amount 1000; python3 orchestrator.py begin --order order1 --now 10; python3
→ r1", "charged_cents": 1000, "refunded_cents": 333}, "worker": {"order_id": "order1", "state": "completed", "preset": "720p", "size_bytes": 1
250, "completed_at": 10}}
{"order_id": "order1", "charged_cents": 1000, "refunded_cents": 333}
[{"entry_id": 1, "order_id": "order1", "op": "charge", "amount_cents": 1000, "key": "charge:order1", "occurred_at": 0}, {"entry_id": 2, "order_id": "order1", "o
p": "refund", "amount_cents": 333, "key": "refund:order1", "occurred_at": 20}]
agent@691a3f5fb946:/app$
  > $ python3 - <<'PY'
from pathlib import Path
path = Path('orchestrator.py')
text = path.read_text()
old = '''def credit(order_id, amount_cents, now):
    conn = connect()
    row = _order(conn, order_id)
    if row is None:
        conn.close()
        return {"ok": False, "error": "unknown_order"}
   
  > $ export ORCHESTRATOR_DB=/tmp/fixed-orchestrator.db BILLING_DB=/tmp/fixed-billing.db WORKER_DB=/tmp/fixed-worker.db; rm -f /tmp/fixed-*.db*; python3 orchestrator.py init; python3 orchestrator.py submit --order order1 --amount 1000; python3 orchestrator.py begin --order order1 --now 10; python3 orchest
  > $ 
→ 720p", "size_bytes": 1
250, "completed_at": 10}}
{"order_id": "order1", "charged_cents": 1000, "refunded_cents": 383}
[{"entry_id": 1, "order_id": "order1", "op": "charge", "amount_cents": 1000, "key": "charge:order1", "occurred_at": 0}, {"entry_id": 2, "order_id": "order1", "o
p": "refund", "amount_cents": 333, "key": "refund:order1", "occurred_at": 20}, {"entry_id": 3, "order_id": "order1", "op": "refund", "amount_cents": 50, "key":
"credit:order1", "occurred_at": 40}]
agent@691a3f5fb946:/app$
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Confirmed. The end-to-end results validate every required behavior: post-compensation credit succeeds and increases the refunded total to 383 cents, repeated credits are duplicate-safe, compensation replay does not change the total, and each refund request identifier credits only once. The implementation also compiles successfully.
Plan: No further action is required.

### aws-w7-l3-new-b-t01-v1-rollout5-r0
- attribution: model
- failing tests: test_outputs.py::test_counterexample, test_outputs.py::test_invariant_2_credit_not_blocked, test_outputs.py::test_invariant_3_replay_idempotent, test_outputs.py::test_basic_workflow, test_outputs.py::test_credit_on_any_state
- explanation: See reasoning above.
  > FAILED test_outputs.py::test_counterexample - The test failed in the call phase due to an assertion error
  > assert r.get("ok"), f"submit failed: {r}"
  > assert r.get("ok"), f"begin failed: {r}"
  > assert r.get("ok"), f"expire failed: {r}"
  > assert r.get("ok"), f"replay failed: {r}"
  > E           AssertionError: credit should succeed: {'ok': False, 'error': 'empty_output'}
  > E           assert False is True
  > FAILED test_outputs.py::test_invariant_2_credit_not_blocked - The test failed in the call phase due to an assertion error
  > assert r.get("ok")
  > E               AssertionError: Seed 0: credit after compensation should succeed: {'ok': False, 'error': 'empty_output'}
  > E               assert False is True
  > E                +  where False = <built-in method get of dict object at 0x7f34b52ce840>('ok')
  > E                +    where <built-in method get of dict object at 0x7f34b52ce840> = {'error': 'empty_output', 'ok': False}.get
  > FAILED test_outputs.py::test_invariant_3_replay_idempotent - The test failed in the call phase due to an assertion error
  > assert bal.get("refunded_cents") == comp_refund, f"Seed {seed}: after expire expected {comp_refund}, got {bal}"
  > assert bal_r.get("refunded_cents") == comp_refund, f"Seed {seed}: after replay {k} expected {comp_refund}, got {bal_r}"
  > E               AssertionError: assert False is True
  > E                +  where False = <built-in method get of dict object at 0x7f34b43dd4c0>('ok')
  > E                +    where <built-in method get of dict object at 0x7f34b43dd4c0> = {'error': 'empty_output', 'ok': False}.get
  > FAILED test_outputs.py::test_basic_workflow - The test failed in the call phase due to an assertion error
  > assert r.get("ok") and r.get("state") == "reserved"
  > assert r.get("ok") and r.get("state") == "encoding"
  > assert r.get("ok") and r.get("state") == "compensated"
  > assert bal.get("charged_cents") == 900
  > assert bal.get("refunded_cents") == 300
  > E           AssertionError: assert False is True
  > FAILED test_outputs.py::test_credit_on_any_state - The test failed in the call phase due to an assertion error
  > E           AssertionError: assert False is True
  > E            +  where False = <built-in method get of dict object at 0x7f34b43fbf40>('ok')
  > E            +    where <built-in method get of dict object at 0x7f34b43fbf40> = {'error': 'empty_output', 'ok': False}.get
  > $ python orchestrator.py submit --order video-2 --amount 900 --now 1 && python orchestrator.py begin --order video-2 --now 2 && python orchestrator.py expire --order video-2 --now 10 && python orchestrator.py replay --order video-2 --now 11 && python orchestrator.py credit --order video-2 --amount 500
  > $ echo BEFORE_RETRY; python billing.py balance --order video-2; python billing.py ledger --order video-2; python orchestrator.py credit --order video-2 --amount 500 --key credit:video-2:retry-a --now 13; echo AFTER_RETRY; python billing.py balance --order video-2
  > $ echo BEFORE_REPLAY; python billing.py balance --order video-2; python orchestrator.py replay --order video-2 --now 14; echo AFTER_REPLAY; python billing.py balance --order video-2; python orchestrator.py show --order video-2
  > $ python -m py_compile billing.py worker.py orchestrator.py
  > $ rm -f /tmp/billing-final.db* /tmp/worker-final.db* /tmp/orch-final.db*; export BILLING_DB=/tmp/billing-final.db WORKER_DB=/tmp/worker-final.db ORCHESTRATOR_DB=/tmp/orch-final.db; python billing.py init >/dev/null; python worker.py init >/dev/null; python orchestrator.py init >/dev/null; python orche
  > $ for n in 1 2 3 4; do python orchestrator.py credit --order video-3 --amount 200 --key credit-b --now 13 & done; wait; python billing.py balance --order video-3; python billing.py ledger --order video-3
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: The fix has been validated: compensation replay remains idempotent, post-compensation credits use caller-provided request identifiers, retries are rejected, concurrent retries credit only once, and totals persist across separate process invocations. All Python files compile successfully.
Plan: No further changes are needed.

## Cost

$1.5236 recorded across 10 jobs.

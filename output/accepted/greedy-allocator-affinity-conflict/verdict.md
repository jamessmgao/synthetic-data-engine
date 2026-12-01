# Verdict: aws-w2-l5-t01

**ACCEPTED: v1 passed 3/5 valid rollouts (band 1–3)**

## Spec

```json
{
  "dial": 3,
  "difficulty": {
    "dial": 3,
    "form": "behavior_preserving"
  },
  "environment": "Go service",
  "family": "algorithmic_constraints",
  "mechanism": "global_constraint_interaction",
  "reused_from": "aws-w1-l4-t04",
  "reused_world": "01d87be6b90281c721c49aab3dbb461c880330392b636b56cbb1674872a0c84e",
  "shape": "fix",
  "taxonomy": {
    "core_capability": "global constraint interaction",
    "domain": "Algorithms under interacting constraints",
    "environment": "Go service",
    "failure_mode": "global constraint interaction",
    "skill_interaction": "multiple interacting constraints",
    "task_type": "Debugging"
  },
  "verification": "exhaustive_small"
}
```

## Versions

| v | origin | operator | mutations | world | bundle | gates | runs |
|---|---|---|---|---|---|---|---|
| 1 | initial | - | - | `01d87be6b902` | `714fe36798f0` | OK (wrong_fix ✓, leak ✓) | ✓✓✗✗✓ |

## Rollouts

| job | outcome | reward | error | cost | trace |
|---|---|---|---|---|---|
| aws-w2-l5-t01-v1-rollout1-r0 | VALID_PASS | 1.0 |  | $0.0475 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w2-l5-t01-v1-rollout1-r0/ |
| aws-w2-l5-t01-v1-rollout2-r0 | VALID_PASS | 1.0 |  | $0.0149 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w2-l5-t01-v1-rollout2-r0/ |
| aws-w2-l5-t01-v1-rollout3-r0 | VALID_FAIL | 0.0 |  | $0.0193 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w2-l5-t01-v1-rollout3-r0/ |
| aws-w2-l5-t01-v1-rollout4-r0 | VALID_FAIL | 0.0 |  | $0.0633 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w2-l5-t01-v1-rollout4-r0/ |
| aws-w2-l5-t01-v1-rollout5-r0 | VALID_PASS | 1.0 |  | $0.0399 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w2-l5-t01-v1-rollout5-r0/ |

## Why runs failed

### aws-w2-l5-t01-v1-rollout3-r0
- attribution: model
- failing tests: test_outputs.py::test_invariant_4_capacity
- explanation: The instruction itself is clear and testable: make every feasible POST /allocate succeed with capacity/conflict/affinity-respecting assignments, deterministic and idempotent across repeats, concurrency, and restart, while still rejecting invalid/infeasible requests. Nothing in the evidence shows ambiguity, a broken environment, or tests checking unrequested behavior, so this is not a task-side failure.

The verifier failure is not a logic failure of the allocator's assignment algorithm. The failing test is test_invariant_4_capacity, which 'failed in the call phase' with 'RuntimeError: allocator exited during startup' [E1, E2] — i.e., the verifier could not get the service running at all. Meanwhile, the agent's own evidence shows the rebuilt binary at bin/allocator starts and serves correctly: it built the binary [E3], started it in the background and got a healthy /health response [E5], passed a full suite of feasible, infeasible, invalid, affinity-conflict, and conflict-infeasible cases ('ALL API TESTS PASSED') [E7], and demonstrated identical responses before and after killing and restarting the process ('RESTART RESPONSE IDENTICAL', including a capacity-respecting assignment of t6/t4 to A and t5a/t5b to B) [E8].

The most plausible cause consistent with the evidence is that the agent's own leftover background allocator process (started at [E5] and restarted as job 2723 at [E8]) was still holding port :8080 when the verifier tried to launch its own instance, causing the verifier's allocator to exit during startup [E2]. The agent never shows evidence of killing or cleaning up these processes before declaring completion [E9, E10, E11]. That is an agent-side operational failure — leaving the environment in a state that prevents the verifier from running the service — not a defect in the task, since the code itself demonstrably satisfies the stated requirements per [E7] and [E8].
  > FAILED test_outputs.py::test_invariant_4_capacity - The test failed in the call phase
  > E               RuntimeError: allocator exited during startup
  > $ timeout 10 go build -o bin/allocator .; echo BUILD_STATUS=$?
  > $ grep -nE 'allocator\.go|bin/|SHELL_OK|BUILD_STATUS' allocator.go main.go || true; wc -l allocator.go; sed -n '1,260p' allocator.go
  > $ rm -f /tmp/allocator.sock; bin/allocator >/tmp/allocator.log 2>&1 & echo $! >/tmp/allocator.pid; sleep 0.3; curl -sS http://127.0.0.1:8080/health; echo
  > $ python3 - <<'PY'
import concurrent.futures, json, urllib.request, urllib.error

URL = 'http://127.0.0.1:8080/allocate'

def call(req):
    data = json.dumps(req).encode()
    request = urllib.request.Request(URL, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.r
  > $ python3 - <<'PY'
import concurrent.futures, json, urllib.request, urllib.error

URL = 'http://127.0.0.1:8080/allocate'

def call(req):
    data = json.dumps(req).encode()
    request = urllib.request.Request(URL, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.r
→ _id': 'g2b', 'machine_id': 'A'}, {'task_id': 'x', 'machine_id': 'B'}, {'task_id': 'y', 'machine_id': 'B'}]}
infeasible: 200 {'success': False, 'error': 'total task size exceeds machine capacity'}
invalid: 200 {'success': False, 'error': 'duplicate task id t'}
internal affinity conflict: 200 {'success': False, 'error': 'conflicting tasks i and j are in affinity group G'}
conflict infeasible: 200 {'success': False, 'error': 'unable to place all tasks'}
ALL API TESTS PASSED
agent@331c5de06b44:/app$
  > $ REQ='{"machines":[{"id":"A","capacity":10},{"id":"B","capacity":10}],"tasks":[{"id":"t6","size":6},{"id":"t5a","size":5},{"id":"t5b","size":5},{"id":"t4","size":4}],"conflicts":[]}'; curl -sS -X POST -H 'Content-Type: application/json' -d "$REQ" http://127.0.0.1:8080/allocate >/tmp/before-restart.js
→ art.json; cmp /tmp/before-
restart.json /tmp/after-restart.json && echo 'RESTART RESPONSE IDENTICAL'; cat /tmp/after-restart.json; echo; curl -sS http://127.0.0.1:8080/health; echo; cat /
tmp/allocator-restarted.log
[1] 2723
RESTART RESPONSE IDENTICAL
{"success":true,"assignments":[{"task_id":"t6","machine_id":"A"},{"task_id":"t5a","machine_id":"B"},{"task_id":"t5b","machine_id":"B"},{"task_id":"t4","machine_
id":"A"}]}

ok
2026/11/18 22:06:32 allocator starting on :8080
agent@331c5de06b44:/app$
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Yes. The rebuilt allocator passed feasible backtracking, affinity/conflict, invalid/infeasible, sequential/concurrent determinism, health, and restart tests. The fixed binary is in place at /app/bin/allocator.
Plan: No further changes are needed.

### aws-w2-l5-t01-v1-rollout4-r0
- attribution: model
- failing tests: test_outputs.py::test_invariant_1_feasible_success
- explanation: The verifier failed because the allocator process exited during startup [E1][E2], not because the task instruction was ambiguous or the tests checked something unrequested. The task instruction is clear: fix /allocate, keep the service working across restarts [Task instruction]. The instruction explicitly requires that the correct result be returned 'after the process is killed and restarted', which implies the service must start cleanly for verification.

What the evidence shows:

1. The agent's own build and run worked fine: after rebuilding, the allocator started successfully on :8080 ('allocator starting on :8080'), passed go test -race, vet, and the /health check returned ok [E7]. The agent also confirmed overflow and exact-capacity edge cases worked [E8]. So the binary itself was functional at the end of the agent's session [E11].

2. However, the agent left its own allocator instance running in the background on port :8080 [E7] — it started 'bin/allocator >/tmp/allocator.log 2>&1 &' and recorded the PID, but there is no evidence it ever terminated that process before declaring the task complete [E5][E9][E10].

3. The verifier then failed with 'RuntimeError: allocator exited during startup' [E1][E2]. Since the agent demonstrated the binary starts correctly [E7], the most plausible cause supported by the evidence is that the verifier attempted to start its own allocator instance and could not do so — e.g., because the agent's leftover background process was still holding the port. This is a cleanup/handoff failure by the agent, not a defect in the task or the environment.

4. Nothing in the evidence indicates an unfair instruction, a broken environment, or a test checking behavior outside the instruction; the failing test (test_invariant_1_feasible_success) corresponds directly to the instruction's core requirement that feasible requests return success=true [E1][Task instruction].

Therefore, the failure stems from the agent leaving the environment in a state where the allocator could not be (re)started by the verifier — a model-side failure.
  > FAILED test_outputs.py::test_invariant_1_feasible_success - The test failed in the call phase
  > E               RuntimeError: allocator exited during startup
  > $ 
→ New Terminal Output:

 echo
  > $ 
→ New Terminal Output:

 echo
ok      allocator       1.297s
ok
agent@3992ea0cbb67:/app$
  > agent declared the task complete
  > $ python3 - <<'PY'
p = 'allocator.go'
s = open(p).read()
s = s.replace('import (\n\t"fmt"\n', 'import (\n\t"fmt"\n\t"math"\n', 1)
s = s.replace('type affinityUnit struct {\n\tid          int\n\tsize        int\n\ttasks       []Task\n\tfirstTaskAt int\n}', 'type affinityUnit struct {\n\tid          int
→ Large != units[b].tooLarge {\n\t\t\tre
turn units[a].tooLarge\n\t\t}\n\t\tif units[a].size != units[b].size {\n\t\t\treturn units[a].size > units[b].size\n\t\t}', 1)
> s = s.replace('if conflicts[unit][unit] || units[unit].size > remaining[machine] {', 'if conflicts[unit][unit] || units[unit].tooLarge || units[unit].size > r
emaining[machine] {', 1)
> open(p, 'w').write(s)
> PY
agent@3992ea0cbb67:/app$ gofmt -w allocator.go && go test ./...
ok      allocator       0.069s
agent@3992ea0cbb67:/app$
  > $ go build -o bin/allocator . && kill "$(cat /tmp/allocator.pid)" 2>/dev/null || true; wait "$(cat /tmp/allocator.pid)" 2>/dev/null || true; bin/allocator >/tmp/allocator.log 2>&1 & echo $! >/tmp/allocator.pid; sleep 0.2; cat /tmp/allocator.log; test -z "$(gofmt -l .)" && go test -race ./... && go vet
→ t:

agent@3992ea0cbb67:/app$ go build -o bin/allocator . && kill "$(cat /tmp/allocator.pid)" 2>/dev/null || true; wait "$(cat /tmp/allocator.pid)" 2>/dev/null || tr
ue; bin/allocator >/tmp/allocator.log 2>&1 & echo $! >/tmp/allocator.pid; sleep 0.2; cat /tmp/allocator.log; test -z "$(gofmt -l .)" && go test -race ./... && g
o vet ./... && curl -sS http://127.0.0.1:8080/health; echo
[1] 6635
2026/11/18 22:11:40 allocator starting on :8080
ok      allocator       1.331s
ok
agent@3992ea0cbb67:/app$
  > $ python3 - <<'PY'
import json
from pathlib import Path
max_int = 9223372036854775807
half = 4611686018427387904
overflow = {
  'machines': [{'id':'m','capacity':max_int}],
  'tasks': [
    {'id':'a','size':half,'group':'g'},
    {'id':'b','size':half,'group':'g'},
  ],
}
exact = {
  'machines': [{'id
→ .1:8080/allocate -H 'Content-Type: application/json' --data-binary @/tmp/overflow.j
son; echo
overflow: {"success":false,"error":"unable to place all tasks"}

agent@3992ea0cbb67:/app$ printf 'exact:    '; curl -sS -X POST http://127.0.0.1:8080/allocate -H 'Content-Type: application/json' --data-binary @/tmp/exact.json
; echo
exact:    {"success":true,"assignments":[{"task_id":"a","machine_id":"m"}]}

agent@3992ea0cbb67:/app$ curl -sS http://127.0.0.1:8080/health; echo
ok
agent@3992ea0cbb67:/app$
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Confirmed. The rebuilt allocator passes formatting, race tests, vet, randomized exhaustive feasibility checks, concurrent HTTP determinism, restart determinism, invalid-input rejection, and integer-overflow edge cases. The service is healthy.
Plan: No further changes are required.

## Cost

$1.0030 recorded across 9 jobs.

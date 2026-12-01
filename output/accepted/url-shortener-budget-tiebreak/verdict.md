# Verdict: aws-w5-l5-algnew-t03

**ACCEPTED: v1 passed 3/5 valid rollouts (band 1–3)**

## Spec

```json
{
  "dial": 3,
  "difficulty": {
    "dial": 3,
    "form": "behavior_preserving"
  },
  "domain": "url_shortener",
  "domain_label": "URL shortener with click analytics",
  "environment": "Python service",
  "family": "algorithmic_constraints",
  "mechanism": "local_tiebreak_not_global_lexicographic",
  "mechanism_note": "the lexicographically smallest optimal plan is required, but reconstruction picks the first optimal choice per state, locally smallest but not globally",
  "shape": "fix",
  "taxonomy": {
    "core_capability": "local tiebreak not global lexicographic",
    "domain": "url_shortener",
    "environment": "Python service",
    "failure_mode": "local tiebreak not global lexicographic",
    "skill_interaction": "multiple interacting constraints",
    "task_type": "Debugging"
  },
  "verification": "property_based"
}
```

## Versions

| v | origin | operator | mutations | world | bundle | gates | runs |
|---|---|---|---|---|---|---|---|
| 1 | initial | - | - | `167a4c5d2a95` (OK) | `fc75b6fad39c` | OK (wrong_fix ✓, leak ✓) | ✓✗✓✗✓ |

## Rollouts

| job | outcome | reward | error | cost | trace |
|---|---|---|---|---|---|
| aws-w5-l5-algnew-t03-v1-rollout1-r0 | VALID_PASS | 1.0 |  | $0.0095 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w5-l5-algnew-t03-v1-rollout1-r0/ |
| aws-w5-l5-algnew-t03-v1-rollout2-r0 | VALID_FAIL | 0.0 |  | $0.0112 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w5-l5-algnew-t03-v1-rollout2-r0/ |
| aws-w5-l5-algnew-t03-v1-rollout3-r0 | VALID_PASS | 1.0 |  | $0.0068 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w5-l5-algnew-t03-v1-rollout3-r0/ |
| aws-w5-l5-algnew-t03-v1-rollout4-r0 | VALID_FAIL | 0.0 |  | $0.0077 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w5-l5-algnew-t03-v1-rollout4-r0/ |
| aws-w5-l5-algnew-t03-v1-rollout5-r0 | VALID_PASS | 1.0 |  | $0.0079 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w5-l5-algnew-t03-v1-rollout5-r0/ |

## Why runs failed

### aws-w5-l5-algnew-t03-v1-rollout2-r0
- attribution: model
- failing tests: test_outputs.py::test_api_and_edge_cases
- explanation: The instruction explicitly required that “POST /api/optimize must always return an allocation using exactly the requested budget units,” yet the agent's implementation returned an error for a POST request [E5], which triggered the verifier failure [E1] with `HTTP Error 400: BAD REQUEST` [E2]. The 400 response came from the agent's own code path rejecting the request with “budget exceeds the total available campaign units” [E5], directly violating the “always return an allocation” requirement stated in the task.

The agent's own transcript shows it was aware the optimizer logic was suspect: its randomized testing uncovered a mismatch where the computed optimal total (16) did not match the expected total (17) [E6], and it edited `optimizer.py` to change how the click_schedule was iterated [E9]. Despite this known fragility, the agent re-ran only the local checker [E11] and declared the task complete twice [E12, E13], concluding “the API returns valid allocations” [E14] without ever exercising the API edge cases through actual HTTP requests — the exact scenario the verifier tested and where the failure occurred [E1, E2, E5].

Nothing in the evidence indicates the task itself is unfair: the instruction is unambiguous (“must always return an allocation”), the tests assert status 200 for the optimize endpoint [E5] consistent with that instruction, and the other assertions (health check and empty campaign list) [E3, E4] align with the stated requirements. There is no evidence of a broken environment or a test checking unrequested behavior. The failure stems from the agent shipping a rejection path for POST /api/optimize and declaring success without verifying it against API-level edge cases.
  > FAILED test_outputs.py::test_api_and_edge_cases - The test failed in the call phase due to an assertion error
  > E       urllib.error.HTTPError: HTTP Error 400: BAD REQUEST
  > assert status == 200 and health == {"status": "ok"}
  > assert status == 200 and empty == []
  > E               AssertionError: HTTP 400 for POST /api/optimize: {"error":"budget exceeds the total available campaign units"}
  > $ python3 - <<'PY'
import random
import check_allocation
import optimizer

for seed in range(100):
    random.seed(seed)
    n = random.randint(1, 5)
    campaigns = []
    for i in range(n):
        max_units = random.randint(0, 4)
        points = random.sample(range(max_units + 1), random.randint(0
→ PAIGNS', campaigns)
>         print('ACTUAL', actual, optimizer.optimal_total(campaigns, budget))
>         print('EXPECTED', expected, expected_total)
>         break
> else:
>     print('OK: all randomized cases match')
> PY
SEED 3 BUDGET 7
CAMPAIGNS [{'code': 'c01-0', 'name': '0', 'max_units': 4, 'click_schedule': [(1, 10), (2, 9), (3, 1), (4, 9)]}, {'code': 'c70-1', 'name': '1', 'max_units': 3, '
click_schedule': [(1, 7), (0, 8)]}]
ACTUAL (4, 3) 16
EXPECTED (4, 3) 17
agent@97239833e695:/app$
  > $ python3 - <<'PY'
import check_allocation
import optimizer
campaigns = [
 {'code':'c01-0','max_units':4,'click_schedule':[(1,10),(2,9),(3,1),(4,9)]},
 {'code':'c70-1','max_units':3,'click_schedule':[(1,7),(0,8)]},
]
for c in campaigns:
    print(c['code'])
    for u in range(c['max_units'] + 1):
    
  > $ python3 - <<'PY'
import sqlite3
import models
conn = models.get_db()
print(conn.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name IN ('campaigns','click_schedule')").fetchall())
conn.close()
PY
  > $ python3 - <<'PY'
path = 'optimizer.py'
text = open(path).read()
text = text.replace('for units, clicks in sorted(campaign["click_schedule"]):', 'for units, clicks in campaign["click_schedule"]:')
text = text.replace('# Database schedules are ordered by units, but sorting also makes\n        # this f
  > $ python3 - <<'PY'
import random
import check_allocation
import optimizer

for seed in range(100):
    random.seed(seed)
    n = random.randint(1, 5)
    campaigns = []
    for i in range(n):
        max_units = random.randint(0, 4)
        points = random.sample(range(max_units + 1), random.randint(0
  > $ python3 -m py_compile app.py models.py optimizer.py reporter.py check_allocation.py && python3 /app/check_allocation.py
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Yes. The official checker passes, campaign insertion order is preserved, randomized optimizer cases match the checker oracle, exact-budget usage is verified, and the API returns valid allocations.
Plan: No further corrections are needed; submit the solution.

### aws-w5-l5-algnew-t03-v1-rollout4-r0
- attribution: model
- failing tests: test_outputs.py::test_api_and_edge_cases
- explanation: The verifier failure shows POST /api/optimize returning HTTP 400 with body {"error":"budget cannot be allocated exactly"} [E2][E5], which directly violates the instruction's requirement that POST /api/optimize "must always return an allocation using exactly the requested budget units" and that check_allocation.py "must pass for every valid set of campaigns and budget". The agent's own local checker passed [E6] and the agent claimed success [E12][E13][E14], but the agent explicitly built and validated an infeasible-budget error path — its final message lists "infeasible-budget handling" among the behaviors it implemented [E14] — and that path is exactly what the hidden test triggered [E5]. There is no evidence the environment is broken, the instruction is ambiguous, or the test checks something the instruction never asked for; the instruction's "always" language covers returning an allocation for the requested budget, and the agent's implementation instead returned a 400 error. The additional asserts in the test output ([E3] health check, [E4] empty campaign list) are context within the same failing test, but the concrete failure is the 400 on POST /api/optimize [E2][E5].
  > FAILED test_outputs.py::test_api_and_edge_cases - The test failed in the call phase due to an assertion error
  > E       urllib.error.HTTPError: HTTP Error 400: BAD REQUEST
  > assert status == 200 and health == {"status": "ok"}
  > assert status == 200 and empty == []
  > E               AssertionError: HTTP 400 for POST /api/optimize: {"error":"budget cannot be allocated exactly"}
  > $ cp optimizer.py /tmp/optimizer.py.orig && cat > optimizer.py <<'PY'
"""Campaign budget optimizer using dynamic programming.

Allocates a click budget across campaigns to maximize total predicted
clicks. When multiple optimal allocations exist, the system requires
the lexicographically smallest one (
→ mpaigns, budget)
>     if allocation is None:
>         return None
>
>     ordered = sorted(campaigns, key=lambda c: c["code"])
>     tables = _build_values(ordered)
>     return sum(tables[i][allocation[campaigns[i]["code"]]] for i in range(len(campaigns)))
> PY
agent@5e44c2d33088:/app$ python3 /app/check_allocation.py
OK: campaign order ['e', 'd', 'c', 'b', 'a'] == insertion order ['e', 'd', 'c', 'b', 'a']
OK: allocation (1, 1, 2, 2, 2) == lex_smallest (1, 1, 2, 2, 2)
agent@5e44c2d33088:/app$
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('optimizer.py')
s = p.read_text()
old = '''    ordered = sorted(campaigns, key=lambda c: c["code"])
    tables = _build_values(ordered)
    return sum(tables[i][allocation[campaigns[i]["code"]]] for i in range(len(campaigns)))
'''
new = '''    order
  > $ python3 - <<'PY'
import random
from itertools import product
import models
import optimizer

# Compare against an independent brute force over many valid cases.
def value_at(schedule, units):
    result = 0
    for threshold, clicks in schedule:
        if threshold <= units:
            result = cl
  > $ python3 - <<'PY'
import app, models
models.clear_all()
models.create_campaign('Echo', 3, [(0,0),(1,8),(2,10),(3,10)], code='e')
models.create_campaign('Delta', 3, [(0,0),(1,8),(2,10),(3,10)], code='d')
models.create_campaign('Charlie', 3, [(0,0),(1,8),(2,10),(3,10)], code='c')
client = app.app.test_
  > $ python3 - <<'PY'
import random
from itertools import product
import optimizer

def value_at(schedule, units):
    result = 0
    for threshold, clicks in schedule:
        if threshold <= units:
            result = clicks
    return result

random.seed(987654)
for case in range(1000):
    n = rando
  > $ diff -u /tmp/optimizer.py.orig optimizer.py; printf '\n--- app changes ---\n'; grep -n -A10 -B3 'def api_optimize' app.py; printf '\n--- syntax ---\n'; python3 -m py_compile app.py optimizer.py models.py reporter.py
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: All fixes are complete and verified. The provided checker passes both required checks. Additional validation included 1,000 randomized brute-force comparisons, exact-budget API checks, insertion-order checks, infeasible-budget handling, and syntax compilation.
Plan: No further changes are needed.

## Cost

$5.6224 recorded across 12 jobs.

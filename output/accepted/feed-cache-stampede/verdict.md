# Verdict: aws-w9-l4-perf-t01

**ACCEPTED: v1 passed 3/5 valid rollouts (band 1–3)**

## Spec

```json
{
  "dial": 3,
  "difficulty": {
    "dial": 3,
    "form": "behavior_preserving"
  },
  "domain": "recommendation_feed",
  "domain_label": "recommendation / social feed builder",
  "environment": "Python service",
  "family": "performance_resources",
  "mechanism": "stampede_on_shared_miss",
  "mechanism_note": "an expired key makes every concurrent request recompute behind a cache layer; naive single-flight shares a failed result or merges keys across tenants; guarantee: K clients each correct within N s",
  "shape": "optimize",
  "taxonomy": {
    "core_capability": "stampede on shared miss",
    "domain": "recommendation_feed",
    "environment": "Python service",
    "failure_mode": "stampede on shared miss",
    "skill_interaction": "multiple interacting constraints",
    "task_type": "Optimization"
  },
  "verification": "benchmark_with_margin"
}
```

## Versions

| v | origin | operator | mutations | world | bundle | gates | runs |
|---|---|---|---|---|---|---|---|
| 1 | initial | - | - | `d4dd8c1958d7` (OK) | `8372cf435d27` | OK (wrong_fix ✓, leak ✓) | ✓✓✗✓✗ |

## Rollouts

| job | outcome | reward | error | cost | trace |
|---|---|---|---|---|---|
| aws-w9-l4-perf-t01-v1-rollout1-r0 | VALID_PASS | 1.0 |  | $0.0101 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w9-l4-perf-t01-v1-rollout1-r0/ |
| aws-w9-l4-perf-t01-v1-rollout2-r0 | VALID_PASS | 1.0 |  | $0.0679 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w9-l4-perf-t01-v1-rollout2-r0/ |
| aws-w9-l4-perf-t01-v1-rollout3-r0 | VALID_FAIL | 0.0 |  | $0.0736 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w9-l4-perf-t01-v1-rollout3-r0/ |
| aws-w9-l4-perf-t01-v1-rollout4-r0 | VALID_PASS | 1.0 |  | $0.0326 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w9-l4-perf-t01-v1-rollout4-r0/ |
| aws-w9-l4-perf-t01-v1-rollout5-r0 | VALID_FAIL | 0.0 |  | $0.0945 | s3://sde-pipeline-artifacts-284460774261/traces/aws-w9-l4-perf-t01-v1-rollout5-r0/ |

## Why runs failed

### aws-w9-l4-perf-t01-v1-rollout3-r0
- attribution: model
- failing tests: test_outputs.py::test_regression_edge_cases
- explanation: The evidence points to a model-side failure, not an unfair task.
  > FAILED test_outputs.py::test_regression_edge_cases - The test failed in the call phase due to an assertion error
  > assert len(feed) == 10, f"expected 10, got {len(feed)}"
  > assert a.score > b.score or (a.score == b.score and a.item_id <= b.item_id), f"sort violation at {i}"
  > assert feed2 == feed, "cache hit returned different result"
  > assert stats["builds"] == 1, f"expected 1 build, got {stats['builds']}"
  > assert stats["cache"]["hits"] >= 1, f"expected cache hit, got {stats['cache']['hits']}"
  > assert stats["cache"]["loads"] >= 1, f"expected loads, got {stats['cache']['loads']}"
  > $ sed -n '30,120p' feed_repository.py && sed -n '145,230p' feed_repository.py
  > $ sed -n '60,180p' feed_cache.py
  > $ sed -n '180,305p' feed_cache.py
  > $ python3 - <<'PY'
from pathlib import Path
path = Path('feed_repository.py')
text = path.read_text()
old = '''        self._populate(seed)

    def _populate(self, seed: int) -> None:
'''
new = '''        # Initialize before population so subclasses may override catalog
        # population and still
  > $ rm -rf /tmp/feed-cache-postpatch && mkdir -p /tmp/feed-cache-postpatch && python3 - <<'PY'
import json, sqlite3, time
from concurrent.futures import ThreadPoolExecutor
from feed_cache import FeedCache
from feed_repository import FeedEntry
from feed_service import FeedService

# Repository indexing r
  > $ python3 - <<'PY'
import ast
from pathlib import Path
for filename in ('feed_repository.py', 'feed_cache.py', 'feed_service.py'):
    source = Path(filename).read_text()
    ast.parse(source, filename=filename)
    print(filename, len(source.splitlines()), 'syntax PASS')
PY
find . -maxdepth 2 -type f
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: Yes. The implementation and validation are complete. Exact original feed ordering, tenant isolation, all limit semantics, concurrent single-flight behavior, multi-process sharing, durable SQLite persistence, restart recovery, and crash-retry correctness were tested successfully.
Plan: No further commands are needed.

### aws-w9-l4-perf-t01-v1-rollout5-r0
- attribution: model
- failing tests: test_outputs.py::test_regression_edge_cases
- explanation: The failure should be attributed to the model, not the task, because the instruction is coherent and internally consistent, the environment demonstrably works, and every assertion in the failing test maps to a requirement the instruction actually states or directly implies.

**The instruction is clear and unambiguous.** It states four concrete requirements: per-tenant isolation, identical feed entries and ordering for a given (tenant, user, limit), correct behavior across retries and kill/restart, and fixing unacceptably slow responses under concurrent load. Nothing in the evidence suggests these requirements contradict each other or are ambiguous.

**The environment is not broken.** The agent was able to edit files, compile all modules successfully, and run its own end-to-end smoke tests [E12][E13]. All expected source files exist with nonzero size at the end of the session [E13]. There is no evidence of a missing dependency, broken harness, or environment failure.

**The failing test does not check anything the instruction failed to ask for.** The failing test, `test_regression_edge_cases` [E1], asserts: feed length of 10 [E2], the documented sort order (score desc, item_id tiebreak) [E3], identical results on a repeated (cached) call [E4], exactly one build with a cache hit [E5][E6], and cache loads [E7]. Each of these maps to an instruction requirement: identical entries and ordering [E3][E4] matches "the feed entries and ordering must stay identical to today"; a single build with cache hits/loads [E5][E6][E7] is the direct verification of "under concurrent load, responses are unacceptably slow" combined with "requests may be retried" — caching a deterministic feed is the natural reading of that requirement, so the test is checking the asked-for behavior, not an unrequested implementation detail. Nothing in E2–E7 contradicts the instruction.

**The model's own behavior indicates the failure is on its side.** The agent declared the task complete [E14][E15] and asserted that its smoke suite "passed, covering exact output parity, tenant isolation, concurrent single-flight, restart persistence" [E16], yet the verifier's regression edge-case test failed with an assertion error [E1]. This gap between the agent's self-verification and the actual test outcome is a model-side verification failure: the agent validated against its own reproduction of expected behavior (e.g., building a reference feed via `FeedRepository(item_count=30, work_units=1)` [E8][E11]) rather than confirming its implementation satisfied the regression suite's specific edge cases, and then declared success [E14][E15] without evidence the verifier's checks would pass.

No evidence shows an ambiguous instruction, a broken environment, or a test asserting behavior outside the stated requirements, so the attribution is model.
  > FAILED test_outputs.py::test_regression_edge_cases - The test failed in the call phase due to an assertion error
  > assert len(feed) == 10, f"expected 10, got {len(feed)}"
  > assert a.score > b.score or (a.score == b.score and a.item_id <= b.item_id), f"sort violation at {i}"
  > assert feed2 == feed, "cache hit returned different result"
  > assert stats["builds"] == 1, f"expected 1 build, got {stats['builds']}"
  > assert stats["cache"]["hits"] >= 1, f"expected cache hit, got {stats['cache']['hits']}"
  > assert stats["cache"]["loads"] >= 1, f"expected loads, got {stats['cache']['loads']}"
  > $ rm -f /tmp/feed-compat-final.sqlite3 /tmp/feed-compat-final.sqlite3-wal /tmp/feed-compat-final.sqlite3-shm
python3 - <<'PY'
from feed_repository import FeedRepository
from feed_service import FeedService

expected_repo = FeedRepository(item_count=30, work_units=1)
expected = expected_repo.build_feed
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('feed_cache.py')
s = p.read_text()
s = s.replace(
'''        self._hits: int = 0
        self._loads: int = 0
        self._evaluations: int = 0
''',
'''        self._hits: int = 0
        self._loads: int = 0
        self._evaluations: int = 0
    
  > $ python3 - <<'PY'
from pathlib import Path
p = Path('feed_service.py')
s = p.read_text()
needle = '''    def clear(self) -> None:
        """Remove entries for this catalog, ignoring unavailable storage."""
'''
insert = '''    def delete(self, tenant_id: str, user_id: str, limit: int) -> None:
      
  > $ rm -f /tmp/feed-compat-final.sqlite3 /tmp/feed-compat-final.sqlite3-wal /tmp/feed-compat-final.sqlite3-shm
python3 - <<'PY'
import sqlite3
from feed_repository import FeedRepository
from feed_service import FeedService

path = '/tmp/feed-compat-final.sqlite3'
config = dict(item_count=30, work_units=
  > $ python3 -m py_compile feed_cache.py feed_repository.py feed_service.py
rm -f /tmp/feed-compat-final.sqlite3 /tmp/feed-compat-final.sqlite3-wal /tmp/feed-compat-final.sqlite3-shm .feed_cache.sqlite3 .feed_cache.sqlite3-wal .feed_cache.sqlite3-shm
find . -maxdepth 2 -type f -not -path './__pycache__/*
  > $ rm -f /tmp/feed-release-test.sqlite3 /tmp/feed-release-test.sqlite3-wal /tmp/feed-release-test.sqlite3-shm
python3 - <<'PY'
import sqlite3, time
from concurrent.futures import ThreadPoolExecutor
from feed_repository import FeedRepository
from feed_service import FeedService

path = '/tmp/feed-releas
→ p$ python3 -m py_compile feed_cache.py feed_repository.py feed_service.py
agent@b6b0cd1b527a:/app$ rm -f /tmp/feed-release-test.sqlite3 /tmp/feed-release-test.sqlite3-wal /tmp/feed-release-test.sqlite3-shm .feed_cache.sqlite3 .feed_ca
che.sqlite3-wal .feed_cache.sqlite3-shm
agent@b6b0cd1b527a:/app$ find . -maxdepth 2 -type f -not -path './__pycache__/*' -printf '%p %s bytes\n' | sort
./feed_cache.py 5389 bytes
./feed_repository.py 6772 bytes
./feed_service.py 11483 bytes
agent@b6b0cd1b527a:/app$
  > agent declared the task complete
  > agent declared the task complete
  > final message: Analysis: The final smoke suite passed, covering exact output parity, tenant isolation, concurrent single-flight, restart persistence, reset behavior, and existing validation errors. All modules compile and generated runtime artifacts were removed.
Plan: No further changes are needed.

## Cost

$2.6051 recorded across 11 jobs.

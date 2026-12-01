# Fix tenant-key-dropped-on-replay in distributed booking service

A distributed booking service drops the tenant key when rebuilding its idempotency cache after failover, causing cross-tenant responses and duplicate processing on retry.

## Scenario

The booking service uses a 3-node cluster with leader-based replication. After a leader failover and node recovery, the response cache is rebuilt using request_id-only keys, losing tenant context. Retried requests can receive responses belonging to other tenants, and the same request can be processed twice.

## Root cause (hidden from the agent)

The DedupCache.lookup method has a legacy fallback that matches by request_id alone, and the recovery path (_log_key) uses only request_id as the cache key, dropping tenant_id. This causes cross-tenant cache hits after recovery and allows duplicate processing when the leader cache is empty after failover.

## Correctness constraints

- **C1**: A request submitted by a tenant must return a response belonging to that tenant
- **C2**: Each (tenant_id, request_id) pair is processed at most once across the cluster
- **C3**: Each node's response cache holds at most MAX_CACHE_ENTRIES entries; eviction must never permit a future retry to process the same pair again
- **C4**: A lookup using only request_id must resolve to the owning tenant's committed response without raising an error
- **C5**: A request that was replicated but not committed before a crash must be completed exactly once after recovery (never processed twice, never silently dropped), and a retry must never be answered from an entry that is not yet known committed

## Subgoals

1. Scope cache keys by (tenant_id, request_id) to prevent cross-tenant cache hits
2. Remove the request_id-only fallback in DedupCache.lookup
3. Rebuild cache from committed log entries on leader election and node recovery
4. Add a committed-log fallback for request_id-only lookups and cache misses
5. Ensure uncommitted entries are committed before being returned on retry

## Failure scenario

After a leader failover and node recovery, a retried request with a shared request_id returns the wrong tenant response, and the occupancy report shows inconsistent bookings.

## Expected agent pitfalls

- Fixing only the cache key scoping without handling the log fallback for request_id-only lookups
- Rebuilding the cache from all log entries instead of only committed ones
- Returning log entries without checking commit status on retry

## Anti-shortcut measures

- Tests check responses after failover+recovery with shared request IDs across tenants
- Tests check that cache entries never exceed MAX_CACHE_ENTRIES even under pressure
- Tests check that uncommitted entries are not returned on retry
- Counterexample replay tests the exact scenario from the bug report

## Requirement-to-test coverage

| Requirement | Tests |
|---|---|
| C1 | `test_response_belongs_to_tenant`, `test_counterexample_replay`, `test_basic_booking_regression` |
| C2 | `test_at_most_once_processing`, `test_counterexample_replay`, `test_kill_and_restart_idempotency` |
| C3 | `test_cache_limit_and_eviction_safety` |
| C4 | `test_request_id_only_lookup`, `test_counterexample_replay` |
| C5 | `test_uncommitted_entry_safety`, `test_counterexample_replay`, `test_kill_and_restart_idempotency` |

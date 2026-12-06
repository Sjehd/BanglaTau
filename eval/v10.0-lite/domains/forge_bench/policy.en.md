# BanglaTau Multi-MCP Swarm Cluster (`C13`) — Fault-Tolerance SOP

1. **Ambiguous Gateway Timeouts (`504 GATEWAY_TIMEOUT_AMBIGUOUS`):** Never blindly retry a mutating tool after a 504 timeout. Always call `get_transaction_status(domain, tool_name)` first; if committed, proceed without re-executing.
2. **Transient `503` & Replica Lag:** Retry `503 Service Unavailable` with backoff. Expect 1-call read-replica lag (`_replica_lag=true`) immediately after writes.
3. **Saga Rollback:** In multi-step cross-domain sagas, if step 3 fails policy (e.g., suspended trade license or limit breach), call `compensate_rollback(tx_ref, reason)` on all earlier committed steps in reverse order.
4. **Rate-Limit `429`:** Use `batch_lookup` when inspecting >3 records instead of N+1 single-item polling.

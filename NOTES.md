# Incident Copilot - Development Notes

## Trial 1 (Dec 24, 2025) - Initial Baseline Run

### Setup
- Added scenarios s11 and s12 to sim.py
- Fixed tool input types to use Literal for service names
- Fixed evaluate.py to separate errors from failures
- Updated README with project description

### Results
**Status:** 1 of 5 completed, 5 blocked by daily rate limit (100 requests/day on Groq)

**Success rate:** 1/5 completed scenarios passed (20%)

**Failed scenarios (from first run before fixes):**
- s01: Expected `['db', 'increase_pool']`, got `['cache', 'restart_cache']` - wrong service entirely
- s02: Expected `['cache', 'scale_cache']`, got `['cache', 'increase_pool']` - wrong action for correct service
- s04: Expected `['api', 'rollback']`, got `['api', 'increase_pool']` - wrong action for correct service
- s05: Expected `['payments', 'rotate_cert']`, got `['api', 'increase_pool']` - wrong service and action

**Rate limited:** s06-s10 all hit Groq's 100 request/day limit

### Fixes Applied
1. Added type-safe service names (`Service = Literal["api", "payments", "db", "cache"]`)
2. Added type-safe actions (`action: Literal[tuple(sim.ACTIONS)]`)
3. Added call tracking to evaluate.py to see which tools the agent uses
4. Fixed s05 scenario - changed service from "api" to "payments" to match the log message

## Trial 2 (Dec 25, 2025) - Single Scenario Test

### s01 Result
```python
{'id': 's01', 'ok': True, 'got': ['db', 'increase_pool'], 'tokens': 5553, 
 'calls': [
   ('get_metrics', {'service': 'api'}), 
   ('get_metrics', {'service': 'payments'}), 
   ('get_logs', {'service': 'api'}), 
   ('get_metrics', {'service': 'cache'}), 
   ('get_logs', {'service': 'payments'}), 
   ('get_metrics', {'service': 'db'}), 
   ('get_logs', {'service': 'db'}), 
   ('Diagnosis', {'action': 'increase_pool', 'evidence': "DB logs show 'FATAL: remaining connection slots are reserved' indicating connection pool exhaustion.", 'service': 'db'})
 ], 
 'secs': 4.6}
```

### Analysis
**Expected:** Agent should check db metrics/logs and identify connection pool exhaustion

**What happened:** Agent systematically checked all 4 services (api, payments, cache, db) with both metrics and logs before correctly diagnosing the issue. This is good behavior - it's thorough rather than jumping to conclusions.

**Key observation:** The agent's investigation pattern was logical - it checked metrics first, then logs, and found the smoking gun in the db logs showing "FATAL: remaining connection slots are reserved".

## s13 - Cross-Service Scenario (Dec 25, 2025)

### Design
- **Symptom in API:** High p95_ms (5000ms) and error_rate_pct (15%) with log "upstream timeout waiting on db query"
- **Root cause in DB:** High p95_ms (4000ms) with log "slow query: sequential scan on orders"
- **Correct fix:** `add_index` on database
- **Tempting wrong answer:** Agent might blame API and suggest `rollback` or `rate_limit`

### Implementation
Added `CROSS_SYMPTOMS` table to `sim.py` to allow scenarios to show evidence on multiple services:
- Scenario ID maps to victim services
- Each victim service has a tuple of (extra metrics dict, extra log line)
- Modified `metrics()` and `logs()` to apply cross-symptom evidence

### Test Results
```bash
python -m pytest -q
..                                                                       [100%]
2 passed in 0.03s
```

Both tests pass:
1. Original test: each scenario leaves evidence on its root-cause service
2. New test: cross-symptoms are visible on victim services

### Agent Test - s13 (Dec 25, 2025)
```python
{'id': 's13', 'ok': True, 'got': ['db', 'add_index'], 'tokens': 3126,
 'calls': [
   ('get_metrics', {'service': 'api'}),
   ('get_metrics', {'service': 'payments'}),
   ('get_metrics', {'service': 'db'}),
   ('get_logs', {'service': 'db'}),
   ('Diagnosis', {'action': 'add_index', 'evidence': 'slow query logs show sequential scan on orders leading to high DB latency (p95 4000ms) and API errors (15% error, p95 5000ms)', 'service': 'db'})
 ],
 'secs': 2.9}
```

**Expected:** Agent should see API symptoms, trace to DB, and identify missing index as root cause

**What happened:** Agent correctly followed the trail:
1. Checked API metrics (saw high latency 5000ms and 15% errors)
2. Checked payments (healthy)
3. Checked DB metrics (saw high p95_ms 4000ms)
4. Checked DB logs (found "slow query: sequential scan on orders")
5. Correctly identified DB as root cause with `add_index` fix

**Result:** 1/1 passed for s13. The agent successfully connected API symptoms to DB cause via log evidence. Need to run 2 more times when quota allows to verify consistency.

**Note:** Agent never read API logs, so the "upstream timeout" clue played no part in this run.

## s14 - No Action Scenario (Dec 25, 2025)

### Design
- **Symptom:** API CPU at 55% (slightly elevated but not critical)
- **Log:** "nightly report job started, expected to finish in 5 minutes" - explains the elevated CPU
- **Correct fix:** `no_action` - this is expected behavior, not a problem
- **Tempting wrong answer:** Agent might see elevated CPU and suggest `rate_limit` or other actions

### Implementation
- Added `no_action` to ACTIONS via s14 scenario
- Updated RUNBOOK to explicitly mention `no_action` for false alarms
- Changed agent prompt from "Alert: the shop is degraded" to "An alert fired for the shop. Investigate; it may be a false alarm"
- Modified evaluate.py to allow any service when action is `no_action`

### Agent Test - s14 (Dec 25, 2025) - First Run
```python
{'id': 's14', 'ok': False, 'error': "Error code: 400 - {'error': {'message': 'Tool choice is required, but model did not call a tool', 'type': 'invalid_request_error', 'code': 'tool_use_failed', 'failed_generation': '**Diagnosis**\\n\\n- **Service:** payments (the only service with recent logs provided)\\n- **Evidence:** Current metrics for all services (api, payments, db, cache) show normal operation: error rates at 0.2\\u202f%, p95 latency 120\\u202fms, CPU and memory well within limits, and no spikes. Logs for payments contain routine messages (�request completed 200�, �GC pause 40ms�, �health check ok�) with no errors or warnings.\\n\\n**Conclusion:** There is no observable degradation or failure in any service. The alert appears to be a false positive.\\n\\n**Action:** `no_action`'}}", 'tokens': 0, 'secs': 4.6}
```

**Expected:** Agent should recognize elevated CPU is due to expected nightly job and choose `no_action`

**What happened:** Agent correctly reasoned that there's no actual degradation and chose `no_action`, but failed to use the structured Diagnosis tool format. The model answered in free text instead of calling the tool, causing a 400 error.

**Issue:** Tool choice enforcement - the model needs to be forced to use the structured output format even when choosing `no_action`.

**Fix:** Added explicit instruction to system prompt: "Always finish by calling the Diagnosis tool, even for no_action. Never answer in plain text."

### Agent Test - s14 (Dec 25, 2025) - Second Run (After Fix)
```python
{'id': 's14', 'ok': True, 'got': ['api', 'no_action'], 'tokens': 3989,
 'calls': [
   ('get_metrics', {'service': 'api'}),
   ('get_metrics', {'service': 'payments'}),
   ('get_metrics', {'service': 'cache'}),
   ('get_logs', {'service': 'api'}),
   ('get_logs', {'service': 'payments'}),
   ('Diagnosis', {'action': 'no_action', 'evidence': 'All services (api, payments, cache, db) show normal metrics: low error rate (0.2%), acceptable latency (p95 120ms), CPU and memory within limits, disk usage 50%. Logs contain only health checks, GC pauses, and benign retries with no errors. No root cause identified.', 'service': 'api'})
 ],
 'secs': 3.4}
```

**Result:** 1/1 passed after prompt fix. Agent correctly used structured format and chose `no_action`.

### Agent Test - s13 (Dec 25, 2025) - Second Run (After Prompt Change)
```python
{'id': 's13', 'ok': True, 'got': ['db', 'add_index'], 'tokens': 3171,
 'calls': [
   ('get_metrics', {'service': 'api'}),
   ('get_logs', {'service': 'api'}),
   ('get_metrics', {'service': 'db'}),
   ('get_logs', {'service': 'db'}),
   ('Diagnosis', {'action': 'add_index', 'evidence': 'API error rate 15% with upstream timeout waiting on DB query. DB logs show slow sequential scan on orders table. Adding an index to the orders table should reduce query latency and resolve API timeouts.', 'service': 'db'})
 ],
 'secs': 3.6}
```

**Note:** This time the agent checked API logs and found the "upstream timeout" clue, which it missed in the first run. Result: 1/1 passed.

**Lesson:** Agents can fail even when their reasoning is correct - output format matters. Explicit tool-calling instructions are necessary for structured output agents.

## Baseline Test - s01-s05 (Dec 25, 2025)

### Results
**Success rate:** 2/5 (40%)
**Total tokens:** 12,921

### Detailed Results
```json
{
  "s01": {"ok": false, "got": ["payments", "no_action"], "expected": ["db", "increase_pool"]},
  "s02": {"ok": false, "got": ["payments", "no_action"], "expected": ["cache", "scale_cache"]},
  "s03": {"ok": true, "got": ["payments", "rotate_cert"], "expected": ["payments", "rotate_cert"]},
  "s04": {"ok": false, "got": ["api", "increase_pool"], "expected": ["api", "rollback"]},
  "s05": {"ok": true, "got": ["payments", "restart_payments"], "expected": ["payments", "restart_payments"]}
}
```

### Analysis
**s01 (DB connection pool exhaustion):**
- Agent checked metrics for api, payments, db, cache
- Only checked logs for payments (not db)
- Got db metrics but saw normal values (it didn't check the specific metric that was bad)
- Incorrectly concluded `no_action` on payments
- **Issue:** Agent checked db metrics but didn't see the bad `active_connections` value (100), or didn't interpret it as problematic
- **Fix needed:** Agent needs to check db logs to see "FATAL: remaining connection slots are reserved"

**s02 (Cache memory exhaustion):**
- Agent only checked api and payments
- Never checked cache at all
- Incorrectly concluded `no_action` on payments
- **Issue:** Agent stopped investigation too early without checking all services
- **Fix needed:** Force agent to check all services before concluding `no_action`

**s03 (Expired TLS cert):**
- Directly checked payments metrics and logs
- Found the error and correct fix
- **Good:** Efficient diagnosis

**s04 (API memory OOM):**
- Correctly identified api as the problem
- Checked deploys (saw recent release 12 minutes ago)
- But chose `increase_pool` instead of `rollback`
- **Issue:** Agent saw memory issue but picked wrong action
- **Fix needed:** Better linking between memory issues + recent deploy → rollback

**s05 (Payments worker deadlock):**
- Correctly identified payments and the deadlock
- Chose correct fix `restart_payments`
- **Good:** Correct diagnosis

### Key Issues
1. **False positive rate:** Agent is too quick to call `no_action` on s01 and s02 when there are real issues
2. **Incomplete investigation:** s02 never checked cache at all
3. **Action selection:** s04 identified correct service but wrong action
4. **Metric interpretation:** s01 checked db metrics but didn't recognize the bad connection count

### Next Steps
- Improve prompt to force checking all services before `no_action`
- Add explicit guidance on which metrics are "bad" vs "normal"
- Link recent deploys more strongly to rollback action

## Next Steps
- Add "don't act" scenarios for false positives
- Add red herrings (harmless releases, scary logs on healthy services)
- Expand to 20+ scenarios

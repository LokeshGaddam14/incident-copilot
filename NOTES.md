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

## Next Steps
- Add "don't act" scenarios for false positives
- Add red herrings (harmless releases, scary logs on healthy services)
- Expand to 20+ scenarios

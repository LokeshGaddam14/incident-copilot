"""Fake 'shop' system: each scenario yields metrics, logs, deploys and a runbook."""
import random

SERVICES = ["api", "payments", "db", "cache"]

# id: (service, symptom metric, bad value, telling log line, correct fix)
SCENARIOS = {
    "s01": ("db", "active_connections", 100, "FATAL: remaining connection slots are reserved", "increase_pool"),
    "s02": ("cache", "hit_rate_pct", 4, "evicting keys: maxmemory reached", "scale_cache"),
    "s03": ("payments", "error_rate_pct", 38, "TLS handshake failed: certificate has expired", "rotate_cert"),
    "s04": ("api", "memory_pct", 98, "OOMKilled, restarting container", "rollback"),
    "s05": ("payments", "p95_ms", 4200, "worker pool deadlocked: all request threads blocked", "restart_payments"),
    "s06": ("db", "disk_pct", 99, "could not extend file: No space left on device", "expand_disk"),
    "s07": ("payments", "error_rate_pct", 61, "KeyError: 'currency' in handler added in latest release", "rollback"),
    "s08": ("api", "cpu_pct", 97, "request rate 9x baseline from a single client", "rate_limit"),
    "s09": ("db", "p95_ms", 3800, "slow query: sequential scan on orders", "add_index"),
    "s10": ("cache", "error_rate_pct", 72, "connection refused: cache process not running", "restart_cache"),
    "s11": ("api", "cpu_pct", 93, "thread dump: hot loop in request serializer since last release", "rollback"),
    "s12": ("db", "active_connections", 95, "timed out after 30s waiting for a free connection", "increase_pool"),
    "s13": ("db", "p95_ms", 4000, "slow query: sequential scan on orders", "add_index"),
    "s14": ("api", "cpu_pct", 55, "nightly report job started, expected to finish in 5 minutes", "no_action"),
}
ACTIONS = sorted({s[4] for s in SCENARIOS.values()})

# Extra evidence on services that are victims, not the cause: id -> service -> (metrics, log line)
CROSS_SYMPTOMS = {
    "s13": {"api": ({"p95_ms": 5000, "error_rate_pct": 15}, "upstream timeout waiting on db query")},
}
BASE = {"error_rate_pct": 0.2, "p95_ms": 120, "cpu_pct": 30, "memory_pct": 45,
        "disk_pct": 50, "active_connections": 20, "hit_rate_pct": 95}
NOISE = ["health check ok", "request completed 200", "retrying once", "GC pause 40ms"]

def metrics(sid, service):
    bad_service, metric, value, _, _ = SCENARIOS[sid]
    out = dict(BASE)
    if service == bad_service:
        out[metric] = value
    out.update(CROSS_SYMPTOMS.get(sid, {}).get(service, ({}, None))[0])
    return out

def logs(sid, service, n=8):
    rng = random.Random(f"{sid}{service}")
    lines = [rng.choice(NOISE) for _ in range(n)]
    if service == SCENARIOS[sid][0]:
        lines.insert(rng.randrange(n), SCENARIOS[sid][3])
    if service in CROSS_SYMPTOMS.get(sid, {}):
        lines.insert(rng.randrange(len(lines)), CROSS_SYMPTOMS[sid][service][1])
    return lines

def deploys(sid, service):
    bad, *_, fix = SCENARIOS[sid]
    if service == bad and fix == "rollback":
        return ["release deployed 12 minutes ago"]
    return ["last release 9 days ago"]

RUNBOOK = """Fix only the root-cause service. If nothing is actually broken, choose no_action.
Available actions: """ + ", ".join(ACTIONS)

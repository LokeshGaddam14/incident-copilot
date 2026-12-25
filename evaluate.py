"""Run every scenario and report success rate, tokens and latency."""
import json, time, sys
import sim
from agent import diagnose

rows = []
for sid, (service, *_, action) in sim.SCENARIOS.items():
    if sys.argv[1:] and sid not in sys.argv[1:]:
        continue
    start = time.time()
    try:
        d, msgs = diagnose(sid)
        ok = d.action == action and (action == "no_action" or d.service == service)
        tokens = sum((getattr(m, "usage_metadata", None) or {}).get("total_tokens", 0) for m in msgs)
        row = {"id": sid, "ok": ok, "got": [d.service, d.action], "tokens": tokens}
        row["calls"] = [(c["name"], c["args"]) for m in msgs for c in getattr(m, "tool_calls", [])]
    except Exception as e:
        row = {"id": sid, "ok": False, "error": str(e), "tokens": 0}
    row["secs"] = round(time.time() - start, 1)
    rows.append(row)
    print(row)

done = [r for r in rows if "error" not in r]
print(f"success {sum(r['ok'] for r in done)}/{len(done)}, errored {len(rows) - len(done)}, tokens {sum(r['tokens'] for r in done)}")
json.dump(rows, open("results.json", "w"), indent=2)

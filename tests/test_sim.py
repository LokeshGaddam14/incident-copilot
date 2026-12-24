import sim

def test_each_scenario_leaves_evidence():
    for sid, (service, metric, value, line, _) in sim.SCENARIOS.items():
        assert sim.metrics(sid, service)[metric] == value
        assert line in sim.logs(sid, service)

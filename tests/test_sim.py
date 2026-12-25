import sim

def test_each_scenario_leaves_evidence():
    for sid, (service, metric, value, line, _) in sim.SCENARIOS.items():
        assert sim.metrics(sid, service)[metric] == value
        assert line in sim.logs(sid, service)

def test_cross_symptoms_are_visible():
    for sid, victims in sim.CROSS_SYMPTOMS.items():
        for service, (values, line) in victims.items():
            assert values.items() <= sim.metrics(sid, service).items()
            assert line in sim.logs(sid, service)

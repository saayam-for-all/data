from cloudwatch_health.config_validator import validate_config
from cloudwatch_health.lambda_function import load_config


def test_dev_alarm_configuration_coverage():
    config = validate_config(load_config())
    services = config["dev"]["services"]

    assert len(services) == 3

    alarms = [
        alarm
        for service in services
        for alarm in service["alarms"]
    ]

    assert len(alarms) == 14

    names = [alarm["name"] for alarm in alarms]
    assert len(names) == len(set(names))

    assert sum(a["severity"] == "critical" for a in alarms) == 7
    assert sum(a["severity"] == "warning" for a in alarms) == 7

    assert all(a.get("required", True) for a in alarms)

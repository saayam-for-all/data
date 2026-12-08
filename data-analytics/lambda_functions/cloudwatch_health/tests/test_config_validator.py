import copy

import pytest

from ..config_validator import ConfigurationError, validate_config

VALID_CONFIG = {
    "dev": {
        "services": [
            {
                "serviceId": "api-service",
                "serviceName": "API Service",
                "accountId": "000000000000",
                "region": "us-east-1",
                "alarms": [
                    {
                        "name": "api-errors-critical",
                        "severity": "critical",
                        "required": True,
                        "issueKey": "api-errors",
                    }
                ],
            }
        ]
    }
}


def test_valid_configuration():
    assert validate_config(copy.deepcopy(VALID_CONFIG)) == VALID_CONFIG


def test_empty_service_inventory():
    assert validate_config({"dev": {"services": []}}) == {"dev": {"services": []}}


def test_missing_services_list():
    with pytest.raises(ConfigurationError):
        validate_config({"dev": {}})


def test_duplicate_service_id():
    config = copy.deepcopy(VALID_CONFIG)
    config["dev"]["services"].append(copy.deepcopy(config["dev"]["services"][0]))

    with pytest.raises(ConfigurationError, match="Duplicate service ID"):
        validate_config(config)


def test_missing_alarm_name():
    config = copy.deepcopy(VALID_CONFIG)
    del config["dev"]["services"][0]["alarms"][0]["name"]

    with pytest.raises(ConfigurationError, match="Alarm name is required"):
        validate_config(config)


def test_invalid_severity():
    config = copy.deepcopy(VALID_CONFIG)
    config["dev"]["services"][0]["alarms"][0]["severity"] = "high"

    with pytest.raises(ConfigurationError, match="Invalid severity"):
        validate_config(config)


def test_duplicate_alarm_name():
    config = copy.deepcopy(VALID_CONFIG)
    config["dev"]["services"][0]["alarms"].append(
        copy.deepcopy(config["dev"]["services"][0]["alarms"][0])
    )

    with pytest.raises(ConfigurationError, match="Duplicate alarm"):
        validate_config(config)


def test_no_required_alarms():
    config = copy.deepcopy(VALID_CONFIG)
    config["dev"]["services"][0]["alarms"][0]["required"] = False

    with pytest.raises(ConfigurationError, match="at least one required alarm"):
        validate_config(config)


def test_invalid_required_flag():
    config = copy.deepcopy(VALID_CONFIG)
    config["dev"]["services"][0]["alarms"][0]["required"] = "yes"

    with pytest.raises(ConfigurationError, match="Invalid required flag"):
        validate_config(config)

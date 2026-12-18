class ConfigurationError(ValueError):
    """Raised when the infrastructure monitoring configuration is invalid."""


def validate_config(config):
    if not isinstance(config, dict) or not config:
        raise ConfigurationError("Configuration must contain environments")

    for environment, settings in config.items():
        if not isinstance(settings, dict):
            raise ConfigurationError(f"Invalid settings for environment: {environment}")

        services = settings.get("services")

        if not isinstance(services, list):
            raise ConfigurationError(
                f"Environment {environment} must contain a services list"
            )

        service_ids = set()

        for service in services:
            if not isinstance(service, dict):
                raise ConfigurationError("Service configuration must be an object")

            for field in ("serviceId", "serviceName", "accountId", "region"):
                if (
                    not isinstance(service.get(field), str)
                    or not service[field].strip()
                ):
                    raise ConfigurationError(f"Missing or invalid {field}")

            service_id = service["serviceId"]

            if service_id in service_ids:
                raise ConfigurationError(f"Duplicate service ID: {service_id}")

            service_ids.add(service_id)

            alarms = service.get("alarms")

            if not isinstance(alarms, list) or not alarms:
                raise ConfigurationError(f"Service {service_id} must contain alarms")

            alarm_names = set()
            has_required_alarm = False

            for alarm in alarms:
                if not isinstance(alarm, dict):
                    raise ConfigurationError("Alarm configuration must be an object")

                name = alarm.get("name")
                severity = alarm.get("severity")

                if not isinstance(name, str) or not name.strip():
                    raise ConfigurationError("Alarm name is required")

                if name in alarm_names:
                    raise ConfigurationError(f"Duplicate alarm: {name}")

                alarm_names.add(name)

                if severity not in ("critical", "warning"):
                    raise ConfigurationError(f"Invalid severity for alarm: {name}")

                required = alarm.get("required", True)

                if not isinstance(required, bool):
                    raise ConfigurationError(f"Invalid required flag for alarm: {name}")

                if required:
                    has_required_alarm = True

            if not has_required_alarm:
                raise ConfigurationError(
                    f"Service {service_id} must have at least one required alarm"
                )

    return config

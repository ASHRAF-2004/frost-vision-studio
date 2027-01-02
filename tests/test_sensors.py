"""Platform selection keeps real providers separate from ACPI guesses."""
from types import SimpleNamespace

import psutil

from frostvision import core


def test_windows_uses_its_validated_providers_without_linux_sensor_override(monkeypatch):
    monkeypatch.setattr(core, "IS_WINDOWS", True)
    monkeypatch.setattr(core, "_windows_metrics", lambda: {
        "cpu_temp": 52.5, "gpu_temp": 39.0, "gpu_usage": 5.0, "gpu_fan_rpm": 0.0})
    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: 12.0)

    def forbidden():
        raise AssertionError("Windows must not replace validated readings with a different thermal source")

    monkeypatch.setattr(psutil, "sensors_temperatures", forbidden, raising=False)
    values = core._sensor_snapshot()
    assert values == {"cpu_temp": 52.5, "gpu_temp": 39.0,
                      "cpu_usage": 12.0, "gpu_usage": 5.0, "gpu_fan_rpm": 0.0}


def test_linux_keeps_hwmon_path_and_never_opens_windows_providers(monkeypatch):
    monkeypatch.setattr(core, "IS_WINDOWS", False)

    def forbidden():
        raise AssertionError("Linux must not launch a Windows sensor companion")

    monkeypatch.setattr(core, "_windows_metrics", forbidden)
    monkeypatch.setattr(psutil, "sensors_temperatures", lambda: {
        "k10temp": [SimpleNamespace(label="Tctl", current=54.0)],
        "amdgpu": [SimpleNamespace(label="edge", current=38.0)]}, raising=False)
    values = core._sensor_snapshot()
    assert values["cpu_temp"] == 54.0
    assert values["gpu_temp"] == 38.0

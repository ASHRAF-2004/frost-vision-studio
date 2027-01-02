Windows temperature update, tracked in issue #1:
https://github.com/ASHRAF-2004/frost-vision-studio/issues/1

- Read AMD GPU temperature, utilization and fan RPM through the existing Windows
  display driver. The tested RX 9060 XT returned a valid 39°C reading at 0 RPM.
- Add a CPU-only LibreHardwareMonitor companion with one-second sampling,
  bounded output, stale-value handling, explicit cleanup and parent-exit handling.
- CPU temperature requires a separately installed official signed PawnIO driver
  and the access it requires, normally administrator access. Frost does not
  install the driver, broaden its permissions or change Windows protections.
  Without that setup, CPU temperature remains unavailable. See WINDOWS-SENSORS.md.
- Include sensor-provider status in connection diagnostics and preserve native
  Linux hwmon readings.
- Track fixes through GitHub issues and include new provider tests and notices.

Screen readings and cooling control are separate. This release does not change
radiator fan curves, PWM/DC modes or pump settings. The reported fan noise was
present before Frost; the saved Gigabyte Voltage-mode profile is an investigation
lead, not proof of the active hardware configuration.

This is an unsigned preview for the existing 480×480 Frost Vision / VMAXD05 panel
(`345f:9132`). Other panels, arbitrary resolutions and macOS remain unqualified.
The Windows setup EXE, portable Windows ZIP, Linux tar.gz, corresponding
dependency sources and SHA256SUMS.txt are provided. No original screen
application or proprietary display driver is bundled.

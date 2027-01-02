Frost Vision Studio 0.3.1 reads temperatures on Windows ([#1](https://github.com/ASHRAF-2004/frost-vision-studio/issues/1)).

- AMD GPU temperature, utilization and fan RPM come from the display driver you already have. No setup needed.
- CPU temperature is optional. It needs the official signed PawnIO driver, which you install separately, and normally administrator access. Frost never installs that driver or changes Windows protections. Without it, CPU temperature shows `--`. See [Windows sensor setup](https://github.com/ASHRAF-2004/frost-vision-studio/blob/v0.3.1/docs/WINDOWS-SENSORS.md).
- Connection diagnostics now report the state of each sensor provider. Linux readings are unchanged.

Temperature display and cooling control are separate. The app does not control cooling, fans, pumps or firmware.

Downloads: Windows 11 x64 setup EXE, portable Windows x64 ZIP and Linux x64 tar.gz. Compare them with `SHA256SUMS.txt`. Corresponding native dependency sources are attached.

Windows USB output requires an already compatible bulk interface driver. This installer does not include or replace USB drivers. Review `docs/INSTALLATION.md` for Linux USB access and runtime requirements.

This is an unsigned preview for the 480×480 Frost Vision / VMAXD05 panel (`345f:9132`). Other panels, other resolutions and macOS are not qualified.

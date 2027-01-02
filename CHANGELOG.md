# Changelog

## 0.3.1 — 2027-01-02 (preview)

- Address [#1](https://github.com/ASHRAF-2004/frost-vision-studio/issues/1): read
  AMD GPU temperature, utilization and fan RPM through the existing Windows driver.
- Add an optional CPU-only LibreHardwareMonitor companion with a one-second
  cadence, bounded output, stale-reading checks and explicit shutdown. CPU
  monitoring requires separately approved signed PawnIO installation and access.
- Include sensor-provider status in connection diagnostics and document Windows
  sensor setup separately from motherboard fan/pump control.
- Remove a cross-thread equality race in the frame-cap verification test while
  preserving its rate and bounded-storage checks.

## 0.3.0 — 2026-12-31 (preview)

- Fix the app icon, which shipped with empty boxes instead of its lettering, and
  add a brand kit in `assets/brand` with a mark, small-size mark, wordmark
  lockups and colour tokens ([#2](https://github.com/ASHRAF-2004/frost-vision-studio/issues/2)).
- Declare per-monitor DPI awareness and the UTF-8 code page in the Windows
  executable, give the installer a file version, and stop the build when a
  required resource is missing ([#3](https://github.com/ASHRAF-2004/frost-vision-studio/issues/3)).
- Drop an image, GIF or video on the editor to use it as the background. Add
  `Ctrl+O`, `Ctrl+Shift+O` and `F1` shortcuts and a themed scroll bar
  ([#4](https://github.com/ASHRAF-2004/frost-vision-studio/issues/4)).

## 0.2.1 — 2026-10-29 (preview)

- Remove unused Qt PDF, virtual keyboard and QML/Quick components from Windows
  packages; preserve the Widgets/SVG editor and native Linux Wayland support.
- Retain corresponding Qt image-format and Wayland sources alongside native
  media sources and license notices.
- The 0.2.0 tag records the initial verified implementation; its release was
  stopped before publication. 0.2.1 is the first packaged Windows/Linux preview.

Notable user-facing changes are recorded here. Git tags and [GitHub Releases](https://github.com/ASHRAF-2004/frost-vision-studio/releases) identify published builds and their prerelease status.

## 0.2.0 — 2026-10-29 · initial prerelease

### Added

- Windows and Linux desktop editor based on PySide6, replacing the Linux-only GTK application path.
- Windows HID control and compatible bulk USB transport for the existing `345f:9132` screen driver arrangement.
- Windows x64 installer and portable packaging, plus a Linux x64 archive release lane.
- Installation, architecture, hardware, contribution, security, privacy, and verification documentation.
- Installer terms and explicit disclosure of current hardware and driver requirements.

### Changed

- Incremental media decoding replaces whole-animation frame retention.
- Preview and physical output share the latest rendered frame.
- Animated editor output is capped at 10 fps; static compositions and metrics use a 1 Hz cadence.
- Renderer ownership, resource replacement, and shutdown cleanup are explicit.
- The editor can apply saved edits to a login/background renderer and stop that session through local session-scoped control files.
- Unavailable sensors display `--` rather than a fabricated reading.

### Compatibility

- Current panel scope remains 480 × 480, `VMAXD05`, USB `345f:9132`.
- The Windows installer does not bundle a proprietary USB driver or install the original screen software.
- Other AIO controllers, arbitrary panel resolutions, and macOS remain outside this release's support scope.
- Resource safeguards require sustained verification on representative media and machines; this release does not claim to eliminate every possible leak or CPU spike.

## Earlier source version

The original application provided a Linux GTK editor, local media backgrounds, hardware overlays, and direct Vmax-compatible USB output. See the Git history for the exact source changes; no historical binary-release version is inferred here.

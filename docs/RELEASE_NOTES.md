Frost Vision Studio 0.3.0 gives the app a proper identity and tightens the Windows package.

- New app icon and wordmark. The previous icon showed empty boxes instead of its lettering.
- Drop an image, GIF or video on the editor to use it as the background, or press `Ctrl+O` / `Ctrl+Shift+O`. `F1` opens About.
- The Windows executable declares per-monitor DPI awareness and the UTF-8 code page. The installer reports its version in Explorer.
- Rendering, USB output, settings and supported hardware are unchanged from 0.2.1.

Downloads: Windows 11 x64 setup EXE, portable Windows x64 ZIP and Linux x64 tar.gz. Compare them with `SHA256SUMS.txt`. Corresponding native dependency sources are attached.

Windows USB output requires an already compatible bulk interface driver. This installer does not include or replace USB drivers. Review `docs/INSTALLATION.md` for Linux USB access and runtime requirements.

This is an unsigned preview for the 480×480 Frost Vision / VMAXD05 panel (`345f:9132`). Other panels, other resolutions and macOS are not qualified. CPU and GPU temperatures depend on the operating system and sensor provider; unavailable readings show `--`. The app does not control cooling, fans or firmware.

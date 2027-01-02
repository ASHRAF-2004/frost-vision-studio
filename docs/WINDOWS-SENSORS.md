# Windows temperatures and fan noise

The Windows sensor update tracked in [issue #1](https://github.com/ASHRAF-2004/frost-vision-studio/issues/1) separates temperature collection from display output. A working USB screen does not mean that Windows has exposed CPU/GPU sensors to the app. Missing display readings also do not establish that the motherboard has lost its own temperature readings.

## AMD GPU: use the existing display driver

On supported AMD graphics cards, Frost reads temperature, utilization and fan RPM through the installed **System32 AMD ADL2 library**. It does not install another GPU driver or run Radeon Software's interface. Discovery is automatic, sampling uses the shared **1 Hz** metrics cache, and one ADL2 context is reused and closed on shutdown.

The provider binds telemetry reads and context lifecycle functions only. It does not set fan speed, power limits, clocks or tuning options. Unsupported values remain unavailable. The preferred Radeon RX adapter is identified separately from integrated graphics, so the app does not silently substitute an integrated GPU's temperature.

The implementation follows [AMD's public ADL headers](https://github.com/GPUOpen-LibrariesAndSDKs/display-library/tree/master/include). The development host's RX 9060 XT returned valid GPU temperature/utilization readings and reported **0 RPM** during the probe. That is a reading at one point in time, not a diagnosis of the reported noise or a promise that the fans should always stop.

## Ryzen CPU: optional signed sensor access

Ordinary Windows psutil readings do not provide the Ryzen CPU temperature. The optional CPU path uses a bundled **CPU-only LibreHardwareMonitor 0.9.6 helper** with the official signed **PawnIO 2.2.0** driver installed separately. LibreHardwareMonitor's [Zen 5 implementation](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/v0.9.6/LibreHardwareMonitorLib/Hardware/Cpu/Amd17Cpu.cs) reads the CPU's Tctl/Tdie sensor through its [PawnIO access layer](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/v0.9.6/LibreHardwareMonitorLib/PawnIo/AmdFamily17.cs).

The helper enables CPU monitoring only. Its purpose is to return readings, not to control motherboard fans or the pump. Installing the driver needs administrator approval; access to CPU registers can also require an elevated sensor helper. GPU readings can work independently of this optional CPU setup.

Frost does **not** silently install PawnIO, change Windows security settings, disable Memory Integrity, enable test signing, or select PawnIO's unsigned unrestricted edition. Without usable sensor access, CPU temperature stays unavailable. A generic ACPI thermal-zone value is not presented as CPU temperature; the development host's `TZ10` zone was not established to be the CPU sensor.

### Verify the optional driver download

Use the [official PawnIO 2.2.0 release](https://github.com/namazso/PawnIO.Setup/releases/tag/2.2.0), reached from the [official PawnIO website](https://pawnio.eu/). The release asset is `PawnIO_setup.exe`; its published SHA-256 is:

```text
1f519a22e47187f70a1379a48ca604981c4fcf694f4e65b734aaa74a9fba3032
```

Before choosing to run it, compare the downloaded file's hash and inspect its Authenticode signature:

```powershell
Get-FileHash -LiteralPath .\PawnIO_setup.exe -Algorithm SHA256
Get-AuthenticodeSignature -LiteralPath .\PawnIO_setup.exe |
  Format-List Status, StatusMessage, SignerCertificate
```

The hash should match exactly and Authenticode should report `Valid`. Review the publisher and use the official signed edition. Stop if verification fails; do not work around Windows protection to enable readings. These commands inspect the download and do not install it.

## Fan and pump control are separate

Frost controls screen content. Temperature overlays are not a fan curve and are not a thermal protection system. On the investigated Gigabyte B840M AORUS ELITE WIFI6E, motherboard header control belongs to [Smart Fan 6](https://www.gigabyte.com/sg/Motherboard/B840M-AORUS-ELITE-WIFI6E-rev-10), independently of this display renderer.

Noise was reported before the sensor update. A saved GCC profile used **Voltage** mode, while the cooler's fans were identified as **4-pin PWM**. This is a lead to check, not a confirmed cause: the live header mode, actual fan/pump wiring, selected temperature source and active curve have not been established by that saved profile.

Identify the noisy component and inspect its connected header, RPM, mode and temperature source before adjusting cooling. Do not apply a quiet fan preset to an unidentified pump header. Restoring display readings alone is not claimed to reduce the noise, and Frost does not change those controls as part of sensor setup.

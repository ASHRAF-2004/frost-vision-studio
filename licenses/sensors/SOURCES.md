# Windows sensor dependency provenance

The companion copies only the managed DLL dependency closure from the official
[LibreHardwareMonitor 0.9.6 .NET Framework ZIP](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/tag/v0.9.6).
The ZIP SHA-256 is
`086d9f1b5a99e643edc2cfaaac16051685b551e4c5ac0b32a57c58c0e529c001`.
The application enables CPU monitoring only. It does not copy the monitor GUI,
its optional driver installer, plotting/UI libraries, or a general .NET runtime.
The Windows .NET Framework is an operating-system prerequisite.

| Copied component | Version | License / copyright | Corresponding source |
| --- | --- | --- | --- |
| LibreHardwareMonitorLib | 0.9.6 | MPL-2.0; LibreHardwareMonitor and contributors | [commit 3d331e3](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/3d331e3370efb858411f19511373eff65a218701) |
| BlackSharp.Core | 1.0.7 | MPL-2.0; Florian K. | [commit c70b735](https://github.com/Blacktempel/BlackSharp/tree/c70b735c6cec123ee8a046ac4a0bc6c606f52cf0) |
| DiskInfoToolkit | 1.1.2 | MPL-2.0; Florian K. | [commit 25319ea](https://github.com/Blacktempel/DiskInfoToolkit/tree/25319eae5781e75bcf141e844ceab2afe94d40ea) |
| RAMSPDToolkit-NDD | 1.4.2 | MPL-2.0; Florian K. | [commit 3b47b96](https://github.com/Blacktempel/RAMSPDToolkit/tree/3b47b960e0830fef344624ad5e389675d5f0a1ce) |
| HidSharp | 2.6.4 | Apache-2.0; Copyright 2010–2025 James F. Bellinger | [upstream project](https://software.seekye.com/hidsharp), [exact NuGet package](https://www.nuget.org/packages/HidSharp/2.6.4) |
| System.Memory | 4.6.3 | MIT; Microsoft Corporation | [commit f62ca00](https://github.com/dotnet/maintenance-packages/tree/f62ca0009b038cab4725a720f386623a969d73ad) |
| System.Runtime.CompilerServices.Unsafe | 6.1.2 | MIT; Microsoft Corporation | [commit f62ca00](https://github.com/dotnet/maintenance-packages/tree/f62ca0009b038cab4725a720f386623a969d73ad) |
| System.Buffers | 4.6.1 | MIT; Microsoft Corporation | [commit 6b84308](https://github.com/dotnet/maintenance-packages/tree/6b84308c9ad012f53240d72c1d716d7e42546483) |
| System.Numerics.Vectors | 4.6.1 | MIT; Microsoft Corporation | [commit 6b84308](https://github.com/dotnet/maintenance-packages/tree/6b84308c9ad012f53240d72c1d716d7e42546483) |

`packages.json` records the eight dependency NuGet package hashes, repository
metadata, copied assembly hashes, and the matching package assembly paths.
Each copied dependency DLL byte-matched its identified official NuGet package.
The LibreHardwareMonitor DLL is taken from the pinned release ZIP itself.
DiskInfoToolkit and RAMSPDToolkit remain in the managed reference closure;
their presence does not mean that storage or memory hardware is polled.

The unmodified LibreHardwareMonitor library also embeds twelve **PawnIO.Modules
0.2.2** binary resources under LGPL-2.1. All twelve resources in the pinned source
tree byte-match the official `release_0_2_2.zip`, whose SHA-256 is
`b9e05e52c07fd76b7f9db3da0f542b710d55511dc995d4f4ca08e9179b4c4032`.
See `pawn-modules-match.json` for individual hashes and
[matching module source](https://github.com/namazso/PawnIO.Modules/tree/0.2.2).
The source tree's old resource README still says 0.1.6; the recorded byte match
is the basis for selecting 0.2.2 here.

The release's third-party source asset retains the exact LibreHardwareMonitor,
BlackSharp, DiskInfoToolkit, RAMSPDToolkit and matching PawnIO.Modules sources.
Their license and copyright notices remain intact. The included upstream source
trees can contain upstream tests or GUI resources; these are not installed as
part of the CPU companion. Sensor license texts are also copied to the binary
distribution under `licenses/open-source/sensors/`.

The PawnIO **kernel driver** is not a bundled DLL or embedded sensor module.
It is a separate optional prerequisite installed by the user from the official
supplier. The application neither installs it nor modifies Windows security
settings to access it.

"""Build the CPU-only .NET Framework companion from pinned official libraries.

Windows only. Never downloads, installs, or launches the PawnIO installer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LHM_VERSION = "0.9.6"
LHM_URL = "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/download/v0.9.6/LibreHardwareMonitor.zip"
LHM_SHA256 = "086d9f1b5a99e643edc2cfaaac16051685b551e4c5ac0b32a57c58c0e529c001"
# Exact managed dependency closure from the official NET4.7.2 assembly metadata.
# No monitor GUI, fan-control application, installer, or general runtime is copied.
LIBRARIES = ("LibreHardwareMonitorLib.dll", "HidSharp.dll", "BlackSharp.Core.dll",
             "DiskInfoToolkit.dll", "RAMSPDToolkit-NDD.dll", "System.Memory.dll",
             "System.Buffers.dll", "System.Numerics.Vectors.dll",
             "System.Runtime.CompilerServices.Unsafe.dll")


def download(url, path):
    request = urllib.request.Request(url, headers={"User-Agent": "FrostVisionStudio-sensors-build"})
    with urllib.request.urlopen(request, timeout=60) as response:
        path.write_bytes(response.read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path,
                        default=ROOT / "verification-local/sensor-provider/LibreHardwareMonitor.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "build/sensor-helper")
    parser.add_argument("--probe", action="store_true", help="Run one read-only availability/sample check; never installs a driver")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("Build this Windows companion on Windows; Linux uses its native sensors.")
    args.archive.parent.mkdir(parents=True, exist_ok=True)
    if not args.archive.is_file():
        download(LHM_URL, args.archive)
    with args.archive.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != LHM_SHA256:
        raise SystemExit("LibreHardwareMonitor archive SHA-256 does not match the pinned official release asset.")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with zipfile.ZipFile(args.archive) as archive:
        for name in LIBRARIES:
            contents = archive.read(name)
            (output / name).write_bytes(contents)
            hashes[name] = hashlib.sha256(contents).hexdigest()
    compiler = Path(os.environ.get("WINDIR", "C:/Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not compiler.is_file():
        raise SystemExit("The Windows .NET Framework 4.x x64 compiler is required; no SDK is installed automatically.")
    executable = output / "FrostVisionSensors.exe"
    subprocess.run([str(compiler), "/nologo", "/target:exe", "/platform:x64", "/optimize+",
                    "/out:" + str(executable), "/reference:" + str(output / "LibreHardwareMonitorLib.dll"),
                    str(ROOT / "native/windows-sensors/SensorReader.cs")], check=True)
    (output / "FrostVisionSensors.exe.config").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<configuration><startup>'
        '<supportedRuntime version="v4.0" sku=".NETFramework,Version=v4.7.2" />'
        '</startup></configuration>\n', encoding="utf-8")
    licenses = output / "licenses"
    licenses.mkdir(exist_ok=True)
    for filename in ("LICENSE", "THIRD-PARTY-NOTICES.txt"):
        download(f"https://raw.githubusercontent.com/LibreHardwareMonitor/LibreHardwareMonitor/v0.9.6/{filename}",
                 licenses / filename)
    (licenses / "SOURCE.txt").write_text(
        "LibreHardwareMonitor 0.9.6, unmodified library: MPL-2.0.\n"
        "Source: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/v0.9.6\n"
        "Archive: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/archive/refs/tags/v0.9.6.tar.gz\n"
        "Embedded PawnIO modules retain their LGPL-2.1 notices in THIRD-PARTY-NOTICES.txt.\n"
        "Module source: https://github.com/namazso/PawnIO.Modules\n"
        "Required DLLs are the exact official NET4.7.2 managed dependency closure.\n"
        "This companion enables only CPU sensors; all fan/controller categories remain disabled.\n"
        "The PawnIO driver is not bundled or installed by this build or helper.\n",
        encoding="utf-8")
    metadata = {"provider": "LibreHardwareMonitor", "version": LHM_VERSION,
                "release_url": LHM_URL, "archive_sha256": actual, "libraries_sha256": hashes,
                "source": "native/windows-sensors/SensorReader.cs", "cpu_only": True,
                "controls_fans": False, "driver_bundled": False, "target_framework": "net472"}
    (output / "build-info.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    if args.probe:
        result = subprocess.run([str(executable), "--probe"], timeout=15, capture_output=True, text=True)
        print(result.stdout.strip())
        if result.returncode not in (0, 3, 4):
            raise SystemExit(result.stderr or "CPU companion probe failed")
    print(str(executable))


if __name__ == "__main__":
    main()

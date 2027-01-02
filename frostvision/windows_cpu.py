"""Nonblocking, CPU-only Windows sensor companion; never installs a driver.

Only the bundled helper is launched, once per client lifetime. The helper owns
one read-only LibreHardwareMonitor CPU instance and sends bounded JSON lines.
Missing/stale/error readings stay unavailable instead of reusing old values.
"""
from __future__ import annotations

import atexit
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

MAX_RECORD_BYTES = 4096
FRESH_SECONDS = 3.0
STARTUP_SECONDS = 10.0


def helper_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "sensor-helper" / "FrostVisionSensors.exe"
    return Path(__file__).resolve().parents[1] / "build" / "sensor-helper" / "FrostVisionSensors.exe"


def pawnio_installed() -> bool:
    """Read the official installer registry marker; no service/device writes."""
    if sys.platform != "win32":
        return False
    import winreg
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                               r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO",
                               0, winreg.KEY_READ | view) as key:
                version, _ = winreg.QueryValueEx(key, "DisplayVersion")
                if isinstance(version, str) and len(version) < 64 and all(
                        part.isdigit() for part in version.split(".")) and len(version.split(".")) >= 2:
                    return True
        except OSError:
            pass
    return False


class WindowsCpuMetrics:
    def __init__(self, helper_path=None, driver_present=None, popen_factory=None,
                 clock=None, freshness=FRESH_SECONDS, startup_timeout=STARTUP_SECONDS):
        self._path = Path(helper_path) if helper_path is not None else globals()["helper_path"]()
        self._driver_present = driver_present if callable(driver_present) else (
            (lambda: bool(driver_present)) if driver_present is not None else pawnio_installed)
        self._popen = popen_factory or subprocess.Popen
        self._clock = clock or time.monotonic
        self._freshness = freshness
        self._startup_timeout = startup_timeout
        self._lock = threading.RLock()
        self._process = None
        self._reader = None
        self._attempted = False
        self._closed = False
        self._latest = None
        self._updated = None
        self._started = None
        self._status = "not_started"
        self._error = ""
        self._sensor = None

    def _start_once(self):
        with self._lock:
            if self._attempted or self._closed:
                return
            self._attempted = True
            if not self._driver_present():
                self._status = "missing_driver"
                self._error = "PawnIO is not installed; explicit user approval is required before installation."
                return
            if not self._path.is_file():
                self._status = "missing_helper"
                self._error = "The CPU sensor companion is not bundled. Rebuild or reinstall Frost Vision Studio."
                return
            self._status = "starting"
            self._started = self._clock()
            try:
                process = self._popen(
                    [str(self._path), "--parent-pid", str(os.getpid())],
                    cwd=str(self._path.parent), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, shell=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), bufsize=0)
            except OSError as error:
                self._status = "start_failed"
                self._error = str(error)[:256]
                return
            self._process = process
            self._reader = threading.Thread(target=self._read_records, args=(process,),
                                            name="FrostVisionCpuSensors", daemon=True)
            self._reader.start()

    def _protocol_failure(self, process, message):
        with self._lock:
            if not self._closed:
                self._latest = None
                self._status = "protocol_error"
                self._error = message
        try:
            if process.poll() is None:
                process.terminate()  # Only the Popen instance created by this client.
        except OSError:
            pass

    def _read_records(self, process):
        interval_start = self._clock()
        interval_count = 0
        try:
            while not self._closed:
                line = process.stdout.readline(MAX_RECORD_BYTES + 1)
                if not line:
                    break
                if len(line) > MAX_RECORD_BYTES:
                    self._protocol_failure(process, "CPU companion record exceeded 4096 bytes.")
                    return
                now = self._clock()
                if now - interval_start >= 1:
                    interval_start, interval_count = now, 0
                interval_count += 1
                if interval_count > 4:
                    self._protocol_failure(process, "CPU companion exceeded its bounded output rate.")
                    return
                try:
                    record = json.loads(line)
                    if not isinstance(record, dict) or record.get("schema_version") != 1:
                        raise ValueError("Unexpected CPU sensor protocol")
                    value = record.get("cpu_temp")
                    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                              or not math.isfinite(value) or not 0 < value <= 125):
                        raise ValueError("Invalid CPU temperature")
                    status = str(record.get("status", "sensor_unavailable"))[:40]
                    if status != "ok":
                        value = None
                except (ValueError, TypeError, UnicodeError):
                    self._protocol_failure(process, "CPU companion sent an invalid temperature record.")
                    return
                with self._lock:
                    if self._closed:
                        return
                    self._latest = value
                    self._updated = now
                    self._status = status
                    self._error = str(record.get("error") or "")[:256]
                    self._sensor = str(record.get("sensor") or "")[:128] or None
        except (OSError, ValueError):
            pass
        finally:
            with self._lock:
                if not self._closed and self._status in ("starting", "ok", "stale"):
                    self._latest = None
                    self._status = "helper_exited"
                    self._error = "The CPU sensor companion stopped; restart the app to retry."
            try:
                process.stdout.close()
            except (OSError, ValueError):
                pass

    def get_metrics(self):
        self._start_once()
        with self._lock:
            now = self._clock()
            if self._closed:
                return {"cpu_temp": None}
            if self._process is not None and self._process.poll() is not None and self._status in ("starting", "ok", "stale"):
                self._latest = None
                self._status = "helper_exited"
                self._error = "The CPU sensor companion stopped; restart the app to retry."
            if self._status == "starting" and now - self._started > self._startup_timeout:
                self._status = "startup_timeout"
                self._error = "The CPU sensor companion did not respond within 10 seconds."
                try:
                    if self._process.poll() is None:
                        self._process.terminate()
                except OSError:
                    pass
            if self._updated is None or now - self._updated > self._freshness:
                if self._status == "ok":
                    self._status = "stale"
                return {"cpu_temp": None}
            return {"cpu_temp": self._latest if self._status == "ok" else None}

    def diagnostics(self):
        with self._lock:
            age = None if self._updated is None else max(0, self._clock() - self._updated)
            status = "stale" if self._status == "ok" and (age is None or age > self._freshness) else self._status
            return {"provider": "LibreHardwareMonitor", "provider_version": "0.9.6",
                    "status": status, "error": self._error, "sensor": self._sensor,
                    "sample_age_seconds": None if age is None else round(age, 2),
                    "helper_running": self._process is not None and self._process.poll() is None,
                    "requires_pawnio": True, "controls_fans": False}

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._latest = None
            self._status = "closed"
            process, reader = self._process, self._reader
        if process is None:
            return
        if process.stdin is not None:
            try:
                process.stdin.write(b"quit\n")
                process.stdin.flush()
            except (OSError, ValueError):
                pass
            finally:
                try:
                    process.stdin.close()  # EOF also stops the helper if the command was not consumed.
                except (OSError, ValueError):
                    pass
        try:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=1)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        if reader is not None and reader is not threading.current_thread():
            reader.join(timeout=0.5)


_client = WindowsCpuMetrics()
atexit.register(_client.close)


def get_metrics():
    return _client.get_metrics()


def diagnostics():
    return _client.diagnostics()


def close():
    _client.close()

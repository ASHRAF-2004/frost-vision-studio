"""CPU companion tests use fake pipes/processes; no real driver or sensor I/O."""
import io
import json
import queue
import subprocess
import time

from frostvision.windows_cpu import WindowsCpuMetrics


class FakeOutput:
    def __init__(self):
        self.records = queue.Queue()
        self.closed = False

    def readline(self, size):
        value = self.records.get(timeout=3)
        return value[:size]

    def close(self):
        self.closed = True


class FakeInput(io.BytesIO):
    def __init__(self, process):
        super().__init__()
        self.process = process
        self.written = b""

    def write(self, value):
        self.written += value
        return super().write(value)

    def close(self):
        self.process.exit()
        super().close()


class FakeProcess:
    def __init__(self):
        self.returncode = None
        self.stdout = FakeOutput()
        self.stdin = FakeInput(self)
        self.terminated = self.killed = 0

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired("fake-helper", timeout)
        return self.returncode

    def terminate(self):
        self.terminated += 1
        self.exit()

    def kill(self):
        self.killed += 1
        self.exit()

    def exit(self):
        self.returncode = 0
        self.stdout.records.put(b"")

    def sample(self, value, status="ok", **extra):
        self.stdout.records.put((json.dumps({"schema_version": 1, "cpu_temp": value,
                                            "status": status, **extra}) + "\n").encode())


def wait_until(predicate):
    end = time.monotonic() + 2
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.005)
    return False


def client(tmp_path, process, **kwargs):
    path = tmp_path / "FrostVisionSensors.exe"
    path.write_bytes(b"fake")
    calls = []

    def factory(*args, **options):
        calls.append((args, options))
        return process

    return WindowsCpuMetrics(path, driver_present=True, popen_factory=factory, **kwargs), calls


def test_missing_driver_never_starts_or_installs_a_helper(tmp_path):
    calls = []
    sensor = WindowsCpuMetrics(tmp_path / "missing.exe", driver_present=False,
                               popen_factory=lambda *a, **k: calls.append(True))
    assert sensor.get_metrics() == {"cpu_temp": None}
    assert sensor.get_metrics() == {"cpu_temp": None}
    assert sensor.diagnostics()["status"] == "missing_driver"
    assert calls == []
    sensor.close()


def test_lazy_single_process_latest_slot_and_stale_values(tmp_path):
    process = FakeProcess()
    now = [100.0]
    sensor, calls = client(tmp_path, process, clock=lambda: now[0])
    assert calls == []
    assert sensor.get_metrics() == {"cpu_temp": None}
    process.sample(55.5, sensor="CPU (Tctl/Tdie)")
    assert wait_until(lambda: sensor.get_metrics()["cpu_temp"] == 55.5)
    assert len(calls) == 1
    command = calls[0][0][0]
    assert command[0] == str(tmp_path / "FrostVisionSensors.exe")
    assert "--parent-pid" in command
    assert calls[0][1]["shell"] is False
    now[0] = 104.0
    assert sensor.get_metrics() == {"cpu_temp": None}
    assert sensor.diagnostics()["status"] == "stale"
    process.sample(56.0)
    assert wait_until(lambda: sensor.get_metrics()["cpu_temp"] == 56.0)
    sensor.close()
    assert process.stdin.written == b"quit\n"
    assert not sensor.diagnostics()["helper_running"]
    assert sensor.get_metrics() == {"cpu_temp": None}
    assert len(calls) == 1


def test_access_denied_is_actionable_and_does_not_auto_restart(tmp_path):
    process = FakeProcess()
    sensor, calls = client(tmp_path, process)
    sensor.get_metrics()
    process.sample(None, "access_denied", error="Run Frost Vision Studio as administrator")
    assert wait_until(lambda: sensor.diagnostics()["status"] == "access_denied")
    process.exit()
    assert sensor.get_metrics() == {"cpu_temp": None}
    assert "administrator" in sensor.diagnostics()["error"]
    assert len(calls) == 1
    sensor.close()


def test_unavailable_record_discards_previous_temperature(tmp_path):
    process = FakeProcess()
    sensor, _ = client(tmp_path, process)
    sensor.get_metrics()
    process.sample(60)
    assert wait_until(lambda: sensor.get_metrics()["cpu_temp"] == 60)
    process.sample(None, "sensor_unavailable")
    assert wait_until(lambda: sensor.diagnostics()["status"] == "sensor_unavailable")
    assert sensor.get_metrics() == {"cpu_temp": None}
    sensor.close()


def test_invalid_or_oversized_records_stop_only_owned_process(tmp_path):
    for line in (b"x" * 5000, b'{"schema_version":1,"status":"ok","cpu_temp":true}\n'):
        process = FakeProcess()
        sensor, _ = client(tmp_path, process)
        sensor.get_metrics()
        process.stdout.records.put(line)
        assert wait_until(lambda: sensor.diagnostics()["status"] == "protocol_error")
        assert process.terminated == 1
        assert sensor.get_metrics() == {"cpu_temp": None}
        sensor.close()


def test_startup_timeout_is_nonblocking_and_not_retried(tmp_path):
    process = FakeProcess()
    now = [100.0]
    sensor, calls = client(tmp_path, process, clock=lambda: now[0])
    sensor.get_metrics()
    now[0] += 11
    started = time.monotonic()
    assert sensor.get_metrics() == {"cpu_temp": None}
    assert time.monotonic() - started < 0.1
    assert sensor.diagnostics()["status"] == "startup_timeout"
    assert process.terminated == 1
    assert len(calls) == 1
    sensor.close()


def test_close_terminates_only_owned_unresponsive_child(tmp_path):
    process = FakeProcess()
    sensor, _ = client(tmp_path, process)
    sensor.get_metrics()
    process.stdin.close = lambda: None
    sensor.close()
    assert process.stdin.written == b"quit\n"
    assert process.terminated == 1
    assert process.killed == 0
    assert sensor.diagnostics()["status"] == "closed"
    assert not sensor._reader.is_alive()


def test_broken_stdin_cannot_skip_owned_process_cleanup(tmp_path):
    process = FakeProcess()
    sensor, _ = client(tmp_path, process)
    sensor.get_metrics()

    def broken(*_args):
        raise OSError("pipe handle unavailable")

    process.stdin.write = broken
    process.stdin.close = broken
    sensor.close()
    assert process.terminated == 1
    assert process.poll() == 0
    assert not sensor._reader.is_alive()

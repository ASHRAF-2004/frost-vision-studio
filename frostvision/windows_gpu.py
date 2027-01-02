"""Read-only AMD GPU metrics through the installed Windows display driver.

The ABI and sensor identifiers follow AMD's public ADL SDK headers:
https://github.com/GPUOpen-LibrariesAndSDKs/display-library/tree/master/include

Only context lifecycle, adapter enumeration and telemetry *Get functions are
bound. This module never changes fan speed, power limits or driver settings.
One lazily created ADL2 context is reused, then explicitly destroyed at close.
"""
from __future__ import annotations

import atexit
import ctypes
import math
from pathlib import Path
import sys
import threading

ADL_OK = 0
MAX_ADAPTERS = 64
ADL_PMLOG_MAX_SENSORS = 256
ADL_PMLOG_TEMPERATURE_EDGE = 8
ADL_PMLOG_FAN_RPM = 14
ADL_PMLOG_INFO_ACTIVITY_GFX = 19
_EMPTY = {"gpu_temp": None, "gpu_usage": None, "gpu_fan_rpm": None}


class _AdapterInfo(ctypes.Structure):
    # Windows AdapterInfo, including its Windows-only trailing members.
    _fields_ = [
        ("iSize", ctypes.c_int), ("iAdapterIndex", ctypes.c_int),
        ("strUDID", ctypes.c_char * 256),
        ("iBusNumber", ctypes.c_int), ("iDeviceNumber", ctypes.c_int),
        ("iFunctionNumber", ctypes.c_int), ("iVendorID", ctypes.c_int),
        ("strAdapterName", ctypes.c_char * 256),
        ("strDisplayName", ctypes.c_char * 256),
        ("iPresent", ctypes.c_int), ("iExist", ctypes.c_int),
        ("strDriverPath", ctypes.c_char * 256),
        ("strDriverPathExt", ctypes.c_char * 256),
        ("strPNPString", ctypes.c_char * 256),
        ("iOSDisplayIndex", ctypes.c_int),
    ]


class _SingleSensor(ctypes.Structure):
    _fields_ = [("supported", ctypes.c_int), ("value", ctypes.c_int)]


class _PMLog(ctypes.Structure):
    _fields_ = [("size", ctypes.c_int),
                ("sensors", _SingleSensor * ADL_PMLOG_MAX_SENSORS)]


class _Temperature(ctypes.Structure):
    _fields_ = [("iSize", ctypes.c_int), ("iTemperature", ctypes.c_int)]


class _FanSpeed(ctypes.Structure):
    _fields_ = [("iSize", ctypes.c_int), ("iSpeedType", ctypes.c_int),
                ("iFanSpeed", ctypes.c_int), ("iFlags", ctypes.c_int)]


def _system_library():
    if sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8:
        raise OSError("AMD ADL telemetry requires 64-bit Windows.")
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.GetSystemDirectoryW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint]
    api.GetSystemDirectoryW.restype = ctypes.c_uint
    path = ctypes.create_unicode_buffer(32768)
    size = api.GetSystemDirectoryW(path, len(path))
    if not size or size >= len(path):
        raise OSError("Cannot resolve the Windows system directory.")
    # An absolute OS-selected path prevents current-directory DLL loading.
    return ctypes.CDLL(str(Path(path.value) / "atiadlxx.dll"))


def _optional(library, name, arguments):
    try:
        function = getattr(library, name)
    except AttributeError:
        return None
    function.argtypes = arguments
    function.restype = ctypes.c_int
    return function


def _number(value, low, high):
    if isinstance(value, (int, float)) and math.isfinite(value) and low <= value <= high:
        return float(value)
    return None


class WindowsGpuMetrics:
    """Own one ADL2 context; construction/import performs no native calls.

    Calls are synchronous driver telemetry reads and should run on the app's
    existing bounded sensor worker, never on its Qt paint/UI thread.
    """
    def __init__(self, *, library_loader=None):
        self._loader = library_loader or _system_library
        self._guard = threading.RLock()
        self._attempted = False
        self._closed = False
        self._library = None
        self._context = ctypes.c_void_p()
        self._alloc_callback = None
        self._allocations = []
        self._allocated_bytes = 0
        self._free = None
        self._destroy = None
        self._query = self._odn_temp = self._od5_temp = self._fan = None
        self.adapters = ()
        self.adapter_name = ""
        self.last_error = ""

    def _initialize(self):
        self._attempted = True
        self._library = library = self._loader()
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(ctypes.c_void_p, ctypes.c_int)
        # ADL's callback allocates application-owned return buffers. AMD's
        # managed example uses CoTaskMemAlloc/Free; retain and free every block
        # after destroying the context rather than leaking callback buffers.
        if sys.platform == "win32":
            allocator = ctypes.WinDLL("ole32")
            allocator.CoTaskMemAlloc.argtypes = [ctypes.c_size_t]
            allocator.CoTaskMemAlloc.restype = ctypes.c_void_p
            allocator.CoTaskMemFree.argtypes = [ctypes.c_void_p]
            allocator.CoTaskMemFree.restype = None
            allocate = allocator.CoTaskMemAlloc
            self._free = allocator.CoTaskMemFree
        else:
            # Injectable fake libraries allow no-hardware tests on Linux.
            allocate = None

        def allocate_callback(size):
            if size <= 0 or size > 16 * 1024 * 1024 or self._allocated_bytes + size > 16 * 1024 * 1024:
                return None
            if allocate is None:
                block = ctypes.create_string_buffer(size)
                self._allocations.append(block)
                pointer = ctypes.addressof(block)
            else:
                pointer = allocate(size)
                if not pointer:
                    return None
                self._allocations.append(pointer)
            self._allocated_bytes += size
            return pointer

        self._alloc_callback = callback_type(allocate_callback)
        context = ctypes.c_void_p
        integer_pointer = ctypes.POINTER(ctypes.c_int)
        create = _optional(library, "ADL2_Main_Control_Create", [callback_type, ctypes.c_int, ctypes.POINTER(context)])
        self._destroy = _optional(library, "ADL2_Main_Control_Destroy", [context])
        count_get = _optional(library, "ADL2_Adapter_NumberOfAdapters_Get", [context, integer_pointer])
        info_get = _optional(library, "ADL2_Adapter_AdapterInfo_Get", [context, ctypes.POINTER(_AdapterInfo), ctypes.c_int])
        active_get = _optional(library, "ADL2_Adapter_Active_Get", [context, ctypes.c_int, integer_pointer])
        self._query = _optional(library, "ADL2_New_QueryPMLogData_Get", [context, ctypes.c_int, ctypes.POINTER(_PMLog)])
        self._odn_temp = _optional(library, "ADL2_OverdriveN_Temperature_Get", [context, ctypes.c_int, ctypes.c_int, integer_pointer])
        self._od5_temp = _optional(library, "ADL2_Overdrive5_Temperature_Get", [context, ctypes.c_int, ctypes.c_int, ctypes.POINTER(_Temperature)])
        self._fan = _optional(library, "ADL2_Overdrive5_FanSpeed_Get", [context, ctypes.c_int, ctypes.c_int, ctypes.POINTER(_FanSpeed)])
        if any(function is None for function in (create, self._destroy, count_get, info_get)):
            raise OSError("Installed AMD driver lacks ADL2 context/adapter telemetry APIs.")
        if create(self._alloc_callback, 1, ctypes.byref(self._context)) != ADL_OK or not self._context:
            raise OSError("Cannot initialize AMD ADL2 telemetry context.")
        count = ctypes.c_int()
        if count_get(self._context, ctypes.byref(count)) != ADL_OK or not 0 < count.value <= MAX_ADAPTERS:
            raise OSError("AMD ADL2 returned no usable bounded adapter list.")
        buffer = (_AdapterInfo * count.value)()
        for item in buffer:
            item.iSize = ctypes.sizeof(_AdapterInfo)
        if info_get(self._context, buffer, ctypes.sizeof(buffer)) != ADL_OK:
            raise OSError("Cannot read AMD adapter information.")
        adapters = []
        seen = set()
        for item in buffer:
            if item.iVendorID not in (1002, 0x1002) or not (item.iPresent or item.iExist):
                continue
            identity = (item.iBusNumber, item.iDeviceNumber, item.iFunctionNumber)
            if identity in seen:
                continue
            seen.add(identity)
            active = ctypes.c_int()
            if active_get is not None:
                active_get(self._context, item.iAdapterIndex, ctypes.byref(active))
            name = bytes(item.strAdapterName).decode("utf-8", errors="replace")
            adapters.append({"index": item.iAdapterIndex, "name": name,
                             "active": bool(active.value)})
        # Prefer a Radeon RX discrete adapter over an integrated Radeon; then
        # prefer adapters with an active display. Never substitute CPU data.
        adapters.sort(key=lambda item: ("radeon rx" in item["name"].lower(), item["active"]), reverse=True)
        self.adapters = tuple(adapters)
        if not self.adapters:
            raise OSError("No present AMD GPU adapter is exposed by ADL2.")

    def _read_adapter(self, adapter):
        result = dict(_EMPTY)
        index = adapter["index"]
        if self._query is not None:
            sample = _PMLog()
            sample.size = ctypes.sizeof(_PMLog)
            if self._query(self._context, index, ctypes.byref(sample)) == ADL_OK:
                for key, sensor_index, low, high in (
                    ("gpu_temp", ADL_PMLOG_TEMPERATURE_EDGE, 0.1, 130),
                    ("gpu_usage", ADL_PMLOG_INFO_ACTIVITY_GFX, 0, 100),
                    ("gpu_fan_rpm", ADL_PMLOG_FAN_RPM, 0, 20000),
                ):
                    sensor = sample.sensors[sensor_index]
                    if sensor.supported:
                        result[key] = _number(sensor.value, low, high)
        if result["gpu_temp"] is None and self._odn_temp is not None:
            temperature = ctypes.c_int()
            # EDGE=1 in ADLODNTemperatureType; its unit is millidegrees C.
            if self._odn_temp(self._context, index, 1, ctypes.byref(temperature)) == ADL_OK:
                result["gpu_temp"] = _number(temperature.value / 1000, 0.1, 130)
        if result["gpu_temp"] is None and self._od5_temp is not None:
            temperature = _Temperature(ctypes.sizeof(_Temperature), 0)
            if self._od5_temp(self._context, index, 0, ctypes.byref(temperature)) == ADL_OK:
                result["gpu_temp"] = _number(temperature.iTemperature / 1000, 0.1, 130)
        if result["gpu_fan_rpm"] is None and self._fan is not None:
            speed = _FanSpeed(ctypes.sizeof(_FanSpeed), 2, 0, 0)
            if self._fan(self._context, index, 0, ctypes.byref(speed)) == ADL_OK:
                result["gpu_fan_rpm"] = _number(speed.iFanSpeed, 0, 20000)
        return result

    def get_metrics(self):
        with self._guard:
            if self._closed:
                return dict(_EMPTY)
            try:
                if not self._attempted:
                    self._initialize()
                if not self._context:
                    return dict(_EMPTY)
                adapter = self.adapters[0]
                result = self._read_adapter(adapter)
                self.adapter_name = adapter["name"]
                self.last_error = ("" if result["gpu_temp"] is not None else
                                   "AMD GPU temperature is not supported by this driver/adapter telemetry path.")
                # Keep valid utilization/fan readings if temperature is absent;
                # never silently substitute the integrated GPU's temperature.
                return result
            except (OSError, AttributeError, ValueError) as error:
                self.last_error = str(error)[:512]
                self.close()
                return dict(_EMPTY)

    def close(self):
        with self._guard:
            if self._closed:
                return
            self._closed = True
            try:
                if self._context and self._destroy is not None:
                    try:
                        self._destroy(self._context)
                    except (OSError, ValueError):
                        pass
            finally:
                self._context = ctypes.c_void_p()
                if self._free is not None:
                    for pointer in self._allocations:
                        self._free(pointer)
                self._allocations.clear()
                self._allocated_bytes = 0
                self._alloc_callback = None


_provider = WindowsGpuMetrics()


def get_metrics():
    return _provider.get_metrics()


def close():
    _provider.close()


atexit.register(close)

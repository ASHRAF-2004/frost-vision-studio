"""ABI and lifecycle tests use a fake ADL library; no GPU is touched."""
import ctypes
from types import SimpleNamespace
from unittest.mock import Mock

from frostvision import windows_gpu as gpu


def set_int(pointer, value):
    ctypes.cast(pointer, ctypes.POINTER(ctypes.c_int))[0] = value


def fake_library(*, query=True, create_result=0, count=2):
    def create(callback, connected, context):
        assert connected == 1
        ctypes.cast(context, ctypes.POINTER(ctypes.c_void_p))[0] = 123
        return create_result

    def count_get(_context, result):
        set_int(result, count)
        return 0

    def info_get(_context, information, byte_size):
        assert byte_size == count * 1572
        for index, item in enumerate(information):
            assert item.iSize == 1572
            item.iAdapterIndex = index
            item.iBusNumber = index
            item.iVendorID = 1002
            item.iPresent = item.iExist = 1
            item.strAdapterName = b"AMD Radeon(TM) Graphics" if index == 0 else b"AMD Radeon RX Test"
        return 0

    def active_get(_context, index, active):
        set_int(active, index == 1)
        return 0

    def pmlog(_context, index, output):
        result = ctypes.cast(output, ctypes.POINTER(gpu._PMLog)).contents
        assert result.size == 2052
        result.sensors[8].supported = 1
        result.sensors[8].value = 25 if index == 0 else 42
        result.sensors[19].supported = 1
        result.sensors[19].value = 15
        result.sensors[14].supported = 1
        result.sensors[14].value = 0
        return 0

    library = SimpleNamespace(
        ADL2_Main_Control_Create=Mock(side_effect=create),
        ADL2_Main_Control_Destroy=Mock(return_value=0),
        ADL2_Adapter_NumberOfAdapters_Get=Mock(side_effect=count_get),
        ADL2_Adapter_AdapterInfo_Get=Mock(side_effect=info_get),
        ADL2_Adapter_Active_Get=Mock(side_effect=active_get),
    )
    if query:
        library.ADL2_New_QueryPMLogData_Get = Mock(side_effect=pmlog)
    return library


def test_documented_windows_abi_and_lazy_reused_context():
    assert ctypes.sizeof(gpu._AdapterInfo) == 1572
    assert ctypes.sizeof(gpu._PMLog) == 2052
    library = fake_library()
    loader = Mock(return_value=library)
    provider = gpu.WindowsGpuMetrics(library_loader=loader)
    assert not loader.called
    for _ in range(20):
        assert provider.get_metrics() == {"gpu_temp": 42.0, "gpu_usage": 15.0, "gpu_fan_rpm": 0.0}
    assert provider.adapter_name == "AMD Radeon RX Test"
    assert loader.call_count == 1
    assert library.ADL2_Main_Control_Create.call_count == 1
    assert provider._alloc_callback is not None
    provider.close()
    provider.close()
    assert library.ADL2_Main_Control_Destroy.call_count == 1
    assert provider._context.value is None
    assert provider._alloc_callback is None
    assert all(value is None for value in provider.get_metrics().values())


def test_missing_driver_is_attempted_once_without_polling_failure_loop():
    loader = Mock(side_effect=OSError("driver unavailable"))
    provider = gpu.WindowsGpuMetrics(library_loader=loader)
    assert all(value is None for value in provider.get_metrics().values())
    assert "driver unavailable" in provider.last_error
    provider.get_metrics()
    assert loader.call_count == 1
    provider.close()


def test_partial_initialization_releases_context_and_bounds_adapter_count():
    for library in (fake_library(create_result=-1), fake_library(count=10000)):
        provider = gpu.WindowsGpuMetrics(library_loader=lambda: library)
        assert all(value is None for value in provider.get_metrics().values())
        assert library.ADL2_Main_Control_Destroy.call_count == 1
        assert not library.ADL2_Adapter_AdapterInfo_Get.called


def test_old_driver_temperature_fallback_and_read_only_function_bindings():
    library = fake_library(query=False)

    def temperature(_context, index, kind, output):
        assert index == 1 and kind == 1
        set_int(output, 43500)
        return 0

    library.ADL2_OverdriveN_Temperature_Get = Mock(side_effect=temperature)
    provider = gpu.WindowsGpuMetrics(library_loader=lambda: library)
    try:
        assert provider.get_metrics() == {"gpu_temp": 43.5, "gpu_usage": None, "gpu_fan_rpm": None}
        assert not any("_Set" in name for name in vars(library))
    finally:
        provider.close()


def test_invalid_values_are_not_clamped_or_substituted_from_integrated_gpu():
    library = fake_library()

    def invalid(_context, index, output):
        assert index == 1  # Do not silently report the integrated adapter instead.
        result = ctypes.cast(output, ctypes.POINTER(gpu._PMLog)).contents
        for sensor, value in ((8, 54000), (19, 20), (14, -100)):
            result.sensors[sensor].supported = 1
            result.sensors[sensor].value = value
        return 0

    library.ADL2_New_QueryPMLogData_Get.side_effect = invalid
    provider = gpu.WindowsGpuMetrics(library_loader=lambda: library)
    try:
        assert provider.get_metrics() == {"gpu_temp": None, "gpu_usage": 20.0, "gpu_fan_rpm": None}
        assert provider.adapter_name == "AMD Radeon RX Test"
        assert "not supported" in provider.last_error
    finally:
        provider.close()


def test_no_context_is_created_when_required_export_is_absent():
    library = fake_library()
    del library.ADL2_Main_Control_Destroy
    provider = gpu.WindowsGpuMetrics(library_loader=lambda: library)
    assert all(value is None for value in provider.get_metrics().values())
    assert not library.ADL2_Main_Control_Create.called
    assert "lacks ADL2" in provider.last_error

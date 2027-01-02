// Frost Vision Studio CPU-only companion. Application source: MIT.
// LibreHardwareMonitor 0.9.6 is unmodified and retains its MPL-2.0 notices.
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using LibreHardwareMonitor.Hardware;
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;

internal static class SensorReader
{
    private static readonly ManualResetEvent Stop = new ManualResetEvent(false);
    private static readonly ManualResetEvent Closed = new ManualResetEvent(false);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern SafeFileHandle CreateFileW(string name, uint access, uint share,
        IntPtr security, uint disposition, uint flags, IntPtr template);

    private static string JsonString(string value)
    {
        if (value == null) return "null";
        if (value.Length > 256) value = value.Substring(0, 256);
        StringBuilder text = new StringBuilder("\"");
        foreach (char item in value)
        {
            if (item == '\\' || item == '"') text.Append('\\').Append(item);
            else if (item < 32) text.Append("\\u").Append(((int)item).ToString("x4"));
            else text.Append(item);
        }
        return text.Append('"').ToString();
    }

    private static void Emit(float? temperature, string status, string sensor, string error)
    {
        string number = temperature.HasValue
            ? temperature.Value.ToString("0.0", CultureInfo.InvariantCulture) : "null";
        Console.WriteLine("{\"schema_version\":1,\"provider\":\"LibreHardwareMonitor\","
            + "\"provider_version\":\"0.9.6\",\"cpu_temp\":" + number
            + ",\"status\":" + JsonString(status) + ",\"sensor\":" + JsonString(sensor)
            + ",\"error\":" + JsonString(error) + "}");
        Console.Out.Flush();
    }

    private static bool DriverInstalled()
    {
        foreach (RegistryView view in new RegistryView[] { RegistryView.Registry64, RegistryView.Registry32 })
        {
            using (RegistryKey machine = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, view))
            using (RegistryKey key = machine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO", false))
            {
                Version version;
                if (key != null && Version.TryParse(key.GetValue("DisplayVersion") as string, out version))
                    return true;
            }
        }
        return false;
    }

    private static int SensorRank(string name)
    {
        string value = name.ToLowerInvariant();
        if (value.Contains("tctl/tdie")) return 0;
        if (value.Contains("tdie")) return 1;
        if (value.Contains("tctl")) return 2;
        if (value.Contains("package")) return 3;
        if (value.Contains("core max")) return 4;
        if (value.Contains("core")) return 5;
        if (value.Contains("ccd")) return 8;
        return 10;
    }

    private static void ReadCpu(IHardware hardware, ref float? selected, ref string name, ref int rank)
    {
        if (hardware.HardwareType != HardwareType.Cpu) return;
        hardware.Update();
        foreach (ISensor sensor in hardware.Sensors)
        {
            if (sensor.SensorType != SensorType.Temperature || !sensor.Value.HasValue) continue;
            float value = sensor.Value.Value;
            if (float.IsNaN(value) || float.IsInfinity(value) || value <= 0 || value > 125) continue;
            int candidateRank = SensorRank(sensor.Name);
            if (!selected.HasValue || candidateRank < rank || (candidateRank == rank && value > selected.Value))
            {
                selected = value;
                name = sensor.Name;
                rank = candidateRank;
            }
        }
        foreach (IHardware child in hardware.SubHardware) ReadCpu(child, ref selected, ref name, ref rank);
    }

    private static bool ParentAlive(Process parent)
    {
        if (parent == null) return true;
        try { return !parent.HasExited; }
        catch (InvalidOperationException) { return false; }
    }

    public static int Main(string[] arguments)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        bool probe = false;
        int parentId = 0;
        for (int index = 0; index < arguments.Length; index++)
        {
            if (arguments[index] == "--probe") probe = true;
            else if (arguments[index] == "--parent-pid" && index + 1 < arguments.Length)
            {
                if (!int.TryParse(arguments[++index], out parentId) || parentId <= 0) return 2;
            }
            else return 2;
        }

        Computer computer = null;
        Process parent = null;
        try
        {
            if (!DriverInstalled())
            {
                Emit(null, "missing_driver", null, "PawnIO is not installed. Installation requires your explicit approval; this helper never installs it.");
                return 3;
            }

            // Opening the existing device checks access only. No IOCTL or setting is sent here.
            using (SafeFileHandle handle = CreateFileW(@"\\?\GLOBALROOT\Device\PawnIO", 0xC0000000, 3,
                IntPtr.Zero, 3, 0x80, IntPtr.Zero))
            {
                if (handle.IsInvalid)
                {
                    int error = Marshal.GetLastWin32Error();
                    Emit(null, error == 5 ? "access_denied" : "driver_unavailable", null,
                        error == 5 ? "PawnIO access denied. Its default permissions require running Frost Vision Studio as administrator. No permissions were changed."
                        : "The installed PawnIO device could not be opened (Windows error " + error + ").");
                    return 4;
                }
            }

            if (parentId > 0)
            {
                parent = Process.GetProcessById(parentId);
                IntPtr retainedHandle = parent.Handle; // Retain this process identity across PID reuse.
            }
            if (!probe)
            {
                Thread input = new Thread(delegate()
                {
                    try
                    {
                        string line;
                        while ((line = Console.ReadLine()) != null)
                            if (line.Trim().Equals("quit", StringComparison.OrdinalIgnoreCase)) break;
                    }
                    catch (System.IO.IOException) { }
                    finally { Stop.Set(); }
                });
                input.IsBackground = true;
                input.Name = "FrostVisionSensorInput";
                input.Start();
                Thread lifetime = new Thread(delegate()
                {
                    while (!Stop.WaitOne(500))
                    {
                        if (!ParentAlive(parent))
                        {
                            Stop.Set();
                            break;
                        }
                    }
                    // Normal shutdown reaches finally/Close. If a native CPU read
                    // hangs after its owner dies, end only this companion process.
                    if (!Closed.WaitOne(3000)) Environment.Exit(0);
                });
                lifetime.IsBackground = true;
                lifetime.Name = "FrostVisionSensorLifetime";
                lifetime.Start();
            }

            // Only CPU discovery is enabled. Never enumerate motherboard, controllers,
            // GPU, storage, power supplies, batteries, or fan-control sensors.
            computer = new Computer
            {
                IsCpuEnabled = true,
                IsGpuEnabled = false,
                IsMotherboardEnabled = false,
                IsControllerEnabled = false,
                IsMemoryEnabled = false,
                IsStorageEnabled = false,
                IsNetworkEnabled = false,
                IsPsuEnabled = false,
                IsBatteryEnabled = false,
                IsPowerMonitorEnabled = false
            };
            computer.Open();
            while (!Stop.WaitOne(0) && ParentAlive(parent))
            {
                float? temperature = null;
                string sensorName = null;
                int rank = int.MaxValue;
                foreach (IHardware hardware in computer.Hardware)
                    ReadCpu(hardware, ref temperature, ref sensorName, ref rank);
                Emit(temperature, temperature.HasValue ? "ok" : "sensor_unavailable", sensorName,
                    temperature.HasValue ? null : "No valid CPU package/Tctl/Tdie reading was exposed by the CPU-only provider.");
                if (probe) break;
                // Wait after emitting; a slow read never produces a catch-up burst.
                Stop.WaitOne(1000);
            }
            return 0;
        }
        catch (Exception error)
        {
            string message = error.GetType().Name + ": " + error.Message;
            Emit(null, error is UnauthorizedAccessException ? "access_denied" : "error", null, message);
            Console.Error.WriteLine(message.Length > 512 ? message.Substring(0, 512) : message);
            return 1;
        }
        finally
        {
            Stop.Set();
            if (computer != null)
            {
                try { computer.Close(); }
                catch (Exception) { /* Process exit releases handles after a failed library cleanup. */ }
            }
            if (parent != null) parent.Dispose();
            Closed.Set();
        }
    }
}

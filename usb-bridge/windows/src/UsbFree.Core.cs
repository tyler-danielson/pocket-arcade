using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

namespace UsbFree
{
    public sealed class UsbDevice
    {
        public string BusId { get; set; }
        public string VendorProduct { get; set; }
        public string Class { get; set; }
        public string Speed { get; set; }
        public string Path { get; set; }
        public string Interfaces { get; set; }
    }

    public sealed class ImportedDevice
    {
        public int Port { get; set; }
        public string Host { get; set; }
        public int TcpPort { get; set; }
        public string BusId { get; set; }
        public string Description { get; set; }
    }

    public static class Validation
    {
        public static string Host(string input)
        {
            string value = (input ?? "").Trim();
            IPAddress address;
            if (value.Length == 0 || value.Length > 253 || (!IPAddress.TryParse(value, out address) &&
                !Regex.IsMatch(value, @"\A[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?\z")))
                throw new ArgumentException("Enter a hostname or IP address, without a URL or port.");
            return value;
        }
        public static string BusId(string input)
        {
            if (input == null || input.Length > 31 || !Regex.IsMatch(input, @"\A[0-9]+-[0-9]+(?:\.[0-9]+)*\z"))
                throw new ArgumentException("Invalid USB bus ID.");
            return input;
        }
        public static string User(string input)
        {
            string value = (input ?? "").Trim();
            if (!Regex.IsMatch(value, @"\A[a-z_][a-z0-9_-]{0,31}\z"))
                throw new ArgumentException("Enter the Pi's Linux username.");
            return value;
        }
        public static string VendorProduct(string input)
        {
            if (input == null || !Regex.IsMatch(input, @"\A[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\z"))
                throw new ArgumentException("Invalid USB vendor/product identity.");
            return input.ToLowerInvariant();
        }
        public static int TcpPort(int port)
        {
            if (port < 1024 || port > 65535) throw new ArgumentException("USB/IP port must be 1024–65535.");
            return port;
        }
    }

    // USB/IP v1.1.1 OP_REQ_DEVLIST / OP_REP_DEVLIST. This only lists devices;
    // actual URB forwarding belongs to the installed Windows virtual USB driver.
    public static class UsbIpDiscovery
    {
        public const int MaximumDevices = 256;
        public static readonly byte[] Request = { 0x01, 0x11, 0x80, 0x05, 0, 0, 0, 0 };
        public static async Task<List<UsbDevice>> ListAsync(string host, int port, CancellationToken cancellation)
        {
            host = Validation.Host(host);
            Validation.TcpPort(port);
            using (var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellation))
            using (var client = new TcpClient())
            {
                deadline.CancelAfter(TimeSpan.FromSeconds(12));
                using (deadline.Token.Register(() => client.Close()))
                {
                    try
                    {
                        Task connect = client.ConnectAsync(host, port);
                        Task cancelled = Task.Delay(Timeout.Infinite, deadline.Token);
                        if (await Task.WhenAny(connect, cancelled).ConfigureAwait(false) != connect)
                        {
                            // DNS may still complete after TcpClient.Close; observe any late failure.
                            ObserveLateFailure(connect);
                            deadline.Token.ThrowIfCancellationRequested();
                        }
                        await connect.ConfigureAwait(false);
                        using (NetworkStream stream = client.GetStream())
                        {
                            await stream.WriteAsync(Request, 0, Request.Length, deadline.Token).ConfigureAwait(false);
                            return await ReadReplyAsync(stream, deadline.Token).ConfigureAwait(false);
                        }
                    }
                    catch (Exception ex)
                    {
                        if (deadline.IsCancellationRequested)
                        {
                            cancellation.ThrowIfCancellationRequested();
                            throw new TimeoutException("The Pi did not answer USB/IP within 12 seconds. Check its address, service, and network access.", ex);
                        }
                        throw;
                    }
                }
            }
        }
        private static void ObserveLateFailure(Task task)
        {
            task.ContinueWith(completed => { var ignored = completed.Exception; }, TaskContinuationOptions.OnlyOnFaulted);
        }

        public static async Task<List<UsbDevice>> ReadReplyAsync(Stream stream, CancellationToken cancellation)
        {
            byte[] header = await ExactAsync(stream, 8, cancellation).ConfigureAwait(false);
            if (U16(header, 0) != 0x0111) throw new InvalidDataException("The server is not using USB/IP protocol 1.1.1.");
            if (U16(header, 2) != 0x0005) throw new InvalidDataException("Unexpected USB/IP device-list reply.");
            if (U32(header, 4) != 0) throw new InvalidDataException("The USB/IP server refused the device list (status " + U32(header, 4) + ").");
            uint count = U32(await ExactAsync(stream, 4, cancellation).ConfigureAwait(false), 0);
            if (count > MaximumDevices) throw new InvalidDataException("The USB/IP server reported more than 256 devices; no partial list was accepted.");
            var devices = new List<UsbDevice>();
            var busIds = new HashSet<string>(StringComparer.Ordinal);
            for (uint i = 0; i < count; i++)
            {
                byte[] record = await ExactAsync(stream, 312, cancellation).ConfigureAwait(false);
                string busId = Validation.BusId(CString(record, 256, 32));
                if (!busIds.Add(busId)) throw new InvalidDataException("The server returned a duplicate USB bus ID.");
                byte[] interfaces = await ExactAsync(stream, record[311] * 4, cancellation).ConfigureAwait(false);
                var classes = new List<string>();
                for (int j = 0; j < interfaces.Length; j += 4)
                    classes.Add(ClassName(interfaces[j]));
                devices.Add(new UsbDevice
                {
                    BusId = busId,
                    Path = CString(record, 0, 256),
                    VendorProduct = U16(record, 300).ToString("x4") + ":" + U16(record, 302).ToString("x4"),
                    Class = ClassName(record[306]),
                    Interfaces = String.Join(", ", classes.Distinct().ToArray()),
                    Speed = SpeedName(U32(record, 296))
                });
            }
            return devices;
        }
        public static async Task<byte[]> ExactAsync(Stream stream, int size, CancellationToken cancellation)
        {
            var bytes = new byte[size];
            int offset = 0;
            while (offset < size)
            {
                int read = await stream.ReadAsync(bytes, offset, size - offset, cancellation).ConfigureAwait(false);
                if (read == 0) throw new EndOfStreamException("The USB/IP server closed a truncated response.");
                offset += read;
            }
            return bytes;
        }
        private static ushort U16(byte[] b, int p) { return (ushort)((b[p] << 8) | b[p + 1]); }
        private static uint U32(byte[] b, int p) { return ((uint)b[p] << 24) | ((uint)b[p + 1] << 16) | ((uint)b[p + 2] << 8) | b[p + 3]; }
        private static string CString(byte[] b, int p, int length)
        {
            int end = Array.IndexOf(b, (byte)0, p, length);
            if (end < 0) throw new InvalidDataException("An exported USB string was not NUL-terminated.");
            return Encoding.UTF8.GetString(b, p, end - p);
        }
        public static string ClassName(byte value)
        {
            switch (value)
            {
                case 0: return "Per interface"; case 1: return "Audio"; case 2: return "Communications";
                case 3: return "HID / controller"; case 6: return "Imaging"; case 7: return "Printer";
                case 8: return "Storage"; case 9: return "Hub"; case 10: return "CDC data";
                case 14: return "Video"; case 224: return "Wireless"; case 239: return "Composite";
                case 255: return "Vendor-specific"; default: return "Class 0x" + value.ToString("x2");
            }
        }
        private static string SpeedName(uint speed)
        {
            switch (speed) { case 1: return "1.5 Mbps"; case 2: return "12 Mbps"; case 3: return "480 Mbps";
                case 4: return "Variable"; case 5: return "5 Gbps"; case 6: return "10 Gbps"; default: return "Unknown"; }
        }
    }

    public sealed class CommandResult
    {
        public int ExitCode { get; set; }
        public string Output { get; set; }
        public string Error { get; set; }
        public string Display { get { return (Output + "\r\n" + Error).Trim(); } }
        public void EnsureSuccess()
        {
            if (ExitCode != 0) throw new InvalidOperationException("Command failed (exit " + ExitCode + ").\r\n" + Display);
        }
    }
    public static class Commands
    {
        // Windows CreateProcess / CommandLineToArgvW argument escaping. No shell is used.
        public static string Quote(string argument)
        {
            if (argument == null || argument.IndexOf('\0') >= 0) throw new ArgumentException("Invalid process argument.");
            var result = new StringBuilder("\"");
            int slashes = 0;
            foreach (char c in argument)
            {
                if (c == '\\') { slashes++; continue; }
                if (c == '"') result.Append('\\', slashes * 2 + 1);
                else result.Append('\\', slashes);
                result.Append(c); slashes = 0;
            }
            result.Append('\\', slashes * 2).Append('"');
            return result.ToString();
        }
        public static Task<CommandResult> RunAsync(string executable, IEnumerable<string> args, int timeoutSeconds, CancellationToken cancellation)
        {
            return Task.Run(async delegate
            {
                cancellation.ThrowIfCancellationRequested();
                using (var process = new Process())
                {
                    process.StartInfo = new ProcessStartInfo(executable, String.Join(" ", args.Select(Quote).ToArray()))
                    {
                        UseShellExecute = false, CreateNoWindow = true,
                        RedirectStandardOutput = true, RedirectStandardError = true,
                        RedirectStandardInput = true,
                        WorkingDirectory = Path.GetDirectoryName(Path.GetFullPath(executable))
                    };
                    process.Start();
                    process.StandardInput.Close();
                    using (cancellation.Register(() => Kill(process)))
                    {
                        Task<string> stdout = ReadBoundedAsync(process.StandardOutput, process);
                        Task<string> stderr = ReadBoundedAsync(process.StandardError, process);
                        bool finished = process.WaitForExit(timeoutSeconds * 1000);
                        if (!finished) Kill(process);
                        await Task.WhenAll(stdout, stderr).ConfigureAwait(false);
                        cancellation.ThrowIfCancellationRequested();
                        if (!finished) throw new TimeoutException("Command timed out. Refresh Windows connections before retrying an attach/detach operation.");
                        return new CommandResult { ExitCode = process.ExitCode, Output = stdout.Result, Error = stderr.Result };
                    }
                }
            }, cancellation);
        }
        private static async Task<string> ReadBoundedAsync(StreamReader reader, Process process)
        {
            var result = new StringBuilder(); var buffer = new char[4096]; int read;
            while ((read = await reader.ReadAsync(buffer, 0, buffer.Length).ConfigureAwait(false)) > 0)
            {
                if (result.Length + read > 1024 * 1024) { Kill(process); throw new InvalidDataException("Command output exceeded 1 MiB."); }
                result.Append(buffer, 0, read);
            }
            return result.ToString();
        }
        private static void Kill(Process process)
        {
            try { if (!process.HasExited) process.Kill(); } catch (InvalidOperationException) { } catch (System.ComponentModel.Win32Exception) { }
        }
    }

    public sealed class UsbIpDriver
    {
        public string Executable { get; private set; }
        public UsbIpDriver(string executable)
        {
            if (String.IsNullOrWhiteSpace(executable) || !Path.IsPathRooted(executable) || !File.Exists(executable))
                throw new FileNotFoundException("Select usbip.exe from an installed usbip-win2 package. Listing the Pi does not require the driver.");
            Executable = Path.GetFullPath(executable);
        }
        public async Task<string> CheckAsync(CancellationToken cancellation)
        {
            var version = await Commands.RunAsync(Executable, new[] { "--version" }, 10, cancellation).ConfigureAwait(false);
            version.EnsureSuccess();
            var help = await Commands.RunAsync(Executable, new[] { "attach", "--help" }, 10, cancellation).ConfigureAwait(false);
            help.EnsureSuccess();
            if (!help.Display.Contains("--once") || !help.Display.Contains("--receive-mode"))
                throw new InvalidOperationException("This usbip.exe lacks required usbip-win2 options. Use the official 0.9.8.x (or compatible newer) package.");
            await PortsAsync(cancellation).ConfigureAwait(false); // Opening the driver must succeed.
            return version.Display;
        }
        public async Task<List<ImportedDevice>> PortsAsync(CancellationToken cancellation)
        {
            var result = await Commands.RunAsync(Executable, new[] { "port" }, 15, cancellation).ConfigureAwait(false);
            result.EnsureSuccess();
            return ParsePorts(result.Output);
        }
        public async Task<int> AttachAsync(string host, int tcpPort, string busId, bool lowLatency, CancellationToken cancellation)
        {
            host = Validation.Host(host); busId = Validation.BusId(busId); Validation.TcpPort(tcpPort);
            var args = new[] { "--tcp-port", tcpPort.ToString(CultureInfo.InvariantCulture), "attach", "--remote", host,
                "--bus-id", busId, "--once", "--terse", "--receive-mode", lowLatency ? "low-latency" : "zero-copy" };
            var result = await Commands.RunAsync(Executable, args, 35, cancellation).ConfigureAwait(false);
            result.EnsureSuccess(); int port;
            if (!Int32.TryParse(result.Output.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out port) || port < 1 || port > 255)
                throw new InvalidDataException("Attach returned an unexpected response. Refresh Windows connections to see whether the device attached.\r\n" + result.Display);
            return port;
        }
        public async Task DetachAsync(int port, CancellationToken cancellation)
        {
            if (port < 1 || port > 255) throw new ArgumentOutOfRangeException("port");
            var result = await Commands.RunAsync(Executable, new[] { "detach", "--port", port.ToString(CultureInfo.InvariantCulture) }, 25, cancellation).ConfigureAwait(false);
            result.EnsureSuccess();
        }
        public static List<ImportedDevice> ParsePorts(string output)
        {
            var devices = new List<ImportedDevice>(); ImportedDevice current = null;
            foreach (string raw in output.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string line = raw.Trim();
                var port = Regex.Match(line, @"^Port ([0-9]{1,3}): device in use at .+$");
                if (port.Success)
                {
                    if (current != null && current.BusId == null) throw new InvalidDataException("Incomplete usbip port response.");
                    current = new ImportedDevice { Port = Int32.Parse(port.Groups[1].Value, CultureInfo.InvariantCulture) };
                    if (current.Port < 1 || current.Port > 255 || devices.Any(d => d.Port == current.Port))
                        throw new InvalidDataException("Invalid or duplicate imported port.");
                    devices.Add(current); continue;
                }
                if (line.StartsWith("Port ", StringComparison.Ordinal)) throw new InvalidDataException("Unsupported usbip port response.\r\n" + output);
                if (current == null) continue;
                var location = Regex.Match(line, @"^-> usbip://(.+):([0-9]+)/([^/\s]+)$");
                if (location.Success)
                {
                    current.Host = location.Groups[1].Value;
                    current.TcpPort = Int32.Parse(location.Groups[2].Value, CultureInfo.InvariantCulture);
                    current.BusId = Validation.BusId(location.Groups[3].Value); continue;
                }
                if (!line.StartsWith("->", StringComparison.Ordinal) && current.Description == null) current.Description = line;
            }
            if (devices.Any(d => d.BusId == null)) throw new InvalidDataException("Incomplete usbip port response.");
            if (devices.Count == 0 && !String.IsNullOrWhiteSpace(output))
                throw new InvalidDataException("Unrecognized usbip port response; connection state is unknown.\r\n" + output);
            return devices;
        }
    }

    public sealed class PiInventory
    {
        public int schema_version { get; set; }
        public List<PiDevice> devices { get; set; }
    }
    public sealed class PiDevice
    {
        public string busid { get; set; }
        public string vendor_id { get; set; }
        public string product_id { get; set; }
        public string manufacturer { get; set; }
        public string product { get; set; }
        public string serial { get; set; }
        public string device_class { get; set; }
        public bool bound_to_usbip { get; set; }
        public bool shareable { get; set; }
        public List<string> share_block_reasons { get; set; }
        public bool requires_sensitive_confirmation { get; set; }
        public string Identity { get { return vendor_id + ":" + product_id; } }
        public string Name { get { return (manufacturer + " " + product).Trim(); } }
        public string State { get { return bound_to_usbip ? "Shared" : (shareable ? "Local to Pi" : "Protected"); } }
    }
    public sealed class AdbInventory
    {
        public int schema_version { get; set; }
        public List<AdbDevice> devices { get; set; }
    }
    public sealed class AdbDevice
    {
        public string serial { get; set; }
        public string state { get; set; }
        public Dictionary<string, object> details { get; set; }
        public bool bound_to_usbip { get; set; }
        public string Model { get { return details != null && details.ContainsKey("model") ? Convert.ToString(details["model"]) : ""; } }
    }
    public sealed class PiConnection
    {
        public string Host { get; set; }
        public string User { get; set; }
        public int Port { get; set; }
        public string IdentityFile { get; set; }
        private string SshPath { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "System32", "OpenSSH", "ssh.exe"); } }
        public Task<CommandResult> RunAsync(string command, CancellationToken cancellation)
        {
            string host = Validation.Host(Host); string user = Validation.User(User);
            if (Port < 1 || Port > 65535) throw new ArgumentException("Invalid SSH port.");
            if (!File.Exists(SshPath)) throw new FileNotFoundException("Install the Windows OpenSSH Client optional feature before using Pi management.");
            var args = new List<string> { "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=8", "-p", Port.ToString(CultureInfo.InvariantCulture) };
            if (!String.IsNullOrWhiteSpace(IdentityFile))
            {
                if (!Path.IsPathRooted(IdentityFile) || !File.Exists(IdentityFile)) throw new FileNotFoundException("SSH identity file does not exist.");
                args.Add("-i"); args.Add(IdentityFile);
            }
            args.Add(user + "@" + host); args.Add(command);
            return Commands.RunAsync(SshPath, args, 35, cancellation);
        }
        public async Task<PiInventory> InventoryAsync(CancellationToken cancellation)
        {
            var result = await RunAsync("usb-free list --json", cancellation).ConfigureAwait(false); result.EnsureSuccess();
            var parsed = new JavaScriptSerializer().Deserialize<PiInventory>(result.Output);
            if (parsed == null || parsed.schema_version != 1 || parsed.devices == null) throw new InvalidDataException("Unsupported Pi inventory response.");
            foreach (var device in parsed.devices) { Validation.BusId(device.busid); Validation.VendorProduct(device.Identity); }
            return parsed;
        }
        public async Task<AdbInventory> AdbAsync(CancellationToken cancellation)
        {
            var result = await RunAsync("usb-free adb-list --json", cancellation).ConfigureAwait(false); result.EnsureSuccess();
            var parsed = new JavaScriptSerializer().Deserialize<AdbInventory>(result.Output);
            if (parsed == null || parsed.schema_version != 1 || parsed.devices == null) throw new InvalidDataException("Unsupported ADB inventory response.");
            return parsed;
        }
        public async Task ShareAsync(PiDevice device, bool allowSensitive, CancellationToken cancellation)
        {
            string command = "sudo -n usb-free share " + Validation.BusId(device.busid) + " --expected " + Validation.VendorProduct(device.Identity) + " --json";
            if (allowSensitive) command += " --allow-sensitive";
            var result = await RunAsync(command, cancellation).ConfigureAwait(false); result.EnsureSuccess();
        }
        public async Task UnshareAsync(PiDevice device, CancellationToken cancellation)
        {
            var result = await RunAsync("sudo -n usb-free unshare " + Validation.BusId(device.busid) + " --json", cancellation).ConfigureAwait(false); result.EnsureSuccess();
        }
    }
}

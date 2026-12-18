using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UsbFree;

internal static class CoreTests
{
    private static int passed;
    private static void Assert(bool condition, string message) { if (!condition) throw new Exception(message); }
    private static void Test(string name, Action test) { test(); passed++; Console.WriteLine("PASS " + name); }
    private static void Throws<T>(Action action) where T : Exception
    {
        try { action(); } catch (T) { return; } throw new Exception("Expected " + typeof(T).Name);
    }
    private static byte[] Reply(params byte[][] devices)
    {
        using (var memory = new MemoryStream())
        {
            memory.Write(new byte[] { 1, 17, 0, 5, 0, 0, 0, 0, 0, 0, 0, (byte)devices.Length }, 0, 12);
            foreach (var device in devices) memory.Write(device, 0, device.Length);
            return memory.ToArray();
        }
    }
    private static byte[] Device(string busId, int interfaceCount)
    {
        byte[] result = new byte[312 + interfaceCount * 4];
        Encoding.UTF8.GetBytes("/sys/devices/platform/usb1/" + busId).CopyTo(result, 0);
        Encoding.ASCII.GetBytes(busId).CopyTo(result, 256);
        result[291] = 1; result[295] = 2; result[299] = 3;
        result[300] = 0x04; result[301] = 0x5e; result[302] = 0x02; result[303] = 0xea;
        result[306] = 255; result[309] = 1; result[310] = 1; result[311] = (byte)interfaceCount;
        for (int i = 0; i < interfaceCount; i++) result[312 + i * 4] = 3;
        return result;
    }
    private static System.Collections.Generic.List<UsbDevice> Read(byte[] bytes)
    { using (var s = new FragmentedStream(bytes)) return UsbIpDiscovery.ReadReplyAsync(s, CancellationToken.None).GetAwaiter().GetResult(); }

    [DllImport("shell32.dll", SetLastError = true)] private static extern IntPtr CommandLineToArgvW([MarshalAs(UnmanagedType.LPWStr)] string command, out int argc);
    [DllImport("kernel32.dll")] private static extern IntPtr LocalFree(IntPtr memory);

    private static int Main()
    {
        try
        {
            Test("fragmented USB/IP reads and network byte order", delegate
            {
                var devices = Read(Reply(Device("1-2.3", 2)));
                Assert(devices.Count == 1 && devices[0].BusId == "1-2.3", "Bus ID was not retained.");
                Assert(devices[0].VendorProduct == "045e:02ea" && devices[0].Speed == "480 Mbps", "Wrong network byte order.");
                Assert(devices[0].Interfaces == "HID / controller", "Interface class was not decoded.");
            });
            Test("multiple device interface alignment", delegate { Assert(Read(Reply(Device("1-1", 3), Device("1-2", 0)))[1].BusId == "1-2", "Interface bytes shifted next record."); });
            Test("empty device list", delegate { Assert(Read(Reply()).Count == 0, "Empty list not accepted."); });
            Test("bounded device count", delegate { var b = Reply(); b[10] = 1; b[11] = 1; Throws<InvalidDataException>(() => Read(b)); });
            Test("protocol mismatch rejected", delegate { var b = Reply(); b[1] = 0; Throws<InvalidDataException>(() => Read(b)); });
            Test("wrong operation rejected", delegate { var b = Reply(); b[3] = 3; Throws<InvalidDataException>(() => Read(b)); });
            Test("server error needs only common header", delegate { Throws<InvalidDataException>(() => Read(new byte[] { 1, 17, 0, 5, 0, 0, 0, 1 })); });
            Test("truncated interface rejected", delegate { var b = Reply(Device("1-1", 2)); Throws<EndOfStreamException>(() => Read(b.Take(b.Length - 1).ToArray())); });
            Test("unterminated bus ID rejected", delegate { var d = Device("1-1", 0); for (int i = 256; i < 288; i++) d[i] = (byte)'1'; Throws<InvalidDataException>(() => Read(Reply(d))); });
            Test("duplicate bus ID rejected", delegate { Throws<InvalidDataException>(() => Read(Reply(Device("1-1", 0), Device("1-1", 0)))); });
            Test("bus ID command injection rejected", delegate { Throws<ArgumentException>(() => Validation.BusId("1-2;reboot")); Throws<ArgumentException>(() => Validation.Host("-oProxyCommand=calc")); Throws<ArgumentException>(() => Validation.User("root;reboot")); });
            Test("CreateProcess argument escaping round-trip", delegate
            {
                var expected = new[] { "program.exe", "", "C:\\a folder\\", "a\"b", "one\\\\\"two", "& whoami", "$(x)", "雪" };
                int count; IntPtr argv = CommandLineToArgvW(String.Join(" ", expected.Select(Commands.Quote).ToArray()), out count);
                Assert(argv != IntPtr.Zero, "CommandLineToArgvW failed.");
                try { Assert(count == expected.Length, "Argument count changed."); for (int i = 0; i < count; i++) Assert(Marshal.PtrToStringUni(Marshal.ReadIntPtr(argv, i * IntPtr.Size)) == expected[i], "Argument changed: " + i); }
                finally { LocalFree(argv); }
            });
            Test("imported-device parser with IPv6 and 3-digit port", delegate
            {
                string output = "Imported USB devices\n====================\nPort 01: device in use at high-speed\n         Xbox Controller\n           -> usbip://encoder-pi.example:3240/1-2\n           -> remote bus/dev: 001/002\n           -> mode: low-latency\nPort 123: device in use at full-speed\n         Arcade\n           -> usbip://[fe80::1]:3240/1-3\n";
                var d = UsbIpDriver.ParsePorts(output); Assert(d.Count == 2 && d[0].Port == 1 && d[1].Port == 123 && d[1].Host == "[fe80::1]", "Imported ports parsed incorrectly.");
                Assert(d[0].BusId == "1-2" && d[0].Description == "Xbox Controller", "Identity parsed incorrectly.");
            });
            Test("empty imports accepted, unknown and partial states rejected", delegate
            {
                Assert(UsbIpDriver.ParsePorts("").Count == 0, "No imported devices is valid.");
                Throws<InvalidDataException>(() => UsbIpDriver.ParsePorts("Port 01: device in use at high-speed\nXbox\n"));
                Throws<InvalidDataException>(() => UsbIpDriver.ParsePorts("unexpected success format"));
            });
            Test("real loopback DEVLIST exchange", delegate { Loopback().GetAwaiter().GetResult(); });
            Console.WriteLine(passed + " tests passed."); return 0;
        }
        catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }

    private static async Task Loopback()
    {
        var listener = new TcpListener(IPAddress.Loopback, 0); listener.Start();
        try
        {
            int port = ((IPEndPoint)listener.LocalEndpoint).Port;
            Task server = Task.Run(async delegate
            {
                using (var client = await listener.AcceptTcpClientAsync())
                using (var stream = client.GetStream())
                {
                    byte[] request = await UsbIpDiscovery.ExactAsync(stream, 8, CancellationToken.None);
                    Assert(request.SequenceEqual(new byte[] { 1, 17, 128, 5, 0, 0, 0, 0 }), "Client sent wrong DEVLIST request.");
                    var payload = Reply(Device("1-4", 1));
                    for (int i = 0; i < payload.Length; i += 7) await stream.WriteAsync(payload, i, Math.Min(7, payload.Length - i));
                }
            });
            var response = await UsbIpDiscovery.ListAsync("127.0.0.1", port, CancellationToken.None);
            await server; Assert(response.Count == 1 && response[0].BusId == "1-4", "Loopback discovery failed.");
        }
        finally { listener.Stop(); }
    }
    private sealed class FragmentedStream : MemoryStream
    {
        public FragmentedStream(byte[] bytes) : base(bytes) { }
        public override Task<int> ReadAsync(byte[] buffer, int offset, int count, CancellationToken cancellation)
        { return base.ReadAsync(buffer, offset, Math.Min(count, 3), cancellation); }
    }
}

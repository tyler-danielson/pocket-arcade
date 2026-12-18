using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Xml.Serialization;

namespace UsbFree
{
    public sealed class Settings
    {
        public string Host = "encoder-pi.example";
        public int UsbPort = 3240;
        public string User = "arcade";
        public int SshPort = 22;
        public string IdentityFile = "";
        public string DriverPath = "";
        public bool LowLatency = true;
        public static string FilePath { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "UsbFree", "settings.xml"); } }
        public static Settings Load()
        {
            try { using (var stream = File.OpenRead(FilePath)) return (Settings)new XmlSerializer(typeof(Settings)).Deserialize(stream); }
            catch (IOException) { return new Settings(); } catch (InvalidOperationException) { return new Settings(); } catch (UnauthorizedAccessException) { return new Settings(); }
        }
        public void Save()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(FilePath));
            string temporary = FilePath + ".tmp";
            using (var stream = File.Create(temporary)) new XmlSerializer(typeof(Settings)).Serialize(stream, this);
            if (File.Exists(FilePath)) File.Replace(temporary, FilePath, null);
            else File.Move(temporary, FilePath);
        }
    }

    public sealed class MainForm : Form
    {
        private readonly Color Ink = Color.FromArgb(27, 45, 59);
        private readonly Color Accent = Color.FromArgb(0, 111, 101);
        private readonly TextBox host = new TextBox();
        private readonly NumericUpDown usbPort = new NumericUpDown { Minimum = 1024, Maximum = 65535, Value = 3240, Width = 90 };
        private readonly TextBox username = new TextBox();
        private readonly NumericUpDown sshPort = new NumericUpDown { Minimum = 1, Maximum = 65535, Value = 22, Width = 90 };
        private readonly TextBox identity = new TextBox();
        private readonly TextBox driver = new TextBox();
        private readonly CheckBox lowLatency = new CheckBox { Text = "Low-latency receive mode for controllers", AutoSize = true, Checked = true };
        private readonly Label driverStatus = new Label { AutoSize = true, Text = "Windows USB driver: not checked" };
        private readonly Label status = new Label { Dock = DockStyle.Fill, Text = "Enter your Pi address and select Refresh devices.", AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
        private readonly TextBox log = new TextBox { Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, BackColor = Color.White, BorderStyle = BorderStyle.FixedSingle };
        private readonly DataGridView exported = Grid();
        private readonly DataGridView imported = Grid();
        private readonly DataGridView pi = Grid();
        private readonly DataGridView adb = Grid();
        private readonly Button attach = new Button { Text = "Connect to Windows", AutoSize = true };
        private readonly Button detach = new Button { Text = "Disconnect selected", AutoSize = true };
        private readonly Button share = new Button { Text = "Share selected USB", AutoSize = true };
        private readonly Button unshare = new Button { Text = "Return USB to Pi", AutoSize = true };
        private readonly Button installApk = new Button { Text = "Install an APK…", AutoSize = true };
        private readonly Button cancel = new Button { Text = "Cancel operation", AutoSize = true, Enabled = false };
        private readonly List<Control> actions = new List<Control>();
        private readonly CancellationTokenSource lifetime = new CancellationTokenSource();
        private CancellationTokenSource operation;
        private bool busy;
        private bool driverReady;
        private readonly bool preview;

        public MainForm(bool previewMode)
        {
            preview = previewMode;
            Text = "USB Free"; MinimumSize = new Size(900, 700); Size = new Size(1120, 840);
            StartPosition = FormStartPosition.CenterScreen; Font = new Font("Segoe UI", 10);
            AutoScaleMode = AutoScaleMode.Dpi; BackColor = Color.FromArgb(242, 245, 247); ForeColor = Ink;
            var settings = preview ? new Settings() : Settings.Load();
            host.Text = settings.Host; username.Text = settings.User; identity.Text = settings.IdentityFile;
            usbPort.Value = Math.Max(1024, Math.Min(65535, settings.UsbPort));
            sshPort.Value = Math.Max(1, Math.Min(65535, settings.SshPort));
            driver.Text = settings.DriverPath; lowLatency.Checked = settings.LowLatency;
            if (String.IsNullOrEmpty(driver.Text))
            {
                string candidate = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "USBip", "usbip.exe");
                if (File.Exists(candidate)) driver.Text = candidate;
            }
            Build();
            exported.SelectionChanged += delegate { UpdateActions(); }; imported.SelectionChanged += delegate { UpdateActions(); };
            pi.SelectionChanged += delegate { UpdateActions(); }; adb.SelectionChanged += delegate { UpdateActions(); };
            driver.TextChanged += delegate { driverReady = false; imported.DataSource = null; driverStatus.Text = "Windows USB driver: check required"; UpdateActions(); };
            host.TextChanged += delegate { InvalidateRemoteInventory(); };
            usbPort.ValueChanged += delegate { InvalidateRemoteInventory(); };
            username.TextChanged += delegate { InvalidateRemoteInventory(); };
            sshPort.ValueChanged += delegate { InvalidateRemoteInventory(); };
            identity.TextChanged += delegate { InvalidateRemoteInventory(); };
            FormClosing += delegate { lifetime.Cancel(); if (operation != null) operation.Cancel(); };
            UpdateActions();
        }

        private void Build()
        {
            var root = new TableLayoutPanel { Dock = DockStyle.Fill, RowCount = 5, ColumnCount = 1, Padding = new Padding(22) };
            root.RowStyles.Add(new RowStyle(SizeType.Absolute, 75));
            root.RowStyles.Add(new RowStyle(SizeType.Absolute, 54));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            root.RowStyles.Add(new RowStyle(SizeType.Absolute, 34));
            root.RowStyles.Add(new RowStyle(SizeType.Absolute, 105));
            Controls.Add(root);
            var header = new Panel { Dock = DockStyle.Fill };
            header.Controls.Add(new Label { Text = "USB Free", Font = new Font("Segoe UI", 24, FontStyle.Bold), AutoSize = true, Location = new Point(0, 0), ForeColor = Accent });
            header.Controls.Add(new Label { Text = "Your Pi’s USB devices, on this PC.", AutoSize = true, Location = new Point(3, 45) });
            root.Controls.Add(header, 0, 0);

            var connection = new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false, Padding = new Padding(0, 9, 0, 0) };
            connection.Controls.Add(LabelFor("Pi address")); host.Width = 280; connection.Controls.Add(host);
            connection.Controls.Add(LabelFor("USB/IP port")); connection.Controls.Add(usbPort);
            var save = MakeButton("Save settings", delegate { ReadSettings().Save(); Log("Settings saved. No passwords are stored."); });
            connection.Controls.Add(save); root.Controls.Add(connection, 0, 1);

            var tabs = new TabControl { Dock = DockStyle.Fill, Padding = new Point(18, 8) };
            root.Controls.Add(tabs, 0, 2);
            BuildShared(tabs); BuildPi(tabs); BuildAdb(tabs); BuildSettings(tabs);
            var footer = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2 };
            footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); footer.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            footer.Controls.Add(status, 0, 0); footer.Controls.Add(cancel, 1, 0);
            cancel.Click += delegate { if (operation != null) operation.Cancel(); };
            root.Controls.Add(footer, 0, 3); root.Controls.Add(log, 0, 4);
            actions.Add(host); actions.Add(usbPort); actions.Add(username); actions.Add(sshPort); actions.Add(identity); actions.Add(driver); actions.Add(lowLatency);
        }

        private void BuildShared(TabControl tabs)
        {
            var page = Page(tabs, "Shared USB");
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 6, Padding = new Padding(12) };
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 35));
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 55));
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 32));
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 45));
            page.Controls.Add(layout);
            layout.Controls.Add(new Label { Text = "Devices exported by your Pi. Share a device from the “On the Pi” tab first.", Dock = DockStyle.Fill }, 0, 0);
            var controls = Flow();
            controls.Controls.Add(MakeAsyncButton("Refresh devices", RefreshExports));
            attach.Click += async delegate { await RunAction(Attach); }; actions.Add(attach); controls.Controls.Add(attach);
            layout.Controls.Add(controls, 0, 1);
            AddColumn(exported, "BusId", "Pi USB port", 90); AddColumn(exported, "VendorProduct", "Vendor : product", 140);
            AddColumn(exported, "Class", "Device class", 160); AddColumn(exported, "Interfaces", "Interfaces", 230); AddColumn(exported, "Speed", "USB link", 110);
            layout.Controls.Add(exported, 0, 2);
            layout.Controls.Add(new Label { Text = "Connected to Windows", Dock = DockStyle.Fill, Font = new Font(Font, FontStyle.Bold), Padding = new Padding(0, 7, 0, 0) }, 0, 3);
            var localControls = Flow(); localControls.Controls.Add(MakeAsyncButton("Refresh connections", RefreshPorts));
            detach.Click += async delegate { await RunAction(Detach); }; actions.Add(detach); localControls.Controls.Add(detach);
            layout.Controls.Add(localControls, 0, 4);
            AddColumn(imported, "Port", "Windows port", 105); AddColumn(imported, "Host", "Pi / server", 150); AddColumn(imported, "BusId", "Pi USB port", 110); AddColumn(imported, "Description", "Device", 370);
            layout.Controls.Add(imported, 0, 5);
        }

        private void BuildPi(TabControl tabs)
        {
            var page = Page(tabs, "On the Pi"); var layout = PageLayout(page);
            layout.Controls.Add(new Label { Text = "Manage USB over SSH. Disconnect from Windows and return USB to the Pi before unplugging or swapping it.", Dock = DockStyle.Fill }, 0, 0);
            var controls = Flow(); controls.Controls.Add(MakeAsyncButton("Refresh Pi inventory", RefreshPi));
            share.Click += async delegate { await RunAction(Share); }; unshare.Click += async delegate { await RunAction(Unshare); };
            actions.Add(share); actions.Add(unshare); controls.Controls.Add(share); controls.Controls.Add(unshare); layout.Controls.Add(controls, 0, 1);
            AddColumn(pi, "busid", "Pi USB port", 100); AddColumn(pi, "Identity", "Vendor : product", 150); AddColumn(pi, "Name", "Device", 350); AddColumn(pi, "State", "Ownership", 150);
            layout.Controls.Add(pi, 0, 2);
            layout.Controls.Add(new Label { Text = "Requires the USB Free Pi setup and key-based SSH login. The helper blocks explicit sharing of hubs, network adapters, and mounted storage.", Dock = DockStyle.Fill, Padding = new Padding(0, 8, 0, 0) }, 0, 3);
        }

        private void BuildAdb(TabControl tabs)
        {
            var page = Page(tabs, "Android (ADB)"); var layout = PageLayout(page);
            layout.Controls.Add(new Label { Text = "Use Android Debug Bridge on the Pi for APK sideloading. Keep the touchscreen’s USB connection local to the Pi.", Dock = DockStyle.Fill }, 0, 0);
            var controls = Flow(); controls.Controls.Add(MakeAsyncButton("Check Android devices", RefreshAdb));
            installApk.Click += async delegate { await RunAction(InstallApk); }; actions.Add(installApk); controls.Controls.Add(installApk);
            layout.Controls.Add(controls, 0, 1);
            AddColumn(adb, "serial", "Device serial", 270); AddColumn(adb, "state", "ADB state", 150); AddColumn(adb, "Model", "Model", 290);
            layout.Controls.Add(adb, 0, 2);
            layout.Controls.Add(new Label { Text = "Enable USB debugging and approve the Pi’s RSA key on the touchscreen once. “unauthorized” means approval is still needed. APK installation requires selecting a device and a file.", Dock = DockStyle.Fill, Padding = new Padding(0, 8, 0, 0) }, 0, 3);
        }

        private void BuildSettings(TabControl tabs)
        {
            var page = Page(tabs, "Setup & driver");
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 10, Padding = new Padding(18), AutoScroll = true };
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 145)); layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 130));
            for (int i = 0; i < 9; i++) layout.RowStyles.Add(new RowStyle(SizeType.Absolute, i == 7 ? 74 : 40));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100)); page.Controls.Add(layout);
            layout.Controls.Add(LabelFor("Windows USB/IP"), 0, 0); driver.Dock = DockStyle.Fill; layout.Controls.Add(driver, 1, 0);
            layout.Controls.Add(MakeButton("Browse…", delegate { Browse(driver, "usbip.exe|usbip.exe|Executables|*.exe"); }), 2, 0);
            layout.Controls.Add(driverStatus, 1, 1); layout.Controls.Add(MakeAsyncButton("Check driver", CheckDriver), 2, 1);
            layout.Controls.Add(lowLatency, 1, 2);
            layout.Controls.Add(LabelFor("Pi SSH username"), 0, 3); username.Dock = DockStyle.Fill; layout.Controls.Add(username, 1, 3);
            layout.Controls.Add(LabelFor("SSH port"), 0, 4); layout.Controls.Add(sshPort, 1, 4);
            layout.Controls.Add(LabelFor("SSH private key"), 0, 5); identity.Dock = DockStyle.Fill; layout.Controls.Add(identity, 1, 5);
            layout.Controls.Add(MakeButton("Browse…", delegate { Browse(identity, "All files|*.*"); }), 2, 5);
            var official = new LinkLabel { Text = "Get the official signed usbip-win2 driver", AutoSize = true };
            official.LinkClicked += delegate { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("https://github.com/vadimgrn/usbip-win2/releases") { UseShellExecute = true }); };
            layout.Controls.Add(official, 1, 6);
            var instructions = new Label { Dock = DockStyle.Fill, Text = "Install the signed x64 package separately, then select its usbip.exe. Driver installation may interrupt local USB devices and require a restart. USB Free does not install drivers or change Windows security settings." };
            layout.Controls.Add(instructions, 1, 7); layout.SetColumnSpan(instructions, 2);
            var sshHelp = new Label { Dock = DockStyle.Fill, Text = "SSH: verify the Pi’s host key and set up key-based login in a terminal first. Leave the key field blank to use your SSH agent/default identity. Passwords are never collected or saved here." };
            layout.Controls.Add(sshHelp, 1, 8); layout.SetColumnSpan(sshHelp, 2); layout.SetRowSpan(sshHelp, 2);
        }

        private Settings ReadSettings()
        {
            return new Settings { Host = Validation.Host(host.Text), UsbPort = (int)usbPort.Value, User = username.Text.Trim(),
                SshPort = (int)sshPort.Value, IdentityFile = identity.Text.Trim(), DriverPath = driver.Text.Trim(), LowLatency = lowLatency.Checked };
        }
        private PiConnection Connection()
        {
            return new PiConnection { Host = host.Text, User = username.Text, Port = (int)sshPort.Value, IdentityFile = identity.Text.Trim() };
        }
        private UsbIpDriver Driver() { return new UsbIpDriver(driver.Text.Trim()); }
        private CancellationToken Token { get { return operation == null ? lifetime.Token : operation.Token; } }
        private async Task RefreshExports()
        {
            var devices = await UsbIpDiscovery.ListAsync(host.Text, (int)usbPort.Value, Token);
            exported.DataSource = devices; Log(devices.Count + " exported USB device(s) on " + host.Text + ".");
        }
        private async Task RefreshPorts()
        {
            try { imported.DataSource = await Driver().PortsAsync(Token); Log("Windows USB connections refreshed."); }
            catch { driverReady = false; driverStatus.Text = "Windows USB driver: unavailable or check required"; imported.DataSource = null; throw; }
        }
        private async Task CheckDriver()
        {
            driverReady = false;
            string version = await Driver().CheckAsync(Token); driverReady = true;
            driverStatus.Text = "Windows USB driver: ready (" + version + ")";
            await RefreshPorts(); Log("The Windows virtual USB driver answered successfully.");
        }
        private async Task Attach()
        {
            UsbDevice device = Selected<UsbDevice>(exported); if (device == null) return;
            if (!driverReady) throw new InvalidOperationException("Check the Windows USB driver in Setup & driver first.");
            var current = await UsbIpDiscovery.ListAsync(host.Text, (int)usbPort.Value, Token);
            if (!current.Any(d => d.BusId == device.BusId && d.VendorProduct == device.VendorProduct && d.Path == device.Path))
            {
                exported.DataSource = current;
                throw new InvalidOperationException("That Pi USB port changed. Review the refreshed list and select the device again.");
            }
            int port = await Driver().AttachAsync(host.Text, (int)usbPort.Value, device.BusId, lowLatency.Checked, Token);
            Log("Attached Pi USB " + device.BusId + " to Windows port " + port + "."); await RefreshPorts();
        }
        private async Task Detach()
        {
            ImportedDevice device = Selected<ImportedDevice>(imported); if (device == null) return;
            if (MessageBox.Show(this, "Disconnect Windows port " + device.Port + " (" + device.Host + "/" + device.BusId + ")? Close apps using this USB device first.", "Disconnect USB", MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
            // Re-read before mutating: a stale port may now refer to a different device.
            var current = await Driver().PortsAsync(Token);
            if (!current.Any(d => d.Port == device.Port && d.Host == device.Host && d.TcpPort == device.TcpPort && d.BusId == device.BusId))
                throw new InvalidOperationException("That Windows port changed. Refresh connections and select the device again.");
            await Driver().DetachAsync(device.Port, Token); Log("Disconnected Windows port " + device.Port + "."); await RefreshPorts();
        }
        private async Task RefreshPi()
        {
            pi.DataSource = (await Connection().InventoryAsync(Token)).devices; Log("Pi physical USB inventory refreshed.");
        }
        private async Task Share()
        {
            PiDevice device = Selected<PiDevice>(pi); if (device == null) return;
            if (!device.shareable) throw new InvalidOperationException("This USB device is protected: " + String.Join(", ", (device.share_block_reasons ?? new List<string>()).ToArray()));
            string message = "Share " + device.Name + " (" + device.busid + ", " + device.Identity + ") with the network? The Pi will release its local use of this device.";
            message += "\r\n\r\nDisconnect from Windows and return USB to the Pi before unplugging or swapping it. Otherwise a replacement in this port may remain shared.";
            if (device.requires_sensitive_confirmation) message += "\r\nThis is a keyboard or storage device; verify that it is safe to release.";
            if (MessageBox.Show(this, message, "Share selected USB", MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
            await Connection().ShareAsync(device, device.requires_sensitive_confirmation, Token); Log("Shared Pi USB " + device.busid + "."); await RefreshPi();
        }
        private async Task Unshare()
        {
            PiDevice device = Selected<PiDevice>(pi); if (device == null) return;
            if (MessageBox.Show(this, "Return " + device.busid + " to local Pi use? Disconnect it from Windows first.", "Return USB to Pi", MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
            await Connection().UnshareAsync(device, Token); Log("Returned USB " + device.busid + " to the Pi."); await RefreshPi();
        }
        private async Task RefreshAdb()
        {
            adb.DataSource = (await Connection().AdbAsync(Token)).devices; Log("Android USB authorization state refreshed from the Pi.");
        }
        private async Task InstallApk()
        {
            AdbDevice device = Selected<AdbDevice>(adb); if (device == null) return;
            if (device.state != "device") throw new InvalidOperationException("The touchscreen must show ADB state ‘device’ before installing an APK.");
            string script = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", "..", "scripts", "Install-AndroidApk.ps1"));
            if (!File.Exists(script)) throw new FileNotFoundException("The APK installer script is not present in this bundle.", script);
            using (var picker = new OpenFileDialog { Filter = "Android packages (*.apk)|*.apk", Title = "Select the APK to install" })
            {
                if (picker.ShowDialog(this) != DialogResult.OK) return;
                if (MessageBox.Show(this, "Install " + Path.GetFileName(picker.FileName) + " on Android device " + device.serial + "?", "Install selected APK", MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
                // The script's CLI is deliberately kept outside the USB/IP core. It owns APK upload, install, and cleanup.
                var args = new List<string> { "-NoProfile", "-NoExit", "-ExecutionPolicy", "Bypass", "-File", script, "-HostName", Validation.Host(host.Text), "-UserName", Validation.User(username.Text), "-Serial", device.serial, "-ApkPath", picker.FileName, "-Port", ((int)sshPort.Value).ToString() };
                if (!String.IsNullOrWhiteSpace(identity.Text)) { args.Add("-IdentityFile"); args.Add(identity.Text.Trim()); }
                string powershell = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
                System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(powershell, String.Join(" ", args.Select(Commands.Quote).ToArray())) { UseShellExecute = true });
                Log("APK installer opened in its own terminal. Read its result, then refresh Android devices here.");
                await Task.FromResult(0);
            }
        }

        private async Task RunAction(Func<Task> action)
        {
            if (busy) return; busy = true; operation = CancellationTokenSource.CreateLinkedTokenSource(lifetime.Token);
            UpdateActions(); status.Text = "Working…";
            try { await action(); if (!IsDisposed) status.Text = "Ready."; }
            catch (OperationCanceledException) { if (!IsDisposed) { Log("Operation cancelled. Refresh connection state before retrying a device change."); status.Text = "Cancelled."; } }
            catch (Exception ex) { if (!IsDisposed) { Log(ex.Message); status.Text = "Action did not complete. See details below."; MessageBox.Show(this, ex.Message, "USB Free", MessageBoxButtons.OK, MessageBoxIcon.Information); } }
            finally { operation.Dispose(); operation = null; busy = false; if (!IsDisposed) UpdateActions(); }
        }
        private void InvalidateRemoteInventory()
        {
            exported.DataSource = null; pi.DataSource = null; adb.DataSource = null;
            status.Text = "Connection settings changed. Refresh device inventory before selecting an action.";
            UpdateActions();
        }
        private void UpdateActions()
        {
            foreach (var action in actions) action.Enabled = !busy;
            attach.Enabled = !busy && driverReady && Selected<UsbDevice>(exported) != null;
            detach.Enabled = !busy && Selected<ImportedDevice>(imported) != null;
            var selectedPi = Selected<PiDevice>(pi);
            share.Enabled = !busy && selectedPi != null && !selectedPi.bound_to_usbip;
            unshare.Enabled = !busy && selectedPi != null && selectedPi.bound_to_usbip;
            var selectedAdb = Selected<AdbDevice>(adb);
            installApk.Enabled = !busy && selectedAdb != null && selectedAdb.state == "device";
            cancel.Enabled = busy;
        }
        private void Log(string message)
        {
            if (log.TextLength > 60000) log.Text = log.Text.Substring(log.TextLength - 30000);
            log.AppendText(DateTime.Now.ToString("HH:mm:ss") + "  " + message + Environment.NewLine);
        }
        private Button MakeButton(string text, Action action)
        {
            var b = new Button { Text = text, AutoSize = true, Padding = new Padding(4, 1, 4, 1) };
            b.Click += delegate { try { action(); } catch (Exception ex) { MessageBox.Show(this, ex.Message, "USB Free"); } }; actions.Add(b); return b;
        }
        private Button MakeAsyncButton(string text, Func<Task> action)
        {
            var b = new Button { Text = text, AutoSize = true, Padding = new Padding(4, 1, 4, 1) };
            b.Click += async delegate { await RunAction(action); }; actions.Add(b); return b;
        }
        private static void Browse(TextBox target, string filter)
        {
            using (var dialog = new OpenFileDialog { Filter = filter }) if (dialog.ShowDialog() == DialogResult.OK) target.Text = dialog.FileName;
        }
        private static T Selected<T>(DataGridView grid) where T : class
        { return grid.CurrentRow == null ? null : grid.CurrentRow.DataBoundItem as T; }
        private static DataGridView Grid()
        {
            return new DataGridView { Dock = DockStyle.Fill, AutoGenerateColumns = false, ReadOnly = true, MultiSelect = false,
                AllowUserToAddRows = false, AllowUserToDeleteRows = false, AllowUserToResizeRows = false,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect, RowHeadersVisible = false,
                BackgroundColor = Color.White, BorderStyle = BorderStyle.FixedSingle, RowTemplate = { Height = 30 },
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill };
        }
        private static void AddColumn(DataGridView grid, string property, string header, int width)
        { grid.Columns.Add(new DataGridViewTextBoxColumn { DataPropertyName = property, HeaderText = header, FillWeight = width, MinimumWidth = Math.Min(width, 100) }); }
        private static TabPage Page(TabControl tabs, string title)
        { var page = new TabPage(title) { BackColor = Color.White }; tabs.TabPages.Add(page); return page; }
        private static Label LabelFor(string value) { return new Label { Text = value, AutoSize = true, Margin = new Padding(3, 5, 10, 0) }; }
        private static FlowLayoutPanel Flow() { return new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false }; }
        private static TableLayoutPanel PageLayout(TabPage page)
        {
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, RowCount = 4, ColumnCount = 1, Padding = new Padding(12) };
            layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 48)); layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100)); layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 75)); page.Controls.Add(layout); return layout;
        }
        internal void VerifySmokeState()
        {
            // Exercise the stale-endpoint guard with in-memory rows only; never contact a host.
            exported.DataSource = new List<UsbDevice> { new UsbDevice { BusId = "1-2", VendorProduct = "045e:02ea", Path = "/test" } };
            driverReady = true; UpdateActions();
            if (!attach.Enabled) throw new InvalidOperationException("Smoke check could not select the test device.");
            host.Text = "different-pi.example";
            if (exported.DataSource != null || attach.Enabled) throw new InvalidOperationException("Changing the endpoint retained a stale USB action.");
            imported.DataSource = new List<ImportedDevice> { new ImportedDevice { Port = 1, Host = "encoder-pi.example", BusId = "1-2" } };
            driver.Text = "C:\\different-driver\\usbip.exe";
            if (imported.DataSource != null || detach.Enabled || driverReady) throw new InvalidOperationException("Changing the driver retained stale connection state.");
        }
    }

    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
            bool screenshot = args.Length == 2 && args[0] == "--screenshot";
            bool smoke = args.Length == 1 && args[0] == "--smoke-test";
            if (args.Length > 0 && !screenshot && !smoke) return 2;
            using (var form = new MainForm(screenshot || smoke))
            {
                if (screenshot || smoke)
                {
                    form.ShowInTaskbar = false; form.Opacity = 0;
                    form.Shown += delegate
                    {
                        form.BeginInvoke((Action)delegate
                        {
                            if (smoke) form.VerifySmokeState();
                            if (screenshot) using (var bitmap = new Bitmap(form.Width, form.Height))
                            { form.DrawToBitmap(bitmap, new Rectangle(0, 0, form.Width, form.Height)); bitmap.Save(Path.GetFullPath(args[1])); }
                            form.Close();
                        });
                    };
                }
                Application.Run(form);
            }
            return 0;
        }
    }
}

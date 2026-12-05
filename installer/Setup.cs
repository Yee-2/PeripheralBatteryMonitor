using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace PeripheralBatteryMonitorSetup
{
    internal sealed class InstallOptions
    {
        public string InstallDir;
        public bool CreateDesktopShortcut = true;
        public bool CreateStartMenuShortcut = true;
        public bool AutoStart = true;
        public bool RunAfterInstall = true;
        public bool Silent = false;
    }

    internal static class SetupProgram
    {
        internal const string AppDisplayName = "外设电量监控";
        internal const string AppVersion = "3.0.4";
        internal const string ExeName = "PeripheralBatteryMonitor.exe";
        internal const string UninstName = "Uninstall.exe";
        private const string RegRunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
        private const string RegUninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\PeripheralBatteryMonitor";

        [STAThread]
        private static int Main(string[] args)
        {
            InstallOptions opts = new InstallOptions();
            opts.InstallDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Programs",
                "PeripheralBatteryMonitor"
            );

            foreach (string raw in args)
            {
                string arg = raw.Trim();
                string up = arg.ToUpperInvariant();
                if (up == "/S" || up == "-S" || up == "--SILENT") opts.Silent = true;
                else if (up == "/NOSHORTCUTS")
                {
                    opts.CreateDesktopShortcut = false;
                    opts.CreateStartMenuShortcut = false;
                }
                else if (up == "/NOAUTOSTART") opts.AutoStart = false;
                else if (up == "/NORUN") opts.RunAfterInstall = false;
                else if (up.StartsWith("/D=") && arg.Length > 3)
                {
                    opts.InstallDir = arg.Substring(3).Trim('"');
                }
            }

            if (opts.Silent)
            {
                try
                {
                    PerformInstall(opts, null);
                    return 0;
                }
                catch
                {
                    return 1;
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            using (SetupForm form = new SetupForm(opts))
            {
                Application.Run(form);
            }
            return 0;
        }

        internal static void PerformInstall(InstallOptions opts, Action<int, string> report)
        {
            if (report != null) report(5, "正在检查运行中的旧版本进程...");
            foreach (Process p in Process.GetProcessesByName("PeripheralBatteryMonitor"))
            {
                try
                {
                    p.Kill();
                    p.WaitForExit(3000);
                }
                catch { }
            }
            Thread.Sleep(250);

            string targetDir = Path.GetFullPath(opts.InstallDir);
            Directory.CreateDirectory(targetDir);

            if (report != null) report(12, "正在解压程序文件...");
            Assembly asm = Assembly.GetExecutingAssembly();
            long totalBytes = 0;
            using (Stream resStream = asm.GetManifestResourceStream("app_payload.zip"))
            {
                if (resStream == null)
                {
                    throw new InvalidOperationException("安装包缺少内置程序资源 app_payload.zip");
                }
                using (ZipArchive archive = new ZipArchive(resStream, ZipArchiveMode.Read))
                {
                    int total = Math.Max(1, archive.Entries.Count);
                    int done = 0;
                    foreach (ZipArchiveEntry entry in archive.Entries)
                    {
                        string destPath = Path.GetFullPath(Path.Combine(targetDir, entry.FullName));
                        if (!destPath.StartsWith(targetDir, StringComparison.OrdinalIgnoreCase))
                        {
                            continue;
                        }
                        if (string.IsNullOrEmpty(entry.Name))
                        {
                            Directory.CreateDirectory(destPath);
                        }
                        else
                        {
                            string parent = Path.GetDirectoryName(destPath);
                            if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
                            entry.ExtractToFile(destPath, true);
                            totalBytes += entry.Length;
                        }
                        done++;
                        int pct = 12 + (int)((done * 74.0) / total);
                        if (report != null && (done % 12 == 0 || done == total))
                        {
                            report(pct, "正在安装：" + entry.Name);
                        }
                    }
                }
            }

            string exePath = Path.Combine(targetDir, ExeName);
            string uninstPath = Path.Combine(targetDir, UninstName);

            if (report != null) report(90, "正在创建系统快捷方式...");
            if (opts.CreateDesktopShortcut)
            {
                string desktopLnk = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                    AppDisplayName + ".lnk"
                );
                CreateShortcut(desktopLnk, exePath, "", targetDir, exePath, "实时监控鼠标、耳机、键盘电量与参数调节");
            }

            if (opts.CreateStartMenuShortcut)
            {
                string menuDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    AppDisplayName
                );
                Directory.CreateDirectory(menuDir);
                CreateShortcut(
                    Path.Combine(menuDir, AppDisplayName + ".lnk"),
                    exePath, "", targetDir, exePath, "外设电量监控"
                );
                if (File.Exists(uninstPath))
                {
                    CreateShortcut(
                        Path.Combine(menuDir, "卸载 " + AppDisplayName + ".lnk"),
                        uninstPath, "", targetDir, uninstPath, "卸载外设电量监控"
                    );
                }
            }

            if (report != null) report(95, "正在写入系统注册信息...");
            try
            {
                using (RegistryKey runKey = Registry.CurrentUser.CreateSubKey(RegRunKey))
                {
                    if (runKey != null)
                    {
                        if (opts.AutoStart)
                        {
                            runKey.SetValue("PeripheralBatteryMonitor", "\"" + exePath + "\" --minimized", RegistryValueKind.String);
                        }
                        else
                        {
                            runKey.DeleteValue("PeripheralBatteryMonitor", false);
                        }
                    }
                }
            }
            catch { }

            using (RegistryKey unKey = Registry.CurrentUser.CreateSubKey(RegUninstallKey))
            {
                if (unKey != null)
                {
                    unKey.SetValue("DisplayName", AppDisplayName, RegistryValueKind.String);
                    unKey.SetValue("DisplayVersion", AppVersion, RegistryValueKind.String);
                    unKey.SetValue("Publisher", "Peripheral Battery Monitor", RegistryValueKind.String);
                    unKey.SetValue("DisplayIcon", exePath, RegistryValueKind.String);
                    unKey.SetValue("InstallLocation", targetDir, RegistryValueKind.String);
                    unKey.SetValue("UninstallString", "\"" + uninstPath + "\"", RegistryValueKind.String);
                    unKey.SetValue("QuietUninstallString", "\"" + uninstPath + "\" /S", RegistryValueKind.String);
                    unKey.SetValue("EstimatedSize", (int)Math.Max(1024, totalBytes / 1024), RegistryValueKind.DWord);
                    unKey.SetValue("NoModify", 1, RegistryValueKind.DWord);
                    unKey.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                }
            }

            if (report != null) report(100, "安装成功！");
        }

        private static void CreateShortcut(
            string lnkPath,
            string targetPath,
            string arguments,
            string workingDir,
            string iconLocation,
            string description
        )
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object shortcut = shellType.InvokeMember(
                "CreateShortcut",
                BindingFlags.InvokeMethod,
                null,
                shell,
                new object[] { lnkPath }
            );
            Type scType = shortcut.GetType();
            scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetPath });
            scType.InvokeMember("Arguments", BindingFlags.SetProperty, null, shortcut, new object[] { arguments });
            scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workingDir });
            scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { iconLocation + ",0" });
            scType.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { description });
            scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly InstallOptions _opts;
        private readonly TextBox _txtPath;
        private readonly Button _btnBrowse;
        private readonly CheckBox _chkDesktop;
        private readonly CheckBox _chkStartMenu;
        private readonly CheckBox _chkAutoStart;
        private readonly CheckBox _chkRunNow;
        private readonly ProgressBar _progress;
        private readonly Label _statusLbl;
        private readonly Button _btnInstall;
        private readonly Button _btnCancel;
        private bool _completed = false;

        public SetupForm(InstallOptions opts)
        {
            _opts = opts;
            Text = string.Format("{0} v{1} · 安装向导", SetupProgram.AppDisplayName, SetupProgram.AppVersion);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(540, 390);
            BackColor = Color.FromArgb(11, 17, 32);
            ForeColor = Color.FromArgb(241, 245, 249);
            Font = new Font("Microsoft YaHei UI", 9.5f);

            try
            {
                Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch { }

            // Header banner
            Panel banner = new Panel();
            banner.Dock = DockStyle.Top;
            banner.Height = 86;
            banner.BackColor = Color.FromArgb(17, 24, 39);
            Controls.Add(banner);

            Label hTitle = new Label();
            hTitle.Text = string.Format("{0}  v{1}", SetupProgram.AppDisplayName, SetupProgram.AppVersion);
            hTitle.Font = new Font("Microsoft YaHei UI", 16f, FontStyle.Bold);
            hTitle.ForeColor = Color.FromArgb(248, 250, 252);
            hTitle.Location = new Point(26, 16);
            hTitle.AutoSize = true;
            banner.Controls.Add(hTitle);

            Label hSub = new Label();
            hSub.Text = "支持蓝牙 / 2.4G / 有线外设电量监控 · 桌面宠物悬浮窗 · 品牌全参数调节 · 托盘常驻";
            hSub.Font = new Font("Microsoft YaHei UI", 9f);
            hSub.ForeColor = Color.FromArgb(56, 189, 248);
            hSub.Location = new Point(26, 52);
            hSub.AutoSize = true;
            banner.Controls.Add(hSub);

            Label lblDir = new Label();
            lblDir.Text = "安装目标目录：";
            lblDir.Location = new Point(26, 106);
            lblDir.AutoSize = true;
            Controls.Add(lblDir);

            _txtPath = new TextBox();
            _txtPath.Text = _opts.InstallDir;
            _txtPath.Location = new Point(26, 130);
            _txtPath.Size = new Size(402, 26);
            _txtPath.BackColor = Color.FromArgb(22, 32, 51);
            _txtPath.ForeColor = Color.FromArgb(241, 245, 249);
            _txtPath.BorderStyle = BorderStyle.FixedSingle;
            Controls.Add(_txtPath);

            _btnBrowse = new Button();
            _btnBrowse.Text = "浏览...";
            _btnBrowse.FlatStyle = FlatStyle.Flat;
            _btnBrowse.BackColor = Color.FromArgb(30, 41, 59);
            _btnBrowse.ForeColor = Color.FromArgb(226, 232, 240);
            _btnBrowse.FlatAppearance.BorderColor = Color.FromArgb(51, 65, 85);
            _btnBrowse.Location = new Point(436, 129);
            _btnBrowse.Size = new Size(78, 28);
            _btnBrowse.Click += OnBrowse;
            Controls.Add(_btnBrowse);

            _chkDesktop = MakeCheck("创建桌面快捷方式", 174, true);
            _chkStartMenu = MakeCheck("创建开始菜单快捷方式及卸载入口", 204, true);
            _chkAutoStart = MakeCheck("开机自动启动（随 Windows 登录静默进托盘）", 234, true);
            _chkRunNow = MakeCheck("安装完成后立即启动外设电量监控", 264, true);
            Controls.Add(_chkDesktop);
            Controls.Add(_chkStartMenu);
            Controls.Add(_chkAutoStart);
            Controls.Add(_chkRunNow);

            _progress = new ProgressBar();
            _progress.Location = new Point(26, 302);
            _progress.Size = new Size(488, 14);
            _progress.Style = ProgressBarStyle.Continuous;
            _progress.Visible = false;
            Controls.Add(_progress);

            _statusLbl = new Label();
            _statusLbl.Text = "免管理员权限安装，可随时通过 Windows 应用设置一键卸载。";
            _statusLbl.ForeColor = Color.FromArgb(148, 163, 184);
            _statusLbl.Location = new Point(26, 320);
            _statusLbl.Size = new Size(488, 20);
            Controls.Add(_statusLbl);

            _btnCancel = new Button();
            _btnCancel.Text = "取消";
            _btnCancel.FlatStyle = FlatStyle.Flat;
            _btnCancel.BackColor = Color.FromArgb(30, 41, 59);
            _btnCancel.ForeColor = Color.FromArgb(226, 232, 240);
            _btnCancel.FlatAppearance.BorderColor = Color.FromArgb(51, 65, 85);
            _btnCancel.Location = new Point(314, 344);
            _btnCancel.Size = new Size(92, 34);
            _btnCancel.Click += delegate { Close(); };
            Controls.Add(_btnCancel);

            _btnInstall = new Button();
            _btnInstall.Text = "立即安装";
            _btnInstall.FlatStyle = FlatStyle.Flat;
            _btnInstall.BackColor = Color.FromArgb(2, 132, 199);
            _btnInstall.ForeColor = Color.White;
            _btnInstall.FlatAppearance.BorderSize = 0;
            _btnInstall.Location = new Point(416, 344);
            _btnInstall.Size = new Size(98, 34);
            _btnInstall.Click += OnInstallClick;
            Controls.Add(_btnInstall);
        }

        private CheckBox MakeCheck(string text, int y, bool check)
        {
            CheckBox cb = new CheckBox();
            cb.Text = text;
            cb.Checked = check;
            cb.Location = new Point(26, y);
            cb.Size = new Size(480, 24);
            cb.ForeColor = Color.FromArgb(226, 232, 240);
            return cb;
        }

        private void OnBrowse(object sender, EventArgs e)
        {
            using (FolderBrowserDialog fbd = new FolderBrowserDialog())
            {
                fbd.Description = "选择外设电量监控安装目录";
                fbd.SelectedPath = _txtPath.Text;
                if (fbd.ShowDialog(this) == DialogResult.OK && !string.IsNullOrEmpty(fbd.SelectedPath))
                {
                    string sel = fbd.SelectedPath;
                    if (!sel.EndsWith("PeripheralBatteryMonitor", StringComparison.OrdinalIgnoreCase))
                    {
                        sel = Path.Combine(sel, "PeripheralBatteryMonitor");
                    }
                    _txtPath.Text = sel;
                }
            }
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            if (_completed)
            {
                if (_chkRunNow.Checked)
                {
                    string exe = Path.Combine(_opts.InstallDir, SetupProgram.ExeName);
                    if (File.Exists(exe))
                    {
                        Process.Start(new ProcessStartInfo(exe) { WorkingDirectory = _opts.InstallDir });
                    }
                }
                Close();
                return;
            }

            string target = _txtPath.Text.Trim();
            if (string.IsNullOrEmpty(target))
            {
                MessageBox.Show(this, "请指定有效的安装目录。", "提示", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            _opts.InstallDir = target;
            _opts.CreateDesktopShortcut = _chkDesktop.Checked;
            _opts.CreateStartMenuShortcut = _chkStartMenu.Checked;
            _opts.AutoStart = _chkAutoStart.Checked;
            _opts.RunAfterInstall = _chkRunNow.Checked;

            _txtPath.Enabled = false;
            _btnBrowse.Enabled = false;
            _chkDesktop.Enabled = false;
            _chkStartMenu.Enabled = false;
            _chkAutoStart.Enabled = false;
            _btnInstall.Enabled = false;
            _btnCancel.Enabled = false;
            _progress.Visible = true;

            Thread worker = new Thread(delegate()
            {
                try
                {
                    SetupProgram.PerformInstall(_opts, delegate(int pct, string msg)
                    {
                        if (!IsDisposed && IsHandleCreated)
                        {
                            BeginInvoke((MethodInvoker)delegate
                            {
                                _progress.Value = Math.Min(100, Math.Max(0, pct));
                                _statusLbl.Text = msg;
                                _statusLbl.ForeColor = Color.FromArgb(56, 189, 248);
                            });
                        }
                    });

                    if (!IsDisposed && IsHandleCreated)
                    {
                        BeginInvoke((MethodInvoker)delegate
                        {
                            _completed = true;
                            _statusLbl.Text = "安装已完成！点击“完成”即可开始使用。";
                            _statusLbl.ForeColor = Color.FromArgb(16, 185, 129);
                            _btnInstall.Text = "完成";
                            _btnInstall.BackColor = Color.FromArgb(16, 185, 129);
                            _btnInstall.Enabled = true;
                        });
                    }
                }
                catch (Exception ex)
                {
                    if (!IsDisposed && IsHandleCreated)
                    {
                        BeginInvoke((MethodInvoker)delegate
                        {
                            _statusLbl.Text = "安装失败：" + ex.Message;
                            _statusLbl.ForeColor = Color.FromArgb(239, 68, 68);
                            _btnInstall.Enabled = true;
                            _btnCancel.Enabled = true;
                        });
                    }
                }
            });
            worker.IsBackground = true;
            worker.Start();
        }
    }
}

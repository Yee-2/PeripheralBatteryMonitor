using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace PeripheralBatteryMonitorSetup
{
    internal static class UninstallProgram
    {
        private const string AppDisplayName = "外设电量监控";
        private const string RegRunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
        private const string RegUninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\PeripheralBatteryMonitor";
        private const string RegValueName = "PeripheralBatteryMonitor";

        [STAThread]
        private static int Main(string[] args)
        {
            bool silent = false;
            bool purgeData = false;
            foreach (string arg in args)
            {
                string up = arg.Trim().ToUpperInvariant();
                if (up == "/S" || up == "-S" || up == "--SILENT") silent = true;
                if (up == "/PURGE") purgeData = true;
            }

            if (silent)
            {
                RunUninstall(purgeData, null);
                return 0;
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            using (UninstallForm form = new UninstallForm())
            {
                Application.Run(form);
            }
            return 0;
        }

        internal static void RunUninstall(bool purgeUserData, Action<int, string> progress)
        {
            string installDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');

            if (progress != null) progress(15, "正在停止正在运行的程序...");
            foreach (Process p in Process.GetProcessesByName("PeripheralBatteryMonitor"))
            {
                try
                {
                    p.Kill();
                    p.WaitForExit(3000);
                }
                catch { }
            }
            Thread.Sleep(350);

            if (progress != null) progress(40, "正在移除快捷方式...");
            try
            {
                string desktopLnk = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                    AppDisplayName + ".lnk"
                );
                if (File.Exists(desktopLnk)) File.Delete(desktopLnk);

                string startMenuDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    AppDisplayName
                );
                if (Directory.Exists(startMenuDir)) Directory.Delete(startMenuDir, true);
            }
            catch { }

            if (progress != null) progress(65, "正在清理系统注册表项...");
            try
            {
                using (RegistryKey runKey = Registry.CurrentUser.OpenSubKey(RegRunKey, true))
                {
                    if (runKey != null) runKey.DeleteValue(RegValueName, false);
                }
            }
            catch { }

            try
            {
                Registry.CurrentUser.DeleteSubKeyTree(RegUninstallKey, false);
            }
            catch { }

            if (purgeUserData)
            {
                if (progress != null) progress(80, "正在删除配置文件与日志...");
                try
                {
                    string appDataDir = Path.Combine(
                        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                        "PeripheralBatteryMonitor"
                    );
                    if (Directory.Exists(appDataDir)) Directory.Delete(appDataDir, true);
                }
                catch { }
            }

            if (progress != null) progress(95, "正在清理安装目录...");
            ScheduleSelfDelete(installDir);
            if (progress != null) progress(100, "卸载已完成！");
        }

        private static void ScheduleSelfDelete(string installDir)
        {
            try
            {
                string cmdArgs = string.Format(
                    "/C ping 127.0.0.1 -n 3 > nul & rd /s /q \"{0}\"",
                    installDir
                );
                ProcessStartInfo psi = new ProcessStartInfo("cmd.exe", cmdArgs);
                psi.CreateNoWindow = true;
                psi.UseShellExecute = false;
                psi.WindowStyle = ProcessWindowStyle.Hidden;
                psi.WorkingDirectory = Path.GetTempPath();
                Process.Start(psi);
            }
            catch { }
        }
    }

    internal sealed class UninstallForm : Form
    {
        private readonly CheckBox _chkPurge;
        private readonly ProgressBar _progress;
        private readonly Label _statusLbl;
        private readonly Button _btnUninstall;
        private readonly Button _btnCancel;

        public UninstallForm()
        {
            Text = "外设电量监控 · 卸载向导";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(460, 250);
            BackColor = Color.FromArgb(15, 23, 42);
            ForeColor = Color.FromArgb(241, 245, 249);
            Font = new Font("Microsoft YaHei UI", 9.5f);

            Label title = new Label();
            title.Text = "卸载 外设电量监控";
            title.Font = new Font("Microsoft YaHei UI", 14f, FontStyle.Bold);
            title.Location = new Point(24, 20);
            title.AutoSize = true;
            Controls.Add(title);

            Label desc = new Label();
            desc.Text = "确定要从计算机中移除“外设电量监控”及其桌面/开始菜单快捷方式吗？";
            desc.ForeColor = Color.FromArgb(148, 163, 184);
            desc.Location = new Point(24, 56);
            desc.Size = new Size(412, 40);
            Controls.Add(desc);

            _chkPurge = new CheckBox();
            _chkPurge.Text = "同时删除个人配置文件与诊断日志 (%APPDATA%\\PeripheralBatteryMonitor)";
            _chkPurge.Location = new Point(24, 104);
            _chkPurge.Size = new Size(416, 26);
            _chkPurge.ForeColor = Color.FromArgb(203, 213, 225);
            Controls.Add(_chkPurge);

            _progress = new ProgressBar();
            _progress.Location = new Point(24, 146);
            _progress.Size = new Size(412, 16);
            _progress.Style = ProgressBarStyle.Continuous;
            _progress.Visible = false;
            Controls.Add(_progress);

            _statusLbl = new Label();
            _statusLbl.Location = new Point(24, 168);
            _statusLbl.Size = new Size(412, 22);
            _statusLbl.ForeColor = Color.FromArgb(56, 189, 248);
            Controls.Add(_statusLbl);

            _btnCancel = new Button();
            _btnCancel.Text = "取消";
            _btnCancel.FlatStyle = FlatStyle.Flat;
            _btnCancel.BackColor = Color.FromArgb(30, 41, 59);
            _btnCancel.ForeColor = Color.FromArgb(226, 232, 240);
            _btnCancel.FlatAppearance.BorderColor = Color.FromArgb(51, 65, 85);
            _btnCancel.Location = new Point(244, 198);
            _btnCancel.Size = new Size(90, 34);
            _btnCancel.Click += delegate { Close(); };
            Controls.Add(_btnCancel);

            _btnUninstall = new Button();
            _btnUninstall.Text = "确认卸载";
            _btnUninstall.FlatStyle = FlatStyle.Flat;
            _btnUninstall.BackColor = Color.FromArgb(220, 38, 38);
            _btnUninstall.ForeColor = Color.White;
            _btnUninstall.FlatAppearance.BorderSize = 0;
            _btnUninstall.Location = new Point(346, 198);
            _btnUninstall.Size = new Size(90, 34);
            _btnUninstall.Click += OnStartUninstall;
            Controls.Add(_btnUninstall);
        }

        private void OnStartUninstall(object sender, EventArgs e)
        {
            bool purge = _chkPurge.Checked;
            _btnUninstall.Enabled = false;
            _btnCancel.Enabled = false;
            _chkPurge.Enabled = false;
            _progress.Visible = true;

            Thread t = new Thread(delegate()
            {
                UninstallProgram.RunUninstall(purge, delegate(int pct, string msg)
                {
                    if (!IsDisposed && IsHandleCreated)
                    {
                        BeginInvoke((MethodInvoker)delegate
                        {
                            _progress.Value = Math.Min(100, Math.Max(0, pct));
                            _statusLbl.Text = msg;
                        });
                    }
                });
                if (!IsDisposed && IsHandleCreated)
                {
                    BeginInvoke((MethodInvoker)delegate
                    {
                        MessageBox.Show(this, "外设电量监控已从您的电脑成功卸载。", "卸载完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
                        Close();
                    });
                }
            });
            t.IsBackground = true;
            t.Start();
        }
    }
}

using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.Versioning;
using System.Threading;
using System.Windows;
using Microsoft.Win32;
using Forms = System.Windows.Forms;

[assembly: AssemblyTitle("Meow Cursor")]
[assembly: AssemblyProduct("Meow Cursor")]
[assembly: AssemblyDescription("A little cat with a mind of her own that chases your mouse pointer")]
[assembly: AssemblyVersion("2.2.0.0")]
[assembly: AssemblyFileVersion("2.2.0.0")]
[assembly: TargetFramework(".NETFramework,Version=v4.8", FrameworkDisplayName = ".NET Framework 4.8")]

namespace MeowCursor
{
    static class Program
    {
        const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run", RunName = "MeowCursor";
        static Settings settings; static Overlay overlay; static MainWindow window; static Forms.NotifyIcon tray; static Dictionary<string, Body> cast; static string path;

        [STAThread]
        static int Main(string[] args)
        {
            int pid;
            if (args.Length == 2 && args[0] == "--guard" && int.TryParse(args[1], out pid)) { Pointer.Guard(pid); return 0; }
            if (args.Length == 1 && args[0] == "--restore-pointer") { Pointer.Restore(); return 0; }

            bool first; bool hidden = Array.IndexOf(args, "--tray") >= 0;
            using (var show = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\MeowCursor.Show"))
            using (var one = new Mutex(true, @"Local\MeowCursor.One", out first))
            {
                if (!first) { show.Set(); return 0; }                // already running: ask it to open its window
                Pointer.Restore();                                   // in case an earlier run was cut short
                path = Settings.DefaultPath; bool fresh = !File.Exists(path);
                settings = Settings.Load(path); cast = Body.LoadCast();
                try { new Studio(cast["cat"]).Dispose(); }
                catch (NotSupportedException e) { MessageBox.Show(settings.L("แมวต้องใช้การ์ดจอที่รองรับ OpenGL 3.3 ลองอัปเดตไดรเวอร์การ์ดจอแล้วเปิดใหม่", "The cat needs a graphics card with OpenGL 3.3. Try updating the graphics driver.") + "\n\n" + e.Message, "Meow Cursor"); return 1; }
                overlay = new Overlay(cast, settings);
                var app = new Application { ShutdownMode = ShutdownMode.OnExplicitShutdown };
                AppDomain.CurrentDomain.UnhandledException += delegate { Pointer.Restore(); };
                app.SessionEnding += delegate { quitting = true; overlay.Stop(); };
                overlay.ToggleRequested += delegate { app.Dispatcher.BeginInvoke(new Action(delegate { settings.Enabled = !settings.Enabled; Changed(); if (window != null) window.Sync(); })); };
                ThreadPool.RegisterWaitForSingleObject(show, delegate { app.Dispatcher.BeginInvoke(new Action(Show)); }, null, -1, false);
                Tray(app); overlay.Start();
                if (!hidden || fresh) Show();
                app.Run();
                overlay.Stop(); tray.Dispose(); settings.Save(path);
                GC.KeepAlive(one);
            }
            return 0;
        }

        static void Changed() { overlay.Apply(settings); settings.Save(path); }
        static void Show()
        {
            if (window == null)
            {
                window = new MainWindow(settings, cast, Changed, overlay.Ask);
                window.Window.Closing += delegate(object o, System.ComponentModel.CancelEventArgs e)
                {
                    if (quitting) return;
                    e.Cancel = true; window.Window.Hide();
                    if (!told) { told = true; tray.ShowBalloonTip(4000, "Meow Cursor", settings.L("แมวยังอยู่ คลิกไอคอนแมวข้างนาฬิกาเพื่อเปลี่ยนสีหรือปิด", "The cat is still here. Click its icon by the clock to change or quit."), Forms.ToolTipIcon.None); }
                };
            }
            window.Sync(); window.Window.Show(); if (window.Window.WindowState == WindowState.Minimized) window.Window.WindowState = WindowState.Normal; window.Window.Activate();
        }
        static bool told, quitting;

        static void Tray(Application app)
        {
            using (var s = typeof(Program).Assembly.GetManifestResourceStream("app.ico")) tray = new Forms.NotifyIcon { Text = "Meow Cursor", Icon = new System.Drawing.Icon(s, Forms.SystemInformation.SmallIconSize), Visible = true };
            var menu = new Forms.ContextMenuStrip(); tray.ContextMenuStrip = menu;
            tray.MouseClick += delegate(object o, Forms.MouseEventArgs e) { if (e.Button == Forms.MouseButtons.Left) Show(); };
            menu.Opening += delegate(object o, System.ComponentModel.CancelEventArgs e)
            {
                e.Cancel = false; menu.Items.Clear();
                Item(menu.Items, settings.L("ตั้งค่า…", "Settings…"), false, Show);
                Item(menu.Items, settings.L("แสดงแมว", "Show the cat"), settings.Enabled, delegate { settings.Enabled = !settings.Enabled; });
                menu.Items.Add(new Forms.ToolStripSeparator());
                var toys = new Forms.ToolStripMenuItem(settings.L("ให้ของเล่น", "Give her a toy")); menu.Items.Add(toys);
                foreach (var t in MainWindow.ToyList) { var name = t[0]; Item(toys.DropDownItems, settings.L(t[1], t[2]), false, delegate { overlay.Ask(name); }); }
                if (settings.Character == "usagi") Item(menu.Items, settings.L("เต้นอู้อูนานายะฮ่า!", "U-una-na dance!"), false, delegate { overlay.Ask("dance"); });
                if (settings.Character == "ditto")
                {
                    Item(menu.Items, settings.L("แปลงร่างเลย!", "Transform now!"), false, delegate { overlay.Ask("transform"); });
                    Item(menu.Items, settings.L("กลับเป็นเมตามอน", "Back to Ditto"), false, delegate { overlay.Ask("revert"); });
                }
                Item(menu.Items, settings.L("เปิดเสียงแมว", "Sound"), settings.Sound, delegate { settings.Sound = !settings.Sound; });
                menu.Items.Add(new Forms.ToolStripSeparator());
                Item(menu.Items, settings.L("จุดเลเซอร์แดง", "Red laser dot"), settings.Laser, delegate { settings.Laser = true; });
                Item(menu.Items, settings.L("เมาส์ปกติ", "Normal arrow"), !settings.Laser, delegate { settings.Laser = false; });
                menu.Items.Add(new Forms.ToolStripSeparator());
                var chars = new Forms.ToolStripMenuItem(settings.L("เลือกตัวละคร", "Pick a character")); menu.Items.Add(chars);
                foreach (var ch in CharacterInfo.All) { var cid = ch.Id; Item(chars.DropDownItems, settings.L(ch.Th, ch.En), cid == settings.Character, delegate { settings.Character = cid; }); }
                var coats = new Forms.ToolStripMenuItem(settings.L("เลือกแมว", "Pick a cat")); menu.Items.Add(coats);
                foreach (var c in Coat.Presets) { var coat = c; Item(coats.DropDownItems, settings.L(c.Th, c.En), settings.IsCat && c.Id == settings.Coat.Id, delegate { settings.Character = "cat"; settings.Coat = coat.Clone(); }); }
                menu.Items.Add(new Forms.ToolStripSeparator());
                Item(menu.Items, settings.L("ปิดโปรแกรม", "Quit"), false, delegate { quitting = true; app.Shutdown(); });
            };
        }
        static void Item(Forms.ToolStripItemCollection to, string text, bool check, Action act)
        {
            var i = new Forms.ToolStripMenuItem(text) { Checked = check };
            i.Click += delegate { act(); Changed(); if (window != null) window.Sync(); }; to.Add(i);
        }

        public static bool GetAutoStart() { using (var k = Registry.CurrentUser.OpenSubKey(RunKey)) return k != null && k.GetValue(RunName) != null; }
        public static void SetAutoStart(bool on)
        {
            using (var k = Registry.CurrentUser.CreateSubKey(RunKey))
                if (on) k.SetValue(RunName, "\"" + Assembly.GetExecutingAssembly().Location + "\" --tray"); else k.DeleteValue(RunName, false);
        }
    }
}

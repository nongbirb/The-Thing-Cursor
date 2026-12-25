using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Diagnostics;

namespace MeowCursor
{
    /// <summary>The cat's own window: see-through, click-through, always on top, redrawn in step with the monitor.</summary>
    sealed class Overlay
    {
        const int WS_EX = 0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000;     // layered, transparent to clicks, topmost, no taskbar button, never active
        const uint WM_INPUT = 0xFF, WM_HOTKEY = 0x312;

        readonly Sprites sprites; readonly Painter painter; readonly Brain brain; readonly VolumeWatch volume = new VolumeWatch();
        volatile Settings settings; volatile bool quit; Thread thread;
        WndProc proc; IntPtr hwnd, dc, dib, old, bits; Bitmap canvas; Graphics gfx; int cw, ch, ax, ay;
        bool ldown, rdown, mdown, lheld; int wheel; bool shown; string error; long drawn = -1;
        IntPtr busyA, busyB;
        public event Action ToggleRequested;
        public string Error { get { return error; } }
        public Brain Brain { get { return brain; } }

        public Overlay(Sprites s, Settings st) { sprites = s; settings = st.Clone(); painter = new Painter(s); brain = new Brain(s.Anims, Environment.TickCount); }
        public void Apply(Settings s) { settings = s.Clone(); }
        public void Start() { volume.Start(); thread = new Thread(Run) { IsBackground = true, Name = "cat", Priority = ThreadPriority.AboveNormal }; thread.SetApartmentState(ApartmentState.STA); thread.Start(); }
        public void Stop() { quit = true; volume.Stop(); if (thread != null) thread.Join(1500); Pointer.Laser = false; }

        void Run()
        {
            try { Create(); Loop(); }
            catch (Exception e) { error = e.ToString(); Trace.WriteLine(error); }
            finally { Pointer.Laser = false; if (hwnd != IntPtr.Zero) Native.DestroyWindow(hwnd); FreeCanvas(); painter.Dispose(); }
        }

        void Create()
        {
            proc = Proc;
            var c = new WNDCLASSEX { cbSize = Marshal.SizeOf(typeof(WNDCLASSEX)), lpfnWndProc = Marshal.GetFunctionPointerForDelegate(proc), hInstance = Native.GetModuleHandle(null), lpszClassName = "MeowCursorCat" };
            Native.RegisterClassEx(ref c);
            hwnd = Native.CreateWindowEx(WS_EX, "MeowCursorCat", "Meow Cursor cat", unchecked((int)0x80000000), 0, 0, 1, 1, IntPtr.Zero, IntPtr.Zero, c.hInstance, IntPtr.Zero);
            if (hwnd == IntPtr.Zero) throw new System.ComponentModel.Win32Exception();
            // raw input only listens; unlike a mouse hook it can never slow the real mouse down
            var d = new[] { new RAWINPUTDEVICE { UsagePage = 1, Usage = 2, Flags = 0x100, Target = hwnd } };
            if (!Native.RegisterRawInputDevices(d, 1, (uint)Marshal.SizeOf(typeof(RAWINPUTDEVICE)))) throw new System.ComponentModel.Win32Exception();
            Native.RegisterHotKey(hwnd, 1, 0x4000 | 1 | 2, 0x4D);        // Ctrl+Alt+M, no repeat
            busyA = Native.LoadCursor(IntPtr.Zero, (IntPtr)32514); busyB = Native.LoadCursor(IntPtr.Zero, (IntPtr)32650);
        }

        readonly byte[] raw = new byte[128];
        IntPtr Proc(IntPtr h, uint m, IntPtr w, IntPtr l)
        {
            if (m == WM_HOTKEY) { var t = ToggleRequested; if (t != null) t(); return IntPtr.Zero; }
            if (m == WM_INPUT)
            {
                uint size = (uint)raw.Length; int head = 8 + 2 * IntPtr.Size;
                if (Native.GetRawInputData(l, 0x10000003, raw, ref size, (uint)head) != uint.MaxValue && BitConverter.ToInt32(raw, 0) == 0)
                {
                    int f = BitConverter.ToUInt16(raw, head + 4); short data = BitConverter.ToInt16(raw, head + 6);
                    if ((f & 1) != 0) { ldown = true; lheld = true; }
                    if ((f & 2) != 0) lheld = false;
                    if ((f & 4) != 0) rdown = true;
                    if ((f & 16) != 0) mdown = true;
                    if ((f & 0x400) != 0) wheel += data;
                }
            }
            return Native.DefWindowProc(h, m, w, l);
        }

        void Loop()
        {
            var clock = Stopwatch.StartNew(); double last = 0, topAt = 0, checkAt = 0; bool covered = false; var s = new Senses(); int px = int.MinValue, py = 0;
            IntPtr mon = IntPtr.Zero; double dpi = 1; var mi = new MONITORINFO { cbSize = Marshal.SizeOf(typeof(MONITORINFO)) };
            while (!quit)
            {
                MSG m; while (Native.PeekMessage(out m, IntPtr.Zero, 0, 0, 1)) Native.DispatchMessage(ref m);
                var st = settings; double now = clock.Elapsed.TotalSeconds;
                if (now > checkAt) { checkAt = now + .5; covered = st.HideFullscreen && Fullscreen(); }
                bool show = st.Enabled && !covered;
                Pointer.Laser = show && st.Laser;
                if (!show)
                {
                    if (shown) { Native.ShowWindow(hwnd, 0); shown = false; }
                    ldown = rdown = mdown = false; wheel = 0; last = now;
                    Native.MsgWaitForMultipleObjects(0, IntPtr.Zero, false, 200, 0x4FF); continue;
                }
                POINT p; if (!Native.GetCursorPos(out p)) { Thread.Sleep(50); continue; }        // locked screen
                var ci = new CURSORINFO { cbSize = Marshal.SizeOf(typeof(CURSORINFO)) }; bool gotCursor = Native.GetCursorInfo(ref ci);
                var at = Native.MonitorFromPoint(p, 2);
                if (at != mon)
                {
                    mon = at; Native.GetMonitorInfo(mon, ref mi); uint dx, dy;
                    dpi = Native.GetDpiForMonitor(mon, 0, out dx, out dy) == 0 ? dx / 96.0 : 1;
                }
                else if (now > topAt) Native.GetMonitorInfo(mon, ref mi);
                double height = Math.Round(st.Size * dpi);
                s.X = p.X; s.Y = p.Y; s.Height = height; s.Dpi = dpi; s.Follow = st.Follow;
                s.Left = mi.Monitor.L; s.Top = mi.Monitor.T; s.Right = mi.Monitor.R; s.Bottom = mi.Monitor.B;
                s.Busy = gotCursor && (ci.hCursor == busyA || ci.hCursor == busyB);
                s.LeftDown = ldown; s.RightDown = rdown; s.MiddleDown = mdown; s.LeftHeld = lheld; s.Wheel = wheel; s.Volume = volume.TakeChange();
                ldown = rdown = mdown = false; wheel = 0;
                brain.Step(now - last, s); last = now;

                painter.Use(st.Coat, height / Sprites.StandingHeight);
                Fit(painter.Scale);
                var a = sprites.Anims[brain.Name]; int f = brain.Frame;
                bool fx = a.Name == "purr" || a.Name == "sleep" || a.Name == "dizzy" || a.Name == "load" || a.Name == "meow" || a.Name == "both" || a.Name.StartsWith("tap");
                long key = ((a.First + brain.Dir * a.Frames + f) * 4096L + (fx ? (long)(brain.Clock * 30) % 4096 : 0)) * 512 + st.Coat.GetHashCode() % 512;
                if (key != drawn)
                {
                    drawn = key; gfx.Clear(Color.Transparent);
                    painter.Draw(gfx, a, brain.Dir, f, ax, ay);
                    if (fx) Fx.Draw(gfx, a.Name, brain.T, a.Frames, brain.Dir, brain.Clock, ax, ay, (float)(128 * painter.Scale), st.Thai);
                    gfx.Flush(System.Drawing.Drawing2D.FlushIntention.Sync); px = int.MinValue;
                }
                int nx = (int)Math.Round(brain.X) - ax, ny = (int)Math.Round(brain.Y) - ay;
                if (px == int.MinValue)
                {
                    var pos = new POINT(nx, ny); var size = new SIZE(cw, ch); var zero = new POINT(0, 0); var bl = new BLENDFUNCTION { Alpha = 255, Format = 1 };
                    Native.UpdateLayeredWindow(hwnd, IntPtr.Zero, ref pos, ref size, dc, ref zero, 0, ref bl, 2);
                }
                else if (nx != px || ny != py) Native.SetWindowPos(hwnd, IntPtr.Zero, nx, ny, 0, 0, 0x1 | 0x4 | 0x10 | 0x400);
                px = nx; py = ny;
                if (!shown) { Native.ShowWindow(hwnd, 8); shown = true; topAt = 0; }
                if (now > topAt) { topAt = now + .25; Native.SetWindowPos(hwnd, (IntPtr)(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x400); }     // stay above menus that opened later

                if (brain.Asleep) Native.MsgWaitForMultipleObjects(0, IntPtr.Zero, false, 33, 0x4FF);            // a sleeping cat needs very little
                else if (Native.DwmFlush() != 0) Thread.Sleep(8);
            }
        }

        void Fit(double scale)
        {
            int side = (int)Math.Ceiling(178 * scale), up = (int)Math.Ceiling(215 * scale), down = (int)Math.Ceiling(84 * scale);
            if (canvas != null && cw == side * 2 && ch == up + down) return;
            FreeCanvas(); cw = side * 2; ch = up + down; ax = side; ay = up;
            var bi = new BITMAPINFO { Size = 40, Width = cw, Height = -ch, Planes = 1, BitCount = 32 };
            var screen = Native.GetDC(IntPtr.Zero); dc = Native.CreateCompatibleDC(screen); dib = Native.CreateDIBSection(screen, ref bi, 0, out bits, IntPtr.Zero, 0); Native.ReleaseDC(IntPtr.Zero, screen);
            if (dib == IntPtr.Zero) throw new OutOfMemoryException("canvas");
            old = Native.SelectObject(dc, dib);
            canvas = new Bitmap(cw, ch, cw * 4, PixelFormat.Format32bppPArgb, bits); gfx = Graphics.FromImage(canvas); drawn = -1;
        }
        void FreeCanvas()
        {
            if (canvas == null) return;
            gfx.Dispose(); canvas.Dispose(); canvas = null; Native.SelectObject(dc, old); Native.DeleteObject(dib); Native.DeleteDC(dc);
        }

        static bool Fullscreen()
        {
            var f = Native.GetForegroundWindow(); RECT r; if (f == IntPtr.Zero || !Native.GetWindowRect(f, out r)) return false;
            var mi = new MONITORINFO { cbSize = Marshal.SizeOf(typeof(MONITORINFO)) }; if (!Native.GetMonitorInfo(Native.MonitorFromWindow(f, 2), ref mi)) return false;
            if (r.L > mi.Monitor.L || r.T > mi.Monitor.T || r.R < mi.Monitor.R || r.B < mi.Monitor.B) return false;
            if (Native.IsZoomed(f) && (Native.GetWindowLong(f, -16) & 0xC00000) == 0xC00000) return false;      // merely maximised over a hidden taskbar
            var n = new StringBuilder(64); Native.GetClassName(f, n, 64); var c = n.ToString();
            return c != "Progman" && c != "WorkerW" && c != "XamlExplorerHostIslandWindow" && c != "Windows.UI.Core.CoreWindow" && c != "MultitaskingViewFrame";
        }
    }
}

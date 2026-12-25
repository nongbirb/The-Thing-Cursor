using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Reflection;

namespace MeowCursor
{
    /// <summary>Swaps the Windows arrow for a red laser dot. It stays a real hardware pointer, so it never lags and always clicks true.
    /// Text, resize and other helpful pointers are left alone. A second tiny process puts everything back if this one dies.</summary>
    static class Pointer
    {
        const uint Arrow = 32512, Wait = 32514, Hand = 32649, AppStarting = 32650, SPI_SETCURSORS = 0x57;
        static bool on; static Process guard; static readonly object gate = new object();

        public static bool Laser
        {
            get { return on; }
            set
            {
                lock (gate)
                {
                    if (value == on) return;
                    if (!value) { Restore(); return; }
                    if (guard == null || guard.HasExited)
                        guard = Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, "--guard " + Process.GetCurrentProcess().Id) { UseShellExecute = false });
                    on = true;
                    int size = Math.Max(32, Native.GetSystemMetrics(13));
                    foreach (uint id in new[] { Arrow, Wait, AppStarting }) Native.SetSystemCursor(Dot(size, false), id);      // Windows takes ownership
                    Native.SetSystemCursor(Dot(size, true), Hand);
                }
            }
        }
        public static void Restore() { on = false; Native.SystemParametersInfo(SPI_SETCURSORS, 0, IntPtr.Zero, 0); }

        /// <summary>Runs in the helper process: wait for the cat to leave, then bring the normal pointer back.</summary>
        public static void Guard(int pid)
        {
            try { using (var p = Process.GetProcessById(pid)) p.WaitForExit(); } catch (ArgumentException) { }
            Restore();
        }

        public static Bitmap Draw(int size, bool ring)
        {
            var b = new Bitmap(size, size); float c = size / 2f, k = size / 32f;
            using (var g = Graphics.FromImage(b))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
                using (var p = new GraphicsPath())
                {
                    float r = 11 * k; p.AddEllipse(c - r, c - r, 2 * r, 2 * r);
                    using (var glow = new PathGradientBrush(p) { CenterColor = Color.FromArgb(190, 255, 30, 30), SurroundColors = new[] { Color.FromArgb(0, 255, 30, 30) } }) g.FillPath(glow, p);
                }
                Disc(g, c, 4.6f * k, Color.FromArgb(255, 255, 28, 34)); Disc(g, c, 2.1f * k, Color.FromArgb(255, 255, 214, 208));
                if (ring) using (var pen = new Pen(Color.FromArgb(240, 255, 28, 34), 1.8f * k)) g.DrawEllipse(pen, c - 9 * k, c - 9 * k, 18 * k, 18 * k);
            }
            return b;
        }
        static void Disc(Graphics g, float c, float r, Color col) { using (var b = new SolidBrush(col)) g.FillEllipse(b, c - r, c - r, 2 * r, 2 * r); }

        static IntPtr Dot(int size, bool ring)
        {
            using (var b = Draw(size, ring))
            {
                IntPtr icon = b.GetHicon(); ICONINFO i; Native.GetIconInfo(icon, out i);
                i.fIcon = false; i.xHotspot = i.yHotspot = size / 2;
                IntPtr cur = Native.CreateIconIndirect(ref i);
                Native.DeleteObject(i.hbmColor); Native.DeleteObject(i.hbmMask); Native.DestroyIcon(icon);
                return cur;
            }
        }
    }
}

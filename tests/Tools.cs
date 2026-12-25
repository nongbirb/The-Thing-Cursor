using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

namespace MeowCursor
{
    /// <summary>Tools.exe icon OUT.ico | frames DIR | coats OUT.png | window DIR  - pictures made with the app's own painter</summary>
    static class Tools
    {
        [STAThread]
        static int Main(string[] a)
        {
            var sp = Sprites.FromResource();
            if (a[0] == "icon") Icon(sp, a[1]); else if (a[0] == "frames") Frames(sp, a[1]); else if (a[0] == "window") Window(sp, a[1]); else Coats(sp, a[1]);
            return 0;
        }
        static void Icon(Sprites sp, string path)
        {
            var png = new List<byte[]>(); int[] sizes = { 16, 20, 24, 32, 40, 48, 64, 128, 256 };
            foreach (int n in sizes)
                using (var b = new Bitmap(n, n, PixelFormat.Format32bppPArgb)) using (var g = Graphics.FromImage(b)) using (var p = new Painter(sp))
                {
                    double k = n / 112.0; p.Use(Coat.Presets[0], k);                       // just the head, big enough to read at 16 px
                    using (var clip = new GraphicsPath()) { p.Draw(g, sp.Anims["sit_loop"], 0, 0, n / 2, (int)Math.Round(163 * k)); }
                    using (var m = new MemoryStream()) { b.Save(m, ImageFormat.Png); png.Add(m.ToArray()); }
                }
            using (var w = new BinaryWriter(File.Create(path)))
            {
                w.Write((short)0); w.Write((short)1); w.Write((short)sizes.Length); int off = 6 + 16 * sizes.Length;
                for (int i = 0; i < sizes.Length; i++) { w.Write((byte)sizes[i]); w.Write((byte)sizes[i]); w.Write((short)0); w.Write((short)1); w.Write((short)32); w.Write(png[i].Length); w.Write(off); off += png[i].Length; }
                foreach (var b in png) w.Write(b);
            }
        }
        /// <summary>Pictures of the three settings pages, without starting the cat.</summary>
        static void Window(Sprites sp, string dir)
        {
            Directory.CreateDirectory(dir); var app = new System.Windows.Application(); var s = new Settings { Thai = true }; var w = new MainWindow(s, sp, delegate { });
            w.Window.ShowActivated = false; w.Window.Show(); int step = 0; string[] tabs = { "TabCat", "TabHow", "TabPose" };
            var t = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromSeconds(.7) }; w.Open(tabs[0]);
            t.Tick += delegate { w.SaveShot(Path.Combine(dir, tabs[step] + ".png")); if (++step == 3) { app.Shutdown(); return; } if (step == 1) { s.Coat = Coat.Presets[4].Clone(); s.Thai = false; w.Sync(); } w.Open(tabs[step]); if (step == 2) w.Preview("meow"); };
            t.Start(); app.Run();
        }
        static void Coats(Sprites sp, string path)
        {
            using (var b = new Bitmap(1500, 640)) using (var g = Graphics.FromImage(b))
            {
                g.Clear(Color.FromArgb(217, 226, 220)); string[] pose = { "sit_loop", "walk", "idle", "sit_loop", "purr", "sit_loop", "run", "tap_l", "lie_loop", "sleep" };
                for (int i = 0; i < 10; i++) using (var p = new Painter(sp)) { p.Use(Coat.Presets[i], 1.35); var a = sp.Anims[pose[i]]; int x = 145 + i % 5 * 300, y = 265 + i / 5 * 310; p.Draw(g, a, i % 5 < 3 ? 1 : 7, a.Frames / 3, x, y); }
                b.Save(path, ImageFormat.Png);
            }
        }
        /// <summary>A short scripted tour at 20 fps for the README animation.</summary>
        static void Frames(Sprites sp, string dir)
        {
            Directory.CreateDirectory(dir); var brain = new Brain(sp.Anims, 3); var s = new Senses { X = -60, Y = 150, Height = 96, Right = 5000, Bottom = 5000 }; int n = 0; double clock = 0;
            using (var p = new Painter(sp)) using (var dot = Pointer.Draw(32, false)) using (var b = new Bitmap(720, 330, PixelFormat.Format32bppPArgb)) using (var g = Graphics.FromImage(b))
                for (int i = 0; i < 60 * 15; i++)
                {
                    clock = i / 60.0; double c = clock;
                    if (c < 1.6) s.X += 5.2; else if (c < 2.2) s.X += 1; else if (c > 8.2 && c < 9.4) s.X += Math.Sin(c * 24) * 9; else if (c > 11.2 && c < 12.1) s.X += Math.Cos((c - 11.2) * 33) * 76;
                    s.LeftDown = i == 160; s.RightDown = i == 205; s.MiddleDown = i == 250; s.Wheel = c > 5.2 && c < 6 && i % 6 == 0 ? -120 : 0; s.Volume = i == 405;
                    brain.Step(1 / 60.0, s); if (i % 3 != 0) continue;
                    p.Use(Coat.Presets[(int)(c / 3.75) % 4 == 0 ? 0 : (int)(c / 3.75) == 1 ? 4 : (int)(c / 3.75) == 2 ? 1 : 5], 96 / Sprites.StandingHeight);
                    g.Clear(Color.FromArgb(217, 226, 220)); var a = sp.Anims[brain.Name]; p.Draw(g, a, brain.Dir, brain.Frame, (int)brain.X, (int)brain.Y);
                    Fx.Draw(g, a.Name, brain.T, a.Frames, brain.Dir, brain.Clock, (float)brain.X, (float)brain.Y, (float)(128 * p.Scale), false); g.DrawImage(dot, (int)s.X - 16, (int)s.Y - 16);
                    b.Save(Path.Combine(dir, (n++).ToString("0000") + ".png"), ImageFormat.Png);
                }
        }
    }
}

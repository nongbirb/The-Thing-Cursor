using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

namespace MeowCursor
{
    /// <summary>Tools.exe icon OUT.ico | frames DIR | coats OUT.png | window DIR | toys DIR  - pictures drawn the way the app draws them</summary>
    static class Tools
    {
        [STAThread]
        static int Main(string[] a)
        {
            if (a[0] == "toys") { ToySheet(a[1]); return 0; }
            if (a[0] == "cast") { CastSheet(a[1]); return 0; }
            if (a[0] == "pokemon") { PokemonSheet(a[1]); return 0; }
            if (a[0] == "fix_check") { FixCheckSheet(a[1]); return 0; }
            if (a[0] == "ditto_ui") { DittoUiShot(a[1]); return 0; }
            if (a[0] == "dance") { DanceSheet(a[1]); return 0; }
            var body = Body.FromResource(); var sp = new Studio(body);
            if (a[0] == "icon") Icon(body, sp, a[1]); else if (a[0] == "frames") Frames(body, sp, a[1]); else if (a[0] == "window") Window(a[1]); else Coats(body, sp, a[1]);
            return 0;
        }
        /// <summary>Close-up live OpenGL check of Nyaoha sitting collar + Rowlet beak, smooth wing unfold, sleep, stretch, glare, and 180-deg stare.</summary>
        static void FixCheckSheet(string path)
        {
            var cast = Body.LoadCast();
            using (var sp = new Studio(cast["cat"]))
            using (var b = new Bitmap(1680, 1260))
            using (var g = Graphics.FromImage(b))
            {
                g.Clear(Color.FromArgb(217, 226, 220));
                Action<string, int, int, Motion, double> putM = delegate(string id, int cx, int cy, Motion mo, double ang)
                {
                    mo.Angle = ang;
                    var pic = sp.Draw(mo, CharacterInfo.Find(id).FixedCoat, 195, 0, 0, false);
                    g.DrawImageUnscaled(pic, cx - sp.AX, cy - sp.AY);
                };
                Func<Body, float, Motion> blendWalkRun = delegate(Body cb, float k)
                {
                    var mo = new Motion(cb); var tmp = new float[cb.PoseSize];
                    cb.Sample("walk", 0.25, mo.Pose); cb.Sample("run", 0.25, tmp); cb.Mix(mo.Pose, tmp, 0, k);
                    return mo;
                };

                // Row 1: Nyaoha capelet collar from ALL critical angles: Sit 3/4, Sit front, Stand SIDE (the beard test!), Walk 3/4
                var ny = cast["nyaoha"];
                putM("nyaoha", 220,  310, Still(ny, "sit_loop", 0.0, -0.55), -0.55);
                putM("nyaoha", 640,  310, Still(ny, "sit_loop", 0.0,  0.00),  0.00);
                putM("nyaoha", 1060, 310, Still(ny, "idle",     0.0,  1.25),  1.25);
                putM("nyaoha", 1460, 310, Still(ny, "walk",     0.25, 0.85),  0.85);

                // Row 2: Rowlet 1-piece egg beak from ALL angles (Front, 3/4, Steep 3/4, Side) + Wing unfold!
                var rw = cast["rowlet"];
                putM("rowlet", 220,  720, Still(rw, "idle", 0.0,  0.00),  0.00);
                putM("rowlet", 640,  720, Still(rw, "idle", 0.0, -0.65), -0.65);
                putM("rowlet", 1060, 720, Still(rw, "idle", 0.0, -1.15), -1.15);
                putM("rowlet", 1460, 720, Still(rw, "run",  0.25, -0.35), -0.35);

                // Row 3: Rowlet unfold mid-blend (45%), sleep, stretch, stalk/glare!
                putM("rowlet", 220,  1130, blendWalkRun(rw, 0.45f), -0.35);
                putM("rowlet", 640,  1130, Still(rw, "sleep",   0.25, -0.55), -0.55);
                putM("rowlet", 1060, 1130, Still(rw, "stretch", 0.50, -0.50), -0.50);
                putM("rowlet", 1460, 1130, Still(rw, "stalk",   0.25, -0.45), -0.45);

                b.Save(path, ImageFormat.Png);
            }
        }
        /// <summary>Live OpenGL proof sheet for Nyaoha, Rowlet, Ditto, and ALL 6 Ditto Transform disguises!</summary>
        static void PokemonSheet(string path)
        {
            var cast = Body.LoadCast();
            using (var sp = new Studio(cast["cat"]))
            using (var b = new Bitmap(1920, 1440))
            using (var g = Graphics.FromImage(b))
            {
                g.Clear(Color.FromArgb(217, 226, 220));
                Action<string, int, int, string, double, double, bool, Coat> put = delegate(string id, int cx, int cy, string clip, double part, double ang, bool ditto, Coat coatOverride)
                {
                    var cb = cast[id]; var mo = Still(cb, clip, part, ang);
                    var coat = coatOverride ?? CharacterInfo.Find(id).FixedCoat ?? Coat.Presets[1];
                    var pic = sp.Draw(mo, coat, 165, 0, 0, ditto);
                    g.DrawImageUnscaled(pic, cx - sp.AX, cy - sp.AY);
                };

                // Row 1: Nyaoha (Idle, Run, Happy/Purr, Sleep, Back 3/4)
                put("nyaoha", 200,  280, "idle", 0.0,  0.22, false, null);
                put("nyaoha", 560,  280, "run",  0.30, 0.45, false, null);
                put("nyaoha", 920,  280, "purr", 0.30,-0.18, false, null);
                put("nyaoha", 1280, 280, "meow", 0.55, 0.14, false, null);
                put("nyaoha", 1640, 280, "idle", 0.0,  2.55, false, null);

                // Row 2: Rowlet (Idle Orb, Flying Run w/ emerald wings, 180-deg Head-Turn Stare, Sleepy Orb, Back 3/4)
                put("rowlet", 200,  640, "idle",  0.0,  0.20, false, null);
                put("rowlet", 560,  640, "run",   0.25,-0.18, false, null);
                put("rowlet", 920,  640, "stare", 0.45, 3.05, false, null);
                put("rowlet", 1280, 640, "sleep", 0.25,-0.12, false, null);
                put("rowlet", 1640, 640, "idle",  0.0,  2.65, false, null);

                // Row 3: Ditto Pokopia Blob (Idle, Pokopia Coral Smile, Bouncy Run, Melted Puddle Sleep, Startle Stretch)
                put("ditto", 200,  1000, "idle",    0.0,  0.10, false, null);
                put("ditto", 560,  1000, "meow",    0.55,-0.10, false, null);
                put("ditto", 920,  1000, "run",     0.25, 0.22, false, null);
                put("ditto", 1280, 1000, "sleep",   0.25, 0.10, false, null);
                put("ditto", 1640, 1000, "startle", 0.20,-0.08, false, null);

                // Row 4: ALL 6 Ditto Transform Disguises ('• ‿ •' face on Cat, Chiikawa, Hachiware, Usagi, Nyaoha, Rowlet!)
                put("cat",       175, 1360, "sit_loop", 0.0,  0.22, true, Coat.Presets[1]);
                put("chiikawa",  485, 1360, "idle",     0.0,  0.18, true, null);
                put("hachiware", 795, 1360, "idle",     0.0, -0.18, true, null);
                put("usagi",    1105, 1360, "idle",     0.0,  0.16, true, null);
                put("nyaoha",   1415, 1360, "idle",     0.0, -0.18, true, null);
                put("rowlet",   1725, 1360, "idle",     0.0,  0.18, true, null);

                b.Save(path, ImageFormat.Png);
            }
        }
        /// <summary>Captures Settings window with Ditto selected showing all 7 characters and the 6 transform checkboxes.</summary>
        static void DittoUiShot(string path)
        {
            var app = new System.Windows.Application();
            var s = new Settings { Thai = false, Character = "ditto" };
            var w = new MainWindow(s, Body.LoadCast(), delegate { }, delegate { });
            w.Window.ShowActivated = false; w.Window.Show();
            var t = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromSeconds(.8) };
            t.Tick += delegate { w.SaveShot(path); app.Shutdown(); };
            t.Start(); app.Run();
        }
        /// <summary>6-frame live OpenGL strip of Usagi's u-una-na-ya-ha dance.</summary>
        static void DanceSheet(string path)
        {
            var us = Body.LoadCast()["usagi"]; var coat = CharacterInfo.Find("usagi").FixedCoat;
            using (var sp = new Studio(us))
            using (var b = new Bitmap(1620, 360))
            using (var g = Graphics.FromImage(b))
            {
                g.Clear(Color.FromArgb(217, 226, 220));
                double[] pts = { 0.08, 0.24, 0.42, 0.56, 0.72, 0.85 };
                for (int i = 0; i < pts.Length; i++)
                {
                    var pic = sp.Draw(Still(us, "dance", pts[i], 0.0), coat, 160, 0, 0);
                    g.DrawImageUnscaled(pic, 145 + i * 265 - sp.AX, 265 - sp.AY);
                }
                b.Save(path, ImageFormat.Png);
            }
        }
        /// <summary>Live OpenGL proof sheet testing mid-run transitions, Hachiware front/back/tail, Usagi moving mouth, and both Chiikawa crying faces.</summary>
        static void CastSheet(string path)
        {
            var cast = Body.LoadCast();
            using (var sp = new Studio(cast["cat"]))
            using (var b = new Bitmap(1650, 1060))
            using (var g = Graphics.FromImage(b))
            {
                g.Clear(Color.FromArgb(217, 226, 220));
                Action<string, int, int, Motion, double> put = delegate(string id, int cx, int cy, Motion mo, double ang)
                {
                    mo.Angle = ang;
                    var pic = sp.Draw(mo, CharacterInfo.Find(id).FixedCoat, 170, 0, 0);
                    g.DrawImageUnscaled(pic, cx - sp.AX, cy - sp.AY);
                };
                Func<Body, float, Motion> blendWalkRun = delegate(Body cb, float k)
                {
                    var mo = new Motion(cb); var tmp = new float[cb.PoseSize];
                    cb.Sample("walk", 0.25, mo.Pose); cb.Sample("run", 0.25, tmp); cb.Mix(mo.Pose, tmp, 0, k);
                    return mo;
                };

                // Row 1: Chiikawa — Idle | Walk->Run 50% blend | Full Run (front-ish) | Crying Ref #1 (startle) | Crying Ref #2 (teary front)
                var ch = cast["chiikawa"];
                put("chiikawa", 180,  260, Still(ch, "idle", 0.0, 0.0), 0.0);
                put("chiikawa", 500,  260, blendWalkRun(ch, 0.5f), 0.28);
                put("chiikawa", 820,  260, Still(ch, "run", 0.25, 0.35), 0.35);
                put("chiikawa", 1140, 260, Still(ch, "startle", 0.45, 0.0), 0.0);
                put("chiikawa", 1460, 260, Still(ch, "run", 0.25, 0.0), 0.0);

                // Row 2: Hachiware — Front | Back (clean hairline & tail!) | Side | Walk->Run 50% blend | Full Run
                var ha = cast["hachiware"];
                put("hachiware", 180,  600, Still(ha, "idle", 0.0, 0.0), 0.0);
                put("hachiware", 500,  600, Still(ha, "idle", 0.0, Math.PI), Math.PI);
                put("hachiware", 820,  600, Still(ha, "idle", 0.0, Math.PI * 0.55), Math.PI * 0.55);
                put("hachiware", 1140, 600, blendWalkRun(ha, 0.5f), 0.25);
                put("hachiware", 1460, 600, Still(ha, "run", 0.25, 0.25), 0.25);

                // Row 3: Usagi — Idle (pout) | Walk moving | Walk->Run 50% blend | Full Run ("YAHA!") | Teary shout
                var us = cast["usagi"];
                put("usagi", 180,  940, Still(us, "idle", 0.0, 0.0), 0.0);
                put("usagi", 500,  940, Still(us, "walk", 0.25, 0.22), 0.22);
                put("usagi", 820,  940, blendWalkRun(us, 0.5f), 0.22);
                put("usagi", 1140, 940, Still(us, "run", 0.45, 0.28), 0.28);
                put("usagi", 1460, 940, Still(us, "yawn", 0.50, 0.0), 0.0);

                b.Save(path, ImageFormat.Png);
            }
        }
        /// <summary>Every toy on its own see-through picture, back and front halves apart.</summary>
        static void ToySheet(string dir)
        {
            Directory.CreateDirectory(dir);
            foreach (Toy t in Enum.GetValues(typeof(Toy))) for (int f = 0; f < 2; f++)
                using (var b = new Bitmap(640, 640, PixelFormat.Format32bppArgb)) using (var g = Graphics.FromImage(b)) { Toys.Draw(g, t, 320, 416, 256, .1, f == 1); b.Save(Path.Combine(dir, t + (f == 1 ? "_front" : "") + ".png"), ImageFormat.Png); }
        }
        static Motion Still(Body body, string clip, double part, double angle) { var m = new Motion(body); for (int i = 0; i < 20; i++) m.Preview(.05, clip, part * (body.Clips[clip].Frames - 1), angle, 0); return m; }
        static void Icon(Body body, Studio sp, string path)
        {
            var png = new List<byte[]>(); int[] sizes = { 16, 20, 24, 32, 40, 48, 64, 128, 256 };
            foreach (int n in sizes)
                using (var b = new Bitmap(n, n, PixelFormat.Format32bppPArgb)) using (var g = Graphics.FromImage(b))
                {
                    double k = n / 112.0; var pic = sp.Draw(Still(body, "sit_loop", 0, 0), Coat.Presets[0], (float)(128 * k), 0, 0);                       // just the head, big enough to read at 16 px
                    g.DrawImageUnscaled(pic, n / 2 - sp.AX, (int)Math.Round(163 * k) - sp.AY);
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
        static void Window(string dir)
        {
            Directory.CreateDirectory(dir); var app = new System.Windows.Application(); var s = new Settings { Thai = true }; var w = new MainWindow(s, Body.LoadCast(), delegate { }, delegate { });
            w.Window.ShowActivated = false; w.Window.Show(); int step = 0; string[] tabs = { "TabCat", "TabHow", "TabPose" };
            var t = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromSeconds(.7) }; w.Open(tabs[0]);
            t.Tick += delegate { w.SaveShot(Path.Combine(dir, tabs[step] + ".png")); if (++step == 3) { app.Shutdown(); return; } if (step == 1) { s.Coat = Coat.Presets[4].Clone(); s.Thai = false; w.Sync(); } w.Open(tabs[step]); if (step == 2) w.Preview("belly"); };
            t.Start(); app.Run();
        }
        static void Coats(Body body, Studio sp, string path)
        {
            using (var b = new Bitmap(1500, 640)) using (var g = Graphics.FromImage(b))
            {
                g.Clear(Color.FromArgb(217, 226, 220)); string[] pose = { "sit_loop", "walk", "idle", "sit_loop", "purr", "sit_loop", "run", "tap_l", "lie_loop", "sleep" };
                for (int i = 0; i < 10; i++) { int x = 145 + i % 5 * 300, y = 265 + i / 5 * 310; var pic = sp.Draw(Still(body, pose[i], .33, (i % 5 < 3 ? 1 : -1) * Math.PI / 4), Coat.Presets[i], 173, 0, 0); g.DrawImageUnscaled(pic, x - sp.AX, y - sp.AY); }
                b.Save(path, ImageFormat.Png);
            }
        }
        /// <summary>A short scripted tour at 20 fps for the README animation.</summary>
        static void Frames(Body body, Studio sp, string dir)
        {
            Directory.CreateDirectory(dir); var brain = new Brain(body.Clips, 11); var m = new Motion(body); float u = (float)(96 / Body.Standing); var s = new Senses { X = -60, Y = 200, Height = 96, Left = 0, Top = 0, Right = 760, Bottom = 400, Toys = false }; int n = 0, act = 0; string[] acts = { "Yarn", "Butterfly", "Box" }; int[] coat = { 0, 1, 4 }; int from = 0; bool had = false;
            using (var dot = Pointer.Draw(32, false)) using (var b = new Bitmap(760, 400, PixelFormat.Format32bppPArgb)) using (var g = Graphics.FromImage(b))
                for (int i = 0; i < 60 * 60 && act < 3; i++)
                {
                    double c = i / 60.0; if (c < 1.4) s.X += 6.4; s.Typing = c > 2.2 && i % 30 == 0;
                    if (c > 2.6 && brain.Toy == null && !had) { brain.Ask(acts[act]); had = true; from = i; }
                    if (had && (brain.Toy != null && brain.Toy.Leaving && brain.Toy.Pop < .05 || i - from > 60 * 14)) { had = false; act++; if (act == 3) break; if (brain.Toy != null) brain.Toy.Leaving = true; }
                    brain.Step(1 / 60.0, s); m.Step(1 / 60.0, brain, u); if (i % 2 != 0) continue;
                    g.Clear(Color.FromArgb(217, 226, 220));
                    if (brain.Toy != null) Scene.Toy(g, brain.Toy, (float)brain.Toy.X, (float)brain.Toy.Y, u);
                    Scene.Cat(g, sp, m, Coat.Presets[coat[act]], brain, brain.X, brain.Y, u); g.DrawImage(dot, (int)s.X - 16, (int)s.Y - 16);
                    b.Save(Path.Combine(dir, (n++).ToString("0000") + ".png"), ImageFormat.Png);
                }
        }
    }
}

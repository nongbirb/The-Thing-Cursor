using System;
using System.Collections.Generic;
using System.Drawing;

namespace MeowCursor
{
    /// <summary>Drives the cat's brain with a scripted mouse, no screen needed.</summary>
    static class Tests
    {
        static int failed, passed; static Sprites sprites;
        static void Check(bool ok, string what) { if (ok) passed++; else { failed++; Console.WriteLine("  FAIL  " + what); } }

        sealed class Rig
        {
            public Brain B = new Brain(sprites.Anims, 1); public Senses S = new Senses { X = 800, Y = 500, Left = 0, Top = 0, Right = 1920, Bottom = 1080 };
            public List<string> Seen = new List<string>();
            public void Tick() { B.Step(1 / 60.0, S); S.LeftDown = S.RightDown = S.MiddleDown = S.Volume = false; S.Wheel = 0; if (Seen.Count == 0 || Seen[Seen.Count - 1] != B.Name) Seen.Add(B.Name); }
            public Rig Wait(double sec) { for (int i = 0; i < sec * 60; i++) Tick(); return this; }
            public Rig Move(double vx, double vy, double sec) { for (int i = 0; i < sec * 60; i++) { S.X += vx / 60; S.Y += vy / 60; Tick(); } return this; }
            public Rig Shake(double amp, double hz, double sec) { double x0 = S.X; for (int i = 0; i < sec * 60; i++) { S.X = x0 + Math.Round(amp * Math.Sin(i / 60.0 * hz * 2 * Math.PI)); Tick(); } return this; }
            public bool Saw(string n) { return Seen.Contains(n); }
        }

        static int Main()
        {
            sprites = Sprites.FromResource();
            Sheet(); Rest(); Moving(); Clicks(); WheelAndVolume(); Shaking(); Following(); Edges(); Prefs(); Noise();
            Console.WriteLine(passed + " passed, " + failed + " failed");
            return failed == 0 ? 0 : 1;
        }

        static void Sheet()
        {
            foreach (var n in new[] { "idle", "walk", "run", "sit", "sit_loop", "load", "lie", "lie_loop", "sleep_in", "sleep", "wake", "tap_l", "tap_r", "both", "roll", "dizzy", "purr", "stretch", "meow", "grab" })
                Check(sprites.Anims.ContainsKey(n), "sheet has " + n);
            foreach (var a in sprites.Anims.Values) for (int d = 0; d < 8; d++)
            {
                Rectangle r; var px = sprites.Paint(a, d, a.Frames / 2, Coat.Presets[(a.Index + d) % Coat.Presets.Length], out r); int solid = 0; bool premul = true;
                foreach (int p in px) { int al = p >> 24 & 255; if (al == 255) solid++; if ((p >> 16 & 255) > al || (p >> 8 & 255) > al || (p & 255) > al) premul = false; }
                Check(solid > 2500 && premul, a.Name + " " + d + " paints a cat (" + solid + ")");
            }
        }
        static void Rest()
        {
            var r = new Rig(); r.Wait(2); Check(r.B.Name == "idle", "stands at first, is " + r.B.Name);
            r.Wait(3); Check(r.B.Name == "sit_loop", "then sits, is " + r.B.Name); r.Wait(12); Check(r.B.Name == "lie_loop", "then lies down, is " + r.B.Name);
            r.Wait(12); Check(r.B.Name == "sleep" && r.B.Asleep, "then sleeps, is " + r.B.Name); Check(string.Join(",", r.Seen) == "idle,sit,sit_loop,lie,lie_loop,sleep_in,sleep", "in order: " + string.Join(",", r.Seen));
            r.Move(40, 0, .1); Check(r.B.Name == "wake", "a nudge wakes it, is " + r.B.Name); r.Wait(1.5); Check(r.B.Name == "idle", "and it gets up, is " + r.B.Name);
            r = new Rig(); r.S.Busy = true; r.Wait(1.5); Check(r.B.Name == "load", "waits while Windows is busy, is " + r.B.Name); r.S.Busy = false; r.Wait(.1); Check(r.B.Name != "load", "stops waiting");
        }
        static void Moving()
        {
            var r = new Rig(); r.Move(150, 0, .5); Check(r.B.Name == "walk", "slow mouse walks, is " + r.B.Name); Check(r.B.Dir == 2, "faces right, is " + r.B.Dir);
            r.Move(1200, 0, .4); Check(r.B.Name == "run", "fast mouse runs, is " + r.B.Name); r.Move(-300, 0, .6); Check(r.B.Dir == 6, "turns left, is " + r.B.Dir);
            r.Move(0, 300, .5); Check(r.B.Dir == 0, "faces down, is " + r.B.Dir); r.Move(0, -300, .5); Check(r.B.Dir == 4, "faces up, is " + r.B.Dir);
            r.Wait(1.5); Check(r.B.Dir != 3 && r.B.Dir != 4 && r.B.Dir != 5, "shows its face again when still, is " + r.B.Dir);
        }
        static void Clicks()
        {
            var r = new Rig(); r.Wait(.5); r.S.LeftDown = true; r.Wait(.1); Check(r.B.Name == "tap_l", "left click"); r.S.RightDown = true; r.Wait(.1); Check(r.B.Name == "tap_r", "right click interrupts"); r.Wait(1); Check(r.B.Name == "idle", "back to idle");
            r.S.MiddleDown = true; r.Wait(.1); Check(r.B.Name == "both", "middle click"); r.Wait(1);
            r.S.LeftDown = r.S.LeftHeld = true; r.Move(100, 0, .8); Check(r.B.Name == "grab", "dragging grabs, is " + r.B.Name); r.S.LeftHeld = false; r.Wait(.6); Check(r.B.Name == "idle", "lets go, is " + r.B.Name);
        }
        static void WheelAndVolume()
        {
            var r = new Rig(); r.Wait(.2); r.S.Wheel = -120; r.Tick(); r.Wait(.1); Check(r.B.Name == "roll", "scrolling rolls"); double a = r.B.T; r.Wait(.1); Check(r.B.T > a, "down rolls forward"); r.Wait(.6); Check(r.B.Name == "idle", "stops rolling, is " + r.B.Name);
            r.S.Wheel = 120; r.Tick(); r.Wait(.1); a = r.B.T; r.Wait(.1); Check(r.B.T < a && r.B.Frame >= 0, "up rolls backwards"); r.Wait(1);
            r.S.Volume = true; r.Wait(.2); Check(r.B.Name == "meow", "volume meows"); r.Wait(2); Check(r.B.Name == "idle", "then quiet");
        }
        static void Shaking()
        {
            var r = new Rig(); r.Shake(35, 3.5, 1.2); Check(r.Saw("purr") && !r.Saw("dizzy"), "gentle shake purrs: " + string.Join(",", r.Seen)); Check(r.B.Dir == 7 || r.B.Dir == 0 || r.B.Dir == 1, "purrs facing you, is " + r.B.Dir); r.Wait(3); Check(r.B.Name == "idle", "purr ends, is " + r.B.Name);
            r = new Rig(); r.Shake(260, 5, 1.2); Check(r.Saw("dizzy"), "hard shake makes it dizzy: " + string.Join(",", r.Seen)); r.Wait(3); Check(r.B.Name != "dizzy", "it recovers");
            r = new Rig(); r.Move(900, 200, .5); r.Move(-900, 100, .5); r.Move(700, -200, .5); Check(!r.Saw("purr") && !r.Saw("dizzy"), "ordinary movement is not shaking: " + string.Join(",", r.Seen));
        }
        static void Following()
        {
            var r = new Rig(); r.S.Follow = true; r.Wait(.5); double x = r.B.X; r.S.X += 900; r.Tick(); Check(Math.Abs(r.B.X - x) < 40, "does not jump"); r.Wait(.5); Check(r.B.Name == "run" && r.B.Dir == 2, "runs after a far pointer, is " + r.B.Name);
            r.Wait(3); double d = Math.Sqrt(Math.Pow(r.B.X - r.S.X, 2) + Math.Pow(r.B.Y - r.S.Y, 2)); Check(d < 1.4 * r.S.Height && d > .3 * r.S.Height, "stops beside it, " + d); Check(r.B.Name == "idle" || r.B.Name == "sit_loop", "and rests, is " + r.B.Name);
            r.S.LeftDown = true; r.Wait(.1); Check(r.B.Name == "tap_l", "still answers clicks");
            r.Wait(40); Check(r.B.Asleep, "falls asleep, is " + r.B.Name); r.S.X -= 600; r.Wait(.3); Check(r.B.Name == "wake", "wakes first, is " + r.B.Name); r.Wait(1.2); Check(r.B.Name == "run" || r.B.Name == "walk", "then follows, is " + r.B.Name);
        }
        static void Edges()
        {
            var r = new Rig(); r.S.X = 1915; r.S.Y = 1070; r.Wait(1); Check(r.B.X < 1900 && r.B.Y < 1075, "stays on screen in the corner, at " + r.B.X + "," + r.B.Y);
            r = new Rig(); r.Move(0, 0, .1); Check(Math.Abs(r.B.X - r.S.X - .45 * 88) < 1, "hangs beside the pointer"); r.Move(600, 0, .2); Check(Math.Abs(r.B.X - r.S.X - .45 * 88) < 1, "without lagging behind");
        }
        static void Prefs()
        {
            var s = new Settings { Follow = true, Laser = false, Size = 120 }; s.Coat = Coat.Presets[4].Clone(); s.Coat.Eye = 0x123456; var b = Settings.Parse(s.Serialize());
            Check(b.Serialize() == s.Serialize(), "settings survive a round trip"); Check(Settings.Parse("size=99999\nbase=zzz\n=\ngarbage\npattern=77").Size == Settings.MaxSize, "bad settings are tamed");
            foreach (var c in Coat.Presets) { double h, sv, v; MainWindow.ToHsv(c.Base, out h, out sv, out v); Check(h >= 0 && h < 1 && sv <= 1 && v <= 1, "hsv " + c.Id); }
        }
        static void Noise()
        {
            var q = new Random(7);
            foreach (bool follow in new[] { false, true })
            {
                var r = new Rig(); r.S.Follow = follow; bool ok = true;
                for (int i = 0; i < 60 * 600; i++)
                {
                    if (q.Next(3) == 0) { r.S.X = Math.Max(0, Math.Min(1919, r.S.X + q.Next(-60, 61))); r.S.Y = Math.Max(0, Math.Min(1079, r.S.Y + q.Next(-60, 61))); }
                    if (q.Next(200) == 0) { r.S.X = q.Next(1920); r.S.Y = q.Next(1080); }
                    r.S.LeftDown = q.Next(50) == 0; r.S.LeftHeld = q.Next(4) == 0; r.S.RightDown = q.Next(90) == 0; r.S.Volume = q.Next(300) == 0; if (q.Next(40) == 0) r.S.Wheel = q.Next(-480, 480); r.S.Busy = q.Next(5) == 0;
                    r.B.Step(q.NextDouble() * .05, r.S); int f = r.B.Frame;
                    ok &= sprites.Anims.ContainsKey(r.B.Name) && f >= 0 && f < sprites.Anims[r.B.Name].Frames && r.B.Dir >= 0 && r.B.Dir < 8 && !double.IsNaN(r.B.X + r.B.Y);
                }
                Check(ok, "ten minutes of random input, follow=" + follow);
            }
        }
    }
}

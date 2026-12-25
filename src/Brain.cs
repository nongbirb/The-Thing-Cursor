using System;
using System.Collections.Generic;

namespace MeowCursor
{
    /// <summary>What happened since the last tick.</summary>
    sealed class Senses
    {
        public double X, Y;                              // pointer
        public double Height = 88, Dpi = 1;              // cat height in px; screen scaling
        public double Left = -1e9, Top = -1e9, Right = 1e9, Bottom = 1e9;    // screen under the pointer
        public bool Follow, Busy;                        // Busy: Windows shows its waiting pointer
        public bool LeftDown, RightDown, MiddleDown;     // pressed this tick
        public bool LeftHeld;
        public int Wheel;                                // notches * 120, + is away from you
        public bool Volume;                              // system volume just changed
    }

    /// <summary>Decides where the cat is, which way it faces and what it is doing. No Windows calls, so it can be tested.</summary>
    sealed class Brain
    {
        // seconds without activity before each step of settling down
        public const double SitAfter = 3, LieAfter = 14, SleepAfter = 26;

        public double X, Y;                              // ground point between the paws
        public int Dir;                                  // 0 faces you, then every 45 degrees towards screen right
        public string Name = "idle";
        public double T;                                 // position in the animation, in frames
        public double Clock;

        readonly Dictionary<string, Anim> anims; readonly Random rnd;
        double lastX, lastY, vx, vy, stillFor, sideX = 1, sideY = 1, turnWait, idle, lookIn = 5;
        double rollLeft, rollSpeed, purrLeft, busyFor, dragDist, catV, loopRate = 1;
        int want, posture; bool started, going, held; string act, settle;

        // shake detector
        double swing, swingSign, swingTime; readonly Queue<double[]> swings = new Queue<double[]>();

        public Brain(Dictionary<string, Anim> a, int seed) { anims = a; rnd = new Random(seed); }
        public int Frame { get { var a = anims[Name]; int f = (int)T; return a.Loop ? ((f % a.Frames) + a.Frames) % a.Frames : Math.Max(0, Math.Min(f, a.Frames - 1)); } }
        public bool Asleep { get { return posture == 3 && act == null; } }

        static double Lerp(double a, double b, double t) { return a + (b - a) * t; }
        static double Clamp(double v, double a, double b) { return v < a ? a : v > b ? b : v; }
        /// <summary>Direction whose sprite best matches a movement on screen; the floor is seen at an angle, so vertical counts for more.</summary>
        public static int DirOf(double dx, double dy) { return ((int)Math.Round(Math.Atan2(dx, dy * 1.4) / (Math.PI / 4)) + 8) % 8; }

        void Act(string name) { act = name; Name = name; T = 0; settle = null; }

        public void Step(double dt, Senses s)
        {
            dt = Clamp(dt, 0.0005, .1); Clock += dt;
            double h = s.Height;
            if (!started) { started = true; lastX = s.X; lastY = s.Y; X = s.X + .45 * h; Y = s.Y + .95 * h; }
            double dx = s.X - lastX, dy = s.Y - lastY; lastX = s.X; lastY = s.Y;
            double k = 1 - Math.Exp(-dt / .05);
            vx = Lerp(vx, dx / dt, k); vy = Lerp(vy, dy / dt, k);
            double pointerV = Math.Sqrt(vx * vx + vy * vy);
            stillFor = dx != 0 || dy != 0 ? 0 : stillFor + dt;

            int shake = Shake(dx, dt, s.Dpi);
            bool click = s.LeftDown || s.RightDown || s.MiddleDown;
            bool input = click || s.Wheel != 0 || s.Volume || shake != 0 || stillFor == 0;

            // waking up comes before anything else
            if (input && posture == 3 && act == null) { posture = 0; idle = 0; Act("wake"); }
            if (input) { if (posture == 2 && !click && act == null && !s.Follow && pointerV < 4 * h && rnd.Next(3) == 0) Act("stretch"); posture = 0; settle = null; idle = 0; }

            // ---- where
            bool moving; double speed;                   // speed in cat heights per second
            if (s.Follow)
            {
                double gx = s.X - X, gy = s.Y + .25 * h - Y, dist = Math.Sqrt(gx * gx + gy * gy);
                bool rooted = act == "wake" || act == "dizzy" || act == "both" || act == "stretch";
                if (going ? dist < .75 * h : dist > 1.25 * h) going = !going;
                double target = going && !rooted ? Clamp((dist - .6 * h) * 3.2, 1.5 * h, 14 * h) : 0;
                catV = Lerp(catV, target, 1 - Math.Exp(-dt / (target > catV ? .16 : .06)));
                if (catV > .05 * h && dist > 1)
                {
                    double step = Math.Min(catV * dt, dist);
                    X += gx / dist * step; Y += gy / dist * step;
                }
                moving = going && !rooted; speed = catV / h;
                if (moving) { if (dist > .4 * h) want = DirOf(gx, gy); }
                else if (dist > .3 * h && posture < 2 && act == null) want = DirOf(gx, gy);
            }
            else
            {
                // hang below and to the right like an arrow does; swap sides rather than leave the screen
                if (s.X + 1.05 * h > s.Right) sideX = -1; else if (s.X - 1.05 * h < s.Left || s.X + 1.6 * h < s.Right) sideX = 1;
                if (s.Y + 1.02 * h > s.Bottom) sideY = -1; else if (s.Y + 1.4 * h < s.Bottom) sideY = 1;
                offX = double.IsNaN(offX) ? .45 * sideX : Lerp(offX, .45 * sideX, 1 - Math.Exp(-dt / .07));
                offY = double.IsNaN(offY) ? (sideY > 0 ? .95 : -.12) : Lerp(offY, sideY > 0 ? .95 : -.12, 1 - Math.Exp(-dt / .07));
                X = s.X + offX * h; Y = s.Y + offY * h;
                speed = pointerV / h; moving = stillFor < .12 && speed > .25;
                if (moving && speed > .6) want = DirOf(vx, vy);
                going = false; catV = 0;
            }

            // ---- reactions
            if (s.LeftHeld) dragDist += Math.Abs(dx) + Math.Abs(dy); else dragDist = 0;
            held = s.LeftHeld && dragDist > 14 * s.Dpi;
            if (s.Wheel != 0) { rollLeft = .32; rollSpeed = Clamp(rollSpeed * .5 - s.Wheel / 120.0 * .8, -2.4, 2.4); if (Math.Abs(rollSpeed) < .7) rollSpeed = s.Wheel > 0 ? -.7 : .7; }
            else rollLeft -= dt;
            busyFor = s.Busy ? busyFor + dt : 0;

            bool dizzy = act == "dizzy";
            if (shake == 2 && !dizzy) { Act("dizzy"); purrLeft = 0; dizzy = true; }
            else if (shake == 1 && !dizzy) purrLeft = 1.7;
            else if (!dizzy)
            {
                if (s.Volume && !(act == "meow" && T < 8)) { if (act == "meow") T = 5; else Act("meow"); }
                bool quick = act == null || act == "wake" && T > 8 || act.StartsWith("tap") || act == "both" || act == "stretch" || act == "meow" && T > 14;
                if (click && quick && !(s.Follow && going)) Act(s.MiddleDown ? "both" : s.RightDown ? "tap_r" : "tap_l");
            }
            purrLeft -= dt;

            bool running = speed > (s.Follow ? 3.2 : 6);
            if (act != null)
            {
                bool brisk = act == "wake" && moving;
                T += dt * anims[act].Fps * (brisk ? 1.8 : 1);
                bool over = T >= anims[act].Frames;
                if (!s.Follow && running && act != "dizzy" && act != "meow" && !(act == "wake" && T < 6)) over = true;
                if (over) { act = null; if (Name == "dizzy") { swings.Clear(); purrLeft = 0; } }
            }
            if (act == null || (act != "dizzy" && rollLeft > 0))
            {
                if (rollLeft > 0) { act = null; Loop("roll", dt, rollSpeed); }
                else if (purrLeft > 0) Loop("purr", dt, 1);
                else if (held && (!s.Follow || !going) && !running) Loop("grab", dt, moving ? 1.5 : 1);
                else if (moving) { if (running) Loop("run", dt, Clamp(speed / 5, .9, 1.7)); else Loop("walk", dt, Clamp(speed / 1.6, .7, 2)); }
                else Rest(dt);
            }
            if (posture > 0 && !moving) idle += dt; else if (!moving && act == null && rollLeft <= 0 && purrLeft <= 0 && !held) idle += dt; else idle = 0;

            // ---- facing: turn one step at a time, like a real turn
            if (!moving && !s.Follow && stillFor > .7 && (want == 3 || want == 4 || want == 5) && posture < 2) want = want == 3 ? 1 : 7;   // show the face again
            if (!moving && act == null && posture < 2 && !s.Follow && (lookIn -= dt) < 0)
            { lookIn = 4 + rnd.NextDouble() * 6; int[] nice = { 0, 1, 7, 7, 1, 6, 2 }; want = nice[rnd.Next(nice.Length)]; }
            if (Name == "purr" && !s.Follow) want = vx < 0 && want != 1 || want == 7 ? 7 : 1;       // a purring cat shows its face, whichever way the shake goes
            turnWait -= dt;
            if (Dir != want && turnWait <= 0 && act != "dizzy")
            {
                int d = ((want - Dir) % 8 + 8) % 8; Dir = (Dir + (d <= 4 ? 1 : 7)) % 8;
                turnWait = running ? .022 : moving ? .035 : .06;
            }
        }
        double offX = double.NaN, offY = double.NaN;

        void Loop(string n, double dt, double rate)
        {
            // walk <-> run keep their stride instead of restarting
            if (Name != n) { T = (n == "run" && Name == "walk" || n == "walk" && Name == "run") ? T / anims[Name].Frames % 1 * anims[n].Frames : 0; Name = n; loopRate = rate; }
            loopRate = Lerp(loopRate, rate, 1 - Math.Exp(-dt / .08));
            T += dt * anims[n].Fps * loopRate;
        }

        void Rest(double dt)
        {
            bool load = busyFor > .35;
            int target = load ? 1 : idle > SleepAfter ? 3 : idle > LieAfter ? 2 : idle > SitAfter ? 1 : 0;
            if (settle == null && posture < target) { settle = posture == 0 ? "sit" : posture == 1 ? "lie" : "sleep_in"; Name = settle; T = 0; }
            if (settle != null)
            {
                Name = settle; T += dt * anims[settle].Fps;
                if (T >= anims[settle].Frames) { posture++; settle = null; }
                else return;
            }
            Loop(posture == 0 ? "idle" : posture == 1 ? (load ? "load" : "sit_loop") : posture == 2 ? "lie_loop" : "sleep", dt, 1);
        }

        /// <summary>Counts quick left-right reversals. 0 none, 1 gentle, 2 hard.</summary>
        int Shake(double dx, double dt, double dpi)
        {
            swingTime += dt; int found = 0;
            if (dx != 0)
            {
                int sg = Math.Sign(dx);
                if (sg != swingSign)
                {
                    if (Math.Abs(swing) > 18 * dpi && swingTime < .4) swings.Enqueue(new[] { Clock, Math.Abs(swing) / dpi });
                    else swings.Clear();
                    swing = 0; swingTime = 0; swingSign = sg;
                    while (swings.Count > 0 && Clock - swings.Peek()[0] > 1.1) swings.Dequeue();
                    if (swings.Count >= 5)
                    {
                        double sum = 0; foreach (var w in swings) sum += w[1];
                        double v = sum / Math.Max(.2, Clock - swings.Peek()[0] + .1);
                        found = v > 2400 && swings.Count >= 6 ? 2 : v < 2400 ? 1 : 0;
                    }
                }
                swing += dx;
            }
            return found;
        }
    }
}

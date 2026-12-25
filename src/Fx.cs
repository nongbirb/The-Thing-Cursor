using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace MeowCursor
{
    /// <summary>Hearts, Zs, stars and speech bubbles. Everything is worked out from the clock, nothing is remembered.</summary>
    static class Fx
    {
        const double Tau = Math.PI * 2;
        static readonly Color Ink = Color.FromArgb(43, 29, 22);

        public static bool Has(string anim) { return anim == "purr" || anim == "sleep" || anim == "dizzy" || anim == "load" || anim == "meow" || anim == "both" || anim == "startle" || anim == "sneeze" || anim.StartsWith("tap"); }

        public static void Draw(Graphics g, string anim, double t, int frames, Motion cat, double clock, float x, float y, float u, bool thai)
        {
            // u: px per art unit (a standing cat is about 1.17 units tall on screen)
            g.SmoothingMode = SmoothingMode.AntiAlias;
            float fx = (float)Math.Sin(cat.Angle), fy = (float)Math.Cos(cat.Angle) * .45f;       // forward, on screen
            float hx = x + cat.HeadX * u, hy = y + Math.Max(-.86f, cat.HeadY - .07f) * u;                             // middle of the head
            float p = (float)(t / frames);
            switch (anim)
            {
                case "tap_l": case "tap_r":
                    if (p > .46f && p < .80f) Ticks(g, x + fx * .36f * u, y + fy * .36f * u + .03f * u, u, (p - .46f) / .34f);
                    break;
                case "both":
                    if (p > .50f && p < .82f) { float q = (p - .50f) / .32f; Ticks(g, x + fx * .34f * u, y + fy * .34f * u + .03f * u, u * 1.35f, q); }
                    break;
                case "purr":
                    for (int i = 0; i < 3; i++)
                    {
                        float q = (float)((clock * .75 + i / 3.0) % 1);
                        Heart(g, hx + (i - 1) * .30f * u + (float)Math.Sin(q * 5 + i) * .04f * u, hy - (.30f + q * .38f) * u, .075f * u * (.7f + .5f * q), Fade(q));
                    }
                    for (int s = -1; s <= 1; s += 2) for (int i = 0; i < 2; i++)
                        using (var pen = Round(Color.FromArgb(120, 90, 84, 80), .018f * u))
                            g.DrawArc(pen, x + s * (.42f + i * .07f + .012f * (float)Math.Sin(clock * 40)) * u - .12f * u, y - .52f * u, .24f * u, .34f * u, s > 0 ? -40 : 140, 80);
                    break;
                case "sleep":
                    for (int i = 0; i < 3; i++)
                    {
                        float q = (float)((clock * .33 + i / 3.0) % 1);
                        Letter(g, "z", hx + (.18f + q * .26f + .03f * (float)Math.Sin(q * 9)) * u, hy + (.02f - q * .52f) * u, (.10f + .10f * q) * u, Fade(q));
                    }
                    break;
                case "startle":
                    if (p > .10f && p < .78f)
                    {
                        float q = Math.Min(1, (p - .10f) / .08f), al = p > .68f ? (.78f - p) / .10f : 1;
                        for (int i = -1; i <= 1; i += 2) using (var path = new GraphicsPath())
                        {
                            float cx = hx + i * .06f * u, top = hy - (.74f + .06f * q) * u, h = .20f * u * q;
                            using (var m = new Matrix()) { path.AddPolygon(new[] { new PointF(cx - .028f * u, top), new PointF(cx + .028f * u, top), new PointF(cx + .012f * u, top + h), new PointF(cx - .012f * u, top + h) }); path.AddEllipse(cx - .022f * u, top + h + .02f * u, .044f * u, .044f * u); m.RotateAt(i * 12, new PointF(cx, top + h)); path.Transform(m); }
                            Outlined(g, path, Color.FromArgb(226, 57, 47), .05f * u, al);
                        }
                    }
                    break;
                case "sneeze":
                    if (p > .54f && p < .86f)
                    {
                        float q = (p - .54f) / .32f;
                        for (int i = 0; i < 5; i++) { float a = (i - 2) * .42f, r = (.16f + q * .34f) * u, z = (.045f - .02f * q) * u, dx = fx * (float)Math.Cos(a) - (float)Math.Sin(a) * .6f, dy = fy + (float)Math.Sin(a) * .35f + .12f; using (var path = new GraphicsPath()) { path.AddEllipse(hx + fx * .18f * u + dx * r - z, hy + .24f * u + dy * r - z, z * 2, z * 2); Outlined(g, path, Color.FromArgb(150, 200, 236), .035f * u, 1 - q); } }
                    }
                    break;
                case "dizzy":
                    if (p > .30f && p < .90f)
                    {
                        float cx = hx, cy = hy - (p < .56f ? .36f : .24f) * u;
                        for (int i = 0; i < 4; i++)
                        {
                            double w = clock * 5 + i * Tau / 4;
                            Star(g, cx + (float)Math.Cos(w) * .27f * u, cy + (float)Math.Sin(w) * .085f * u, .062f * u, (float)w);
                        }
                    }
                    break;
                case "load":
                    for (int i = 0; i < 8; i++)
                    {
                        double w = i * Tau / 8; float q = (float)(((clock * 1.1 - i / 8.0) % 1 + 1) % 1);
                        float cx = hx + (float)Math.Cos(w) * .11f * u, cy = hy - .52f * u + (float)Math.Sin(w) * .11f * u, r = .028f * u;
                        using (var b = new SolidBrush(Color.FromArgb(235, 255, 255, 255))) g.FillEllipse(b, cx - r * 1.5f, cy - r * 1.5f, r * 3, r * 3);
                        using (var b = new SolidBrush(Color.FromArgb((int)(70 + 185 * (1 - q)), 226, 57, 47))) g.FillEllipse(b, cx - r, cy - r, r * 2, r * 2);
                    }
                    break;
                case "meow":
                    if (p > .20f && p < .92f)
                    {
                        float q = Math.Min(1, (p - .20f) / .12f), pop = q < 1 ? .5f + .6f * q : 1 + .03f * (float)Math.Sin(clock * 18), al = p > .82f ? (.92f - p) / .10f : 1;
                        Bubble(g, thai ? "เหมียว!" : "MEOW!", hx + (fx < .1f ? -.12f : .12f) * u, hy - .62f * u, u * pop, al);
                    }
                    break;
            }
        }

        static float Fade(float q) { return Math.Min(1, Math.Min(q / .18f, (1 - q) / .3f)); }
        static Pen Round(Color c, float w) { return new Pen(c, Math.Max(1, w)) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }; }

        /// <summary>Little dashes jumping out from under a paw.</summary>
        static void Ticks(Graphics g, float x, float y, float u, float q)
        {
            int al = (int)(255 * (1 - q * q));
            for (int pass = 0; pass < 2; pass++)
                using (var pen = Round(pass == 0 ? Color.FromArgb(al, 255, 255, 255) : Color.FromArgb(al, Ink), (pass == 0 ? .055f : .024f) * u))
                    for (int i = 0; i < 7; i++)
                    {
                        double a = Math.PI * (i / 6.0) ; float c = (float)Math.Cos(a), s = (float)Math.Sin(a) * .5f, r0 = (.13f + .10f * q) * u, r1 = r0 + .065f * u * (1 - q * .5f);
                        g.DrawLine(pen, x + c * r0, y + s * r0, x + c * r1, y + s * r1);
                    }
        }
        static void Outlined(Graphics g, GraphicsPath path, Color fill, float u, float al)
        {
            using (var pen = Round(Color.FromArgb((int)(255 * al), 255, 255, 255), u)) g.DrawPath(pen, path);
            using (var b = new SolidBrush(Color.FromArgb((int)(255 * al), fill))) g.FillPath(b, path);
        }
        static void Heart(Graphics g, float x, float y, float r, float al)
        {
            using (var p = new GraphicsPath())
            {
                p.AddBezier(x, y + r, x - r * 1.7f, y - r * .1f, x - r * .75f, y - r * 1.25f, x, y - r * .4f);
                p.AddBezier(x, y - r * .4f, x + r * .75f, y - r * 1.25f, x + r * 1.7f, y - r * .1f, x, y + r);
                p.CloseFigure(); Outlined(g, p, Color.FromArgb(236, 84, 96), r * .55f, al);
            }
        }
        static void Star(Graphics g, float x, float y, float r, float spin)
        {
            var pts = new PointF[10];
            for (int i = 0; i < 10; i++) { double a = spin + i * Math.PI / 5; float k = i % 2 == 0 ? r : r * .48f; pts[i] = new PointF(x + (float)Math.Cos(a) * k, y + (float)Math.Sin(a) * k); }
            using (var p = new GraphicsPath()) { p.AddPolygon(pts); Outlined(g, p, Color.FromArgb(250, 190, 50), r * .5f, 1); }
        }
        static void Letter(Graphics g, string s, float x, float y, float size, float al)
        {
            using (var f = new FontFamily("Segoe UI")) using (var p = new GraphicsPath())
            { p.AddString(s, f, (int)FontStyle.Bold, size * 1.6f, new PointF(x, y - size), StringFormat.GenericTypographic); Outlined(g, p, Color.FromArgb(92, 104, 140), size * .30f, al); }
        }
        static void Bubble(Graphics g, string text, float x, float y, float u, float al)
        {
            using (var f = new FontFamily(text[0] > 127 ? "Leelawadee UI" : "Segoe UI")) using (var p = new GraphicsPath()) using (var o = new GraphicsPath())
            {
                p.AddString(text, f, (int)FontStyle.Bold, .20f * u, new PointF(0, 0), StringFormat.GenericTypographic);
                var b = p.GetBounds(); float w = b.Width + .22f * u, h = Math.Max(.29f * u, b.Height + .13f * u);
                using (var m = new Matrix()) { m.Translate(x - b.X - b.Width / 2, y - b.Y - b.Height / 2); p.Transform(m); }
                o.AddEllipse(x - w / 2, y - h / 2, w, h);
                int A = (int)(255 * al);
                using (var white = new SolidBrush(Color.FromArgb(A, 255, 255, 255))) using (var ink = new SolidBrush(Color.FromArgb(A, Ink))) using (var pen = Round(Color.FromArgb(A, Ink), .022f * u))
                {
                    for (int i = 0; i < 2; i++) { float r = (.042f - i * .014f) * u, cx = x + .02f * u, cy = y + h / 2 + (.055f + i * .075f) * u; g.FillEllipse(white, cx - r, cy - r, 2 * r, 2 * r); g.DrawEllipse(pen, cx - r, cy - r, 2 * r, 2 * r); }
                    g.FillPath(white, o); g.DrawPath(pen, o); g.FillPath(ink, p);
                }
            }
        }
    }
}

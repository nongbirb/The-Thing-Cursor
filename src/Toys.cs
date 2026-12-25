using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace MeowCursor
{
    enum Toy { Yarn, Mouse, Butterfly, Box, Cushion }

    /// <summary>Flat sticker toys with the cat's white edge. x, y: the point on the floor; u: px per art unit; turn: how far a rolling or flapping toy has gone.</summary>
    static class Toys
    {
        static readonly Color Ink = Color.FromArgb(43, 29, 22);
        static Pen Line(Color c, float w) { return new Pen(c, Math.Max(1, w)) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }; }
        static void Fill(Graphics g, GraphicsPath p, int rgb) { using (var b = new SolidBrush(Color.FromArgb(255, Color.FromArgb(rgb)))) g.FillPath(b, p); }
        static void Edge(Graphics g, GraphicsPath p, float u) { using (var pen = Line(Color.White, .062f * u)) g.DrawPath(pen, p); }
        static void Shadow(Graphics g, float x, float y, float w, float h) { for (int i = 0; i < 4; i++) using (var b = new SolidBrush(Color.FromArgb(17, 0, 0, 0))) { float k = 1 + i * .09f; g.FillEllipse(b, x - w * k / 2, y - h * k / 2, w * k, h * k); } }
        static GraphicsPath Ellipse(float x, float y, float rx, float ry) { var p = new GraphicsPath(); p.AddEllipse(x - rx, y - ry, rx * 2, ry * 2); return p; }
        static GraphicsPath Poly(params float[] v) { var p = new GraphicsPath(); var q = new PointF[v.Length / 2]; for (int i = 0; i < q.Length; i++) q[i] = new PointF(v[i * 2], v[i * 2 + 1]); p.AddPolygon(q); return p; }

        /// <summary>front: the half that covers the cat (box walls, cushion rim); false: everything behind her.</summary>
        public static void Draw(Graphics g, Toy toy, float x, float y, float u, double turn, bool front, bool left = false)
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            if (toy == Toy.Box) { Box(g, x, y, u, front); return; }
            if (toy == Toy.Cushion) { if (!front) Cushion(g, x, y, u); return; }
            if (front) return;
            if (toy == Toy.Yarn) Yarn(g, x, y, u, turn); else if (toy == Toy.Mouse) Mouse(g, x, y, u, turn, left); else Butterfly(g, x, y, u, turn);
        }

        static void Yarn(Graphics g, float x, float y, float u, double turn)
        {
            float r = .165f * u, cy = y - r * .92f; Shadow(g, x + .07f * u, y, .38f * u, .13f * u);
            using (var tail = new GraphicsPath())
            {
                tail.AddBezier(x + r * .3f, y - .01f * u, x + r * 1.5f, y + .07f * u, x + r * 1.7f, y - .06f * u, x + r * 2.7f, y + .02f * u);
                using (var w = Line(Color.White, .085f * u)) g.DrawPath(w, tail); using (var c = Line(Color.FromArgb(226, 171, 47), .026f * u)) g.DrawPath(c, tail);
            }
            using (var ball = Ellipse(x, cy, r, r))
            {
                Edge(g, ball, u); Fill(g, ball, 0xE2AB2F); var s = g.Save(); g.SetClip(ball, CombineMode.Intersect); g.TranslateTransform(x, cy); g.RotateTransform((float)(turn * 180 / Math.PI) - 25);
                using (var p = Line(Color.FromArgb(178, 124, 24), .013f * u))
                {
                    // three bundles of strands crossing over each other
                    for (int b = 0; b < 3; b++) { var q = g.Save(); g.RotateTransform(b * 118); for (int i = 0; i < 4; i++) g.DrawArc(p, -r * 1.5f, -r * (.05f + i * .26f), r * 3f, r * 2.2f, 200, 140); g.Restore(q); }
                }
                g.Restore(s);
            }
        }

        static void Mouse(Graphics g, float x, float y, float u, double turn, bool left)
        {
            Shadow(g, x + .05f * u, y, .46f * u, .12f * u); var s = g.Save(); g.TranslateTransform(x, y + (float)Math.Abs(Math.Sin(turn * 6)) * -.012f * u); if (!left) g.ScaleTransform(-1, 1);
            using (var tail = new GraphicsPath()) using (var body = new GraphicsPath()) using (var ear = Ellipse(-.075f * u, -.165f * u, .052f * u, .056f * u)) using (var inner = Ellipse(-.072f * u, -.160f * u, .028f * u, .032f * u))
            {
                float w = (float)Math.Sin(turn * 9) * .05f * u; tail.AddBezier(.17f * u, -.04f * u, .28f * u, -.02f * u, .28f * u, -.17f * u + w, .40f * u, -.12f * u + w);
                body.AddBezier(-.235f * u, -.045f * u, -.14f * u, -.20f * u, .16f * u, -.26f * u, .195f * u, -.055f * u); body.AddBezier(.195f * u, -.055f * u, .20f * u, .012f * u, -.17f * u, .012f * u, -.235f * u, -.045f * u); body.CloseFigure();
                using (var p = Line(Color.White, .085f * u)) g.DrawPath(p, tail); Edge(g, body, u); Edge(g, ear, u);
                using (var p = Line(Color.FromArgb(236, 136, 150), .024f * u)) g.DrawPath(p, tail); Fill(g, body, 0xAEB6C2); Fill(g, ear, 0x8E97A6); Fill(g, inner, 0xF0A9B4);
            }
            using (var ink = new SolidBrush(Ink)) g.FillEllipse(ink, -.165f * u, -.105f * u, .028f * u, .030f * u); using (var nose = new SolidBrush(Color.FromArgb(236, 104, 124))) g.FillEllipse(nose, -.252f * u, -.066f * u, .036f * u, .034f * u);
            g.Restore(s);
        }

        static void Butterfly(Graphics g, float x, float y, float u, double turn)
        {
            float up = (.62f + .05f * (float)Math.Sin(turn * 2)) * u, f = .35f + .65f * (float)Math.Abs(Math.Cos(turn * 7)); Shadow(g, x, y, .20f * u * f, .06f * u);
            var s = g.Save(); g.TranslateTransform(x, y - up); g.RotateTransform(14);
            for (int pass = 0; pass < 2; pass++) for (int k = -1; k <= 1; k += 2)
                using (var a = Ellipse(k * .088f * u * f, -.045f * u, .082f * u * f, .078f * u)) using (var b = Ellipse(k * .066f * u * f, .062f * u, .056f * u * f, .056f * u))
                    if (pass == 0) { Edge(g, a, u); Edge(g, b, u); }
                    else { Fill(g, a, 0x6FB4EA); Fill(g, b, 0x9CD0F5); using (var d = Ellipse(k * .100f * u * f, -.052f * u, .032f * u * f, .032f * u)) Fill(g, d, 0xFFF3CF); }
            using (var body = Line(Ink, .026f * u)) g.DrawLine(body, 0, -.06f * u, 0, .075f * u); using (var p = Line(Ink, .010f * u)) { g.DrawLine(p, 0, -.07f * u, -.035f * u, -.13f * u); g.DrawLine(p, 0, -.07f * u, .035f * u, -.13f * u); }
            g.Restore(s);
        }

        static void Box(Graphics g, float x, float y, float u, bool front)
        {
            float w = .43f * u, t = y - .36f * u, b = y + .12f * u, back = y - .53f * u, i = .055f * u;
            if (!front)
            {
                Shadow(g, x + .10f * u, b - .02f * u, 1.02f * u, .20f * u);
                using (var hole = Poly(x - w, t, x - w + i, back, x + w - i, back, x + w, t)) using (var flap = Poly(x - w + i, back, x + w - i, back, x + w - i * 2.4f, back - .13f * u, x - w + i * 2.4f, back - .13f * u)) { Edge(g, hole, u); Edge(g, flap, u); Fill(g, hole, 0x8E6238); Fill(g, flap, 0xC9955A); }
                return;
            }
            using (var wall = Poly(x - w, t, x + w, t, x + w - .025f * u, b, x - w + .025f * u, b)) using (var fl = Poly(x - w, t, x - .02f * u, t, x - .06f * u, t + .13f * u, x - w - .05f * u, t + .12f * u)) using (var fr = Poly(x + .02f * u, t, x + w, t, x + w + .05f * u, t + .12f * u, x + .06f * u, t + .13f * u))
            {
                var keep = g.Save(); g.SetClip(new RectangleF(x - w + .02f * u, y - 2 * u, 2 * w - .04f * u, t - y + 2 * u), CombineMode.Exclude);     // no white line across the opening
                Edge(g, wall, u); Edge(g, fl, u); Edge(g, fr, u); g.Restore(keep); Fill(g, wall, 0xD9A566); Fill(g, fl, 0xE9BD84); Fill(g, fr, 0xE9BD84);
                using (var p = Line(Color.FromArgb(176, 126, 70), .012f * u)) { g.DrawLine(p, x - w, t, x + w, t); }
                float r = .036f * u, cy = y + .035f * u; using (var br = new SolidBrush(Color.FromArgb(150, 100, 50)))                                        // a paw print, not a brand
                { g.FillEllipse(br, x - r * 1.25f, cy - r * .5f, r * 2.5f, r * 2); for (int k = -1; k <= 1; k++) g.FillEllipse(br, x + k * r * 1.25f - r * .5f, cy - r * (k == 0 ? 2.0f : 1.6f), r, r * 1.25f); }
            }
        }

        static void Cushion(Graphics g, float x, float y, float u)
        {
            Shadow(g, x + .07f * u, y + .07f * u, 1.18f * u, .42f * u);
            using (var rim = Ellipse(x, y - .01f * u, .55f * u, .235f * u)) using (var side = Ellipse(x, y + .035f * u, .55f * u, .235f * u)) using (var bed = Ellipse(x, y - .03f * u, .43f * u, .155f * u))
            { Edge(g, side, u); Edge(g, rim, u); Fill(g, side, 0xC25B63); Fill(g, rim, 0xE58088); Fill(g, bed, 0xFBE9DC); }
        }
    }
}

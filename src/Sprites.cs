using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.IO.Compression;
using System.Runtime.InteropServices;
using System.Text;

namespace MeowCursor
{
    sealed class Anim { public string Name; public int Index, Frames, Fps, First; public bool Loop; }

    /// <summary>assets/cat.bin: mask planes for every frame. A coat turns masks into pixels.</summary>
    sealed class Sprites
    {
        const int Planes = 16;
        // order written by art/pack.py
        const int Cat = 0, Outline = 1, Shadow = 2, Line = 3, Stripe = 5, PatchA = 6, PatchB = 7, Points = 8, White = 9, Iris = 10, Dark = 11, Tongue = 12, FaceLine = 13;
        struct Entry { public int X, Y, W, H, Off, Len; }

        public readonly Dictionary<string, Anim> Anims = new Dictionary<string, Anim>();
        public readonly int Cell, AnchorX, AnchorY;
        public const double StandingHeight = 150;        // px in the sheet, ears to paws
        readonly Entry[] table; readonly Func<Stream> open; readonly long blob;

        public Sprites(Func<Stream> source)
        {
            open = source;
            using (var r = new BinaryReader(open()))
            {
                if (Encoding.ASCII.GetString(r.ReadBytes(4)) != "MEOW") throw new InvalidDataException("cat.bin");
                int n = r.ReadUInt16(); Cell = r.ReadUInt16(); AnchorX = r.ReadUInt16(); AnchorY = r.ReadUInt16();
                int total = 0;
                for (int i = 0; i < n; i++)
                {
                    var a = new Anim { Index = i, First = total };
                    a.Name = Encoding.ASCII.GetString(r.ReadBytes(r.ReadByte()));
                    a.Frames = r.ReadUInt16(); a.Fps = r.ReadByte(); a.Loop = r.ReadByte() != 0;
                    total += a.Frames * 8; Anims[a.Name] = a;
                }
                table = new Entry[total];
                for (int i = 0; i < total; i++)
                    table[i] = new Entry { X = r.ReadUInt16(), Y = r.ReadUInt16(), W = r.ReadUInt16(), H = r.ReadUInt16(), Off = r.ReadInt32(), Len = r.ReadInt32() };
                blob = r.BaseStream.Position;
            }
        }

        /// <summary>Frames are read straight from the mapped exe, so the sheet never has to be held in memory.</summary>
        public static Sprites FromResource() { return new Sprites(delegate { return typeof(Sprites).Assembly.GetManifestResourceStream("cat.bin"); }); }

        struct C3
        {
            public float R, G, B;
            public C3(int rgb) { R = (rgb >> 16) & 255; G = (rgb >> 8) & 255; B = rgb & 255; }
            public C3(float r, float g, float b) { R = r; G = g; B = b; }
            public void Mix(C3 o, float t) { R += (o.R - R) * t; G += (o.G - G) * t; B += (o.B - B) * t; }
            public float Lum { get { return (R * .3f + G * .59f + B * .11f) / 255f; } }
            public C3 Add(float v) { return new C3(R + v, G + v, B + v); }
        }

        /// <summary>One frame in this coat, as premultiplied ARGB, at sheet resolution. Its place in the cell is returned in rect.</summary>
        public int[] Paint(Anim a, int dir, int frame, Coat coat, out Rectangle rect)
        {
            var e = table[a.First + dir * a.Frames + frame];
            int n = e.W * e.H; var raw = new byte[n * Planes / 2];
            using (var file = open()) using (var z = new DeflateStream(file, CompressionMode.Decompress))
            {
                file.Position = blob + e.Off; int got = 0, k; while (got < raw.Length && (k = z.Read(raw, got, raw.Length - got)) > 0) got += k; }
            rect = new Rectangle(e.X, e.Y, e.W, e.H);
            var px = new int[n];
            C3 bas = new C3(coat.Base), mark = new C3(coat.Mark), mark2 = new C3(coat.Mark2), eye = new C3(coat.Eye), white = new C3(0xFFFBF4),
               dark = new C3(0x0B0A0B), ink = new C3(0x2B1D16), tongue = new C3(0xE0484E);
            bool darkCat = bas.Lum < .3f;
            for (int i = 0; i < n; i++)
            {
                float cat = P(raw, n, Cat, i), rim = P(raw, n, Outline, i), sh = P(raw, n, Shadow, i) * .26f;
                if (cat + rim + sh <= 0) continue;
                // shadow, then the sticker border, then the cat
                float al = sh + rim * (1 - sh);
                C3 c = new C3(255 * rim + 56 * sh * (1 - rim), 255 * rim + 50 * sh * (1 - rim), 255 * rim + 48 * sh * (1 - rim));
                if (cat > 0)
                {
                    C3 f = bas;
                    if (coat.Pattern == Pattern.Tabby) f.Mix(mark, P(raw, n, Stripe, i));
                    else if (coat.Pattern == Pattern.Points) f.Mix(mark, P(raw, n, Points, i));
                    else if (coat.Pattern == Pattern.Calico) { f.Mix(mark, P(raw, n, PatchA, i)); f.Mix(mark2, P(raw, n, PatchB, i)); }
                    if (coat.White) f.Mix(white, P(raw, n, White, i));
                    float lum = f.Lum, v;
                    if ((v = P(raw, n, Line, i)) > 0) f.Mix(lum < .25f ? f.Add(43) : new C3(f.R * .72f, f.G * .72f, f.B * .72f), v);
                    if ((v = P(raw, n, Iris, i)) > 0) f.Mix(eye, v);
                    if ((v = P(raw, n, Dark, i)) > 0) f.Mix(dark, v);
                    if ((v = P(raw, n, Tongue, i)) > 0) f.Mix(tongue, v);
                    if ((v = P(raw, n, FaceLine, i)) > 0) f.Mix(darkCat && lum < .4f ? eye : lum < .4f ? f.Add(90) : ink, v);
                    c.R = c.R * (1 - cat) + f.R * cat; c.G = c.G * (1 - cat) + f.G * cat; c.B = c.B * (1 - cat) + f.B * cat;
                    al = al * (1 - cat) + cat;
                }
                int A = (int)(al * 255 + .5f);
                px[i] = A << 24 | Clip(c.R, A) << 16 | Clip(c.G, A) << 8 | Clip(c.B, A);
            }
            return px;
        }
        static float P(byte[] raw, int n, int plane, int i) { int b = raw[(plane >> 1) * n + i]; return ((plane & 1) == 0 ? b & 15 : b >> 4) / 15f; }
        static int Clip(float v, int max) { int i = (int)(v + .5f); return i < 0 ? 0 : i > max ? max : i; }
    }

    /// <summary>Draws frames at one size, remembering the ones it has already painted.</summary>
    sealed class Painter : IDisposable
    {
        sealed class Item { public Bitmap Bmp; public int X, Y; public LinkedListNode<int> Node; }
        const long MaxBytes = 40L << 20;
        readonly Sprites sprites; readonly Dictionary<int, Item> cache = new Dictionary<int, Item>(); readonly LinkedList<int> recent = new LinkedList<int>();
        Coat coat; double scale; long bytes;

        public Painter(Sprites s) { sprites = s; }
        public double Scale { get { return scale; } }
        public void Use(Coat c, double s)
        {
            if (coat != null && s == scale && c.Pattern == coat.Pattern && c.Base == coat.Base && c.Mark == coat.Mark && c.Mark2 == coat.Mark2 && c.Eye == coat.Eye && c.White == coat.White) return;
            Dispose(); coat = c.Clone(); scale = s;
        }

        /// <summary>ox, oy: where the cat stands (ground point between its paws).</summary>
        public void Draw(Graphics g, Anim a, int dir, int frame, int ox, int oy)
        {
            int key = (a.First + dir * a.Frames + frame); Item it;
            if (cache.TryGetValue(key, out it)) { recent.Remove(it.Node); recent.AddFirst(it.Node); }
            else
            {
                Rectangle r; var px = sprites.Paint(a, dir, frame, coat, out r);
                double x0 = (r.X - sprites.AnchorX) * scale, y0 = (r.Y - sprites.AnchorY) * scale;
                int ix = (int)Math.Floor(x0) - 1, iy = (int)Math.Floor(y0) - 1;
                int w = (int)Math.Ceiling(x0 + r.Width * scale) + 1 - ix, h = (int)Math.Ceiling(y0 + r.Height * scale) + 1 - iy;
                it = new Item { X = ix, Y = iy, Bmp = new Bitmap(w, h, PixelFormat.Format32bppPArgb) };
                var pin = GCHandle.Alloc(px, GCHandleType.Pinned);
                try
                {
                    using (var src = new Bitmap(r.Width, r.Height, r.Width * 4, PixelFormat.Format32bppPArgb, pin.AddrOfPinnedObject()))
                    using (var gg = Graphics.FromImage(it.Bmp))
                    {
                        gg.InterpolationMode = InterpolationMode.HighQualityBicubic; gg.PixelOffsetMode = PixelOffsetMode.HighQuality; gg.CompositingMode = CompositingMode.SourceCopy;
                        gg.DrawImage(src, new RectangleF((float)(x0 - ix), (float)(y0 - iy), (float)(r.Width * scale), (float)(r.Height * scale)));
                    }
                }
                finally { pin.Free(); }
                it.Node = recent.AddFirst(key); cache[key] = it; bytes += 4L * w * h;
                while (bytes > MaxBytes && recent.Count > 1)
                {
                    int old = recent.Last.Value; recent.RemoveLast(); var o = cache[old]; cache.Remove(old);
                    bytes -= 4L * o.Bmp.Width * o.Bmp.Height; o.Bmp.Dispose();
                }
            }
            g.DrawImageUnscaled(it.Bmp, ox + it.X, oy + it.Y);
        }
        public void Dispose() { foreach (var i in cache.Values) i.Bmp.Dispose(); cache.Clear(); recent.Clear(); bytes = 0; }
    }
}

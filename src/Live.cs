using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Runtime.InteropServices;
using System.Text;

namespace MeowCursor
{
    /// <summary>One movement: where every bone is, 50 times a second. Frames and Fps are the beat it was animated to.</summary>
    sealed class Clip { public string Name; public int Count, Frames, Fps; public bool Loop; public float Seconds; public float[] Data; }

    /// <summary>Her body and bones from assets/cat3d.bin. A pose is ten numbers per bone: place, turn (quaternion), stretch.</summary>
    sealed class Body
    {
        public const double Standing = 1.171875, Tilt = .4539905;       // her height on screen in art units; how much the floor is squashed by the view from above
        public readonly int Head; public readonly bool InkRim; public const int Vert = 13;                                     // floats per corner: place 3, fur fields 5, material, weights 4
        public readonly string[] Bones; public readonly float[] Inverse, Verts; public readonly byte[] BoneOf; public readonly int[] Tris;
        public readonly Dictionary<string, Clip> Clips = new Dictionary<string, Clip>();
        readonly Dictionary<string, int[]> sets = new Dictionary<string, int[]>();
        public int PoseSize { get { return Bones.Length * 10; } }

        public Body(Stream packed, bool inkRim = false)
        {
            InkRim = inkRim;
            using (var m = new MemoryStream())
            {
                using (var z = new DeflateStream(packed, CompressionMode.Decompress)) z.CopyTo(m); m.Position = 0; var r = new BinaryReader(m);
                if (Encoding.ASCII.GetString(r.ReadBytes(4)) != "CAT3") throw new InvalidDataException("cat3d.bin");
                int nb = r.ReadInt32(), nv = r.ReadInt32(), nt = r.ReadInt32(); Bones = new string[nb]; Inverse = new float[nb * 12];
                for (int b = 0; b < nb; b++) { Bones[b] = Name(r); Buffer.BlockCopy(r.ReadBytes(48), 0, Inverse, b * 48, 48); }
                Verts = Floats(r, nv * Vert); BoneOf = r.ReadBytes(nv * 4); Tris = new int[nt]; Buffer.BlockCopy(r.ReadBytes(nt * 4), 0, Tris, 0, nt * 4);
                for (int n = r.ReadInt32(); n > 0; n--) { var c = new Clip { Name = Name(r), Count = r.ReadInt32(), Loop = r.ReadByte() != 0, Seconds = r.ReadSingle(), Frames = r.ReadUInt16(), Fps = r.ReadByte() }; c.Data = Floats(r, c.Count * nb * 10); Clips[c.Name] = c; }
            }
            Head = Array.IndexOf(Bones, "head"); Set("head", "head", "ear.", "eyes", "pupils", "mouth"); Set("neck", "neck", "head", "ear.", "eyes", "pupils", "mouth");
            for (int i = 1; i <= 6; i++)
            {
                if (Array.IndexOf(Bones, "tail" + i) < 0) continue;
                var l = new List<string>(); for (int k = i; k <= 6; k++) l.Add("tail" + k); Set("tail" + i, l.ToArray());
            }
        }
        public static Body FromResource() { return FromResource("cat3d.bin", false); }
        public static Body FromResource(string resourceName, bool inkRim) { using (var s = typeof(Body).Assembly.GetManifestResourceStream(resourceName)) return new Body(s, inkRim); }
        public static Dictionary<string, Body> LoadCast()
        {
            var cast = new Dictionary<string, Body>();
            foreach (var c in CharacterInfo.All) cast[c.Id] = FromResource(c.Resource, c.InkRim);
            return cast;
        }
        static string Name(BinaryReader r) { return Encoding.ASCII.GetString(r.ReadBytes(r.ReadByte())); }
        static float[] Floats(BinaryReader r, int n) { var f = new float[n]; Buffer.BlockCopy(r.ReadBytes(n * 4), 0, f, 0, n * 4); return f; }
        void Set(string name, params string[] starts)
        {
            if (Array.IndexOf(Bones, name) < 0) return;
            var l = new List<int>(); for (int b = 0; b < Bones.Length; b++) foreach (var s in starts) if (Bones[b].StartsWith(s)) { l.Add(b); break; }
            if (l.Count > 0) sets[name] = l.ToArray();
        }

        /// <summary>The pose at part t (0..1) of a clip.</summary>
        public void Sample(string clip, double t, float[] pose)
        {
            var c = Clips[clip]; int n = PoseSize; double f; int a, b;
            if (c.Loop) { t -= Math.Floor(t); f = t * c.Count; a = (int)f % c.Count; b = (a + 1) % c.Count; } else { f = Math.Max(0, Math.Min(1, t)) * (c.Count - 1); a = (int)f; b = Math.Min(a + 1, c.Count - 1); }
            Array.Copy(c.Data, a * n, pose, 0, n); Mix(pose, c.Data, b * n, (float)(f - Math.Floor(f)));
        }
        /// <summary>Moves pose towards another one by k (0..1).</summary>
        public void Mix(float[] pose, float[] to, int at, float k)
        {
            if (k <= 0) return;
            for (int o = 0; o < pose.Length; o += 10)
            {
                int q = at + o;
                bool swap = (pose[o + 7] < .3f) != (to[q + 7] < .3f);
                for (int i = 0; i < 3; i++)
                {
                    pose[o + i] += (to[q + i] - pose[o + i]) * k;
                    if (swap) { if (k >= .5f) pose[o + 7 + i] = to[q + 7 + i]; }
                    else pose[o + 7 + i] += (to[q + 7 + i] - pose[o + 7 + i]) * k;
                }
                float dot = 0; for (int i = 3; i < 7; i++) dot += pose[o + i] * to[q + i]; float s = dot < 0 ? -k : k, len = 0;
                for (int i = 3; i < 7; i++) { pose[o + i] = pose[o + i] * (1 - k) + to[q + i] * s; len += pose[o + i] * pose[o + i]; }
                len = 1 / (float)Math.Sqrt(Math.Max(len, 1e-9)); for (int i = 3; i < 7; i++) pose[o + i] *= len;
            }
        }
        /// <summary>Turns a part of her about its own joint; the axis is in cat space (x left, y back, z up).</summary>
        public void Turn(float[] pose, string set, double angle, double ax, double ay, double az)
        {
            int[] bones; if (!sets.TryGetValue(set, out bones)) return;
            string joint = set; int j = Array.IndexOf(Bones, joint) * 10; float px = pose[j], py = pose[j + 1], pz = pose[j + 2], c = (float)Math.Cos(angle / 2), s = (float)Math.Sin(angle / 2), x = (float)ax * s, y = (float)ay * s, z = (float)az * s;
            foreach (int b in bones)
            {
                int o = b * 10; float vx = pose[o] - px, vy = pose[o + 1] - py, vz = pose[o + 2] - pz, tx = 2 * (y * vz - z * vy), ty = 2 * (z * vx - x * vz), tz = 2 * (x * vy - y * vx);
                pose[o] = px + vx + c * tx + y * tz - z * ty; pose[o + 1] = py + vy + c * ty + z * tx - x * tz; pose[o + 2] = pz + vz + c * tz + x * ty - y * tx;
                float X = pose[o + 3], Y = pose[o + 4], Z = pose[o + 5], W = pose[o + 6];
                pose[o + 3] = c * X + x * W + y * Z - z * Y; pose[o + 4] = c * Y - x * Z + y * W + z * X; pose[o + 5] = c * Z + x * Y - y * X + z * W; pose[o + 6] = c * W - x * X - y * Y - z * Z;
            }
        }
        /// <summary>Pose -> three matrix rows per bone, ready for the graphics card.</summary>
        public void Skin(float[] pose, float[] rows)
        {
            for (int b = 0; b < Bones.Length; b++)
            {
                int o = b * 10, v = b * 12; float x = pose[o + 3], y = pose[o + 4], z = pose[o + 5], w = pose[o + 6], sx = pose[o + 7], sy = pose[o + 8], sz = pose[o + 9];
                for (int r = 0; r < 3; r++)
                {
                    float a = (r == 0 ? 1 - 2 * (y * y + z * z) : r == 1 ? 2 * (x * y + z * w) : 2 * (x * z - y * w)) * sx, d = (r == 0 ? 2 * (x * y - z * w) : r == 1 ? 1 - 2 * (x * x + z * z) : 2 * (y * z + x * w)) * sy, e = (r == 0 ? 2 * (x * z + y * w) : r == 1 ? 2 * (y * z - x * w) : 1 - 2 * (x * x + y * y)) * sz;
                    for (int k = 0; k < 4; k++) rows[v + r * 4 + k] = a * Inverse[v + k] + d * Inverse[v + 4 + k] + e * Inverse[v + 8 + k] + (k == 3 ? pose[o + r] : 0);
                }
            }
        }
    }

    /// <summary>The few OpenGL calls that are needed.</summary>
    static class GL
    {
        const string D = "opengl32.dll";
        [DllImport(D)] public static extern void glClear(int m); [DllImport(D)] public static extern void glClearColor(float r, float g, float b, float a); [DllImport(D)] public static extern void glViewport(int x, int y, int w, int h);
        [DllImport(D)] public static extern void glEnable(int c); [DllImport(D)] public static extern void glDisable(int c); [DllImport(D)] public static extern void glBlendFunc(int s, int d); [DllImport(D)] public static extern void glDrawElements(int m, int n, int t, IntPtr o); [DllImport(D)] public static extern void glDrawArrays(int m, int f, int n);
        [DllImport(D)] public static extern void glGenTextures(int n, out int t); [DllImport(D)] public static extern void glDeleteTextures(int n, ref int t); [DllImport(D)] public static extern void glBindTexture(int k, int t); [DllImport(D)] public static extern void glTexParameteri(int k, int p, int v);
        [DllImport(D)] public static extern void glTexImage2D(int k, int l, int f, int w, int h, int b, int e, int t, IntPtr d); [DllImport(D)] public static extern void glReadPixels(int x, int y, int w, int h, int f, int t, IntPtr d); [DllImport(D)] public static extern int glGetError(); [DllImport(D)] public static extern void glFinish(); [DllImport(D)] public static extern IntPtr glGetString(int n);
        [DllImport(D)] public static extern IntPtr wglCreateContext(IntPtr dc); [DllImport(D)] public static extern bool wglMakeCurrent(IntPtr dc, IntPtr rc); [DllImport(D)] public static extern bool wglDeleteContext(IntPtr rc); [DllImport(D)] static extern IntPtr wglGetProcAddress(string n);
        [DllImport("gdi32.dll")] public static extern int ChoosePixelFormat(IntPtr dc, byte[] p); [DllImport("gdi32.dll")] public static extern bool SetPixelFormat(IntPtr dc, int f, byte[] p);

        public delegate int I0(); public delegate int I1(int a); public delegate void V1(int a); public delegate void V2(int a, int b); public delegate void Gen(int n, out int o); public delegate void V1f(int l, float a); public delegate void V2f(int l, float a, float b); public delegate void V3f(int l, float a, float b, float c); public delegate void V4v(int l, int n, float[] v);
        public delegate void Data(int k, IntPtr size, IntPtr d, int use); public delegate void Attr(int i, int n, int t, bool norm, int stride, IntPtr o); public delegate void AttrI(int i, int n, int t, int stride, IntPtr o); public delegate void Src(int s, int n, string[] c, int[] len); public delegate void Iv(int s, int p, out int v); public delegate void Log(int s, int n, out int len, StringBuilder b); public delegate int Loc(int p, string n);
        public delegate void Fb(int k, int a, int tk, int t, int l); public delegate void Rb(int k, int f, int w, int h); public delegate void Fr(int k, int a, int rk, int r); public delegate void Bufs(int n, int[] b); public delegate void Cfv(int b, int i, float[] v);
        public static I1 CreateShader, CheckFramebuffer; public static I0 CreateProgram; public static V1 Compile, Link, Use, Active, BindVao, EnableAttr, Mipmap; public static V2 Attach, BindBuffer, BindFb, BindRb, Uniform1i; public static Gen GenBuffers, GenVao, GenFb, GenRb;
        public static V1f Uniform1f; public static V2f Uniform2f; public static V3f Uniform3f; public static V4v Uniform4fv; public static Data BufferData; public static Attr AttrPointer; public static AttrI AttrIPointer; public static Src Source; public static Iv ShaderIv, ProgramIv; public static Log ShaderLog, ProgramLog; public static Loc Location; public static Fb FbTexture; public static Rb RbStorage; public static Fr FbRb; public static Bufs DrawBuffers; public static Cfv ClearBufferfv;
        static T Get<T>(string n) where T : class { var p = wglGetProcAddress(n); if (p == IntPtr.Zero) throw new NotSupportedException("The graphics driver has no " + n); return (T)(object)Marshal.GetDelegateForFunctionPointer(p, typeof(T)); }

        /// <summary>Starts OpenGL on a window. The returned context belongs to the calling thread.</summary>
        public static IntPtr Start(IntPtr dc)
        {
            var p = new byte[40]; p[0] = 40; p[2] = 1; BitConverter.GetBytes(0x4 | 0x20 | 0x1).CopyTo(p, 4); p[9] = 32; p[23] = 0;
            int f = ChoosePixelFormat(dc, p); if (f == 0 || !SetPixelFormat(dc, f, p)) throw new NotSupportedException("no pixel format"); var rc = wglCreateContext(dc); if (rc == IntPtr.Zero || !wglMakeCurrent(dc, rc)) throw new NotSupportedException("no OpenGL");
            CreateShader = Get<I1>("glCreateShader"); CheckFramebuffer = Get<I1>("glCheckFramebufferStatus"); CreateProgram = Get<I0>("glCreateProgram"); Compile = Get<V1>("glCompileShader"); Link = Get<V1>("glLinkProgram"); Use = Get<V1>("glUseProgram"); Active = Get<V1>("glActiveTexture"); BindVao = Get<V1>("glBindVertexArray"); EnableAttr = Get<V1>("glEnableVertexAttribArray"); Mipmap = Get<V1>("glGenerateMipmap");
            Attach = Get<V2>("glAttachShader"); BindBuffer = Get<V2>("glBindBuffer"); BindFb = Get<V2>("glBindFramebuffer"); BindRb = Get<V2>("glBindRenderbuffer"); Uniform1i = Get<V2>("glUniform1i"); GenBuffers = Get<Gen>("glGenBuffers"); GenVao = Get<Gen>("glGenVertexArrays"); GenFb = Get<Gen>("glGenFramebuffers"); GenRb = Get<Gen>("glGenRenderbuffers");
            Uniform1f = Get<V1f>("glUniform1f"); Uniform2f = Get<V2f>("glUniform2f"); Uniform3f = Get<V3f>("glUniform3f"); Uniform4fv = Get<V4v>("glUniform4fv"); BufferData = Get<Data>("glBufferData"); AttrPointer = Get<Attr>("glVertexAttribPointer"); AttrIPointer = Get<AttrI>("glVertexAttribIPointer"); Source = Get<Src>("glShaderSource"); ShaderIv = Get<Iv>("glGetShaderiv"); ProgramIv = Get<Iv>("glGetProgramiv"); ShaderLog = Get<Log>("glGetShaderInfoLog"); ProgramLog = Get<Log>("glGetProgramInfoLog");
            Location = Get<Loc>("glGetUniformLocation"); FbTexture = Get<Fb>("glFramebufferTexture2D"); RbStorage = Get<Rb>("glRenderbufferStorage"); FbRb = Get<Fr>("glFramebufferRenderbuffer"); DrawBuffers = Get<Bufs>("glDrawBuffers"); ClearBufferfv = Get<Cfv>("glClearBufferfv");
            return rc;
        }
        public static int Program(string vs, string fs)
        {
            int p = CreateProgram(), ok, len; var log = new StringBuilder(4000);
            foreach (var s in new[] { new { K = 0x8B31, T = vs }, new { K = 0x8B30, T = fs } }) { int h = CreateShader(s.K); Source(h, 1, new[] { "#version 330\n" + s.T }, null); Compile(h); ShaderIv(h, 0x8B81, out ok); if (ok == 0) { ShaderLog(h, 4000, out len, log); throw new NotSupportedException("shader: " + log); } Attach(p, h); }
            Link(p); ProgramIv(p, 0x8B82, out ok); if (ok == 0) { ProgramLog(p, 4000, out len, log); throw new NotSupportedException("link: " + log); } return p;
        }
        public static void Buffer(int kind, Array a, int bytes) { int b; GenBuffers(1, out b); BindBuffer(kind, b); var h = GCHandle.Alloc(a, GCHandleType.Pinned); BufferData(kind, (IntPtr)bytes, h.AddrOfPinnedObject(), 0x88E4); h.Free(); }
    }

    /// <summary>Draws the cat from any angle in any pose, in the flat sticker look: white edge, soft crease lines, shadow on the floor.</summary>
    sealed class LiveCat
    {
        public const float Side = 1.5f, Up = 1.62f, Down = .78f;       // room around the floor point, in art units
        const string Rows = "uniform vec4 bone[96];uniform vec2 turn;const float S=.4539905,C=.8910065;layout(location=0)in vec3 p;layout(location=1)in vec4 f0;layout(location=2)in vec2 f1;layout(location=3)in vec4 w;layout(location=4)in uvec4 b;" +
            "vec3 posed(){vec4 q=vec4(p,1),r0=vec4(0),r1=vec4(0),r2=vec4(0);for(int i=0;i<4;i++){int k=int(b[i])*3;r0+=bone[k]*w[i];r1+=bone[k+1]*w[i];r2+=bone[k+2]*w[i];}vec3 v=vec3(dot(r0,q),dot(r1,q),dot(r2,q));return vec3(v.x*turn.x-v.y*turn.y,v.x*turn.y+v.y*turn.x,v.z);}" +
            "uniform vec2 shift;vec4 place(vec3 v){return vec4((v.x+shift.x)/1.5,(v.y*S+v.z*C+shift.y+.78)/1.2-1.,(v.y*C-v.z*S)*.2,1);}\n";
        const string CatV = Rows + "out vec4 a0;out vec2 a1;out float far;void main(){vec3 v=posed();a0=f0;a1=f1;far=v.y*C-v.z*S;gl_Position=place(v);}";
        const string CatF = "in vec4 a0;in vec2 a1;in float far;layout(location=0)out vec4 o;layout(location=1)out float z;uniform vec3 base,mark,mark2,eye;uniform int pattern;uniform int bib;float L(vec3 c){return dot(c,vec3(.3,.59,.11));}float on(float v){return smoothstep(-.002,.002,v);}" +
            "void main(){int m=int(a1.y+.5);vec3 c=base;if(m==0){if(pattern==1)c=mix(c,mark,on(a0.x));else if(pattern==3)c=mix(c,mark,on(a0.w));else if(pattern==2){c=mix(c,mark,on(a0.y));c=mix(c,mark2,on(a0.z));}if(bib==1)c=mix(c,vec3(1,.984,.957),on(a1.x));}" +
            "else if(m==1)c=eye;else if(m==2)c=vec3(.043,.039,.043);else if(m==3)c=vec3(.878,.282,.306);else if(m==4)c=L(base)<.3?eye:L(base)<.4?base+.353:vec3(.169,.114,.086);" +
            "else if(m==5)c=vec3(1.);else if(m==6)c=vec3(.215,.135,.095);else if(m==7)c=vec3(.985,.785,.815);else if(m==8)c=vec3(.975,.705,.750);else c=vec3(.715,.905,.992);o=vec4(c,1);z=far;}";
        const string ShV = Rows + "void main(){vec3 v=posed();gl_Position=place(vec3(v.x+.34*v.z,v.y+.10*v.z,0));}";
        const string ShF = "out vec4 o;void main(){o=vec4(1);}";
        const string QuadV = "uniform float flip;out vec2 uv;void main(){uv=vec2(gl_VertexID&1,gl_VertexID>>1)*2.;gl_Position=vec4(uv.x*2.-1.,(uv.y*2.-1.)*flip,0,1);}";
        const string BlurF = "in vec2 uv;out vec4 o;uniform sampler2D t;uniform vec2 d;void main(){float s=0,n=0;for(int i=-9;i<=9;i++){float g=exp(-float(i*i)/18.);s+=g*texture(t,uv+d*float(i)).r;n+=g;}o=vec4(s/n);}";
        // u: art units -> texture coordinates;  ss: fine pixels per screen pixel;  inkRim: 1 draws Nagano warm-brown outline inside white sticker rim
        const string MixF = "in vec2 uv;out vec4 o;uniform sampler2D cat,far,shade;uniform vec2 u,px;uniform int ss,inkRim;uniform float lod;float L(vec3 c){return dot(c,vec3(.3,.59,.11));}" +
            "void main(){float a=0;vec3 c=vec3(0);float n=float(ss*ss),inner=1.;for(int i=0;i<8;i++){float t=float(i)*.785398;inner=min(inner,textureLod(cat,uv+u*.017*vec2(cos(t),sin(t)),lod).a);}" +
            "for(int y=0;y<ss;y++)for(int x=0;x<ss;x++){vec2 q=uv+(vec2(x,y)+.5-float(ss)*.5)*px;vec4 k=textureLod(cat,q,0.);if(k.a<.5)continue;float z=textureLod(far,q,0.).r,j=0.;" +
            "if(inner>.01)for(int i=0;i<12;i++){float t=float(i)*.523599;float w=textureLod(far,q+u*.0085*vec2(cos(t),sin(t)),0.).r;if(w<50.)j=max(j,w-z);}float s=smoothstep(.035,.10,j)*inner;vec3 e=inkRim==1?vec3(.215,.135,.095):(L(k.rgb)<.25?k.rgb+.169:k.rgb*.72);c+=mix(k.rgb,e,s);a+=1.;}" +
            "if(a>0.)c/=a;a/=n;float rim=a,ink=a;float rr=inkRim==1?.048:.0352;" +
            "for(int i=0;i<40;i++){float t=float(i)*.15708;vec2 v=vec2(cos(t),sin(t))*u;rim=max(rim,textureLod(cat,uv+v*rr,lod).a);if((i&3)==0)rim=max(rim,textureLod(cat,uv+v*(rr*.55),lod).a);if(inkRim==1){ink=max(ink,textureLod(cat,uv+v*.0205,lod).a);if((i&3)==0)ink=max(ink,textureLod(cat,uv+v*.0105,lod).a);}}" +
            "float sh=texture(shade,uv).r*.26;vec3 r=vec3(.21,.19,.185)*sh*(1.-rim)+vec3(1)*rim;float al=sh+rim*(1.-sh);" +
            "if(inkRim==1){r=r*(1.-ink)+vec3(.215,.135,.095)*ink;al=al*(1.-ink)+ink;}" +
            "o=vec4(r*(1.-a)+c*a,al*(1.-a)+a);}";

        readonly Body body; readonly int cat, shade, blur, mix, vao, empty; readonly float[] rows; readonly int fbCat, fbA, fbB; int tCat, tFar, tA, tB, depth, w, h, ss;
        public int Width { get { return w; } } public int Height { get { return h; } }
        public LiveCat(Body b)
        {
            body = b; rows = new float[96 * 4]; cat = GL.Program(CatV, CatF); shade = GL.Program(ShV, ShF); blur = GL.Program(QuadV, BlurF); mix = GL.Program(QuadV, MixF); GL.GenVao(1, out empty); GL.GenVao(1, out vao); GL.BindVao(vao);
            GL.Buffer(0x8892, b.Verts, b.Verts.Length * 4); int st = Body.Vert * 4; int[] size = { 3, 4, 2, 4 }, at = { 0, 12, 28, 36 }; for (int i = 0; i < 4; i++) { GL.EnableAttr(i); GL.AttrPointer(i, size[i], 0x1406, false, st, (IntPtr)at[i]); }
            GL.Buffer(0x8892, b.BoneOf, b.BoneOf.Length); GL.EnableAttr(4); GL.AttrIPointer(4, 4, 0x1401, 0, IntPtr.Zero); GL.Buffer(0x8893, b.Tris, b.Tris.Length * 4); GL.BindVao(0); GL.GenFb(1, out fbCat); GL.GenFb(1, out fbA); GL.GenFb(1, out fbB); GL.GenRb(1, out depth);
        }
        public static void Tex(ref int t, int format, int w, int h, int kind, bool smooth, bool mips)
        {
            if (t != 0) GL.glDeleteTextures(1, ref t); GL.glGenTextures(1, out t); GL.glBindTexture(0xDE1, t); GL.glTexImage2D(0xDE1, 0, format, w, h, 0, 0x1908, kind, IntPtr.Zero);
            GL.glTexParameteri(0xDE1, 0x2801, mips ? 0x2703 : smooth ? 0x2601 : 0x2600); GL.glTexParameteri(0xDE1, 0x2800, smooth ? 0x2601 : 0x2600); GL.glTexParameteri(0xDE1, 0x2802, 0x812F); GL.glTexParameteri(0xDE1, 0x2803, 0x812F);
        }
        void Fit(int nw, int nh)
        {
            if (w == nw && h == nh) return; w = nw; h = nh; ss = w > 1300 ? 2 : w > 700 ? 3 : 4; int W = w * ss, H = h * ss;
            Tex(ref tCat, 0x8058, W, H, 0x1401, true, true); Tex(ref tFar, 0x822E, W, H, 0x1406, false, false); Tex(ref tA, 0x8229, w, h, 0x1401, true, false); Tex(ref tB, 0x8229, w, h, 0x1401, true, false);
            GL.BindRb(0x8D41, depth); GL.RbStorage(0x8D41, 0x81A6, W, H); GL.BindFb(0x8D40, fbCat); GL.FbTexture(0x8D40, 0x8CE0, 0xDE1, tCat, 0); GL.FbTexture(0x8D40, 0x8CE1, 0xDE1, tFar, 0); GL.FbRb(0x8D40, 0x8D00, 0x8D41, depth); GL.DrawBuffers(2, new[] { 0x8CE0, 0x8CE1 });
            if (GL.CheckFramebuffer(0x8D40) != 0x8CD5) throw new NotSupportedException("framebuffer");
            GL.BindFb(0x8D40, fbA); GL.FbTexture(0x8D40, 0x8CE0, 0xDE1, tA, 0); GL.BindFb(0x8D40, fbB); GL.FbTexture(0x8D40, 0x8CE0, 0xDE1, tB, 0);
        }
        static void Colour(int p, string n, int c) { GL.Uniform3f(GL.Location(p, n), (c >> 16 & 255) / 255f, (c >> 8 & 255) / 255f, (c & 255) / 255f); }
        static void Unit(int p, string n, int slot, int tex) { GL.Active(0x84C0 + slot); GL.glBindTexture(0xDE1, tex); GL.Uniform1i(GL.Location(p, n), slot); }

        /// <summary>angle: 0 faces you, + turns to screen right. unit: pixels per art unit. The floor point lands exactly on x, y (from the top left), fractions of a pixel included.</summary>
        public void Draw(float[] pose, double angle, Coat coat, float unit, double x, double y, int target, int screenHeight)
        {
            Fit((int)Math.Ceiling(2 * Side * unit), (int)Math.Ceiling((Up + Down) * unit)); double left = x - w / 2.0, bottom = screenHeight - y - Down * (h / (Up + Down)); int ix = (int)Math.Floor(left), iy = (int)Math.Floor(bottom);
            body.Skin(pose, rows); GL.glDisable(0xBE2); GL.BindVao(vao);
            foreach (int p in new[] { cat, shade })
            {
                GL.Use(p); GL.Uniform4fv(GL.Location(p, "bone"), 96, rows); GL.Uniform2f(GL.Location(p, "turn"), (float)Math.Cos(angle), (float)Math.Sin(angle)); GL.Uniform2f(GL.Location(p, "shift"), (float)(left - ix) / unit, (float)(bottom - iy) / unit);
                if (p == cat)
                {
                    Colour(p, "base", coat.Base); Colour(p, "mark", coat.Mark); Colour(p, "mark2", coat.Mark2); Colour(p, "eye", coat.Eye); GL.Uniform1i(GL.Location(p, "pattern"), (int)coat.Pattern); GL.Uniform1i(GL.Location(p, "bib"), coat.White ? 1 : 0);
                    GL.BindFb(0x8D40, fbCat); GL.glViewport(0, 0, w * ss, h * ss); GL.glEnable(0xB71); GL.ClearBufferfv(0x1800, 0, new float[4]); GL.ClearBufferfv(0x1800, 1, new[] { 100f, 0, 0, 0 }); GL.glClear(0x100);
                }
                else { GL.glDisable(0xB71); GL.BindFb(0x8D40, fbA); GL.glViewport(0, 0, w, h); GL.ClearBufferfv(0x1800, 0, new float[4]); }
                GL.glDrawElements(4, body.Tris.Length, 0x1405, IntPtr.Zero);
            }
            GL.BindVao(empty); GL.Use(blur); GL.Uniform1f(GL.Location(blur, "flip"), 1); float s = Math.Max(.3f, .0135f * unit);
            for (int i = 0; i < 2; i++) { GL.BindFb(0x8D40, i == 0 ? fbB : fbA); Unit(blur, "t", 0, i == 0 ? tA : tB); GL.Uniform2f(GL.Location(blur, "d"), i == 0 ? s / w : 0, i == 0 ? 0 : s / h); GL.glDrawArrays(4, 0, 3); }
            GL.Active(0x84C0); GL.glBindTexture(0xDE1, tCat); GL.Mipmap(0xDE1); GL.Use(mix); GL.Uniform1f(GL.Location(mix, "flip"), -1); Unit(mix, "cat", 0, tCat); Unit(mix, "far", 1, tFar); Unit(mix, "shade", 2, tA); GL.Uniform2f(GL.Location(mix, "u"), unit / w, unit / h); GL.Uniform2f(GL.Location(mix, "px"), 1f / (w * ss), 1f / (h * ss)); GL.Uniform1i(GL.Location(mix, "ss"), ss); GL.Uniform1i(GL.Location(mix, "inkRim"), body.InkRim ? 1 : 0); GL.Uniform1f(GL.Location(mix, "lod"), (float)Math.Log(ss, 2));
            GL.BindFb(0x8D40, target); GL.glViewport(ix, screenHeight - iy - h, w, h); GL.glEnable(0xBE2); GL.glBlendFunc(1, 0x303); GL.glDrawArrays(4, 0, 3); GL.BindVao(0);
        }
    }
}

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace MeowCursor
{
    enum Pattern { Solid, Tabby, Calico, Points }

    /// <summary>Everything needed to paint a cat. Colours are 0xRRGGBB.</summary>
    sealed class Coat
    {
        public string Id, Th, En;
        public Pattern Pattern;
        public int Base, Mark, Mark2, Eye;
        public bool White;

        public Coat(string id, string th, string en, Pattern p, int b, int m, int m2, int eye, bool white)
        { Id = id; Th = th; En = en; Pattern = p; Base = b; Mark = m; Mark2 = m2; Eye = eye; White = white; }

        public Coat Clone() { return (Coat)MemberwiseClone(); }

        public static readonly Coat[] Presets =
        {
            new Coat("black",   "ดำ",          "Black",         Pattern.Solid,  0x0B0A0B, 0x3A3638, 0x3A3638, 0xE8B13A, false),
            new Coat("orange",  "ส้มลาย",      "Ginger",        Pattern.Tabby,  0xF2953D, 0xB9591B, 0x37302F, 0xFFF6E4, false),
            new Coat("tuxedo",  "ดำถุงเท้าขาว", "Tuxedo",        Pattern.Solid,  0x161416, 0x3A3638, 0x3A3638, 0xA6CF4F, true),
            new Coat("white",   "ขาว",         "White",         Pattern.Solid,  0xF7F1E8, 0xE4DACB, 0x9A8F86, 0x4FA3E0, false),
            new Coat("calico",  "สามสี",       "Calico",        Pattern.Calico, 0xFBF3E6, 0xEE9440, 0x2B2624, 0xE0A030, false),
            new Coat("siamese", "วิเชียรมาศ",   "Siamese",       Pattern.Points, 0xEFE0CA, 0x4E3A30, 0x37302F, 0x5DB4F2, false),
            new Coat("grey",    "เทาสวาด",     "Korat grey",    Pattern.Solid,  0x7D8998, 0x5F6A79, 0x37302F, 0xD4E37A, false),
            new Coat("silver",  "เทาลาย",      "Silver tabby",  Pattern.Tabby,  0xB4BBC2, 0x59616C, 0x37302F, 0xFFF6E4, true),
            new Coat("brown",   "น้ำตาลลาย",    "Brown tabby",   Pattern.Tabby,  0x9C7350, 0x4A3222, 0x37302F, 0xF3D57A, false),
            new Coat("cream",   "ครีม",        "Cream",         Pattern.Tabby,  0xF4D8AC, 0xD9A566, 0x37302F, 0xFFFFFF, false),
        };
    }

    /// <summary>Selectable character metadata (Cat + Chiikawa, Hachiware, Usagi).</summary>
    sealed class CharacterInfo
    {
        public readonly string Id, Th, En, Resource, RunTh, RunEn;
        public readonly bool InkRim;
        public readonly Coat FixedCoat;

        public CharacterInfo(string id, string th, string en, string res, bool inkRim, Coat fixedCoat, string runTh, string runEn)
        { Id = id; Th = th; En = en; Resource = res; InkRim = inkRim; FixedCoat = fixedCoat; RunTh = runTh; RunEn = runEn; }

        public static readonly CharacterInfo[] All =
        {
            new CharacterInfo("cat", "แมว", "Cat", "cat3d.bin", false, null,
                "วิ่งสี่ขาสุดพริ้ว เลือกสีและลายขนได้เอง", "Agile cat run with 10 coats and custom colour mixer"),
            new CharacterInfo("chiikawa", "ชิอิคาวะ", "Chiikawa", "chiikawa3d.bin", true,
                new Coat("chiikawa", "ชิอิคาวะ", "Chiikawa", Pattern.Solid, 0xFFFDF9, 0xFFFDF9, 0x372218, 0x372218, false),
                "วิ่งเตาะแตะขี้กลัว ยกแขนโบกข้างแก้มพร้อมสีหน้าร้องไห้/ตกใจ",
                "Timid rapid waddle with flailing arms and classic crying/panic/happy faces"),
            new CharacterInfo("hachiware", "ฮาจิวาเระ", "Hachiware", "hachiware3d.bin", true,
                new Coat("hachiware", "ฮาจิวาเระ", "Hachiware", Pattern.Calico, 0xFFFDF9, 0x86B1C8, 0x372218, 0x372218, false),
                "วิ่งกระฉับกระเฉงแกว่งแขนและหางฟ้า พร้อมตาเป็นประกายและรอยยิ้มสดใส",
                "Eager rhythmic trot with pumping arms, wagging blue tail, and sparkle/happy faces"),
            new CharacterInfo("usagi", "อุซางิ", "Usagi", "usagi3d.bin", true,
                new Coat("usagi", "อุซางิ", "Usagi", Pattern.Calico, 0xF9F1BE, 0xF9C6CE, 0x372218, 0x372218, false),
                "กระโดดพุ่งสุดป่วน กางแขนไปข้างหลัง หูกระต่ายปลิวลม พร้อมสีหน้าอุซางิครบ 5 แบบ",
                "Chaotic springy bunny bound with streaming ears and all 5 official Usagi expressions"),
            new CharacterInfo("nyaoha", "เนียวฮะ", "Nyaoha", "nyaoha3d.bin", true,
                new Coat("nyaoha", "เนียวฮะ", "Nyaoha", Pattern.Solid, 0xD5EFBF, 0x65B13C, 0x2A581B, 0xE04B8B, false),
                "แมวใบไม้สุดน่ารัก วิ่งสี่ขาพริ้วเหมือนแมว พร้อมหน้ากากใบไม้และตาชมพูแวววาว",
                "Playful grass kitten with agile cat movement, 4-petal leaf mask, and glossy pink eyes"),
            new CharacterInfo("rowlet", "โมคุโร่", "Rowlet", "rowlet3d.bin", true,
                new Coat("rowlet", "โมคุโร่", "Rowlet", Pattern.Solid, 0xEBC8A6, 0x25AC79, 0xE47C41, 0x2E2522, false),
                "นกฮูกกลมเดินเตาะแตะ กางปีกเขียวมรกตบินไล่เมาส์ หมุนหัว 180 องศา และงีบสังเคราะห์แสง",
                "Round owl orb that waddles, spreads emerald wings to fly, swivels its head 180°, and naps"),
            new CharacterInfo("ditto", "เมตามอน", "Ditto", "ditto3d.bin", true,
                new Coat("ditto", "เมตามอน", "Ditto", Pattern.Solid, 0xB68EE4, 0x986FD0, 0xF18377, 0x342118, false),
                "เยลลี่ม่วงเด้งดึ๋งสไตล์ Pokopia แปลงร่างเป็นตัวละครอื่นที่ติ๊กเลือกไว้ได้ แต่ยังเป็นหน้าเมตามอน •‿•",
                "Squishy Pokopia jelly that transforms into any checked character while keeping Ditto's •‿• face"),
        };

        public static readonly string[] DittoTargets = { "cat", "chiikawa", "hachiware", "usagi", "nyaoha", "rowlet" };

        public static CharacterInfo Find(string id)
        {
            for (int i = 0; i < All.Length; i++) if (All[i].Id == id) return All[i];
            return All[0];
        }
    }

    sealed class Settings
    {
        public bool Enabled = true, Toys = true, Sound = true, Laser = true, HideFullscreen = true, Thai = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "th";
        public int Volume = 50;                       // of her voice, 0-100
        public int Size = 88;                         // height of a standing cat in px at 100% scaling
        public string Character = "cat";
        public HashSet<string> DittoForms = new HashSet<string>(CharacterInfo.DittoTargets);
        public Coat Coat = Coat.Presets[0].Clone();

        public const int MinSize = 48, MaxSize = 200;
        public bool IsCat { get { return Character == "cat"; } }
        public Coat ActiveCoat { get { return CoatFor(Character); } }
        public Coat CoatFor(string id) { var info = CharacterInfo.Find(id); return info.FixedCoat ?? Coat; }
        public Settings Clone() { var s = (Settings)MemberwiseClone(); s.Coat = Coat.Clone(); s.DittoForms = new HashSet<string>(DittoForms); return s; }
        public string L(string th, string en) { return Thai ? th : en; }

        public static string DefaultPath
        { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "MeowCursor", "settings.ini"); } }

        public string Serialize()
        {
            var df = new List<string>();
            foreach (var id in CharacterInfo.DittoTargets) if (DittoForms.Contains(id)) df.Add(id);
            return string.Join("\r\n", new[] {
                "enabled=" + Enabled, "toys=" + Toys, "sound=" + Sound, "volume=" + Volume, "laser=" + Laser, "hideFullscreen=" + HideFullscreen, "thai=" + Thai, "size=" + Size,
                "character=" + Character, "dittoForms=" + string.Join(",", df.ToArray()),
                "coat=" + Coat.Id, "pattern=" + Coat.Pattern, "base=" + Coat.Base.ToString("X6"), "mark=" + Coat.Mark.ToString("X6"),
                "mark2=" + Coat.Mark2.ToString("X6"), "eye=" + Coat.Eye.ToString("X6"), "white=" + Coat.White });
        }

        /// <summary>Unknown or broken lines are ignored, so a damaged file just falls back to defaults.</summary>
        public static Settings Parse(string text)
        {
            var s = new Settings();
            var d = new Dictionary<string, string>();
            foreach (var line in text.Split('\n'))
            {
                int i = line.IndexOf('=');
                if (i > 0) d[line.Substring(0, i).Trim()] = line.Substring(i + 1).Trim();
            }
            Bool(d, "enabled", ref s.Enabled); Bool(d, "toys", ref s.Toys); Bool(d, "sound", ref s.Sound); Bool(d, "laser", ref s.Laser);
            Bool(d, "hideFullscreen", ref s.HideFullscreen); Bool(d, "thai", ref s.Thai); Bool(d, "white", ref s.Coat.White);
            string v; int n; Pattern p;
            if (d.TryGetValue("size", out v) && int.TryParse(v, out n)) s.Size = Math.Max(MinSize, Math.Min(MaxSize, n));
            if (d.TryGetValue("volume", out v) && int.TryParse(v, out n)) s.Volume = Math.Max(0, Math.Min(100, n));
            if (d.TryGetValue("character", out v)) s.Character = CharacterInfo.Find(v).Id;
            if (d.TryGetValue("dittoForms", out v))
            {
                s.DittoForms.Clear();
                foreach (var part in v.Split(','))
                {
                    var p2 = part.Trim();
                    if (Array.IndexOf(CharacterInfo.DittoTargets, p2) >= 0) s.DittoForms.Add(p2);
                }
            }
            if (d.TryGetValue("coat", out v)) s.Coat.Id = v;
            if (d.TryGetValue("pattern", out v) && Enum.TryParse(v, out p) && Enum.IsDefined(typeof(Pattern), p)) s.Coat.Pattern = p;
            Hex(d, "base", ref s.Coat.Base); Hex(d, "mark", ref s.Coat.Mark); Hex(d, "mark2", ref s.Coat.Mark2); Hex(d, "eye", ref s.Coat.Eye);
            return s;
        }
        static void Bool(Dictionary<string, string> d, string k, ref bool b) { string v; bool r; if (d.TryGetValue(k, out v) && bool.TryParse(v, out r)) b = r; }
        static void Hex(Dictionary<string, string> d, string k, ref int c) { string v; int r; if (d.TryGetValue(k, out v) && TryHex(v, out r)) c = r; }
        public static bool TryHex(string v, out int rgb)
        {
            v = v.Trim().TrimStart('#');
            return int.TryParse(v, NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out rgb) && v.Length == 6;
        }

        public static Settings Load(string path)
        {
            try { return File.Exists(path) ? Parse(File.ReadAllText(path)) : new Settings(); }
            catch (IOException) { return new Settings(); }
            catch (UnauthorizedAccessException) { return new Settings(); }
        }
        public void Save(string path)
        {
            try { Directory.CreateDirectory(Path.GetDirectoryName(path)); File.WriteAllText(path, Serialize()); }
            catch (IOException) { }                      // losing a preference is better than crashing a cursor
            catch (UnauthorizedAccessException) { }
        }
    }
}

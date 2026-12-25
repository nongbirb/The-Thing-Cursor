# Meow Cursor

แมวตัวเล็กที่อาศัยอยู่บนเมาส์ของคุณ สำหรับ Windows 10 และ 11

![แมวกำลังเดิน แตะ กลิ้ง ร้อง คราง และหมุนจนล้ม](docs/demo.gif)

## เริ่มใช้

ดาวน์โหลด `MeowCursor.exe` จากหน้า Releases แล้วดับเบิลคลิก ไม่ต้องติดตั้งอะไรเพิ่ม

- หน้าต่างตั้งค่าจะเปิดขึ้นมา ปิดได้เลย แมวจะยังอยู่
- เปลี่ยนสี เปลี่ยนโหมด หรือปิดโปรแกรมได้จากไอคอนแมวข้างนาฬิกา
- **Ctrl+Alt+M** ซ่อนหรือเรียกแมวกลับมาได้ทุกเมื่อ

ไฟล์นี้ยังไม่มีลายเซ็นดิจิทัล Windows SmartScreen จึงอาจเตือนตอนเปิดครั้งแรก

## แมวทำอะไรได้บ้าง

| คุณทำ | แมวทำ |
| --- | --- |
| เลื่อนเมาส์ช้า / เร็ว | เดิน / วิ่ง หันได้ 8 ทิศ |
| คลิกซ้าย / ขวา / ปุ่มกลาง | แตะซ้าย / แตะขวา / ตบสองมือ |
| กดค้างแล้วลาก | ตะครุบ |
| หมุนล้อเมาส์ | กลิ้งไปข้างหน้าหรือถอยหลัง |
| ปรับเสียงเครื่อง | ร้องเหมียว |
| ส่ายเมาส์เบาๆ | คราง มีหัวใจลอย |
| เขย่าเมาส์แรงๆ | หมุนจนล้ม |
| Windows กำลังโหลด | นั่งรอ |
| ไม่ขยับเมาส์ | นั่ง หมอบ แล้วหลับ |

**สองโหมด:** ให้แมวเป็นเคอร์เซอร์เอง หรือให้วิ่งไล่ตามเมาส์

**จุดชี้:** เลเซอร์แดง หรือเมาส์ปกติของ Windows

**สี:** มีแมวให้เลือก 10 ตัว หรือผสมสีขน ลาย และตาเองได้

![แมวทั้งสิบสี](docs/coats.png)

![หน้าต่างตั้งค่า](docs/settings.png)

## ข้อจำกัด

- แมวไม่ตอบสนองการคลิกในหน้าต่างที่เปิดแบบ Run as administrator เพราะ Windows ไม่ส่งข้อมูลเมาส์ให้โปรแกรมทั่วไป
- เกมที่ยึดทั้งจอจะไม่เห็นแมว ค่าเริ่มต้นคือซ่อนแมวให้เองเมื่อเปิดเต็มจอ
- เลเซอร์แทนลูกศร มือ และวงกลมโหลดเท่านั้น เคอร์เซอร์พิมพ์ข้อความกับปรับขนาดหน้าต่างยังเหมือนเดิม
- ถ้าเลเซอร์ค้างหลังโปรแกรมปิด ให้รัน `MeowCursor.exe --restore-pointer`

## For developers

The app is plain C# on .NET Framework 4.8 and builds with the compiler already inside Windows:

```powershell
.\build.ps1 -Test
```

| Path | What it is |
| --- | --- |
| `src/Brain.cs` | Behaviour: mouse in, position + direction + animation out. No Windows calls. |
| `src/Overlay.cs` | The click-through window, raw input and frame loop |
| `src/Pointer.cs` | Laser pointer, plus a helper process that restores the normal one if the app dies |
| `src/Sprites.cs` | Reads the sprite sheet and paints a coat onto it |
| `src/Fx.cs` | Hearts, Zs, stars, speech bubble |
| `art/meow_cat.blend` | The rigged cat, one Action per animation |
| `tests/LiveCheck.cs` | Runs the real app and drives the real mouse for 25 seconds; build it with `.\build.ps1 -Tools` |
| `assets/cat.bin` | 4,048 rendered frames stored as colour masks, so any coat works without rendering again |

The cat is sculpted, rigged and animated by script. To change it, edit `art/build_cat.py` or `art/anims.py`, then (Blender 5.3):

```powershell
blender -b --factory-startup -P art/build_cat.py
blender -b art/meow_cat.blend -P art/render.py -- C:\temp\frames
& "<blender folder>\5.3\python\bin\python.exe" art/pack.py C:\temp\frames assets/cat.bin
```

Add `--shard 0/4`, `1/4`… to `render.py` to split the render over several Blender processes.

# Meow Cursor

แมวตัวเล็กที่วิ่งไล่เมาส์ของคุณ และทำอะไรตามใจตัวเองเมื่อคุณหยุด สำหรับ Windows 10 และ 11

![แมววิ่งไล่เมาส์ เล่นไหมพรม ไล่ผีเสื้อ และนั่งในกล่อง](docs/demo.gif)

## เริ่มใช้

ดาวน์โหลด `MeowCursor.exe` จากหน้า Releases แล้วดับเบิลคลิก ไม่ต้องติดตั้งอะไรเพิ่ม

- หน้าต่างตั้งค่าจะเปิดขึ้นมา ปิดได้เลย แมวจะยังอยู่
- เปลี่ยนสี ให้ของเล่น ปิดเสียง หรือปิดโปรแกรมได้จากไอคอนแมวข้างนาฬิกา
- **Ctrl+Alt+M** ซ่อนหรือเรียกแมวกลับมาได้ทุกเมื่อ

ไฟล์นี้ยังไม่มีลายเซ็นดิจิทัล Windows SmartScreen จึงอาจเตือนตอนเปิดครั้งแรก

## แมวทำอะไรได้บ้าง

แมวถูกวาดสดด้วยการ์ดจอทุกครั้งที่จอรีเฟรช จึงหันได้ทุกมุมและเปลี่ยนท่าได้ลื่นไหล

| คุณทำ | แมวทำ |
| --- | --- |
| เลื่อนเมาส์ | วิ่งไล่ตาม บางครั้งขอทำธุระให้เสร็จก่อน |
| หยุดเมาส์ หรือพิมพ์งาน | เดินเล่นทั่วจอ เลียขน หาว งีบ หงายพุง ไล่หางตัวเอง หรือมานั่งข้างเมาส์ |
| คลิกซ้าย / ขวา / ปุ่มกลางใกล้แมว | แตะซ้าย / แตะขวา / ตบสองมือ |
| ลากเมาส์ใกล้แมว | ตะครุบ |
| หมุนล้อเมาส์ใกล้แมว | กลิ้ง |
| ปรับเสียงเครื่อง | ร้องเหมียว |
| ส่ายเมาส์เบาๆ / เขย่าแรงๆ | คราง / หมุนจนล้ม |
| ไม่อยู่หน้าเครื่องนานๆ | หลับ |

**ของเล่น:** ไหมพรม หนูไขลาน ผีเสื้อ กล่อง และเบาะ โผล่มาเองเป็นครั้งคราว หรือกดให้จากหน้าตั้งค่า ไหมพรมหยิบแล้วโยนได้

**เสียง:** ร้องทุกๆ สองสามนาที คราง หาว และจาม ปรับความดังหรือปิดได้ และเงียบเองเมื่อเปิดเกมหรือวิดีโอเต็มจอ

**ความเป็นส่วนตัว:** โปรแกรมรู้แค่ว่ามีการกดแป้นพิมพ์ ไม่รู้และไม่บันทึกว่ากดปุ่มอะไร และไม่ต่ออินเทอร์เน็ต

**จุดชี้:** เลเซอร์แดง หรือเมาส์ปกติของ Windows

**สี:** มีแมวให้เลือก 10 ตัว หรือผสมสีขน ลาย และตาเองได้

![แมวทั้งสิบสี](docs/coats.png)

![หน้าต่างตั้งค่า](docs/settings.png)

## ข้อจำกัด

- ต้องใช้การ์ดจอที่รองรับ OpenGL 3.3 ขึ้นไป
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
| `src/Brain.cs` | Behaviour: mouse in, position + facing + activity out. No Windows calls. |
| `src/Motion.cs` | Turns that into a pose: blends movements, matches steps to speed, swings head and tail |
| `src/Live.cs` | Draws the posed cat with OpenGL: flat colours, white edge, crease lines, shadow |
| `src/Toys.cs`, `src/Voice.cs` | The toys and her sounds |
| `src/Overlay.cs` | The click-through window, raw input and frame loop |
| `src/Pointer.cs` | Laser pointer, plus a helper process that restores the normal one if the app dies |
| `src/Fx.cs` | Hearts, Zs, stars and little marks |
| `art/meow_cat.blend` | The rigged cat, one Action per animation |
| `tests/LiveCheck.cs` | Checks on the real desktop: `LiveCheck.exe windows` leaves the mouse alone, `LiveCheck.exe DIR` drives it for 25 seconds; build it with `.\build.ps1 -Tools` |
| `assets/cat3d.bin` | Her body, bones and movements, exported from Blender |
| `assets/voice.bin` | Her sounds, packed by `art/voice.py`. The meow is [LITTLE CAT MEOW by escobarrb26](https://freesound.org/people/escobarrb26/sounds/538527/) (CC0); the rest is made with code |

The cat is sculpted, rigged and animated by script. To change it, edit `art/build_cat.py` or `art/anims.py`, then (Blender 5.3):

```powershell
blender -b --factory-startup -P art/build_cat.py
blender -b art/meow_cat.blend -P art/export3d.py -- assets/cat3d.bin
```

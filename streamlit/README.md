# Dice21 บน Streamlit (ตัวเกม Godot เวอร์ชันเว็บ)

หน้าเว็บนี้ฝังตัวเกม Godot จริงไว้ตรงกลาง และมีแบบฟอร์มให้ผู้ทดสอบส่งความเห็นด้านล่าง

## รันในเครื่อง
```
pip install -r requirements.txt
streamlit run app.py
```

## ขึ้นเว็บ (Streamlit Community Cloud ฟรี)
1. เอาทั้งโฟลเดอร์นี้ขึ้น GitHub (รวมโฟลเดอร์ `static/` และ `.streamlit/`)
2. share.streamlit.io → Create app → เลือก repo → Main file: `app.py`
3. Advanced settings → Secrets ใส่ `ADMIN_PASSWORD = "ตั้งรหัสเอง"`
4. Deploy แล้วส่งลิงก์ให้ผู้ทดสอบ

ดูความเห็น: แถบข้าง → ผู้ดูแล → ใส่รหัส → ดาวน์โหลด feedback.csv
(บน Cloud ไฟล์จะหายเมื่อแอปรีสตาร์ต ดาวน์โหลดเก็บบ่อยๆ)

## อัปเดตตัวเกม
Export Godot เป็น Web (preset "Web") แล้วให้ Claude แปลงไฟล์ใส่ `static/game/` และ `game.html` ใหม่

## ไฟล์
- `app.py` หน้าเว็บ · `game.html` ตัวโหลดเกม · `static/game/` ไฟล์เกม
- `text_version/` เวอร์ชันตัวหนังสือแบบเก่า (ไม่ได้ใช้แล้ว)

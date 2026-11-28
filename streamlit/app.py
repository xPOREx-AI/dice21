"""Dice21 — ตัวเกม Godot (เวอร์ชันเว็บ) บน Streamlit + แบบฟอร์มความเห็นของผู้ทดสอบ
รัน:  streamlit run app.py
ไฟล์เกมอยู่ใน static/game/ (ต้องเปิด server.enableStaticServing ใน .streamlit/config.toml)
"""
import csv
import os
from datetime import datetime

import streamlit as st
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
FEEDBACK_FILE = os.path.join(HERE, "feedback.csv")

st.set_page_config(page_title="Dice21 · ทดลองเล่น", page_icon="🎲", layout="centered")
st.markdown("""<style>
.block-container { padding-top: 1.2rem; max-width: 760px; }
header[data-testid="stHeader"] { background: transparent; }
.stButton button, .stFormSubmitButton button { width: 100%; font-weight: 700; }
</style>""", unsafe_allow_html=True)


@st.cache_data
def game_html():
    with open(os.path.join(HERE, "game.html"), encoding="utf-8") as fp:
        return fp.read()


st.markdown("<h2 style='text-align:center;color:#f2d27a;margin:0'>🎲 DICE 21</h2>"
            "<p style='text-align:center;color:#bdb6a2;margin:0 0 6px'>แบล็กแจ็ก × ลูกเต๋า × ดันเจี้ยน · เวอร์ชันทดลอง</p>",
            unsafe_allow_html=True)

with st.expander("📜 วิธีเล่นแบบย่อ"):
    st.markdown("""
- ผลัดกัน **ทอยเต๋าทีละลูก** กับศัตรู ใครใกล้ **21** กว่าชนะ เกิน 21 = **Bust**
- ต้องทอยอย่างน้อย **2 ลูก** ก่อน **Stand**
- เกิน 21 ใช้ **Reroll** ทอยลูกแต้มสูงสุดใหม่ได้ (จำกัดต่อด่าน)
- ด่านละ **ชนะ 2 ใน 3 รอบ** · ได้ **21 พอดี** = Blackjack เงินเยอะ · เลข **666** ได้เต๋าโบนัส
- จบด่านเลือกรางวัล แล้วเข้าร้าน Grubdan ซื้อหน้าเต๋าติดรูน
- ครั้งแรกโหลดตัวเกมราว 15 MB รอสักครู่
""")

# ---------------- ตัวเกม ----------------
if hasattr(st, "iframe"):
    st.iframe(Path(HERE) / "game.html", height=760)
else:  # Streamlit รุ่นเก่า
    import streamlit.components.v1 as components
    components.html(game_html(), height=760, scrolling=False)

# ---------------- ความเห็นผู้ทดสอบ ----------------
st.divider()
st.subheader("📝 เล่นจบแล้ว ช่วยบอกความรู้สึกหน่อย")
if st.session_state.get("sent"):
    st.success("ขอบคุณมาก! ได้รับความเห็นแล้ว")
    if st.button("ส่งอีกครั้ง (เล่นรอบใหม่)"):
        st.session_state.sent = False
        st.rerun()
else:
    with st.form("fb", clear_on_submit=True):
        name = st.text_input("ชื่อเล่น (ไม่ใส่ก็ได้)")
        c1, c2 = st.columns(2)
        mode = c1.radio("โหมดที่เล่น", ["ปกติ (♥♥♥)", "One Run"], horizontal=True)
        result = c2.radio("ผล", ["ชนะบอส", "แพ้"], horizontal=True, index=1)
        reached = st.text_input("ไปถึงด่านไหน (เช่น ด่าน 3/6 หรือ บอส)")
        fun = st.slider("สนุกแค่ไหน", 1, 5, 3)
        hard = st.select_slider("ความยาก", ["ง่ายไป", "พอดี", "ยากไป"], value="พอดี")
        again = st.radio("อยากเล่นอีกไหม", ["อยาก", "เฉยๆ", "ไม่อยาก"], horizontal=True)
        device = st.radio("เล่นบน", ["มือถือ", "คอม/โน้ตบุ๊ก", "แท็บเล็ต"], horizontal=True)
        liked = st.text_area("ชอบอะไร")
        disliked = st.text_area("ไม่ชอบ / งง / เจอบั๊กตรงไหน")
        if st.form_submit_button("ส่งความเห็น", type="primary"):
            row = {"time": datetime.now().strftime("%Y-%m-%d %H:%M"), "name": name, "mode": mode,
                   "result": result, "reached": reached, "fun": fun, "difficulty": hard, "again": again,
                   "device": device, "liked": liked, "disliked": disliked}
            new = not os.path.exists(FEEDBACK_FILE)
            with open(FEEDBACK_FILE, "a", newline="", encoding="utf-8-sig") as fp:
                w = csv.DictWriter(fp, fieldnames=list(row.keys()))
                if new:
                    w.writeheader()
                w.writerow(row)
            st.session_state.sent = True
            st.rerun()

# ---------------- ผู้ดูแล ----------------
with st.sidebar:
    st.markdown("### 🎲 Dice21 Playtest")
    st.caption("ตัวเกม Godot 4.7 · กฎ v0.4")
    try:
        pw = st.secrets.get("ADMIN_PASSWORD", "")
    except Exception:
        pw = ""
    with st.expander("ผู้ดูแล"):
        entered = st.text_input("รหัสผ่าน", type="password")
        if not pw:
            st.caption("ตั้ง ADMIN_PASSWORD ใน secrets ก่อน ถึงจะดาวน์โหลดผลได้")
        elif entered == pw:
            if os.path.exists(FEEDBACK_FILE):
                with open(FEEDBACK_FILE, "rb") as fp:
                    st.download_button("ดาวน์โหลด feedback.csv", fp.read(), "feedback.csv", "text/csv")
            else:
                st.caption("ยังไม่มีความเห็น")

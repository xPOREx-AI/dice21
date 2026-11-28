"""Dice21 — เวอร์ชันทดลองเล่นบนเว็บ (Streamlit)
รัน:  streamlit run app.py
"""
import csv
import os
import random
import time
from datetime import datetime

import streamlit as st

import engine as E

st.set_page_config(page_title="Dice21 · ทดลองเล่น", page_icon="🎲", layout="centered")

FAST = os.environ.get("D21_FAST") == "1"   # ใช้ตอนทดสอบอัตโนมัติ


def nap(t):
    if not FAST:
        time.sleep(t)


FEEDBACK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "feedback.csv")

# ============================ หน้าตา ============================
st.markdown("""
<style>
.stApp { background: #15131c; }
h1, h2, h3, p, li, label, .stMarkdown { color: #e8e2d0; }
.d21-bar { display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;
  background:#0d0c12; border:3px solid #6b5a3a; padding:8px 12px; font-weight:600; color:#f2d27a; }
.d21-card { background:#1f1c2b; border:3px solid #3e3a5a; padding:10px 12px; margin:8px 0; }
.d21-card.enemy { border-color:#7a3a3a; }
.d21-card.me { border-color:#3a6a7a; }
.d21-name { font-size:1.05rem; font-weight:700; color:#f0e6c8; }
.d21-total { font-size:1.6rem; font-weight:800; color:#f2d27a; }
.d21-total.bust { color:#ff6b5e; }
.d21-total.bj { color:#ffe066; text-shadow:0 0 8px #ffcc00; }
.d21-tag { display:inline-block; padding:1px 8px; margin-left:6px; font-size:.8rem; border-radius:3px; background:#333; color:#ddd; }
.d21-tile { display:inline-flex; flex-direction:column; align-items:center; justify-content:center;
  width:42px; height:42px; margin:2px; border:3px solid #555; font-weight:800; font-size:1.15rem;
  font-family: 'Courier New', monospace; vertical-align:middle; }
.d21-tile small { font-size:.5rem; font-weight:700; line-height:1; }
.d21-tile.plain { background:#f0f0f0; color:#111; border-color:#888; }
.d21-tile.buff { background:#2f9a92; color:#fff; border-color:#1c5f5a; }
.d21-tile.debuff { background:#b33030; color:#fff; border-color:#6e1c1c; }
.d21-tile.mixed { background:#9a74d6; color:#fff; border-color:#5b3f8a; }
.d21-tile.hexed { opacity:.45; }
.d21-tile.big { width:110px; height:110px; font-size:3rem; border-width:5px; }
.d21-tile.sm { width:30px; height:30px; font-size:.85rem; border-width:2px; }
.d21-log { background:#0d0c12; border:2px solid #333; padding:6px 10px; font-size:.85rem; color:#bdb6a2; }
.d21-suspense { text-align:center; padding:18px 0; background:#000a; border:3px solid #f2d27a; margin:8px 0; }
.d21-suspense .cap { color:#f2d27a; font-size:1.6rem; font-weight:800; letter-spacing:2px; }
.d21-banner { text-align:center; font-size:2rem; font-weight:900; padding:10px; margin:6px 0; }
.d21-banner.bj { color:#1a1400; background:linear-gradient(90deg,#ffd84d,#fff3b0,#ffd84d); }
.d21-banner.bust { color:#fff; background:#b3261e; }
.d21-banner.six { color:#fff; background:#6a2a9a; }
.stButton button, .stFormSubmitButton button { width:100%; font-weight:700; }
header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)


def tile_class(face):
    if not face["runes"]:
        return "plain"
    kinds = {E.RUNES[r]["kind"] for r in face["runes"]}
    if len(kinds) == 2:
        return "mixed"
    return "buff" if "buff" in kinds else "debuff"


def tile(face, size="", hexed=False, text=None):
    cls = f"d21-tile {tile_class(face)} {size}" + (" hexed" if hexed else "")
    tags = "/".join(r[:3].upper() for r in face["runes"])
    label = text if text is not None else str(face["v"])
    tip = E.describe(face).replace('"', "'")
    sub = f"<small>{tags}</small>" if tags and size != "sm" else ""
    return f'<span class="{cls}" title="{tip}">{label}{sub}</span>'


def die_html(die, size="sm"):
    return "".join(tile(f, size) for f in die)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


# ============================ สถานะ ============================
ss = st.session_state
if "phase" not in ss:
    ss.phase = "title"


def new_game(mode):
    ss.run = E.Run(mode, random.random())
    ss.mode = mode
    ss.started_at = time.time()
    ss.feedback_sent = False
    start_stage()


def start_stage():
    run = ss.run
    first = run.start_stage()
    ss.toss = "🪙 โยนเหรียญ: " + ("คุณเริ่มก่อน!" if first == 0 else f"{run.enemy['name']} เริ่มก่อน")
    start_round()


def start_round():
    ss.rs = ss.run.new_round()
    ss.rs.log.append(f"— รอบ {ss.run.round_no} —")
    ss.anim = None
    ss.banner = None
    ss.phase = "battle"
    enemy_loop()


def enemy_loop():
    rs = ss.rs
    guard = 0
    while not rs.finished() and rs.turn == 1 and guard < 100:
        guard += 1
        d = E.ai_decide(rs, 1)
        if d["action"] == "stand":
            pass
        ev = E.apply_action(rs, 1, d)
        if ev:
            check_banner(1, ev)
    if rs.finished():
        ss.summary = ss.run.end_round(rs)
        ss.phase = "round_end"


def check_banner(i, ev):
    rs = ss.rs
    s = rs.side(i)
    if ev.get("six") == "buff":
        ss.banner = ("six", "✨ 666! ได้เต๋าโบนัส" if i == 0 else "✨ ศัตรูได้ 666!")
    elif ev.get("six") == "devil":
        ss.banner = ("six", "😈 666 ปีศาจ!")
    if s.total() == E.LIMIT and not s.bust:
        ss.banner = ("bj", "🃏 BLACKJACK!" if i == 0 else f"⚠️ {s.name} ได้ 21!")
    elif s.bust or s.over:
        ss.banner = ("bust", "💥 BUST!" if i == 0 else f"💥 {s.name} BUST!")


def player_hit(k):
    rs = ss.rs
    die = rs.side(0).hand[k]
    bj = rs.blackjack_faces(0, die)
    ss.banner = None
    ev = rs.hit(0, k)
    ss.anim = {"die": die, "face": ev["face"], "bj": bj}
    check_banner(0, ev)
    after_player()


def player_reroll():
    rs = ss.rs
    idx = rs.rerollable_index(0)
    item = rs.side(0).rolled[idx]
    base = rs.side(0).total() - item["val"]
    bj = sum(1 for f in item["die"] if base + E.RoundState.value_of(f) == E.LIMIT)
    ss.banner = None
    ev = rs.reroll(0, idx)
    ss.anim = {"die": item["die"], "face": ev["face"], "bj": bj, "reroll": True}
    check_banner(0, ev)
    after_player()


def player_stand():
    rs = ss.rs
    if rs.side(0).over:
        rs.accept_bust(0)
        ss.banner = ("bust", "💥 BUST!")
    else:
        rs.stand(0)
    after_player()


def player_flex(d):
    ss.rs.resolve_flex(0, d)
    if ss.rs.side(0).total() == E.LIMIT:
        ss.banner = ("bj", "🃏 BLACKJACK!")
    after_player()


def after_player():
    if ss.rs.side(0).flex_pending:
        return
    enemy_loop()


# ============================ ส่วนประกอบหน้าจอ ============================
def top_bar():
    run = ss.run
    wl = "🟩" * run.wins + "🟥" * run.losses + "⬜" * max(0, 3 - run.wins - run.losses)
    lives = "♥" * run.lives if ss.mode == "normal" else "☠ One Run"
    html(f'<div class="d21-bar"><span>{run.stage_label()}</span><span>{wl}</span>'
         f'<span style="color:#ff6b6b">{lives}</span><span>G {run.coins}</span></div>')


def seat_card(i):
    rs = ss.rs
    s = rs.side(i)
    t = s.total()
    tcls = "bust" if s.bust or s.over else ("bj" if t == E.LIMIT else "")
    state = ""
    if s.bust:
        state = '<span class="d21-tag" style="background:#b3261e">BUST</span>'
    elif s.over:
        state = '<span class="d21-tag" style="background:#b3261e">เกิน 21!</span>'
    elif s.stood:
        state = '<span class="d21-tag">STAND</span>'
    if s.shield:
        state += '<span class="d21-tag">🛡️ โล่</span>'
    if s.silenced:
        state += '<span class="d21-tag">🤐 เงียบ</span>'
    if s.bonus:
        state += f'<span class="d21-tag">โบนัส {s.bonus:+d}</span>'
    rolled = "".join(tile(r["face"], hexed=r["hex"], text=(f"+{r['val']}" if r["hex"] else None))
                     for r in s.rolled) or '<span style="color:#777">ยังไม่ได้ทอย</span>'
    if i == 1:
        icon = ss.run.enemy["icon"]
        head = f'{icon} <span class="d21-name">{s.name}</span>'
        extra = f'<div style="color:#999;font-size:.85rem">เต๋าในมือ {len(s.hand)} ลูก · รีโรล {rs.rerolls[1]}</div>'
        cls = "enemy"
    else:
        head = '🧙 <span class="d21-name">คุณ</span>'
        extra = ""
        cls = "me"
    turn = ' <span class="d21-tag" style="background:#6b5a3a">ตาของ' + ("คุณ" if i == 0 else "ศัตรู") + "</span>" \
        if rs.turn == i and not rs.finished() and not s.done() else ""
    html(f'<div class="d21-card {cls}">{head}{turn}{state}'
         f'<div><span class="d21-total {tcls}">{t}</span><span style="color:#888"> / 21</span></div>'
         f'<div>{rolled}</div>{extra}</div>')


def play_anim():
    a = ss.anim
    ss.anim = None
    if not a:
        return
    ph = st.empty()
    die, face, bj = a["die"], a["face"], a["bj"]
    rng = random.Random()
    if bj > 0:
        delays = [0.05, 0.05, 0.06, 0.07, 0.08, 0.1, 0.12, 0.15, 0.19, 0.24, 0.3]
        for k, dl in enumerate(delays):
            f = rng.choice(die)
            pulse = "1.15" if k % 3 == 0 else "1"
            ph.markdown(f'<div class="d21-suspense"><div class="cap" style="transform:scale({pulse})">'
                        f'ลุ้น 21!  ({bj}/6)</div>{tile(f, "big")}</div>', unsafe_allow_html=True)
            nap(dl)
        ph.markdown(f'<div class="d21-suspense"><div class="cap">ลุ้น 21!  ({bj}/6)</div>{tile(face, "big")}</div>',
                    unsafe_allow_html=True)
        nap(0.6)
    else:
        for _ in range(5):
            ph.markdown(f'<div class="d21-suspense" style="border-color:#555">{tile(rng.choice(die), "big")}</div>',
                        unsafe_allow_html=True)
            nap(0.06)
        ph.markdown(f'<div class="d21-suspense" style="border-color:#555">{tile(face, "big")}</div>',
                    unsafe_allow_html=True)
        nap(0.3)
    ph.empty()


def show_banner():
    if ss.get("banner"):
        kind, text = ss.banner
        html(f'<div class="d21-banner {kind}">{text}</div>')
        if kind == "bj" and "BLACKJACK" in text:
            st.balloons()
        ss.banner = None


def log_box(n=8):
    lines = ss.rs.log[-n:]
    html('<div class="d21-log">' + "<br>".join(lines) + "</div>")


# ============================ หน้า: เริ่มเกม ============================
def page_title():
    html('<h1 style="text-align:center;color:#f2d27a">🎲 DICE 21</h1>')
    html('<p style="text-align:center">แบล็กแจ็ก × ลูกเต๋า × ดันเจี้ยน — เวอร์ชันทดลองเล่น</p>')
    with st.expander("📜 วิธีเล่นแบบย่อ", expanded=True):
        st.markdown("""
- ผลัดกัน **ทอยเต๋าทีละลูก** กับศัตรู ใครแต้มใกล้ **21** กว่าชนะ เกิน 21 = **Bust**
- ต้องทอยอย่างน้อย **2 ลูก** ก่อนจะ **Stand** (หยุด)
- ถ้าเกิน 21 ใช้ **Reroll** ทอยลูกที่แต้มสูงสุดใหม่ได้ (มีจำกัดต่อด่าน)
- ด่านละ **ชนะ 2 ใน 3 รอบ** · ทอยได้ **21 พอดี** = Blackjack ได้เงินเยอะ
- เลข **6 สามครั้ง (666)** ได้เต๋าโบนัส
- คอมโบ (คู่ ตอง เรียง ฯลฯ) ให้ **เงิน** ไว้ซื้อหน้าเต๋าติดรูนที่ร้าน
- จบด่านได้ **เลือกรางวัล** แล้วเข้าร้าน Grubdan
""")
    st.text_input("ชื่อผู้ทดสอบ (ไม่ใส่ก็ได้)", key="tester")
    c1, c2 = st.columns(2)
    if c1.button(width="stretch", label="▶ เริ่มผจญภัย (♥♥♥)", type="primary"):
        new_game("normal")
        st.rerun()
    if c2.button(width="stretch", label="☠ One Run (ตายครั้งเดียว)"):
        new_game("onerun")
        st.rerun()


# ============================ หน้า: ต่อสู้ ============================
def page_battle():
    run, rs = ss.run, ss.rs
    top_bar()
    if ss.get("toss"):
        st.info(ss.toss)
        ss.toss = None
    seat_card(1)
    play_anim()
    show_banner()
    seat_card(0)
    me = rs.side(0)

    if rs.turn == 0 and not rs.finished():
        if me.flex_pending:
            st.warning(f"รูนยืดหยุ่น: ตอนนี้ {me.total()} แต้ม เลือก +1 หรือ −1")
            c1, c2 = st.columns(2)
            c1.button(width="stretch", label="+1", on_click=player_flex, args=(1,), key="fx+")
            c2.button(width="stretch", label="−1", on_click=player_flex, args=(-1,), key="fx-")
        elif me.over:
            st.error(f"เกิน 21 ({me.total()})! ใช้ Reroll ทอยลูกแต้มสูงสุดใหม่ หรือยอมรับ Bust")
            c1, c2 = st.columns(2)
            c1.button(width="stretch", label=f"🔁 Reroll (เหลือ {rs.rerolls[0]})", on_click=player_reroll, key="rr_over")
            c2.button(width="stretch", label="ยอมรับ Bust", on_click=player_stand, key="acc_bust")
        else:
            if me.forced_pending:
                st.warning("รูนบังคับ: ต้องทอยอีก 1 ลูก")
            st.markdown("**เลือกเต๋าที่จะทอย**")
            for k, die in enumerate(me.hand):
                bust = rs.bust_chance(0, die)
                bj = rs.blackjack_faces(0, die)
                c1, c2 = st.columns([3, 2])
                c1.markdown(die_html(die), unsafe_allow_html=True)
                label = f"🎲 ทอย · Bust {int(bust * 100)}%" + (f" · 21: {bj}/6" if bj else "")
                c2.button(width="stretch", label=label, key=f"hit{k}_{len(me.rolled)}", on_click=player_hit, args=(k,),
                          type="primary" if bj else "secondary")
            c1, c2 = st.columns(2)
            c1.button(width="stretch", label=f"🔁 Reroll (เหลือ {rs.rerolls[0]})", on_click=player_reroll,
                      disabled=not rs.can_reroll(0), key="rr")
            c2.button(width="stretch", label=f"✋ Stand ที่ {me.total()}", on_click=player_stand,
                      disabled=not rs.can_stand(0), key="stand")
            if not rs.can_stand(0) and me.hand:
                st.caption("ต้องทอยอย่างน้อย 2 ลูกก่อน Stand")
    elif me.done() and not rs.finished():
        st.caption("รอศัตรู…")
    log_box()


# ============================ หน้า: จบรอบ ============================
def page_round_end():
    run, rs = ss.run, ss.rs
    top_bar()
    seat_card(1)
    play_anim()
    show_banner()
    seat_card(0)
    s = ss.summary
    c = s["combo"]
    title = {"win": "🏆 ชนะรอบ!", "lose": "แพ้รอบ", "tie": "เสมอ · เล่นใหม่"}[s["result"]]
    color = {"win": "#f2d27a", "lose": "#ff6b5e", "tie": "#aaa"}[s["result"]]
    lines = [f"แต้มรวม **{c['total']}** · คอมโบ: **{c['name']}**",
             f"Chips {c['chips']} × Mult {c['mult']:.1f}"]
    if c["factor"] < 1:
        lines.append(f"× {c['factor']:.2f} ({'Bust' if c['bust'] else 'แพ้รอบ'})")
    lines.append(f"คะแนนคอมโบ {c['score']} → **+{c['coins']} G**")
    html(f'<div class="d21-banner" style="color:{color};font-size:1.6rem">{title}</div>')
    st.markdown("  \n".join(lines))
    log_box(6)
    if st.button(width="stretch", label="ต่อไป ▶", type="primary"):
        if s["stage_done"]:
            r = run.end_stage(s["stage_won"])
            ss.stage_result = r
            if r in ("victory", "gameover"):
                ss.phase = "run_end"
            else:
                ss.rewards = run.reward_options(3 if r == "next" else 2)
                ss.phase = "reward"
        else:
            start_round()
        st.rerun()


# ============================ หน้า: รางวัล ============================
def page_reward():
    run = ss.run
    top_bar()
    if ss.stage_result == "next":
        html('<div class="d21-banner" style="color:#f2d27a">ชนะด่าน! +5 G</div>')
        st.caption("ประตูวาร์ปปิดลง… เลือกรางวัล 1 อย่าง แล้วไปเกวียนทองของ Grubdan")
    else:
        html('<div class="d21-banner" style="color:#ff6b5e">แพ้ด่าน · เสียความหวัง 1 ดวง</div>')
        st.caption("ไม่ได้แวะร้าน แต่ยังเลือกรางวัลปลอบใจได้ 1 อย่าง")
    for k, o in enumerate(ss.rewards):
        kind = o["kind"]
        if kind in ("rune_face", "rune_face2"):
            head = "หน้าเต๋ารูน" if kind == "rune_face" else "หน้าเต๋ารูนคู่ (หายาก)"
            pic, desc = tile(o["item"]), E.describe(o["item"]) + " · เลือกหน้าที่จะติดทับได้"
        elif kind == "die":
            head, pic, desc = "เต๋าใหม่ 1 ลูก", die_html(o["item"]), "หน้าสุ่ม มีโอกาสติดรูน เข้าถุงทันที"
        elif kind == "coins":
            head, pic, desc = "ถุงเงิน", f'<span class="d21-total">+{o["amount"]} G</span>', "ไว้ใช้ที่ร้าน"
        else:
            head, pic, desc = "รีโรลเพิ่ม", '<span class="d21-total">🔁 +1</span>', \
                f"รีโรลต่อด่าน +1 (ตอนนี้ {run.rerolls_per_stage})"
        html(f'<div class="d21-card"><span class="d21-name">{head}</span><div>{pic}</div>'
             f'<div style="color:#aaa;font-size:.85rem">{desc}</div></div>')
        if st.button(width="stretch", label="เลือกอันนี้", key=f"rw{k}"):
            if o["type"] == "face":
                ss.forge = {"offer": o, "back": "after_reward", "free": True}
                ss.phase = "forge"
            else:
                run.claim_reward(o)
                st.toast({"die": "ได้เต๋าใหม่!", "coins": f"+{o.get('amount', 0)} G", "reroll": "รีโรล +1"}[o["type"]])
                after_reward()
            st.rerun()


def after_reward():
    if ss.stage_result == "next":
        ss.offers = E.shop_offers(ss.run.rng, ss.run.hand_size)
        ss.phase = "shop"
    else:
        start_stage()


# ============================ หน้า: โรงตีเต๋า ============================
def page_forge():
    run = ss.run
    o = ss.forge["offer"]
    html(f'<div class="d21-card"><span class="d21-name">🔨 โรงตีเต๋า</span><div>{tile(o["item"], "big")}</div>'
         f'<div style="color:#aaa">{E.describe(o["item"])}<br>หน้าเดิมจะหายไปถาวร</div></div>')
    for i, die in enumerate(run.bag):
        html(f"เต๋า {i + 1}: {die_html(die)}")
    di = st.selectbox("เลือกเต๋า", range(len(run.bag)), format_func=lambda i: f"เต๋า {i + 1}")
    fi = st.radio("เลือกหน้าที่จะติดทับ", range(6), horizontal=True,
                  format_func=lambda k: f"{k + 1}) {E.short(run.bag[di][k])}")
    c1, c2 = st.columns(2)
    if c1.button(width="stretch", label="ติดหน้านี้", type="primary"):
        ok = True
        if not ss.forge["free"]:
            ok = run.buy(o)
        if ok:
            run.apply_face(di, fi, o["item"])
            st.toast("ตีหน้าเต๋าสำเร็จ!")
        back = ss.forge["back"]
        ss.forge = None
        if back == "after_reward":
            after_reward()
        else:
            ss.phase = "shop"
        st.rerun()
    if not ss.forge["free"] and c2.button(width="stretch", label="ยกเลิก"):
        ss.forge = None
        ss.phase = "shop"
        st.rerun()


# ============================ หน้า: ร้านค้า ============================
def page_shop():
    run = ss.run
    html('<div class="d21-card" style="border-color:#c9a23a"><span class="d21-name">🐗 เกวียนทองของ Grubdan</span>'
         '<div style="color:#e0c39a">"หน้าเต๋าดีๆ ไม่มีของฟรีหรอกนะ"</div>'
         f'<div class="d21-total">G {run.coins}</div>'
         f'<div style="color:#999;font-size:.85rem">ถือเต๋า {run.hand_size} ลูก · ถุง {len(run.bag)} ลูก · '
         f'รีโรล/ด่าน {run.rerolls_per_stage}</div></div>')
    with st.expander("🎒 ดูเต๋าในถุง"):
        for i, die in enumerate(run.bag):
            html(f"เต๋า {i + 1}: {die_html(die)}")
    for k, o in enumerate(ss.offers):
        if o["type"] == "face":
            kind = "หน้าเต๋าธรรมดา" if not o["item"]["runes"] else f"หน้าเต๋า + รูน {len(o['item']['runes'])} เม็ด"
            pic, desc = tile(o["item"]), E.describe(o["item"])
        elif o["type"] == "die":
            kind, pic, desc = "เต๋า d6 สุ่มหน้า", die_html(o["item"]), "หน้าไม่เรียง 1–6 เข้าถุงทันที"
        else:
            kind, pic, desc = "ถือเต๋าเพิ่ม (Hand Size)", '<span class="d21-total">+1</span>', "หยิบเต๋าขึ้นมือได้อีก 1 ลูก (สูงสุด 6)"
        c1, c2 = st.columns([3, 1])
        c1.markdown(f'<div class="d21-card"><b>{kind}</b><div>{pic}</div>'
                    f'<div style="color:#aaa;font-size:.8rem">{desc}</div></div>', unsafe_allow_html=True)
        label = "ขายแล้ว" if o["sold"] else f"G {o['price']}"
        if c2.button(width="stretch", label=label, key=f"buy{k}", disabled=o["sold"] or run.coins < o["price"]):
            if o["type"] == "face":
                ss.forge = {"offer": o, "back": "shop", "free": False}
                ss.phase = "forge"
            else:
                run.buy(o)
                st.toast("ซื้อแล้ว!")
            st.rerun()
    c1, c2 = st.columns(2)
    if c1.button(width="stretch", label=f"🔄 สุ่มของใหม่ · {E.SHOP_REROLL_PRICE} G", disabled=run.coins < E.SHOP_REROLL_PRICE):
        run.coins -= E.SHOP_REROLL_PRICE
        ss.offers = E.shop_offers(run.rng, run.hand_size)
        st.rerun()
    if c2.button(width="stretch", label="🌀 ประตูวาร์ป ▶", type="primary"):
        start_stage()
        st.rerun()


# ============================ หน้า: จบรัน + ความเห็น ============================
def save_feedback(row):
    new = not os.path.exists(FEEDBACK_FILE)
    with open(FEEDBACK_FILE, "a", newline="", encoding="utf-8-sig") as fp:
        w = csv.DictWriter(fp, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)


def page_run_end():
    run = ss.run
    victory = ss.stage_result == "victory"
    html(f'<div class="d21-banner" style="color:{"#f2d27a" if victory else "#ff6b5e"}">'
         f'{"🏆 ชนะเจ้ามือผี!" if victory else "หมดความหวัง…"}</div>')
    st.write("คุณลุกจากโต๊ะครึ่งตัวได้… ครั้งนี้" if victory else "คุณกลายเป็นอีกคนที่ไม่อยากลุกจากโต๊ะนี้อีก")
    s = run.stats
    st.markdown(f"ไปถึง **{run.stage_label()}** · เงินเหลือ **{run.coins} G** · เต๋าในถุง **{len(run.bag)}** ลูก  \n"
                f"เล่นไป {s['rounds']} รอบ · Blackjack {s['bj']} ครั้ง · Bust {s['bust']} ครั้ง · 666 {s['six']} ครั้ง")
    st.divider()
    st.subheader("📝 ช่วยบอกความรู้สึกหน่อย")
    if ss.feedback_sent:
        st.success("ขอบคุณมาก! ได้รับความเห็นแล้ว")
    else:
        with st.form("fb"):
            fun = st.slider("สนุกแค่ไหน", 1, 5, 3)
            hard = st.select_slider("ความยาก", ["ง่ายไป", "พอดี", "ยากไป"], value="พอดี")
            again = st.radio("อยากเล่นอีกไหม", ["อยาก", "เฉยๆ", "ไม่อยาก"], horizontal=True)
            liked = st.text_area("ชอบอะไร")
            disliked = st.text_area("ไม่ชอบ / งงตรงไหน")
            if st.form_submit_button(width="stretch", label="ส่งความเห็น", type="primary"):
                save_feedback({
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "tester": ss.get("tester", ""), "mode": ss.mode,
                    "result": "win" if victory else "lose", "reached": run.stage_label(),
                    "stages": run.n_stages, "rounds": s["rounds"], "blackjack": s["bj"],
                    "bust": s["bust"], "six": s["six"], "coins": run.coins, "bag": len(run.bag),
                    "minutes": round((time.time() - ss.started_at) / 60, 1),
                    "fun": fun, "difficulty": hard, "again": again, "liked": liked, "disliked": disliked,
                })
                ss.feedback_sent = True
                st.rerun()
    if st.button(width="stretch", label="🔁 เล่นอีกครั้ง"):
        ss.phase = "title"
        st.rerun()


# ============================ แถบข้าง: ผู้ดูแล ============================
with st.sidebar:
    st.markdown("### 🎲 Dice21 Playtest")
    st.caption("เวอร์ชันทดลอง · กฎ v0.4")
    if ss.phase not in ("title", "run_end") and st.button(width="stretch", label="ยอมแพ้ / เริ่มใหม่"):
        ss.phase = "title"
        st.rerun()
    pw = ""
    try:
        pw = st.secrets.get("ADMIN_PASSWORD", "")
    except Exception:
        pw = ""
    with st.expander("ผู้ดูแล"):
        entered = st.text_input("รหัสผ่าน", type="password", key="admin_pw")
        if pw and entered == pw and os.path.exists(FEEDBACK_FILE):
            with open(FEEDBACK_FILE, "rb") as fp:
                st.download_button("ดาวน์โหลด feedback.csv", fp.read(), "feedback.csv", "text/csv")
        elif not pw:
            st.caption("ตั้ง ADMIN_PASSWORD ใน secrets ก่อน ถึงจะดาวน์โหลดผลได้")

# ============================ ตัวสลับหน้า ============================
PAGES = {"title": page_title, "battle": page_battle, "round_end": page_round_end, "reward": page_reward,
         "forge": page_forge, "shop": page_shop, "run_end": page_run_end}
if os.environ.get("D21_DEMO") and ss.phase == "title":   # ใช้ถ่ายภาพหน้าจอตอนทดสอบเท่านั้น
    new_game("normal")
    for _ in range(int(os.environ.get("D21_DEMO"))):
        if ss.phase == "battle" and ss.rs.turn == 0 and ss.rs.can_hit(0):
            player_hit(0)
    ss.anim = None
PAGES[ss.phase]()

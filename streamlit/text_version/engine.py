"""Dice21 — ตัวเกมแบบ Python (พอร์ตจาก Godot v0.4: runes / combos / round_state / ai / shop / run)
ใช้ได้ทั้งกับ Streamlit และรันจำลองแบบไม่มีหน้าจอ
"""
from __future__ import annotations
import math
import random
import copy

LIMIT = 21
MIN_DICE = 2
SIX_BOOST = 0.35

# ============================ รูน ============================
RUNES = {
    # --- บัฟ ---
    "flame":    {"kind": "buff",   "tier": 1, "name": "เปลวไฟ",      "desc": "+4 Mult"},
    "prism":    {"kind": "buff",   "tier": 2, "name": "ปริซึม",       "desc": "Mult ×1.5"},
    "golden":   {"kind": "buff",   "tier": 1, "name": "ทองคำ",       "desc": "+3 Coins"},
    "soft":     {"kind": "buff",   "tier": 1, "name": "นุ่มนวล",      "desc": "ลด 2 แต้มถ้าจะ Bust"},
    "flex":     {"kind": "buff",   "tier": 1, "name": "ยืดหยุ่น",     "desc": "เลือก +1 หรือ −1 แต้ม"},
    "echo":     {"kind": "buff",   "tier": 2, "name": "เสียงสะท้อน",  "desc": "ทำรูนของลูกก่อนหน้าซ้ำ"},
    "twin":     {"kind": "buff",   "tier": 1, "name": "ฝาแฝด",       "desc": "+20 Chips ถ้าเลขซ้ำ"},
    "lucky":    {"kind": "buff",   "tier": 2, "name": "นำโชค",       "desc": "นับเลข 6 สองครั้งสำหรับ 666"},
    "bless":    {"kind": "buff",   "tier": 2, "name": "อวยพร",       "desc": "ปรับแต้ม ±2 ให้ใกล้ 21"},
    "shield":   {"kind": "buff",   "tier": 2, "name": "โล่",         "desc": "กันดีบัฟจากศัตรู 1 ครั้ง"},
    "rally":    {"kind": "buff",   "tier": 2, "name": "ถอยตั้งหลัก",  "desc": "คืนเต๋าแต้มสูงสุดกลับเข้ามือ"},
    # --- ดีบัฟ ---
    "glass":    {"kind": "debuff", "tier": 1, "name": "แก้ว",        "desc": "Mult ×2.5 แต่ 25% แตกเป็นหน้า 0"},
    "volatile": {"kind": "debuff", "tier": 1, "name": "ระเบิด",      "desc": "+8 แต้ม +30 Chips, Bust เสีย 5 Coins"},
    "heavy":    {"kind": "debuff", "tier": 1, "name": "หนัก",        "desc": "+25 Chips แต่ Reroll ไม่ได้"},
    "forced":   {"kind": "debuff", "tier": 1, "name": "บังคับ",      "desc": "ต้องทอยอีก 1 ลูก"},
    "cracked":  {"kind": "debuff", "tier": 1, "name": "ร้าว",        "desc": "แต้มลดครึ่ง"},
    "taxed":    {"kind": "debuff", "tier": 1, "name": "ภาษี",        "desc": "−2 Coins"},
    "devil":    {"kind": "debuff", "tier": 2, "name": "ปีศาจ",       "desc": "666 ที่มีหน้านี้ เต๋าโบนัสไปให้ศัตรู"},
    "hex":      {"kind": "debuff", "tier": 2, "name": "สาป Hex",     "desc": "แต้มหน้านี้ไปบวกให้ศัตรู"},
    "curse":    {"kind": "debuff", "tier": 2, "name": "คำสาป",       "desc": "เต๋าลูกล่าสุดของศัตรู +2"},
    "silence":  {"kind": "debuff", "tier": 2, "name": "เงียบ",       "desc": "ศัตรู Reroll ไม่ได้รอบนี้"},
}
PRICE_PLAIN_FACE = 2
PRICE_BY_TIER = {1: 3, 2: 5}


def rune_pool(kind):
    return [k for k, v in RUNES.items() if v["kind"] == kind]


def random_rune(rng):
    pool = rune_pool("buff") if rng.random() < 0.5 else rune_pool("debuff")
    return rng.choice(pool)


def rune_price(rid):
    return PRICE_BY_TIER[RUNES[rid]["tier"]]


def face_price(face):
    return PRICE_PLAIN_FACE + sum(rune_price(r) for r in face["runes"])


def has(face, rid):
    return rid in face["runes"]


def plain_d6():
    return [{"v": v, "runes": []} for v in range(1, 7)]


def describe(face):
    if not face["runes"]:
        return f"หน้า {face['v']} (ธรรมดา)"
    parts = [f"{RUNES[r]['name']}: {RUNES[r]['desc']}" for r in face["runes"]]
    return f"หน้า {face['v']} · " + " · ".join(parts)


def short(face):
    if not face["runes"]:
        return str(face["v"])
    return f"{face['v']}·" + "/".join(r[:3].upper() for r in face["runes"])


# ============================ คอมโบ ============================
COMBOS = [
    {"id": "four", "name": "โฟร์", "chips": 80, "mult": 2},
    {"id": "fullhouse", "name": "ฟูลเฮาส์", "chips": 70, "mult": 2},
    {"id": "straight4", "name": "เรียง 4", "chips": 60, "mult": 1},
    {"id": "trips", "name": "ตอง", "chips": 40, "mult": 1},
    {"id": "straight3", "name": "เรียง 3", "chips": 30, "mult": 0},
    {"id": "twopair", "name": "2 คู่", "chips": 25, "mult": 0},
    {"id": "pair", "name": "คู่", "chips": 10, "mult": 0},
]
NO_COMBO = {"id": "none", "name": "-", "chips": 0, "mult": 0}


def best_combo(vals):
    if not vals:
        return NO_COMBO
    cnt = {}
    for v in vals:
        cnt[v] = cnt.get(v, 0) + 1
    counts = sorted(cnt.values(), reverse=True)
    s = set(vals)

    def run(n):
        return any(all((v + k) in s for k in range(n)) for v in s)

    found = set()
    if counts[0] >= 4: found.add("four")
    if counts[0] >= 3 and len(counts) > 1 and counts[1] >= 2: found.add("fullhouse")
    if run(4): found.add("straight4")
    if counts[0] >= 3: found.add("trips")
    if run(3): found.add("straight3")
    if len(counts) > 1 and counts[0] >= 2 and counts[1] >= 2: found.add("twopair")
    if counts[0] >= 2: found.add("pair")
    for row in COMBOS:
        if row["id"] in found:
            return row
    return NO_COMBO


# ============================ หนึ่งรอบ ============================
class Seat:
    def __init__(self, name, hand):
        self.name = name
        self.hand = hand          # รายการเต๋า (อ้างอิงเต๋าในถุง)
        self.rolled = []          # [{die, idx, face, val, hex}]
        self.bonus = 0
        self.stood = False
        self.bust = False
        self.over = False
        self.flex_pending = False
        self.forced_pending = False
        self.shield = False
        self.silenced = False
        self.soft_used = 0
        self.six_count = 0
        self.six_done = False
        self.six_boost = False
        self.stand_at = 17
        self.max_risk = 0.34

    def total(self):
        return self.bonus + sum(r["val"] for r in self.rolled if not r["hex"])

    def done(self):
        return self.stood or self.bust or (not self.hand and not self.over and not self.flex_pending)


class RoundState:
    def __init__(self, p_hand, e_hand, first, rerolls, rng):
        self.rng = rng
        self.rerolls = rerolls
        self.sides = [Seat("คุณ", p_hand), Seat("ศัตรู", e_hand)]
        self.first = first
        self.turn = first
        self.log = []
        self.bust_order = []
        self.pending_bonus_next = {0: 0, 1: 0}
        self.events = []   # เหตุการณ์ล่าสุดไว้ให้หน้าจอแสดง

    def side(self, i):
        return self.sides[i]

    @staticmethod
    def other(i):
        return 1 - i

    def finished(self):
        return self.sides[0].done() and self.sides[1].done()

    def waiting_choice(self, i):
        s = self.sides[i]
        return s.over or s.flex_pending

    # ---------- คำถาม ----------
    def can_stand(self, i):
        s = self.sides[i]
        if s.done() or s.over or s.flex_pending:
            return False
        if not s.hand:
            return True
        if s.forced_pending:
            return False
        return len(s.rolled) >= MIN_DICE

    def can_hit(self, i):
        s = self.sides[i]
        return not s.done() and not s.over and not s.flex_pending and bool(s.hand)

    def can_reroll(self, i):
        s = self.sides[i]
        if s.done() or s.flex_pending or s.silenced or self.rerolls[i] <= 0:
            return False
        return self.rerollable_index(i) >= 0

    def rerollable_index(self, i):
        s = self.sides[i]
        best, best_v = -1, -999
        for k, r in enumerate(s.rolled):
            if r["hex"] or has(r["face"], "heavy"):
                continue
            if r["val"] > best_v:
                best_v, best = r["val"], k
        return best

    def bust_chance(self, i, die):
        t = self.sides[i].total()
        n = sum(1 for f in die if not has(f, "hex") and t + self.value_of(f) > LIMIT)
        return n / 6.0

    def blackjack_faces(self, i, die):
        t = self.sides[i].total()
        n = 0
        for f in die:
            if has(f, "hex"):
                continue
            v = self.value_of(f)
            if t + v == LIMIT or (has(f, "flex") and abs(t + v - LIMIT) == 1):
                n += 1
        return n

    # ---------- การกระทำ ----------
    def hit(self, i, hand_index):
        s = self.sides[i]
        die = s.hand.pop(hand_index)
        s.forced_pending = False
        ev = self._roll(i, die)
        if not self.waiting_choice(i):
            self._advance()
        return ev

    def reroll(self, i, rolled_index=-1):
        s = self.sides[i]
        if rolled_index < 0:
            rolled_index = self.rerollable_index(i)
        item = s.rolled.pop(rolled_index)
        self.rerolls[i] -= 1
        s.over = False
        ev = self._roll(i, item["die"])
        ev["reroll"] = True
        if not self.waiting_choice(i):
            self._advance()
        return ev

    def accept_bust(self, i):
        s = self.sides[i]
        s.over = False
        s.bust = True
        self.bust_order.append(i)
        self._log(f"💥 {s.name} Bust! ({s.total()})")
        self._advance()

    def resolve_flex(self, i, delta):
        s = self.sides[i]
        s.flex_pending = False
        s.bonus += delta
        self._log(f"{s.name} เลือก Flex {delta:+d}")
        self._check_over(i)
        if not self.waiting_choice(i):
            self._advance()

    def stand(self, i):
        self.sides[i].stood = True
        self._log(f"✋ {self.sides[i].name} Stand ที่ {self.sides[i].total()}")
        self._advance()

    # ---------- ผล ----------
    def result(self):
        p, e = self.sides
        if p.bust and e.bust:
            return "lose" if self.bust_order[0] == 0 else "win"
        if p.bust:
            return "lose"
        if e.bust:
            return "win"
        if p.total() > e.total():
            return "win"
        if p.total() < e.total():
            return "lose"
        return "tie"

    def combo(self, i, outcome):
        s = self.sides[i]
        items = [r for r in s.rolled if not r["hex"]]
        if s.bust and items:
            items = items[:-1]
        vals = [r["face"]["v"] for r in items]
        total = s.bonus + sum(r["val"] for r in items)
        if s.bust:
            total = sum(r["val"] for r in items)
        c = best_combo(vals)
        chips = total + c["chips"]
        mult = 1.0 + c["mult"]
        coins_flat = 0
        seen = set()
        prev = []
        for r in items:
            runes = list(r["face"]["runes"])
            if "echo" in runes:
                runes += [p for p in prev if p != "echo"]
            for rn in runes:
                if rn == "flame": mult += 4.0
                elif rn == "prism": mult *= 1.5
                elif rn == "glass": mult *= 2.5
                elif rn == "golden": coins_flat += 3
                elif rn == "taxed": coins_flat -= 2
                elif rn == "heavy": chips += 25
                elif rn == "volatile":
                    chips += 30
                    if s.bust:
                        coins_flat -= 5
                elif rn == "twin":
                    if r["face"]["v"] in seen:
                        chips += 20
            seen.add(r["face"]["v"])
            prev = r["face"]["runes"]
        bj = (not s.bust) and s.total() == LIMIT
        name = c["name"]
        if bj:
            chips += 50
            name = "BLACKJACK + " + name if name != "-" else "BLACKJACK"
        score = chips * mult
        if bj:
            score *= 2.0
        factor = 1.0
        if s.bust:
            factor = 0.25
        elif outcome == "lose":
            factor = 0.5
        score *= factor
        coins = int(math.floor(score / 10.0)) + coins_flat
        return {"name": name, "total": s.total(), "chips": chips, "mult": mult, "factor": factor,
                "score": int(round(score)), "coins": coins, "bj": bj, "bust": s.bust}

    def glass_breaks(self, i, luck=0):
        p = min(max(0.25 - 0.05 * luck, 0.0), 1.0)
        return [(r["die"], r["idx"]) for r in self.sides[i].rolled
                if has(r["face"], "glass") and self.rng.random() < p]

    # ---------- ภายใน ----------
    @staticmethod
    def value_of(f):
        v = f["v"]
        if has(f, "volatile"):
            v += 8
        if has(f, "cracked"):
            v = int(v / 2)
        return v

    def _roll(self, i, die):
        s = self.sides[i]
        o = self.sides[self.other(i)]
        idx = self.rng.randrange(len(die))
        if s.six_boost and die[idx]["v"] != 6:
            sixes = [k for k, f in enumerate(die) if f["v"] == 6]
            if sixes and self.rng.random() < SIX_BOOST:
                idx = self.rng.choice(sixes)
        face = copy.deepcopy(die[idx])
        item = {"die": die, "idx": idx, "face": face, "val": self.value_of(face), "hex": False}
        s.rolled.append(item)
        ev = {"side": i, "face": face, "val": item["val"], "msgs": [], "six": "", "die": die}
        self._log(f"🎲 {s.name} ทอยได้ {short(face)}")
        runes = list(face["runes"])
        if "echo" in runes and len(s.rolled) >= 2:
            runes += [p for p in s.rolled[-2]["face"]["runes"] if p != "echo"]
        for rn in runes:
            if rn == "hex":
                item["hex"] = True
                if o.shield:
                    o.shield = False
                    ev["msgs"].append(f"Hex ถูกโล่ของ{o.name}กันไว้")
                else:
                    o.bonus += item["val"]
                    ev["msgs"].append(f"HEX! +{item['val']} ไปที่{o.name}")
                    self._check_hard_bust(self.other(i))
            elif rn == "curse":
                if o.shield:
                    o.shield = False
                    ev["msgs"].append("คำสาปถูกโล่กันไว้")
                elif o.rolled:
                    o.bonus += 2
                    ev["msgs"].append(f"คำสาป! เต๋าล่าสุดของ{o.name} +2")
                    self._check_hard_bust(self.other(i))
            elif rn == "silence":
                if o.shield:
                    o.shield = False
                else:
                    o.silenced = True
                    ev["msgs"].append(f"{o.name} ถูกทำให้เงียบ Reroll ไม่ได้")
            elif rn == "shield":
                s.shield = True
                ev["msgs"].append(f"{s.name} ได้โล่")
            elif rn == "bless":
                d = 2 if s.total() + 2 <= LIMIT else -2
                s.bonus += d
                ev["msgs"].append(f"อวยพร {d:+d}")
            elif rn == "rally":
                best = -1
                for k in range(len(s.rolled) - 1):
                    if not s.rolled[k]["hex"] and (best < 0 or s.rolled[k]["val"] > s.rolled[best]["val"]):
                        best = k
                if best >= 0:
                    back = s.rolled.pop(best)
                    s.hand.append(back["die"])
                    ev["msgs"].append(f"ถอยตั้งหลัก คืนเต๋า {back['val']} กลับมือ")
            elif rn == "forced":
                s.forced_pending = True
                ev["msgs"].append("บังคับทอยอีก 1 ลูก")
            elif rn == "flex":
                s.flex_pending = True
        if not item["hex"] and face["v"] == 6:
            s.six_count += 2 if has(face, "lucky") else 1
            if s.six_count >= 3 and not s.six_done:
                s.six_done = True
                devil = any(r["face"]["v"] == 6 and has(r["face"], "devil") for r in s.rolled)
                if devil:
                    ev["six"] = "devil"
                    if o.done():
                        self.pending_bonus_next[self.other(i)] += 1
                    else:
                        o.hand.append(plain_d6())
                    ev["msgs"].append(f"😈 666 ปีศาจ! {o.name} ได้เต๋าโบนัส")
                else:
                    ev["six"] = "buff"
                    s.six_boost = True
                    s.hand.append(plain_d6())
                    ev["msgs"].append("✨ 666! ได้เต๋าโบนัส + โอกาสออก 6 สูงขึ้น")
        if not s.flex_pending:
            self._check_over(i)
        for m in ev["msgs"]:
            self._log(m)
        self.events.append(ev)
        return ev

    def _check_over(self, i):
        s = self.sides[i]
        soft = sum(1 for r in s.rolled if has(r["face"], "soft"))
        while s.total() > LIMIT and s.soft_used < soft:
            s.soft_used += 1
            s.bonus -= 2
            self._log("นุ่มนวล −2")
        if s.total() > LIMIT:
            if self.can_reroll(i):
                s.over = True
            else:
                s.bust = True
                self.bust_order.append(i)
                self._log(f"💥 {s.name} Bust! ({s.total()})")

    def _check_hard_bust(self, i):
        s = self.sides[i]
        if s.bust:
            return
        if s.total() > LIMIT:
            s.bust = True
            s.over = False
            self.bust_order.append(i)
            self._log(f"💥 {s.name} ถูกดันจน Bust! ({s.total()})")

    def _advance(self):
        if self.finished():
            return
        o = self.other(self.turn)
        if not self.sides[o].done():
            self.turn = o
        elif self.sides[self.turn].done():
            self.turn = o

    def _log(self, t):
        self.log.append(t)


# ============================ AI ศัตรู ============================
def ai_decide(rs: RoundState, i: int) -> dict:
    s = rs.side(i)
    o = rs.side(rs.other(i))
    if s.flex_pending:
        return {"action": "flex", "delta": 1 if s.total() + 1 <= LIMIT else -1}
    if s.over:
        if rs.can_reroll(i):
            return {"action": "reroll", "index": rs.rerollable_index(i)}
        return {"action": "bust"}
    if not s.hand:
        return {"action": "stand"}
    best, best_p = 0, 2.0
    for k, d in enumerate(s.hand):
        p = rs.bust_chance(i, d)
        if p < best_p:
            best_p, best = p, k
    if not rs.can_stand(i):
        return {"action": "hit", "index": best}
    if o.bust:
        return {"action": "hit", "index": best} if best_p == 0.0 else {"action": "stand"}
    if o.done():
        return {"action": "stand"} if s.total() > o.total() else {"action": "hit", "index": best}
    if s.total() >= s.stand_at or best_p > s.max_risk:
        return {"action": "stand"}
    return {"action": "hit", "index": best}


def apply_action(rs, i, d):
    a = d["action"]
    if a == "hit":
        return rs.hit(i, d["index"])
    if a == "reroll":
        return rs.reroll(i, d.get("index", -1))
    if a == "stand":
        rs.stand(i)
    elif a == "bust":
        rs.accept_bust(i)
    elif a == "flex":
        rs.resolve_flex(i, d["delta"])
    return None


# ============================ ร้านค้า ============================
SHOP_ONE_RUNE = 0.25
SHOP_TWO_RUNES = 0.05
SHOP_DIE_RUNE_CHANCE = 0.04
SHOP_DIE_RUNE_MARKUP = 1.5
HAND_PRICE = 10
SHOP_REROLL_PRICE = 1
FACE_SLOTS = 4


def shop_face(rng):
    f = {"v": rng.randint(1, 6), "runes": []}
    r = rng.random()
    n = 2 if r < SHOP_TWO_RUNES else (1 if r < SHOP_TWO_RUNES + SHOP_ONE_RUNE else 0)
    while len(f["runes"]) < n:
        rid = random_rune(rng)
        if rid not in f["runes"]:
            f["runes"].append(rid)
    return f


def random_die(rng, rune_chance=SHOP_DIE_RUNE_CHANCE):
    d = []
    for _ in range(6):
        f = {"v": rng.randint(1, 6), "runes": []}
        if rng.random() < rune_chance:
            f["runes"].append(random_rune(rng))
        d.append(f)
    return d


def die_price(d):
    extra = sum(rune_price(r) for f in d for r in f["runes"])
    return 6 * PRICE_PLAIN_FACE + int(math.ceil(extra * SHOP_DIE_RUNE_MARKUP))


def shop_offers(rng, hand_size):
    out = []
    for _ in range(FACE_SLOTS):
        f = shop_face(rng)
        out.append({"type": "face", "item": f, "price": face_price(f), "sold": False})
    d = random_die(rng)
    out.append({"type": "die", "item": d, "price": die_price(d), "sold": False})
    if hand_size < 6:
        out.append({"type": "hand", "item": None, "price": HAND_PRICE, "sold": False})
    return out


# ============================ ทั้งรัน ============================
ENEMIES = [
    ("โครงกระดูกยาม", "💀"), ("หนูยักษ์นักเสี่ยง", "🐀"), ("ก๊อบลินนักพนัน", "👺"),
    ("แม่มดไพ่ตาย", "🧙‍♀️"), ("คนแคระขี้โกง", "🧔"), ("อัศวินไร้หัว", "🛡️"),
    ("เมือกทองคำ", "🟡"), ("ปิศาจลูกเต๋า", "👿"), ("นักบวชเงามืด", "🕯️"),
]
BOSS = ("เจ้ามือผี", "👻")

REWARD_POOL = [("rune_face", 4), ("rune_face2", 1), ("die", 3), ("coins", 2), ("reroll", 1)]
REWARD_DIE_RUNE_CHANCE = 0.25
REWARD_COINS = 8
MAX_REROLLS = 5


class Run:
    def __init__(self, mode="normal", seed=None):
        self.rng = random.Random(seed)
        self.mode = mode
        self.lives = 3 if mode == "normal" else 1
        self.bag = [plain_d6() for _ in range(4)]
        self.hand_size = 4
        self.rerolls_per_stage = 2
        self.luck = 0
        self.coins = 0
        self.stage = 0
        self.n_stages = self.rng.randint(4, 9)
        self.enemy = {}
        self.wins = self.losses = 0
        self.starter = 0
        self.reroll_pool = {0: 2, 1: 1}
        self.bonus_next = {0: 0, 1: 0}
        self.round_no = 0
        self.history = []
        self.stats = {"rounds": 0, "bj": 0, "bust": 0, "six": 0}

    def is_boss(self):
        return self.stage == self.n_stages

    def stage_label(self):
        return "บอส" if self.is_boss() else f"ด่าน {self.stage + 1}/{self.n_stages}"

    def start_stage(self):
        name, icon = BOSS if self.is_boss() else ENEMIES[self.stage % len(ENEMIES)]
        ebag = [plain_d6() for _ in range(4)]
        upgrades = self.stage + (3 if self.is_boss() else 0)
        ehand = 4
        for _ in range(upgrades):
            r = self.rng.random()
            if r < 0.35:
                ebag.append(random_die(self.rng))
            elif r < 0.85:
                d = self.rng.choice(ebag)
                d[self.rng.randrange(6)] = {"v": self.rng.randint(1, 6), "runes": [random_rune(self.rng)]}
            else:
                ehand = min(ehand + 1, 6)
        ehand = max(ehand, min(len(ebag), 4 + int(self.stage / 3)))
        self.enemy = {"name": name, "icon": icon, "bag": ebag, "hand_size": ehand,
                      "stand_at": 17 + (1 if self.is_boss() else 0), "max_risk": 0.34}
        self.wins = self.losses = self.round_no = 0
        self.reroll_pool = {0: self.rerolls_per_stage, 1: 1 + int(self.stage / 3)}
        self.bonus_next = {0: 0, 1: 0}
        self.starter = 0 if self.rng.random() < 0.5 else 1
        return self.starter

    def _draw(self, src, n):
        idx = list(range(len(src)))
        self.rng.shuffle(idx)
        return [src[k] for k in idx[:min(n, len(src))]]

    def new_round(self):
        self.round_no += 1
        ph = self._draw(self.bag, self.hand_size) + [plain_d6() for _ in range(self.bonus_next[0])]
        eh = self._draw(self.enemy["bag"], self.enemy["hand_size"]) + [plain_d6() for _ in range(self.bonus_next[1])]
        self.bonus_next = {0: 0, 1: 0}
        rs = RoundState(ph, eh, self.starter, self.reroll_pool, self.rng)
        e = rs.side(1)
        e.name = self.enemy["name"]
        e.stand_at = self.enemy["stand_at"]
        e.max_risk = self.enemy["max_risk"]
        return rs

    def end_round(self, rs):
        res = rs.result()
        pc = rs.combo(0, res)
        self.coins = max(0, self.coins + pc["coins"])
        for die, idx in rs.glass_breaks(0, self.luck):
            die[idx] = {"v": 0, "runes": []}
        for die, idx in rs.glass_breaks(1, 0):
            die[idx] = {"v": 0, "runes": []}
        self.bonus_next = dict(rs.pending_bonus_next)
        if res == "win":
            self.wins += 1
        elif res == "lose":
            self.losses += 1
        if res != "tie":
            self.starter = 1 - self.starter
        self.stats["rounds"] += 1
        self.stats["bj"] += 1 if pc["bj"] else 0
        self.stats["bust"] += 1 if rs.side(0).bust else 0
        self.stats["six"] += 1 if rs.side(0).six_done else 0
        done = self.wins >= 2 or self.losses >= 2
        summary = {"result": res, "combo": pc, "p_total": rs.side(0).total(), "e_total": rs.side(1).total(),
                   "p_bust": rs.side(0).bust, "e_bust": rs.side(1).bust,
                   "stage_done": done, "stage_won": self.wins >= 2}
        self.history.append(summary)
        return summary

    def end_stage(self, won):
        if won:
            self.coins += 5
            if self.is_boss():
                return "victory"
            self.stage += 1
            return "next"
        self.lives -= 1
        if self.is_boss() or self.lives <= 0:
            return "gameover"
        self.stage += 1
        return "next_no_shop"

    def buy(self, offer):
        if offer["sold"] or self.coins < offer["price"]:
            return False
        if offer["type"] == "hand" and self.hand_size >= 6:
            return False
        self.coins -= offer["price"]
        offer["sold"] = True
        if offer["type"] == "die":
            self.bag.append(offer["item"])
        elif offer["type"] == "hand":
            self.hand_size += 1
        return True

    def apply_face(self, die_index, face_index, face):
        self.bag[die_index][face_index] = copy.deepcopy(face)

    # ---------- รางวัลหลังจบด่าน ----------
    def _reward_face(self, n):
        f = {"v": self.rng.randint(1, 6), "runes": []}
        while len(f["runes"]) < n:
            rid = random_rune(self.rng)
            if rid not in f["runes"]:
                f["runes"].append(rid)
        return f

    def _make_reward(self, t):
        if t == "rune_face":
            return {"type": "face", "kind": t, "item": self._reward_face(1), "price": 0, "sold": False}
        if t == "rune_face2":
            return {"type": "face", "kind": t, "item": self._reward_face(2), "price": 0, "sold": False}
        if t == "die":
            return {"type": "die", "kind": t, "item": random_die(self.rng, REWARD_DIE_RUNE_CHANCE), "price": 0, "sold": False}
        if t == "coins":
            return {"type": "coins", "kind": t, "amount": REWARD_COINS}
        return {"type": "reroll", "kind": t}

    def reward_options(self, n):
        pool = [e for e in REWARD_POOL if not (e[0] == "reroll" and self.rerolls_per_stage >= MAX_REROLLS)]
        picked = []
        while len(picked) < n and pool:
            t = self.rng.choices(pool, weights=[w for _, w in pool])[0]
            picked.append(t[0])
            pool.remove(t)
        if not any(t in ("rune_face", "rune_face2", "die") for t in picked) and picked:
            picked[-1] = "rune_face"
        return [self._make_reward(t) for t in picked]

    def claim_reward(self, r):
        if r["type"] == "die":
            self.bag.append(r["item"])
        elif r["type"] == "coins":
            self.coins += r["amount"]
        elif r["type"] == "reroll":
            self.rerolls_per_stage = min(self.rerolls_per_stage + 1, MAX_REROLLS)


# ============================ จำลองทั้งรัน (ไว้เช็คความสมดุล) ============================
def simulate(n=500, mode="normal", seed=1):
    rng = random.Random(seed)
    clears = 0
    for k in range(n):
        run = Run(mode, rng.random())
        while True:
            run.start_stage()
            while True:
                rs = run.new_round()
                guard = 0
                while not rs.finished() and guard < 200:
                    guard += 1
                    apply_action(rs, rs.turn, ai_decide(rs, rs.turn))
                s = run.end_round(rs)
                if s["stage_done"]:
                    break
            r = run.end_stage(s["stage_won"])
            if r in ("victory", "gameover"):
                clears += r == "victory"
                break
            opts = run.reward_options(3 if r == "next" else 2)
            o = opts[0]
            if o["type"] == "face":
                run.apply_face(0, 0, o["item"])
            else:
                run.claim_reward(o)
    return clears / n


if __name__ == "__main__":
    print("clear normal", simulate(400, "normal"))
    print("clear onerun", simulate(400, "onerun"))

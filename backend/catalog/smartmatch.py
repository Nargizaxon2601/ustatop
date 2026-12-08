"""
SmartMatch — ustalarni mijoz uchun ball bo'yicha saralash.

Asosiy formula (Muvozanatli rejim):

    Ball = 0.35*R + 0.25*Y + 0.20*B + 0.10*T + 0.10*V

Har bir mezon 0 dan 1 gacha normallashtiriladi:
    R — reyting:        R = reyting / 5   (yangi usta uchun R = 0.8)
    Y — yaqinlik:       Y = 1 - km / 10   (10 km dan uzoq bo'lsa 0)
    B — bo'shlik:       B = 1 (hozir bo'sh) yoki 0.3 (band)
    T — tajriba:        T = yil / 15       (15 yildan ko'p bo'lsa 1)
    V — faollik:        V = 1 - javob_daqiqasi / 30
    N — narx (Arzon):   N = eng_arzon_narx / ustaning_narxi

Cold start: "Yangi usta" (dastlabki 5 buyurtma) ballga +0.05 bonus oladi,
va har 10 ta natijadan kamida bittasi yangi usta bo'ladi.

Bu fayl bazaga bog'liq emas: oddiy sonlar bilan ishlaydi, shuning uchun
testlash va himoyada tushuntirish oson.
"""
from dataclasses import dataclass

# Rejimlar va ularning og'irliklari (har birining yig'indisi = 1.0)
MODES = {
    "bal": {"R": 0.35, "Y": 0.25, "B": 0.20, "T": 0.10, "V": 0.10},   # Muvozanatli
    "fast": {"Y": 0.35, "V": 0.30, "B": 0.20, "R": 0.15},             # Eng tez
    "cheap": {"N": 0.40, "R": 0.25, "Y": 0.20, "B": 0.15},            # Arzon
    "best": {"R": 0.50, "T": 0.25, "B": 0.15, "Y": 0.10},             # Eng yaxshi
}
MODE_NAMES = {"bal": "Muvozanatli", "fast": "Eng tez", "cheap": "Arzon", "best": "Eng yaxshi"}

NEW_MASTER_RATING = 0.8   # yangi usta uchun R qiymati
NEW_MASTER_BONUS = 0.05   # yangi usta uchun bonus
MAX_DISTANCE_KM = 10      # shundan uzoqda Y = 0
BUSY_AVAILABILITY = 0.3   # band ustaning B qiymati
MAX_EXPERIENCE_YEARS = 15
MAX_RESPONSE_MIN = 30
NEW_MASTER_EVERY = 10     # har 10 o'rinda kamida 1 yangi usta


@dataclass
class Candidate:
    """SmartMatch uchun usta haqidagi kerakli ma'lumotlar."""

    id: int
    rating: float          # 1..5 (baho bo'lmasa 0)
    distance_km: float
    is_available: bool
    experience_years: int
    avg_response_min: int
    price_from: int
    is_new: bool = False


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def criteria(c: Candidate, min_price: int) -> dict:
    """Ustaning har bir mezon bo'yicha 0..1 qiymatlari."""
    return {
        "R": NEW_MASTER_RATING if c.is_new else clamp(c.rating / 5),
        "Y": clamp(1 - c.distance_km / MAX_DISTANCE_KM),
        "B": 1.0 if c.is_available else BUSY_AVAILABILITY,
        "T": clamp(c.experience_years / MAX_EXPERIENCE_YEARS),
        "V": clamp(1 - c.avg_response_min / MAX_RESPONSE_MIN),
        "N": clamp(min_price / c.price_from) if c.price_from else 1.0,
    }


def score(crit: dict, mode: str = "bal", is_new: bool = False) -> float:
    """Mezonlar va rejim bo'yicha yakuniy ball (0..1)."""
    weights = MODES.get(mode, MODES["bal"])
    total = sum(w * crit[key] for key, w in weights.items())
    if is_new:
        total += NEW_MASTER_BONUS
    return round(clamp(total), 4)


def rank(candidates, mode: str = "bal"):
    """
    Ustalarni ball bo'yicha kamayish tartibida saralaydi.

    Qaytaradi: [(candidate, criteria, {rejim: ball}), ...]
    """
    if not candidates:
        return []
    min_price = min(c.price_from for c in candidates if c.price_from) if any(c.price_from for c in candidates) else 0

    rows = []
    for c in candidates:
        crit = criteria(c, min_price)
        scores = {m: score(crit, m, c.is_new) for m in MODES}
        rows.append((c, crit, scores))

    rows.sort(key=lambda row: row[2].get(mode, row[2]["bal"]), reverse=True)
    return _ensure_new_masters(rows)


def _ensure_new_masters(rows):
    """
    Cold start qoidasi: har 10 ta o'rinning ichida kamida bitta yangi usta bo'lsin.
    Agar blokda yangi usta bo'lmasa, keyingi eng yaxshi yangi usta
    shu blokning oxirgi o'rniga ko'chiriladi.
    """
    rows = list(rows)
    for start in range(0, len(rows), NEW_MASTER_EVERY):
        block = rows[start:start + NEW_MASTER_EVERY]
        if len(block) < NEW_MASTER_EVERY or any(r[0].is_new for r in block):
            continue
        later = next((i for i in range(start + NEW_MASTER_EVERY, len(rows)) if rows[i][0].is_new), None)
        if later is None:
            break
        rows.insert(start + NEW_MASTER_EVERY - 1, rows.pop(later))
    return rows

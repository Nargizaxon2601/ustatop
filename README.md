# UstaTop

> **Buyumingizga ikkinchi hayot bering.**
> Ta'mirlashning aqlli ekotizimi.

UstaTop — mijozlarni ishonchli ta'mirlash ustalari bilan bog'laydigan aqlli marketplace. Mijoz muammosini yozadi, **SmartMatch** esa reyting, masofa, bandlik va narx bo'yicha eng mos ustani tavsiya qiladi. Buyurtma holatini real vaqtda kuzatish mumkin.

## Rollar
- **Mijoz** — usta qidiradi, buyurtma beradi, holatni kuzatadi, baho qo'yadi.
- **Usta** — buyurtmalarni qabul qiladi, profil va reytingini yuritadi.
- **Admin** — foydalanuvchilar, kategoriyalar va nizolarni boshqaradi.

## MVP imkoniyatlari
- Ro'yxatdan o'tish va rollar
- Xizmatlar katalogi, kategoriyalar, qidiruv va filtrlar
- Buyurtma berish va holatini kuzatish (Yangi → Qabul qilindi → Yo'lda → Bajarilmoqda → Tugadi → Tasdiqlandi)
- Reyting va sharhlar
- SmartMatch: `Ball = 0.35·Reyting + 0.25·Yaqinlik + 0.20·Bo'shlik + 0.10·Tajriba + 0.10·Faollik`
- Yangi ustalar uchun "cold start" yordami, oddiy SOS rejimi, Telegram bildirishnomalari
- Yorug'/qorong'i rejim, shrift o'lchami (A− / A+), UZ / EN / RU tillari

## Texnologiyalar
- Frontend: oddiy HTML, CSS, JavaScript (React'siz)
- Backend: Python, Django 5.2, JSON API
- Ma'lumotlar bazasi: PostgreSQL (lokal ishlash uchun SQLite avtomatik)
- Keyinchalik: xarita, Telegram bot, AI imkoniyatlari

## Loyiha tuzilmasi
```
index.html                — sayt sahifasi
css/style.css             — uslublar
js/app.js                 — interfeys, tarjimalar, API bilan ishlash
js/demo-server.js         — backendsiz demo rejim (brauzer ichidagi API nusxasi)
backend/
  manage.py
  config/                 — sozlamalar, URL'lar, API yordamchilari
  accounts/               — foydalanuvchi va rollar (mijoz, usta, admin), login
  catalog/                — kategoriyalar, usta profillari, SmartMatch
    smartmatch.py         — SmartMatch formulasi (bazaga bog'liq emas)
    districts.py          — Toshkent tumanlari va masofa hisobi
  orders/                 — buyurtmalar, holatlar, baholar, shikoyatlar
    workflow.py           — buyurtma holatlari mashinasi (state machine)
```

## Ishga tushirish (backend bilan)
Python 3.11+ kerak.

```bash
cd backend
python -m venv .venv
# Windows:  .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo        # demo ma'lumotlar
python manage.py runserver
```

Brauzerda oching: **http://127.0.0.1:8000** (sayt) va **http://127.0.0.1:8000/admin/** (Django admin).

### Demo akkauntlar (parol: `demo12345`)
| Login | Rol | Nima ko'rsatadi |
|---|---|---|
| `mijoz` | Mijoz | Usta qidirish, buyurtma, holatni kuzatish, baho |
| `usta` | Usta | Yangi so'rovlarni qabul qilish, holatni o'zgartirish |
| `admin` | Admin | Statistika, ustalarni tasdiqlash, nizolar, Django admin |

Saytda yuqoridagi **Kirish** tugmasi orqali bitta bosish bilan kirish mumkin.

### Testlar
```bash
cd backend
python manage.py test
```
31 ta test: SmartMatch formulasi va rejimlari, cold start, buyurtma holatlari, ruxsatlar, telefon raqamini yashirish, baho qoidalari, avto-tasdiq, ro'yxatdan o'tish.

### PostgreSQL bilan ishlatish
```bash
pip install "psycopg[binary]"
# muhit o'zgaruvchilari (Windows'da: set POSTGRES_DB=ustatop)
export POSTGRES_DB=ustatop POSTGRES_USER=postgres POSTGRES_PASSWORD=parol
python manage.py migrate && python manage.py seed_demo
```
`POSTGRES_DB` berilmasa, SQLite (`backend/db.sqlite3`) ishlatiladi.

### Backendsiz: demo rejim (GitHub Pages)
Sayt GitHub Pages'da yoki `index.html` to'g'ridan-to'g'ri ochilganda Django server bo'lmaydi. Shunda `js/demo-server.js` ishga tushadi: u Django API'ning brauzer ichidagi nusxasi.
- Ro'yxatdan o'tish va kirish (mijoz yoki usta), demo akkauntlar `mijoz`, `usta`, `admin` (parol `demo12345`)
- Buyurtma berish, holatlar, telefonni qabul qilingandan keyin ochish, baho, SOS, admin tasdiqlashi: hammasi backenddagi qoidalar bilan bir xil
- Ma'lumotlar faqat shu brauzerning xotirasida (localStorage) saqlanadi va boshqa qurilmada ko'rinmaydi. Akkaunt oynasidagi "Demo ma'lumotlarni tozalash" tugmasi boshlang'ich holatga qaytaradi

Bu faqat namoyish uchun. Haqiqiy foydalanuvchilar uchun Django backend hostingga (masalan, Render yoki PythonAnywhere) joylanadi.

## Asosiy qoidalar (backendda)
- **SmartMatch:** `Ball = 0.35R + 0.25Y + 0.20B + 0.10T + 0.10V`, har bir mezon 0–1 oralig'ida, `Y = 1 − km/10`. Rejimlar: Muvozanatli, Eng tez, Arzon (narx og'irligi 0.40), Eng yaxshi. Kod: `backend/catalog/smartmatch.py`.
- **Cold start:** dastlabki 5 buyurtmagacha "Yangi usta", `R = 0.8`, +0.05 bonus, har 10 natijada kamida 1 yangi usta.
- **Buyurtma holatlari:** Yangi → Qabul qilindi → Yo'lda → Bajarilmoqda → Tugadi → Tasdiqlandi; shuningdek Nizo va Bekor qilindi. "Tugadi"dan 24 soat o'tsa avtomatik tasdiqlanadi (`python manage.py auto_confirm_orders`, sahifa ochilganda ham tekshiriladi). Kod: `backend/orders/workflow.py`.
- Usta telefon raqami faqat buyurtmani **qabul qilgandan keyin** ko'rinadi.
- Baho faqat **tasdiqlangan** buyurtmaga va bir marta qo'yiladi.
- Yangi ro'yxatdan o'tgan usta **admin tasdiqlaguncha** qidiruvda ko'rinmaydi.
- Nizo ochilsa shikoyat yaratiladi, admin uni hal qiladi.

## API (qisqacha)
| Manzil | Vazifa |
|---|---|
| `GET /api/categories/` | Kategoriyalar va tumanlar |
| `GET /api/masters/?district=&category=&mode=&q=` | SmartMatch bo'yicha ustalar |
| `GET /api/masters/<id>/` | Usta profili va sharhlar |
| `POST /api/auth/register/`, `/login/`, `/logout/`, `GET /api/me/` | Kirish va ro'yxatdan o'tish |
| `GET/POST /api/orders/` | Mening buyurtmalarim / yangi buyurtma |
| `POST /api/orders/<id>/action/` | Holatni o'zgartirish (`accept`, `on_the_way`, `start`, `finish`, `confirm`, `dispute`, `cancel`) |
| `POST /api/orders/<id>/review/` | Baho qo'yish |
| `POST /api/sos/` | SOS: eng yaqin bo'sh ustaga buyurtma |
| `GET /api/admin/overview/`, `POST /api/admin/masters/<id>/approve/` | Admin |

## Hujjatlar
- Loyiha konsepsiyasi: https://claude.ai/artifact/P8bCTBv595s7i5arwtyUSc

---
O'quv loyihasi: tashabbus va reja, Kanban, Kanban metrikalari, Scrum, jamoa/risk/sifat, yakuniy himoya.

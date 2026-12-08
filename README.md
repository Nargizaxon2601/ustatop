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
- Frontend: oddiy HTML, CSS, JavaScript
- Backend (reja): Python (Django), PostgreSQL
- Keyinchalik: xarita, Telegram bot, AI imkoniyatlari

## Loyiha tuzilmasi
```
index.html      — bosiladigan prototip
css/style.css   — uslublar
js/app.js       — interaktivlik, tarjimalar, SmartMatch demo
```

## Ishga tushirish
`index.html` faylini brauzerda oching. Hech narsa o'rnatish shart emas.

## Hujjatlar
- Loyiha konsepsiyasi: https://claude.ai/artifact/P8bCTBv595s7i5arwtyUSc

---
O'quv loyihasi: tashabbus va reja, Kanban, Kanban metrikalari, Scrum, jamoa/risk/sifat, yakuniy himoya.

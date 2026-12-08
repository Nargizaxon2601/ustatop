/* =====================================================================
   UstaTop DEMO SERVER (brauzer ichida)

   Sayt Django'siz ochilsa (GitHub Pages yoki index.html to'g'ridan-to'g'ri),
   app.js shu fayldagi DemoServer'dan foydalanadi. U Django API bilan bir xil
   manzillarga (/api/...) bir xil javob beradi, faqat ma'lumotlar brauzerning
   localStorage xotirasida saqlanadi.

   Bu faqat namoyish uchun: parollar shifrlanmaydi, ma'lumotlar faqat shu
   brauzerda ko'rinadi. Haqiqiy ishlash uchun backend/ dagi Django ishlatiladi.
   Qoidalar backend bilan bir xil: SmartMatch (catalog/smartmatch.py) va
   buyurtma holatlari (orders/workflow.py).
   ===================================================================== */
window.DemoServer = (() => {
  const DB_KEY = "ut_demo_db", SESSION_KEY = "ut_demo_session", DEMO_PASSWORD = "demo12345";

  // --- Toshkent tumanlari (backend/catalog/districts.py bilan bir xil) ---
  const DISTRICTS = {
    "Chilonzor": [41.2756, 69.2034], "Yunusobod": [41.3640, 69.2847], "Mirzo Ulug'bek": [41.3380, 69.3346],
    "Yakkasaroy": [41.2860, 69.2560], "Sergeli": [41.2270, 69.2190], "Olmazor": [41.3500, 69.2100],
    "Shayxontohur": [41.3260, 69.2280], "Mirobod": [41.2950, 69.2800], "Yashnobod": [41.2930, 69.3400],
    "Uchtepa": [41.2950, 69.1700],
  };
  function distanceKm(a, b) {
    const R = 6371, rad = x => x * Math.PI / 180;
    const dp = rad(b[0] - a[0]), dl = rad(b[1] - a[1]);
    const h = Math.sin(dp / 2) ** 2 + Math.cos(rad(a[0])) * Math.cos(rad(b[0])) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  // --- Kategoriyalar ---
  const CATEGORIES = [
    ["pipe", "Santexnik", "Plumber", "Сантехник", "i-pipe", "kran,suv,quvur,unitaz,rakovina,tap,leak,pipe,кран,теч,труб"],
    ["el", "Elektrik", "Electrician", "Электрик", "i-bolt", "tok,rozetka,svet,chiroq,simlar,electric,socket,light,свет,розет,ток"],
    ["ac", "Konditsioner", "Air conditioning", "Кондиционеры", "i-snow", "konditsioner,kondi,sovutgich,air,кондиц"],
    ["mb", "Mebel", "Furniture", "Мебель", "i-sofa", "mebel,shkaf,divan,stol,furniture,мебел,шкаф"],
    ["pt", "Bo'yoqchi", "Painter", "Маляр", "i-brush", "bo'yoq,devor,shpaklyovka,paint,wall,краск,стен"],
    ["pc", "Kompyuter", "Computers", "Компьютеры", "i-pc", "kompyuter,noutbuk,laptop,windows,computer,компьют,ноут"],
    ["cl", "Tozalash", "Cleaning", "Уборка", "i-spark", "tozalash,yig'ishtirish,gilam,clean,уборк,чист"],
    ["lk", "Qulf ustasi", "Locksmith", "Замки", "i-key", "qulf,eshik,kalit,lock,door,замок,двер"],
  ];
  function guessCategory(text) {
    text = (text || "").toLowerCase();
    const hit = CATEGORIES.find(c => c[5].split(",").some(w => w && text.includes(w)));
    return hit ? hit[0] : "";
  }

  // --- SmartMatch (backend/catalog/smartmatch.py bilan bir xil) ---
  const MODES = {
    bal: { R: .35, Y: .25, B: .20, T: .10, V: .10 },
    fast: { Y: .35, V: .30, B: .20, R: .15 },
    cheap: { N: .40, R: .25, Y: .20, B: .15 },
    best: { R: .50, T: .25, B: .15, Y: .10 },
  };
  const clamp = x => Math.max(0, Math.min(1, x));
  const NEW_LIMIT = 5;
  const isNew = m => m.completed < NEW_LIMIT;
  const rating = m => m.rating_count ? Math.round(m.rating_sum / m.rating_count * 10) / 10 : 0;
  function criteria(m, km, minPrice) {
    return {
      R: isNew(m) ? 0.8 : clamp(rating(m) / 5),
      Y: clamp(1 - km / 10),
      B: m.available ? 1 : 0.3,
      T: clamp(m.years / 15),
      V: clamp(1 - m.resp / 30),
      N: m.price ? clamp(minPrice / m.price) : 1,
    };
  }
  function score(crit, mode, fresh) {
    let s = 0;
    for (const k in MODES[mode]) s += MODES[mode][k] * crit[k];
    if (fresh) s += 0.05;
    return Math.round(clamp(s) * 10000) / 10000;
  }
  function rankMasters(list, district, mode) {
    const here = DISTRICTS[district] || DISTRICTS.Chilonzor;
    const minPrice = Math.min(...list.map(m => m.price));
    const rows = list.map(m => {
      const km = distanceKm(here, [m.lat, m.lng]), crit = criteria(m, km, minPrice);
      const scores = {};
      for (const md in MODES) scores[md] = score(crit, md, isNew(m));
      return { m, km, crit, scores };
    });
    rows.sort((a, b) => b.scores[mode] - a.scores[mode]);
    // Cold start: har 10 o'rinda kamida bitta yangi usta
    for (let start = 0; start + 10 <= rows.length; start += 10) {
      if (rows.slice(start, start + 10).some(r => isNew(r.m))) continue;
      const later = rows.findIndex((r, i) => i >= start + 10 && isNew(r.m));
      if (later < 0) break;
      rows.splice(start + 9, 0, rows.splice(later, 1)[0]);
    }
    return rows;
  }

  // --- Buyurtma holatlari (backend/orders/workflow.py bilan bir xil) ---
  const TRANSITIONS = {
    new: { accept: ["accepted", ["master"]], decline: ["cancelled", ["master"]], cancel: ["cancelled", ["client", "admin"]] },
    accepted: { on_the_way: ["on_the_way", ["master"]], cancel: ["cancelled", ["client", "master", "admin"]] },
    on_the_way: { start: ["in_progress", ["master"]], cancel: ["cancelled", ["client", "admin"]] },
    in_progress: { finish: ["finished", ["master"]], dispute: ["dispute", ["client", "master"]] },
    finished: { confirm: ["confirmed", ["client", "system"]], dispute: ["dispute", ["client"]] },
    dispute: { resolve_confirm: ["confirmed", ["admin"]], resolve_cancel: ["cancelled", ["admin"]] },
    confirmed: {}, cancelled: {},
  };
  const LABELS = { new: "Yangi", accepted: "Qabul qilindi", on_the_way: "Yo'lda", in_progress: "Bajarilmoqda",
    finished: "Tugadi", confirmed: "Tasdiqlandi", dispute: "Nizo", cancelled: "Bekor qilindi" };
  const STEP = { new: 0, accepted: 1, on_the_way: 2, in_progress: 3, finished: 4, confirmed: 5, dispute: 4, cancelled: 0 };
  const PHONE_VISIBLE = ["accepted", "on_the_way", "in_progress", "finished", "confirmed", "dispute"];
  const AUTO_CONFIRM_MS = 24 * 3600 * 1000;

  // --- Ma'lumotlarni saqlash ---
  let db = null;
  function load() {
    if (db) return db;
    try { db = JSON.parse(localStorage.getItem(DB_KEY)); } catch (e) { db = null; }
    if (!db || db.version !== 1) { db = seed(); save(); }
    return db;
  }
  function save() { try { localStorage.setItem(DB_KEY, JSON.stringify(db)); } catch (e) { } }
  const nextId = table => (db[table].reduce((mx, x) => Math.max(mx, x.id), 0) + 1);
  const now = () => new Date().toISOString();
  const sessionUser = () => db.users.find(u => u.id === +localStorage.getItem(SESSION_KEY)) || null;

  // --- Demo ma'lumotlar (backend/catalog/management/commands/seed_demo.py ga o'xshash) ---
  function seed() {
    let r = 42;
    const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647;  // har safar bir xil "tasodif"
    const pick = arr => arr[Math.floor(rnd() * arr.length)];
    const d = { version: 1, users: [], masters: [], orders: [], complaints: [] };
    const user = (username, role, name, phone, district) => {
      const u = { id: d.users.length + 1, username, password: DEMO_PASSWORD, role, name, phone, district };
      d.users.push(u); return u;
    };
    const daysAgo = n => new Date(Date.now() - n * 86400000).toISOString();

    user("admin", "admin", "Admin", "+998 71 200 00 00", "");
    const client = user("mijoz", "client", "Azizbek Qosimov", "+998 90 111 22 33", "Chilonzor");
    const ustaUser = user("usta", "master", "Jasur Ismoilov", "+998 90 123 45 17", "Chilonzor");
    const C = DISTRICTS.Chilonzor;
    d.masters.push({ id: 1, user_id: ustaUser.id, category: "pipe", district: "Chilonzor", lat: C[0] + .004, lng: C[1] + .006,
      bio: "9 yillik tajribaga ega santexnik. O'z asboblari bilan keladi, ishga 3 oy kafolat beradi.",
      years: 9, price: 80, resp: 6, available: true, verified: true, rating_sum: 627, rating_count: 128, completed: 412 });

    const FIRST = ["Dilshod", "Aziza", "Bekzod", "Sardor", "Otabek", "Umid", "Rustam", "Nodir", "Kamola", "Farrux", "Laylo",
      "Jamshid", "Sherzod", "Akmal", "Madina", "Ulug'bek", "Bobur", "Shahzod", "Zafar", "Islom", "Komil", "Sanjar",
      "Doniyor", "Javohir", "Nilufar", "Temur", "Anvar"];
    const FEMALE = ["Aziza", "Kamola", "Laylo", "Madina", "Nilufar"];
    const LAST = ["Karimov", "Rahimov", "Tursunov", "Aliyev", "Yusupov", "Nazarov", "Qodirov", "Ergashev", "Saidov",
      "Olimov", "Hasanov", "Rasulov", "Mahmudov", "Xolmatov", "Ahmedov", "Sobirov", "Mirzayev"];
    const dnames = Object.keys(DISTRICTS), slugs = CATEGORIES.map(c => c[0]);
    FIRST.forEach((first, i) => {
      const last = LAST[(i * 7) % LAST.length] + (FEMALE.includes(first) ? "a" : "");
      const district = dnames[i % dnames.length], [lat, lng] = DISTRICTS[district];
      const fresh = i % 6 === 5, count = fresh ? Math.floor(rnd() * 5) : 20 + Math.floor(rnd() * 120);
      const avg = 4.3 + rnd() * 0.7, years = fresh ? 1 + Math.floor(rnd() * 3) : 3 + Math.floor(rnd() * 16);
      const u = user(`usta${i + 2}`, "master", `${first} ${last}`,
        `+998 9${Math.floor(rnd() * 10)} ${100 + Math.floor(rnd() * 900)} ${10 + Math.floor(rnd() * 90)} ${10 + Math.floor(rnd() * 90)}`, district);
      d.masters.push({ id: d.masters.length + 1, user_id: u.id, category: slugs[i % slugs.length], district,
        lat: lat + (rnd() - .5) * .024, lng: lng + (rnd() - .5) * .024,
        bio: `${years} yillik tajriba. Sifatli va o'z vaqtida ishlayman.`, years,
        price: pick([50, 60, 70, 80, 90, 100, 120, 150]), resp: 4 + Math.floor(rnd() * 22), available: rnd() > .3,
        verified: i < 24, rating_sum: Math.round(avg * count), rating_count: count,
        completed: fresh ? count : count + 10 + Math.floor(rnd() * 190) });
    });

    const order = (clientU, master, status, days, text, review) => {
      const o = { id: d.orders.length + 1, client_id: clientU.id, master_id: master.id, category: master.category,
        description: text, district: clientU.district || "Chilonzor", address: "", when: "now", is_sos: false,
        price: master.price * 1000, status, created_at: daysAgo(days), updated_at: daysAgo(days), finished_at: null,
        logs: [{ to: "new", at: daysAgo(days) }], review: review ? { stars: review[0], text: review[1] } : null };
      if (status !== "new") o.logs.push({ to: status, at: daysAgo(days) });
      d.orders.push(o); return o;
    };
    const usta = d.masters[0], others = d.masters.filter(m => m.verified && m.id !== 1);
    order(client, usta, "accepted", 0, "Oshxonada kran oqyapti, almashtirish kerak");
    order(client, others[5], "confirmed", 17, "Noutbuk qizib ketyapti, tozalash kerak", [5, "Tez keldi, ishni 20 daqiqada tugatdi. Narx kelishilganidek."]);
    order(client, others[1], "confirmed", 36, "Yotoqxonada rozetka ishlamayapti", [5, "Toza ishladi, keyin o'zi tozalab ketdi."]);
    order(client, others[6], "confirmed", 55, "Bahorgi umumiy tozalash", [4, "Vaqtida keldi, maslahatlari foydali bo'ldi."]);
    [["Malika", "Chilonzor", "Vannada quvur teshilgan", [5, "Juda tajribali usta, tavsiya qilaman."]],
     ["Shohruh", "Yakkasaroy", "Unitaz bachogi suv o'tkazyapti", [5, "Toza ishladi, keyin o'zi tozalab ketdi."]],
     ["Gulnora", "Chilonzor", "Yangi rakovina o'rnatish kerak", [4, "Vaqtida keldi, maslahatlari foydali bo'ldi."]]]
      .forEach(([name, district, text, rev], k) => {
        const c = user(name.toLowerCase(), "client", name, `+998 93 ${200 + k * 111} 4${k} 5${k}`, district);
        order(c, usta, "new", 0, text);
        order(c, usta, "confirmed", 20 + k * 15, "Avvalgi buyurtma", rev);
      });
    return d;
  }

  // --- JSON ko'rinishlari (Django javoblari bilan bir xil) ---
  const userOf = m => db.users.find(u => u.id === m.user_id);
  function masterJson(m, row) {
    return { id: m.id, n: userOf(m).name, c: m.category, r: rating(m), rv: m.rating_count,
      km: row ? Math.round(row.km * 10) / 10 : null, free: m.available ? 1 : 0, yrs: m.years, resp: m.resp, p: m.price,
      done: m.completed, nw: isNew(m) ? 1 : 0, district: m.district, bio: m.bio,
      crit: row ? row.crit : null, scores: row ? row.scores : null };
  }
  function userJson(u) {
    if (!u) return null;
    const out = { id: u.id, username: u.username, name: u.name || u.username, role: u.role, phone: u.phone, district: u.district };
    const m = u.role === "master" && db.masters.find(x => x.user_id === u.id);
    if (m) Object.assign(out, { master_id: m.id, verified: m.verified, available: m.available, category: m.category });
    return out;
  }
  function roleIn(u, o) {
    if (!u) return "system";
    if (u.role === "admin") return "admin";
    if (o.client_id === u.id) return "client";
    if (db.masters.find(m => m.id === o.master_id).user_id === u.id) return "master";
    return null;
  }
  const actionsFor = (o, role) => Object.entries(TRANSITIONS[o.status]).filter(([, v]) => v[1].includes(role)).map(([a]) => a);
  function orderJson(o, viewer) {
    const role = roleIn(viewer, o), master = db.masters.find(m => m.id === o.master_id);
    const client = db.users.find(u => u.id === o.client_id), open = PHONE_VISIBLE.includes(o.status);
    return { id: o.id, code: "UT-" + (10000 + o.id), status: o.status, status_label: LABELS[o.status], step: STEP[o.status],
      category: o.category, description: o.description, district: o.district, address: o.address, when: o.when,
      is_sos: o.is_sos, price: o.price, created_at: o.created_at, master: masterJson(master),
      client: { name: client.name || client.username },
      master_phone: open ? userOf(master).phone : null,
      client_phone: open && (role === "master" || role === "admin") ? client.phone : null,
      actions: actionsFor(o, role), can_review: role === "client" && o.status === "confirmed" && !o.review,
      review: o.review, log: o.logs.map(l => ({ to: l.to, label: LABELS[l.to], at: l.at })) };
  }
  function ordersFor(u) {
    const list = db.orders.slice().sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);
    if (u.role === "admin") return list;
    if (u.role === "master") { const m = db.masters.find(x => x.user_id === u.id); return list.filter(o => m && o.master_id === m.id); }
    return list.filter(o => o.client_id === u.id);
  }
  function applyAction(o, action, u, note) {
    const role = roleIn(u, o), rule = TRANSITIONS[o.status][action];
    if (!rule) throw err(`'${LABELS[o.status]}' holatida '${action}' amali mumkin emas`);
    if (!rule[1].includes(role)) throw err("Bu amalni bajarishga ruxsatingiz yo'q");
    const old = o.status;
    o.status = rule[0]; o.updated_at = now();
    if (o.status === "finished") o.finished_at = now();
    o.logs.push({ to: o.status, at: now() });
    if (o.status === "confirmed") db.masters.find(m => m.id === o.master_id).completed++;
    if (o.status === "dispute") db.complaints.push({ id: nextId("complaints"), order_id: o.id, author_id: u.id, text: note || "Nizo ochildi", state: "open", created_at: now() });
    if (old === "dispute") db.complaints.filter(c => c.order_id === o.id).forEach(c => c.state = "resolved");
  }
  function autoConfirm() {
    db.orders.filter(o => o.status === "finished" && o.finished_at && Date.now() - Date.parse(o.finished_at) > AUTO_CONFIRM_MS)
      .forEach(o => applyAction(o, "confirm", null, ""));
  }

  // --- Xatolar ---
  function err(message, status = 400) { const e = new Error(message); e.status = status; return e; }
  function need(role) {
    const u = sessionUser();
    if (!u) throw err("Avval tizimga kiring", 401);
    if (role && u.role !== role) throw err("Bu amal sizning rolingiz uchun emas", 403);
    return u;
  }

  // --- So'rovlarni qayta ishlash: handle("masters/?district=...", body) ---
  function handle(path, body) {
    load();
    const [route, query] = path.split("?");
    const q = Object.fromEntries(new URLSearchParams(query || ""));
    const post = body !== undefined;
    let m;
    const result = (() => {
      if (route === "me/") return { user: userJson(sessionUser()) };
      if (route === "auth/login/") {
        const u = db.users.find(x => x.username.toLowerCase() === String(body.username || "").trim().toLowerCase() && x.password === body.password);
        if (!u) throw err("Login yoki parol noto'g'ri");
        localStorage.setItem(SESSION_KEY, u.id); return { user: userJson(u) };
      }
      if (route === "auth/logout/") { localStorage.removeItem(SESSION_KEY); return { ok: true }; }
      if (route === "auth/register/") return register(body);
      if (route === "categories/") {
        return { categories: CATEGORIES.map(c => ({ slug: c[0], icon: c[4], name: { uz: c[1], en: c[2], ru: c[3] },
          count: db.masters.filter(x => x.verified && x.category === c[0]).length })), districts: Object.keys(DISTRICTS) };
      }
      if (route === "masters/") {
        const mode = MODES[q.mode] ? q.mode : "bal", district = q.district || "Chilonzor";
        const guessed = !q.category && q.q ? guessCategory(q.q) : "";
        const cat = q.category || guessed;
        const rows = rankMasters(db.masters.filter(x => x.verified && (!cat || x.category === cat)), district, mode);
        return { mode, district, category: cat, guessed_category: guessed, weights: MODES, masters: rows.map(r => masterJson(r.m, r)) };
      }
      if ((m = route.match(/^masters\/(\d+)\/$/))) {
        const ms = db.masters.find(x => x.id === +m[1] && x.verified);
        if (!ms) throw err("Topilmadi", 404);
        const row = rankMasters(db.masters.filter(x => x.verified && x.category === ms.category), q.district || "Chilonzor", "bal").find(r => r.m === ms);
        const out = masterJson(ms, row);
        out.reviews = db.orders.filter(o => o.master_id === ms.id && o.review).slice(0, 10)
          .map(o => ({ author: db.users.find(u => u.id === o.client_id).name, stars: o.review.stars, text: o.review.text }));
        return { master: out };
      }
      if (route === "master/availability/") {
        const u = need("master"), ms = db.masters.find(x => x.user_id === u.id);
        ms.available = body.available !== undefined ? !!body.available : !ms.available; return { available: ms.available };
      }
      if (route === "orders/" && !post) {
        const u = need(); autoConfirm();
        const list = ordersFor(u);
        return { orders: list.slice(0, 50).map(o => orderJson(o, u)), stats: u.role === "admin" ? null : stats(u, list) };
      }
      if (route === "orders/") return createOrder(need(), body, false);
      if (route === "sos/") return createOrder(need("client"), body, true);
      if ((m = route.match(/^orders\/(\d+)\/(action\/|review\/)?$/))) {
        const u = need(); autoConfirm();
        const o = ordersFor(u).find(x => x.id === +m[1]);
        if (!o) throw err("Topilmadi", 404);
        if (m[2] === "action/") applyAction(o, body.action, u, String(body.note || "").slice(0, 200));
        if (m[2] === "review/") {
          if (u.role !== "client") throw err("Bu amal sizning rolingiz uchun emas", 403);
          if (o.status !== "confirmed") throw err("Baho faqat tasdiqlangan buyurtmaga qo'yiladi");
          if (o.review) throw err("Bu buyurtmaga baho allaqachon qo'yilgan");
          const stars = parseInt(body.stars, 10);
          if (!(stars >= 1 && stars <= 5)) throw err("Baho 1 dan 5 gacha bo'lishi kerak");
          o.review = { stars, text: String(body.text || "").slice(0, 1000) };
          const ms = db.masters.find(x => x.id === o.master_id); ms.rating_sum += stars; ms.rating_count++;
        }
        return { order: orderJson(o, u) };
      }
      if (route === "admin/overview/") {
        need("admin"); autoConfirm();
        const monthAgo = Date.now() - 30 * 86400000, byCat = {};
        db.orders.forEach(o => byCat[o.category] = (byCat[o.category] || 0) + 1);
        const open = db.complaints.filter(c => c.state === "open");
        return {
          stats: { users: db.users.length, masters: db.masters.filter(x => x.verified).length,
            orders_month: db.orders.filter(o => Date.parse(o.created_at) >= monthAgo).length, disputes: open.length },
          by_category: Object.entries(byCat).sort((a, b) => b[1] - a[1]).map(([category, count]) => ({ category, count })),
          pending_masters: db.masters.filter(x => !x.verified).map(x => masterJson(x)),
          complaints: open.map(c => ({ id: c.id, order_id: c.order_id, order: "UT-" + (10000 + c.order_id),
            author: db.users.find(u => u.id === c.author_id).name, text: c.text, created_at: c.created_at })),
        };
      }
      if ((m = route.match(/^admin\/masters\/(\d+)\/approve\/$/))) {
        need("admin"); const ms = db.masters.find(x => x.id === +m[1]);
        if (!ms) throw err("Topilmadi", 404);
        ms.verified = true; return { master: masterJson(ms) };
      }
      throw err("Bunday manzil yo'q", 404);
    })();
    save();
    // Haqiqiy serverdan kelgandek nusxa qaytaramiz
    return JSON.parse(JSON.stringify(result));
  }

  function register(b) {
    const username = String(b.username || "").trim(), password = String(b.password || ""), role = b.role || "client";
    const district = b.district || "Chilonzor";
    if (username.length < 3) throw err("Login kamida 3 ta belgidan iborat bo'lsin");
    if (password.length < 6) throw err("Parol kamida 6 ta belgidan iborat bo'lsin");
    if (!["client", "master"].includes(role)) throw err("Noto'g'ri rol");
    if (!DISTRICTS[district]) throw err("Noto'g'ri tuman");
    if (db.users.some(u => u.username.toLowerCase() === username.toLowerCase())) throw err("Bu login band");
    if (role === "master" && !CATEGORIES.some(c => c[0] === b.category)) throw err("Usta uchun xizmat turini tanlang");
    const u = { id: nextId("users"), username, password, role, name: String(b.name || "").trim().slice(0, 150) || username,
      phone: String(b.phone || "").trim().slice(0, 20), district };
    db.users.push(u);
    if (role === "master") {
      const [lat, lng] = DISTRICTS[district];
      db.masters.push({ id: nextId("masters"), user_id: u.id, category: b.category, district, lat, lng, bio: "",
        years: Math.max(0, Math.min(60, parseInt(b.experience_years, 10) || 0)), price: 50, resp: 15, available: true,
        verified: false, rating_sum: 0, rating_count: 0, completed: 0 });  // admin tasdiqlaguncha ko'rinmaydi
    }
    localStorage.setItem(SESSION_KEY, u.id);
    return { user: userJson(u) };
  }

  function createOrder(u, b, sos) {
    if (u.role !== "client") throw err("Buyurtmani faqat mijoz bera oladi", 403);
    const district = DISTRICTS[b.district] ? b.district : (u.district || "Chilonzor");
    let master;
    if (sos) {
      const cat = b.category || guessCategory(b.description);
      const rows = rankMasters(db.masters.filter(x => x.verified && x.available && (!cat || x.category === cat)), district, "fast");
      if (!rows.length) throw err("Hozir bo'sh usta topilmadi, birozdan keyin urinib ko'ring", 404);
      master = rows[0].m;
    } else {
      master = db.masters.find(x => x.id === +b.master_id && x.verified);
      if (!master) throw err("Usta topilmadi");
      if (!String(b.description || "").trim()) throw err("Muammoni qisqacha yozing");
    }
    const o = { id: nextId("orders"), client_id: u.id, master_id: master.id, category: master.category,
      description: String(b.description || "SOS: shoshilinch yordam kerak").trim().slice(0, 2000), district,
      address: String(b.address || "").slice(0, 200), when: ["now", "today", "tomorrow"].includes(b.when) ? b.when : "now",
      is_sos: sos, price: master.price * 1000, status: "new", created_at: now(), updated_at: now(), finished_at: null,
      logs: [{ to: "new", at: now() }], review: null };
    db.orders.push(o);
    return { order: orderJson(o, u), notified: sos ? 3 : undefined };
  }

  function stats(u, list) {
    const sumConfirmed = arr => arr.filter(o => o.status === "confirmed").reduce((s, o) => s + (o.price || 0), 0);
    if (u.role === "master") {
      const ms = db.masters.find(x => x.user_id === u.id), d = new Date(), monthly = [];
      for (let k = 5; k >= 0; k--) {
        const t = new Date(d.getFullYear(), d.getMonth() - k, 1);
        monthly.push({ year: t.getFullYear(), month: t.getMonth() + 1,
          count: list.filter(o => { const c = new Date(o.created_at); return c.getFullYear() === t.getFullYear() && c.getMonth() === t.getMonth(); }).length });
      }
      const monthStart = new Date(d.getFullYear(), d.getMonth(), 1).getTime();
      return { new: list.filter(o => o.status === "new").length,
        in_work: list.filter(o => ["accepted", "on_the_way", "in_progress"].includes(o.status)).length,
        rating: ms ? rating(ms) : 0, earned_month: sumConfirmed(list.filter(o => Date.parse(o.updated_at) >= monthStart)), monthly };
    }
    return { active: list.filter(o => !["confirmed", "cancelled"].includes(o.status)).length, total: list.length,
      masters: new Set(list.map(o => o.master_id)).size, spent: sumConfirmed(list) };
  }

  /* Demo ma'lumotlarni boshlang'ich holatga qaytarish */
  function reset() { localStorage.removeItem(DB_KEY); localStorage.removeItem(SESSION_KEY); db = null; load(); }

  return { handle, reset };
})();

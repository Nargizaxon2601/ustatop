"""
Demo ma'lumotlar: 8 kategoriya, 28 usta, 3 rol uchun demo akkauntlar va namuna buyurtmalar.

    python manage.py seed_demo          # bo'sh bazaga yozadi
    python manage.py seed_demo --reset  # avval eski ma'lumotlarni o'chiradi
"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from catalog.districts import DISTRICTS
from catalog.models import Category, MasterProfile
from orders.models import Order, Review, Status, StatusLog

DEMO_PASSWORD = "demo12345"

CATEGORIES = [
    # slug, uz, en, ru, ikonka, qidiruv so'zlari
    ("pipe", "Santexnik", "Plumber", "Сантехник", "i-pipe", "kran,suv,quvur,unitaz,rakovina,tap,leak,pipe,кран,теч,труб"),
    ("el", "Elektrik", "Electrician", "Электрик", "i-bolt", "tok,rozetka,svet,chiroq,simlar,electric,socket,light,свет,розет,ток"),
    ("ac", "Konditsioner", "Air conditioning", "Кондиционеры", "i-snow", "konditsioner,kondi,sovutgich,air,кондиц"),
    ("mb", "Mebel", "Furniture", "Мебель", "i-sofa", "mebel,shkaf,divan,stol,furniture,мебел,шкаф"),
    ("pt", "Bo'yoqchi", "Painter", "Маляр", "i-brush", "bo'yoq,devor,shpaklyovka,paint,wall,краск,стен"),
    ("pc", "Kompyuter", "Computers", "Компьютеры", "i-pc", "kompyuter,noutbuk,laptop,windows,computer,компьют,ноут"),
    ("cl", "Tozalash", "Cleaning", "Уборка", "i-spark", "tozalash,yig'ishtirish,gilam,clean,уборк,чист"),
    ("lk", "Qulf ustasi", "Locksmith", "Замки", "i-key", "qulf,eshik,kalit,lock,door,замок,двер"),
]

FIRST = ["Dilshod", "Aziza", "Bekzod", "Sardor", "Otabek", "Umid", "Rustam", "Nodir", "Kamola",
         "Farrux", "Laylo", "Jamshid", "Sherzod", "Akmal", "Madina", "Ulug'bek", "Bobur", "Shahzod", "Zafar",
         "Islom", "Komil", "Sanjar", "Doniyor", "Javohir", "Nilufar", "Temur", "Anvar", "Ravshan"]
FEMALE = {"Aziza", "Kamola", "Laylo", "Madina", "Nilufar"}
LAST = ["Karimov", "Rahimov", "Tursunov", "Aliyev", "Yusupov", "Nazarov", "Qodirov", "Ergashev", "Saidov",
        "Olimov", "Hasanov", "Rasulov", "Mahmudov", "Xolmatov", "Ahmedov", "Sobirov", "Mirzayev"]

REVIEWS = [
    (5, "Tez keldi, ishni 20 daqiqada tugatdi. Narx kelishilganidek."),
    (5, "Toza ishladi, keyin o'zi tozalab ketdi."),
    (4, "Vaqtida keldi, maslahatlari foydali bo'ldi."),
    (5, "Juda tajribali usta, tavsiya qilaman."),
]


class Command(BaseCommand):
    help = "Demo ma'lumotlarni yaratadi (ustalar, demo akkauntlar, buyurtmalar)"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Eski ma'lumotlarni o'chirib, qaytadan yaratish")

    @transaction.atomic
    def handle(self, *args, **options):
        rnd = random.Random(42)  # har safar bir xil natija
        if options["reset"]:
            Order.objects.all().delete()
            MasterProfile.objects.all().delete()
            User.objects.all().delete()
            Category.objects.all().delete()
        if Category.objects.exists():
            self.stdout.write(self.style.WARNING("Ma'lumotlar allaqachon bor. Qaytadan yaratish: seed_demo --reset"))
            return

        cats = {}
        for i, (slug, uz, en, ru, icon, kw) in enumerate(CATEGORIES):
            cats[slug] = Category.objects.create(slug=slug, name_uz=uz, name_en=en, name_ru=ru, icon=icon,
                                                 keywords=kw, position=i)

        # --- Demo akkauntlar ---
        admin = User.objects.create_superuser("admin", password=DEMO_PASSWORD, role=User.Role.ADMIN,
                                              first_name="Admin", phone="+998 71 200 00 00")
        client = User.objects.create_user("mijoz", password=DEMO_PASSWORD, role=User.Role.CLIENT,
                                          first_name="Azizbek", last_name="Qosimov",
                                          phone="+998 90 111 22 33", district="Chilonzor")
        usta_user = User.objects.create_user("usta", password=DEMO_PASSWORD, role=User.Role.MASTER,
                                             first_name="Jasur", last_name="Ismoilov",
                                             phone="+998 90 123 45 17", district="Chilonzor")
        lat, lng = DISTRICTS["Chilonzor"]
        usta = MasterProfile.objects.create(
            user=usta_user, category=cats["pipe"], district="Chilonzor", lat=lat + 0.004, lng=lng + 0.006,
            bio="9 yillik tajribaga ega santexnik. O'z asboblari bilan keladi, ishga 3 oy kafolat beradi.",
            experience_years=9, price_from=80, avg_response_min=6, is_verified=True,
            rating_sum=627, rating_count=128, completed_orders=412,
        )

        # --- 27 ta qo'shimcha usta (jami 28). Oxirgi 3 tasi admin tasdiqlashini kutadi ---
        districts = list(DISTRICTS)
        slugs = list(cats)
        masters = [usta]
        for i in range(27):
            first, last = FIRST[i % len(FIRST)], LAST[(i * 7) % len(LAST)]
            if first in FEMALE:
                last += "a"  # ayollar familiyasi: Rahimov -> Rahimova
            district = districts[i % len(districts)]
            dlat, dlng = DISTRICTS[district]
            is_new = i % 6 == 5  # har 6-usta yangi
            count = rnd.randint(0, 4) if is_new else rnd.randint(20, 140)
            avg = rnd.uniform(4.3, 5.0)
            user = User.objects.create_user(
                f"usta{i + 2}", password=DEMO_PASSWORD, role=User.Role.MASTER, first_name=first, last_name=last,
                phone=f"+998 9{rnd.randint(0, 9)} {rnd.randint(100, 999)} {rnd.randint(10, 99)} {rnd.randint(10, 99)}",
                district=district,
            )
            years = rnd.randint(1, 3) if is_new else rnd.randint(3, 18)
            masters.append(MasterProfile.objects.create(
                user=user, category=cats[slugs[i % len(slugs)]], district=district,
                lat=dlat + rnd.uniform(-0.012, 0.012), lng=dlng + rnd.uniform(-0.012, 0.012),
                bio=f"{years} yillik tajriba. Sifatli va o'z vaqtida ishlayman.",
                experience_years=years, price_from=rnd.choice([50, 60, 70, 80, 90, 100, 120, 150]),
                avg_response_min=rnd.randint(4, 25), is_available=rnd.random() > 0.3,
                is_verified=i < 24, rating_sum=round(avg * count), rating_count=count,
                completed_orders=count if is_new else count + rnd.randint(10, 200),
            ))

        # --- Namuna buyurtmalar ---
        now = timezone.now()

        def make_order(master, status, days_ago, text, review=None):
            order = Order.objects.create(client=client, master=master, category=master.category, description=text,
                                         district="Chilonzor", address="Bunyodkor ko'chasi, 12-uy",
                                         status=status, price=master.price_from * 1000)
            created = now - timedelta(days=days_ago)
            Order.objects.filter(pk=order.pk).update(created_at=created, updated_at=created)
            path = [Status.NEW, Status.ACCEPTED, Status.ON_THE_WAY, Status.IN_PROGRESS, Status.FINISHED, Status.CONFIRMED]
            steps = path[:path.index(status) + 1] if status in path else [Status.NEW, status]
            prev = ""
            for k, st in enumerate(steps):
                log = StatusLog.objects.create(order=order, from_status=prev, to_status=st)
                StatusLog.objects.filter(pk=log.pk).update(created_at=created + timedelta(minutes=25 * k))
                prev = st
            if review:
                Review.objects.create(order=order, stars=review[0], text=review[1])
            return order

        make_order(usta, Status.ACCEPTED, 0, "Oshxonada kran oqyapti, almashtirish kerak")
        others = [m for m in masters[1:] if m.is_verified]
        make_order(others[5], Status.CONFIRMED, 17, "Noutbuk qizib ketyapti, tozalash kerak", REVIEWS[0])
        make_order(others[1], Status.CONFIRMED, 36, "Yotoqxonada rozetka ishlamayapti", REVIEWS[1])
        make_order(others[6], Status.CONFIRMED, 55, "Bahorgi umumiy tozalash", REVIEWS[2])

        # Usta panelida ko'rinadigan yangi so'rovlar (boshqa mijozlardan)
        for name, district, text in [("Malika", "Chilonzor", "Vannada quvur teshilgan"),
                                     ("Shohruh", "Yakkasaroy", "Unitaz bachogi suv o'tkazyapti"),
                                     ("Gulnora", "Chilonzor", "Yangi rakovina o'rnatish kerak")]:
            c = User.objects.create_user(name.lower(), password=DEMO_PASSWORD, first_name=name, district=district,
                                         phone=f"+998 93 {rnd.randint(100, 999)} {rnd.randint(10, 99)} {rnd.randint(10, 99)}")
            o = Order.objects.create(client=c, master=usta, category=usta.category, description=text,
                                     district=district, price=usta.price_from * 1000)
            o.logs.create(to_status=Status.NEW, changed_by=c)
            # va shu mijozning ustaga avvalgi bahosi (profil sahifasidagi sharhlar uchun)
            stars, review = REVIEWS[len(name) % len(REVIEWS)]
            old = Order.objects.create(client=c, master=usta, category=usta.category, description="Avvalgi buyurtma",
                                       district=district, status=Status.CONFIRMED, price=usta.price_from * 1000)
            past = now - timedelta(days=rnd.randint(10, 90))
            Order.objects.filter(pk=old.pk).update(created_at=past, updated_at=past)
            Review.objects.create(order=old, stars=stars, text=review)

        self.stdout.write(self.style.SUCCESS(
            f"Tayyor: {Category.objects.count()} kategoriya, {MasterProfile.objects.count()} usta, "
            f"{Order.objects.count()} buyurtma.\n"
            f"Demo akkauntlar (parol: {DEMO_PASSWORD}): mijoz, usta, admin"
        ))

from django.conf import settings
from django.db import models

# Shuncha buyurtmagacha usta "Yangi usta" hisoblanadi (cold start)
NEW_MASTER_ORDER_LIMIT = 5


class Category(models.Model):
    """Xizmat kategoriyasi: santexnik, elektrik va h.k."""

    slug = models.SlugField("Kod", unique=True)  # frontend shu kod bilan ishlaydi: pipe, el, ac...
    name_uz = models.CharField("Nomi (UZ)", max_length=60)
    name_en = models.CharField("Nomi (EN)", max_length=60)
    name_ru = models.CharField("Nomi (RU)", max_length=60)
    icon = models.CharField("Ikonka", max_length=30, blank=True, help_text="index.html dagi SVG id, masalan i-pipe")
    keywords = models.CharField(
        "Qidiruv so'zlari", max_length=300, blank=True,
        help_text="Vergul bilan: kran,suv,quvur. Matnli qidiruv shu so'zlar bilan kategoriyani topadi.",
    )
    position = models.PositiveSmallIntegerField("Tartib", default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "Kategoriya"
        verbose_name_plural = "Kategoriyalar"

    def name(self, lang="uz"):
        return getattr(self, f"name_{lang}", self.name_uz)

    def __str__(self):
        return self.name_uz


class MasterProfile(models.Model):
    """Usta profili. Har bir usta foydalanuvchisiga bitta profil."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="master_profile")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="masters")
    bio = models.TextField("O'zi haqida", blank=True)
    experience_years = models.PositiveSmallIntegerField("Tajriba (yil)", default=0)
    price_from = models.PositiveIntegerField("Narx (ming so'mdan)", default=50)
    district = models.CharField("Tuman", max_length=50)
    lat = models.FloatField("Kenglik")
    lng = models.FloatField("Uzunlik")
    is_available = models.BooleanField("Hozir bo'sh", default=True)
    avg_response_min = models.PositiveSmallIntegerField("O'rtacha javob vaqti (daq)", default=15)

    # Admin tasdiqlamaguncha usta qidiruvda ko'rinmaydi
    is_verified = models.BooleanField("Admin tasdiqlagan", default=False)

    # Reyting yig'indisi va soni (har baho qo'shilganda yangilanadi)
    rating_sum = models.PositiveIntegerField(default=0)
    rating_count = models.PositiveIntegerField("Sharhlar soni", default=0)
    completed_orders = models.PositiveIntegerField("Bajarilgan buyurtmalar", default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Usta profili"
        verbose_name_plural = "Usta profillari"

    @property
    def rating(self):
        """O'rtacha baho (1..5). Baho bo'lmasa 0."""
        if self.rating_count == 0:
            return 0.0
        return round(self.rating_sum / self.rating_count, 1)

    @property
    def is_new(self):
        """Cold start: dastlabki 5 ta buyurtmagacha "Yangi usta"."""
        return self.completed_orders < NEW_MASTER_ORDER_LIMIT

    def add_rating(self, stars):
        self.rating_sum += stars
        self.rating_count += 1
        self.save(update_fields=["rating_sum", "rating_count"])

    def __str__(self):
        return f"{self.user.display_name()} — {self.category}"

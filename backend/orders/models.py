from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from catalog.models import Category, MasterProfile


class Status(models.TextChoices):
    """Buyurtma holatlari (state machine). Qaysi holatdan qaysiga o'tish mumkinligi workflow.py da."""

    NEW = "new", "Yangi"
    ACCEPTED = "accepted", "Qabul qilindi"
    ON_THE_WAY = "on_the_way", "Yo'lda"
    IN_PROGRESS = "in_progress", "Bajarilmoqda"
    FINISHED = "finished", "Tugadi"
    CONFIRMED = "confirmed", "Tasdiqlandi"
    DISPUTE = "dispute", "Nizo"
    CANCELLED = "cancelled", "Bekor qilindi"


class Order(models.Model):
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders")
    master = models.ForeignKey(MasterProfile, on_delete=models.CASCADE, related_name="orders")
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    description = models.TextField("Muammo tavsifi")
    district = models.CharField("Tuman", max_length=50)
    address = models.CharField("Manzil", max_length=200, blank=True)
    when = models.CharField("Qachon", max_length=20, default="now")  # now / today / tomorrow
    is_sos = models.BooleanField("SOS buyurtma", default=False)
    price = models.PositiveIntegerField("Kelishilgan narx (so'm)", null=True, blank=True)

    status = models.CharField("Holat", max_length=20, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField("Tugagan vaqt", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Buyurtma"
        verbose_name_plural = "Buyurtmalar"

    @property
    def code(self):
        """Foydalanuvchiga ko'rinadigan raqam, masalan UT-10027."""
        return f"UT-{10000 + self.pk}"

    @property
    def is_active(self):
        return self.status not in (Status.CONFIRMED, Status.CANCELLED)

    def __str__(self):
        return f"{self.code} — {self.get_status_display()}"


class StatusLog(models.Model):
    """Holat o'zgarishlari tarixi. Kanban metrikalari (lead time, cycle time) shundan hisoblanadi."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="logs")
    from_status = models.CharField(max_length=20, choices=Status.choices, blank=True)
    to_status = models.CharField(max_length=20, choices=Status.choices)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class Review(models.Model):
    """Baho. Faqat tasdiqlangan buyurtmaga, bitta buyurtmaga bitta."""

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="review")
    stars = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Baho"
        verbose_name_plural = "Baholar"

    def __str__(self):
        return f"{self.order.code}: {self.stars}★"


class Complaint(models.Model):
    """Shikoyat / nizo. Admin ko'rib chiqadi."""

    class State(models.TextChoices):
        OPEN = "open", "Ochiq"
        RESOLVED = "resolved", "Hal qilindi"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="complaints")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    text = models.TextField("Shikoyat matni")
    state = models.CharField(max_length=10, choices=State.choices, default=State.OPEN)
    admin_note = models.TextField("Admin izohi", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Shikoyat"
        verbose_name_plural = "Shikoyatlar"

    def __str__(self):
        return f"{self.order.code}: {self.get_state_display()}"

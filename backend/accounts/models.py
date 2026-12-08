from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """UstaTop foydalanuvchisi. Har bir foydalanuvchining bitta roli bor."""

    class Role(models.TextChoices):
        CLIENT = "client", "Mijoz"
        MASTER = "master", "Usta"
        ADMIN = "admin", "Admin"

    role = models.CharField("Rol", max_length=10, choices=Role.choices, default=Role.CLIENT)
    phone = models.CharField("Telefon", max_length=20, blank=True)
    district = models.CharField("Tuman", max_length=50, blank=True)

    @property
    def is_client(self):
        return self.role == self.Role.CLIENT

    @property
    def is_master(self):
        return self.role == self.Role.MASTER

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def display_name(self):
        return self.get_full_name() or self.username

    def __str__(self):
        return f"{self.display_name()} ({self.get_role_display()})"

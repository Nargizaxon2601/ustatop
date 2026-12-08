from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class UstaTopUserAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "role", "phone", "district", "is_active")
    list_filter = ("role", "is_active", "district")
    search_fields = ("username", "first_name", "last_name", "phone")
    fieldsets = UserAdmin.fieldsets + (("UstaTop", {"fields": ("role", "phone", "district")}),)

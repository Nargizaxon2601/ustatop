from django.contrib import admin

from .models import Category, MasterProfile


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name_uz", "name_en", "name_ru", "slug", "position")
    list_editable = ("position",)


@admin.register(MasterProfile)
class MasterProfileAdmin(admin.ModelAdmin):
    list_display = ("__str__", "district", "is_verified", "is_available", "rating", "rating_count", "completed_orders")
    list_filter = ("is_verified", "is_available", "category", "district")
    search_fields = ("user__username", "user__first_name", "user__last_name")
    actions = ["approve"]

    @admin.action(description="Tanlangan ustalarni tasdiqlash")
    def approve(self, request, queryset):
        n = queryset.update(is_verified=True)
        self.message_user(request, f"{n} ta usta tasdiqlandi")

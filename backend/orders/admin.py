from django.contrib import admin

from . import workflow
from .models import Complaint, Order, Review, StatusLog


class StatusLogInline(admin.TabularInline):
    model = StatusLog
    extra = 0
    readonly_fields = ("from_status", "to_status", "changed_by", "note", "created_at")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("code", "client", "master", "category", "status", "is_sos", "created_at")
    list_filter = ("status", "is_sos", "category")
    search_fields = ("client__username", "master__user__username", "description")
    inlines = [StatusLogInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("order", "stars", "text", "created_at")


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("order", "author", "state", "created_at")
    list_filter = ("state",)
    actions = ["resolve_confirm", "resolve_cancel"]

    def _resolve(self, request, queryset, action):
        for complaint in queryset.filter(state=Complaint.State.OPEN):
            order = complaint.order
            if order.status == "dispute":
                workflow.apply_action(order, action, request.user, note="Admin qarori")
            complaint.state = Complaint.State.RESOLVED
            complaint.save(update_fields=["state"])

    @admin.action(description="Nizoni hal qilish: ishni tasdiqlash")
    def resolve_confirm(self, request, queryset):
        self._resolve(request, queryset, "resolve_confirm")

    @admin.action(description="Nizoni hal qilish: buyurtmani bekor qilish")
    def resolve_cancel(self, request, queryset):
        self._resolve(request, queryset, "resolve_cancel")

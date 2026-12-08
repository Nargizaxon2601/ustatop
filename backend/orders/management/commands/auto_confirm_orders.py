from django.core.management.base import BaseCommand

from orders.workflow import auto_confirm_overdue


class Command(BaseCommand):
    help = "'Tugadi' holatida 24 soatdan ortiq turgan buyurtmalarni avtomatik tasdiqlaydi (cron uchun)."

    def handle(self, *args, **options):
        n = auto_confirm_overdue()
        self.stdout.write(self.style.SUCCESS(f"{n} ta buyurtma avtomatik tasdiqlandi"))

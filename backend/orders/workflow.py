"""
Buyurtma holatlari mashinasi (state machine).

TRANSITIONS jadvali: qaysi holatda qaysi amal mumkin, kim bajaradi va
buyurtma qaysi holatga o'tadi. Jadvalda yo'q amal — taqiqlangan.

    Yangi ──accept──> Qabul qilindi ──on_the_way──> Yo'lda ──start──> Bajarilmoqda
      │                                                                    │
      └─decline/cancel─> Bekor qilindi                                  finish
                                                                           v
    Tasdiqlandi <──confirm (yoki 24 soatdan keyin avtomatik)── Tugadi ──dispute──> Nizo
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Complaint, Order, Status, StatusLog

CLIENT, MASTER, ADMIN, SYSTEM = "client", "master", "admin", "system"

# holat -> {amal: (yangi_holat, kim_bajara_oladi)}
TRANSITIONS = {
    Status.NEW: {
        "accept": (Status.ACCEPTED, {MASTER}),
        "decline": (Status.CANCELLED, {MASTER}),
        "cancel": (Status.CANCELLED, {CLIENT, ADMIN}),
    },
    Status.ACCEPTED: {
        "on_the_way": (Status.ON_THE_WAY, {MASTER}),
        "cancel": (Status.CANCELLED, {CLIENT, MASTER, ADMIN}),
    },
    Status.ON_THE_WAY: {
        "start": (Status.IN_PROGRESS, {MASTER}),
        "cancel": (Status.CANCELLED, {CLIENT, ADMIN}),
    },
    Status.IN_PROGRESS: {
        "finish": (Status.FINISHED, {MASTER}),
        "dispute": (Status.DISPUTE, {CLIENT, MASTER}),
    },
    Status.FINISHED: {
        "confirm": (Status.CONFIRMED, {CLIENT, SYSTEM}),
        "dispute": (Status.DISPUTE, {CLIENT}),
    },
    Status.DISPUTE: {
        "resolve_confirm": (Status.CONFIRMED, {ADMIN}),
        "resolve_cancel": (Status.CANCELLED, {ADMIN}),
    },
    Status.CONFIRMED: {},
    Status.CANCELLED: {},
}

# Usta raqami mijozga faqat shu holatlarda ko'rinadi (qabul qilingandan keyin)
PHONE_VISIBLE = {Status.ACCEPTED, Status.ON_THE_WAY, Status.IN_PROGRESS, Status.FINISHED, Status.CONFIRMED, Status.DISPUTE}


class TransitionError(Exception):
    """Bu amalni hozirgi holatda yoki bu rol bilan bajarib bo'lmaydi."""


def actor_role(user, order):
    """Foydalanuvchi shu buyurtmaga nisbatan kim: client, master yoki admin."""
    if user is None:
        return SYSTEM
    if user.is_admin_role:
        return ADMIN
    if order.client_id == user.id:
        return CLIENT
    if order.master.user_id == user.id:
        return MASTER
    return None


def allowed_actions(order, role):
    """Shu rol hozir bajarishi mumkin bo'lgan amallar ro'yxati."""
    return [a for a, (_, roles) in TRANSITIONS.get(order.status, {}).items() if role in roles]


@transaction.atomic
def apply_action(order, action, user=None, note=""):
    """
    Amalni bajaradi va buyurtmani yangi holatga o'tkazadi.
    user=None — tizim (masalan, avto-tasdiq).
    """
    role = actor_role(user, order)
    rule = TRANSITIONS.get(order.status, {}).get(action)
    if rule is None:
        raise TransitionError(f"'{order.get_status_display()}' holatida '{action}' amali mumkin emas")
    new_status, roles = rule
    if role not in roles:
        raise TransitionError("Bu amalni bajarishga ruxsatingiz yo'q")

    old_status = order.status
    order.status = new_status
    if new_status == Status.FINISHED:
        order.finished_at = timezone.now()
    order.save()

    StatusLog.objects.create(order=order, from_status=old_status, to_status=new_status, changed_by=user, note=note)

    if new_status == Status.CONFIRMED:
        # Bajarilgan buyurtmalar soni oshadi (cold start shu son bilan tugaydi)
        master = order.master
        master.completed_orders += 1
        master.save(update_fields=["completed_orders"])
    if new_status == Status.DISPUTE:
        Complaint.objects.create(order=order, author=user, text=note or "Nizo ochildi")
    if old_status == Status.DISPUTE:
        order.complaints.filter(state=Complaint.State.OPEN).update(state=Complaint.State.RESOLVED)
    return order


def auto_confirm_overdue(now=None):
    """'Tugadi' holatida 24 soatdan ortiq turgan buyurtmalarni tasdiqlaydi. Nechtasi tasdiqlanganini qaytaradi."""
    now = now or timezone.now()
    limit = now - timedelta(hours=settings.AUTO_CONFIRM_HOURS)
    overdue = Order.objects.filter(status=Status.FINISHED, finished_at__lte=limit)
    count = 0
    for order in overdue:
        apply_action(order, "confirm", user=None, note="24 soatdan keyin avtomatik tasdiqlandi")
        count += 1
    return count

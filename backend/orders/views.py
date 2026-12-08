from datetime import timedelta

from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import User
from catalog.districts import DEFAULT_DISTRICT, DISTRICTS
from catalog.models import Category, MasterProfile
from catalog.views import guess_category, master_json, ranked_masters
from config.api import error, login_required_json, ok, read_json, role_required, to_int

from . import workflow
from .models import Complaint, Order, Review, Status

# Frontenddagi 6 bosqichli kuzatuv shkalasi uchun holat raqami
STEP = {Status.NEW: 0, Status.ACCEPTED: 1, Status.ON_THE_WAY: 2, Status.IN_PROGRESS: 3,
        Status.FINISHED: 4, Status.CONFIRMED: 5, Status.DISPUTE: 4, Status.CANCELLED: 0}


def order_json(order, viewer):
    role = workflow.actor_role(viewer, order)
    phone_open = order.status in workflow.PHONE_VISIBLE
    data = {
        "id": order.id,
        "code": order.code,
        "status": order.status,
        "status_label": order.get_status_display(),
        "step": STEP[order.status],
        "category": order.category.slug,
        "description": order.description,
        "district": order.district,
        "address": order.address,
        "when": order.when,
        "is_sos": order.is_sos,
        "price": order.price,
        "created_at": order.created_at.isoformat(),
        "master": master_json(order.master),
        "client": {"name": order.client.display_name()},
        # Raqamlar faqat usta qabul qilgandan keyin ochiladi
        "master_phone": order.master.user.phone if phone_open else None,
        "client_phone": order.client.phone if phone_open and role in ("master", "admin") else None,
        "actions": workflow.allowed_actions(order, role),
        "can_review": role == "client" and order.status == Status.CONFIRMED and not hasattr(order, "review"),
        "review": {"stars": order.review.stars, "text": order.review.text} if hasattr(order, "review") else None,
        "log": [{"to": log.to_status, "label": log.get_to_status_display(), "at": log.created_at.isoformat()}
                for log in order.logs.all()],
    }
    return data


def orders_for(user):
    qs = Order.objects.select_related("master__user", "master__category", "client", "category")
    if user.is_admin_role:
        return qs
    if user.is_master:
        return qs.filter(master__user=user)
    return qs.filter(client=user)


def months_back(n):
    """Oxirgi n oyning (yil, oy) juftliklari, eskisidan yangisiga."""
    today = timezone.localdate()
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        out.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


def user_stats(user, qs):
    if user.is_master:
        profile = user.master_profile
        month_start = timezone.localdate().replace(day=1)
        monthly = [{"year": y, "month": m, "count": qs.filter(created_at__year=y, created_at__month=m).count()}
                   for y, m in months_back(6)]
        return {
            "new": qs.filter(status=Status.NEW).count(),
            "in_work": qs.filter(status__in=[Status.ACCEPTED, Status.ON_THE_WAY, Status.IN_PROGRESS]).count(),
            "rating": profile.rating,
            "earned_month": qs.filter(status=Status.CONFIRMED, updated_at__date__gte=month_start)
                              .aggregate(s=Sum("price"))["s"] or 0,
            "monthly": monthly,
        }
    return {
        "active": qs.exclude(status__in=[Status.CONFIRMED, Status.CANCELLED]).count(),
        "total": qs.count(),
        "masters": qs.values("master").distinct().count(),
        "spent": qs.filter(status=Status.CONFIRMED).aggregate(s=Sum("price"))["s"] or 0,
    }


@require_http_methods(["GET", "POST"])
@login_required_json
def orders(request):
    if request.method == "POST":
        return create_order(request)
    workflow.auto_confirm_overdue()
    qs = orders_for(request.user)
    return ok({
        "orders": [order_json(o, request.user) for o in qs[:50]],
        "stats": user_stats(request.user, qs) if not request.user.is_admin_role else None,
    })


def create_order(request):
    if not request.user.is_client:
        return error("Buyurtmani faqat mijoz bera oladi", 403)
    data = read_json(request)
    master = MasterProfile.objects.filter(pk=to_int(data.get("master_id")), is_verified=True).first()
    if master is None:
        return error("Usta topilmadi")
    description = (data.get("description") or "").strip()
    if not description:
        return error("Muammoni qisqacha yozing")
    district = data.get("district") if data.get("district") in DISTRICTS else (request.user.district or DEFAULT_DISTRICT)
    order = Order.objects.create(
        client=request.user, master=master, category=master.category, description=description[:2000],
        district=district, address=(data.get("address") or "")[:200],
        when=data.get("when") if data.get("when") in ("now", "today", "tomorrow") else "now",
        price=master.price_from * 1000,
    )
    order.logs.create(to_status=Status.NEW, changed_by=request.user)
    return ok({"order": order_json(order, request.user)}, status=201)


@require_GET
@login_required_json
def order_detail(request, pk):
    workflow.auto_confirm_overdue()
    order = get_object_or_404(orders_for(request.user), pk=pk)
    return ok({"order": order_json(order, request.user)})


@require_POST
@login_required_json
def order_action(request, pk):
    """Holatni o'zgartirish: {"action": "accept"} va h.k. (workflow.TRANSITIONS ga qarang)."""
    order = get_object_or_404(orders_for(request.user), pk=pk)
    data = read_json(request)
    try:
        workflow.apply_action(order, data.get("action", ""), request.user, note=(data.get("note") or "")[:200])
    except workflow.TransitionError as e:
        return error(str(e))
    return ok({"order": order_json(order, request.user)})


@require_POST
@role_required("client")
def order_review(request, pk):
    """Baho faqat tasdiqlangan buyurtmaga va faqat bir marta qo'yiladi."""
    order = get_object_or_404(Order, pk=pk, client=request.user)
    if order.status != Status.CONFIRMED:
        return error("Baho faqat tasdiqlangan buyurtmaga qo'yiladi")
    if hasattr(order, "review"):
        return error("Bu buyurtmaga baho allaqachon qo'yilgan")
    data = read_json(request)
    stars = to_int(data.get("stars"))
    if not 1 <= stars <= 5:
        return error("Baho 1 dan 5 gacha bo'lishi kerak")
    Review.objects.create(order=order, stars=stars, text=(data.get("text") or "")[:1000])
    order.master.add_rating(stars)
    order.refresh_from_db()
    return ok({"order": order_json(order, request.user)}, status=201)


@require_POST
@role_required("client")
def sos(request):
    """
    SOS: eng yaqin bo'sh ustaga darhol buyurtma.
    'Eng tez' rejimida eng yuqori ball olgan bo'sh usta tanlanadi.
    """
    data = read_json(request)
    district = data.get("district") if data.get("district") in DISTRICTS else (request.user.district or DEFAULT_DISTRICT)
    category = Category.objects.filter(slug=data.get("category")).first() or guess_category(data.get("description"))
    rows = ranked_masters(district, category, mode="fast", available_only=True)
    if not rows:
        return error("Hozir bo'sh usta topilmadi, birozdan keyin urinib ko'ring", 404)
    master = rows[0][0]
    order = Order.objects.create(
        client=request.user, master=master, category=master.category,
        description=(data.get("description") or "SOS: shoshilinch yordam kerak")[:2000],
        district=district, when="now", is_sos=True, price=master.price_from * 1000,
    )
    order.logs.create(to_status=Status.NEW, changed_by=request.user, note="SOS")
    return ok({"order": order_json(order, request.user), "notified": min(3, len(rows))}, status=201)


# ---------- Admin ----------

@require_GET
@role_required("admin")
def admin_overview(request):
    workflow.auto_confirm_overdue()
    month_ago = timezone.now() - timedelta(days=30)
    by_cat = (Order.objects.values("category__slug").annotate(n=Count("id")).order_by("-n"))
    pending = MasterProfile.objects.filter(is_verified=False).select_related("user", "category")
    complaints = Complaint.objects.filter(state=Complaint.State.OPEN).select_related("order", "author")
    return ok({
        "stats": {
            "users": User.objects.count(),
            "masters": MasterProfile.objects.filter(is_verified=True).count(),
            "orders_month": Order.objects.filter(created_at__gte=month_ago).count(),
            "disputes": complaints.count(),
        },
        "by_category": [{"category": r["category__slug"], "count": r["n"]} for r in by_cat],
        "pending_masters": [master_json(p) for p in pending],
        "complaints": [{"id": c.id, "order_id": c.order_id, "order": c.order.code, "author": c.author.display_name(),
                        "text": c.text, "created_at": c.created_at.isoformat()} for c in complaints],
    })


@require_POST
@role_required("admin")
def admin_approve_master(request, pk):
    profile = get_object_or_404(MasterProfile, pk=pk)
    profile.is_verified = True
    profile.save(update_fields=["is_verified"])
    return ok({"master": master_json(profile)})

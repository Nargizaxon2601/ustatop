from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.views.decorators.http import require_GET, require_POST

from catalog.districts import DISTRICTS, district_coords
from catalog.models import Category, MasterProfile
from config.api import error, ok, read_json, to_int

from .models import User


def user_json(user):
    if not user.is_authenticated:
        return None
    data = {
        "id": user.id,
        "username": user.username,
        "name": user.display_name(),
        "role": "admin" if user.is_admin_role else user.role,
        "phone": user.phone,
        "district": user.district,
    }
    profile = getattr(user, "master_profile", None) if user.is_master else None
    if profile:
        data["master_id"] = profile.id
        data["verified"] = profile.is_verified
        data["available"] = profile.is_available
        data["category"] = profile.category.slug
    return data


@require_GET
def me(request):
    return ok({"user": user_json(request.user)})


@require_POST
def login_view(request):
    data = read_json(request)
    user = authenticate(request, username=data.get("username", "").strip(), password=data.get("password", ""))
    if user is None:
        return error("Login yoki parol noto'g'ri", 400)
    login(request, user)
    return ok({"user": user_json(user)})


@require_POST
def logout_view(request):
    logout(request)
    return ok()


@require_POST
@transaction.atomic
def register(request):
    """Ro'yxatdan o'tish. Mijoz yoki usta bo'lish mumkin (admin faqat Django admin orqali)."""
    data = read_json(request)
    username = data.get("username", "").strip()
    password = data.get("password", "")
    role = data.get("role", "client")
    district = data.get("district") or "Chilonzor"

    if len(username) < 3:
        return error("Login kamida 3 ta belgidan iborat bo'lsin")
    if len(password) < 6:
        return error("Parol kamida 6 ta belgidan iborat bo'lsin")
    if role not in ("client", "master"):
        return error("Noto'g'ri rol")
    if district not in DISTRICTS:
        return error("Noto'g'ri tuman")
    if User.objects.filter(username__iexact=username).exists():
        return error("Bu login band")

    category = None
    if role == "master":
        category = Category.objects.filter(slug=data.get("category")).first()
        if category is None:
            return error("Usta uchun xizmat turini tanlang")

    user = User.objects.create_user(
        username=username, password=password, role=role,
        first_name=data.get("name", "").strip()[:150], phone=data.get("phone", "").strip()[:20], district=district,
    )
    if role == "master":
        lat, lng = district_coords(district)
        # Yangi usta admin tasdiqlaguncha qidiruvda ko'rinmaydi
        MasterProfile.objects.create(user=user, category=category, district=district, lat=lat, lng=lng,
                                     experience_years=max(0, min(60, to_int(data.get("experience_years")))))
    login(request, user)
    return ok({"user": user_json(user)}, status=201)

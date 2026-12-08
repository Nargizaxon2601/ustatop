"""JSON API uchun kichik yordamchi funksiyalar (Django REST Framework'siz, oddiy va tushunarli)."""
import json
from functools import wraps

from django.http import JsonResponse


def ok(data=None, status=200):
    return JsonResponse(data if data is not None else {"ok": True}, status=status, safe=False)


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def read_json(request):
    """So'rov tanasidagi JSON'ni lug'at ko'rinishida qaytaradi."""
    try:
        return json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return {}


def login_required_json(view):
    """Kirmagan foydalanuvchiga 401 JSON xato qaytaradi (login sahifasiga yo'naltirmaydi)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("Avval tizimga kiring", 401)
        return view(request, *args, **kwargs)
    return wrapper


def role_required(*roles):
    """Faqat ko'rsatilgan rollarga ruxsat beradi. 'admin' superuser'ni ham qamraydi."""
    def decorator(view):
        @wraps(view)
        @login_required_json
        def wrapper(request, *args, **kwargs):
            user = request.user
            allowed = user.role in roles or ("admin" in roles and user.is_admin_role)
            if not allowed:
                return error("Bu amal sizning rolingiz uchun emas", 403)
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

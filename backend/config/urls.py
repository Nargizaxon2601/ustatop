"""
UstaTop URL manzillari.

/            — frontend (index.html)
/css/, /js/  — frontend fayllari
/api/...     — JSON API
/admin/      — Django admin panel
"""
from django.conf import settings
from django.contrib import admin
from django.http import FileResponse
from django.urls import path, re_path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.static import serve

from accounts import views as accounts
from catalog import views as catalog
from orders import views as orders


@ensure_csrf_cookie
def index(request):
    """Frontend sahifasi. CSRF cookie ham shu yerda o'rnatiladi (POST so'rovlar uchun)."""
    return FileResponse(open(settings.FRONTEND_DIR / "index.html", "rb"), content_type="text/html")


api = [
    path("api/me/", accounts.me),
    path("api/auth/login/", accounts.login_view),
    path("api/auth/logout/", accounts.logout_view),
    path("api/auth/register/", accounts.register),
    path("api/categories/", catalog.categories),
    path("api/masters/", catalog.masters),
    path("api/masters/<int:pk>/", catalog.master_detail),
    path("api/master/availability/", catalog.toggle_available),
    path("api/orders/", orders.orders),
    path("api/orders/<int:pk>/", orders.order_detail),
    path("api/orders/<int:pk>/action/", orders.order_action),
    path("api/orders/<int:pk>/review/", orders.order_review),
    path("api/sos/", orders.sos),
    path("api/admin/overview/", orders.admin_overview),
    path("api/admin/masters/<int:pk>/approve/", orders.admin_approve_master),
]

urlpatterns = [
    path("", index),
    path("admin/", admin.site.urls),
    *api,
    # Frontend fayllari (o'quv loyihasi uchun Django o'zi beradi)
    re_path(r"^css/(?P<path>.*)$", serve, {"document_root": settings.FRONTEND_DIR / "css"}),
    re_path(r"^js/(?P<path>.*)$", serve, {"document_root": settings.FRONTEND_DIR / "js"}),
]

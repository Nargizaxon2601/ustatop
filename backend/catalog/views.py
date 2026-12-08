from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_POST

from config.api import ok, read_json, role_required

from . import smartmatch
from .districts import DEFAULT_DISTRICT, DISTRICTS, district_coords, distance_km
from .models import Category, MasterProfile


def category_json(cat, count=None):
    data = {"slug": cat.slug, "icon": cat.icon, "name": {"uz": cat.name_uz, "en": cat.name_en, "ru": cat.name_ru}}
    if count is not None:
        data["count"] = count
    return data


def guess_category(text):
    """Matndan kategoriyani topadi: 'kran oqyapti' -> santexnik."""
    text = (text or "").lower()
    for cat in Category.objects.all():
        for word in cat.keywords.split(","):
            word = word.strip().lower()
            if word and word in text:
                return cat
    return None


def master_json(profile, crit=None, scores=None, km=None):
    """Usta ma'lumotlari. Maydon nomlari frontenddagi (js/app.js) bilan bir xil."""
    user = profile.user
    return {
        "id": profile.id,
        "n": user.display_name(),
        "c": profile.category.slug,
        "r": profile.rating,
        "rv": profile.rating_count,
        "km": round(km, 1) if km is not None else None,
        "free": 1 if profile.is_available else 0,
        "yrs": profile.experience_years,
        "resp": profile.avg_response_min,
        "p": profile.price_from,
        "done": profile.completed_orders,
        "nw": 1 if profile.is_new else 0,
        "district": profile.district,
        "bio": profile.bio,
        "crit": crit,
        "scores": scores,
    }


def ranked_masters(district=DEFAULT_DISTRICT, category=None, mode="bal", available_only=False):
    """Tasdiqlangan ustalarni SmartMatch bo'yicha saralab beradi: [(profile, crit, scores, km), ...]"""
    qs = MasterProfile.objects.filter(is_verified=True, user__is_active=True).select_related("user", "category")
    if category:
        qs = qs.filter(category=category)
    if available_only:
        qs = qs.filter(is_available=True)

    lat, lng = district_coords(district)
    profiles = {p.id: p for p in qs}
    candidates = []
    for p in profiles.values():
        km = distance_km(lat, lng, p.lat, p.lng)
        candidates.append(smartmatch.Candidate(
            id=p.id, rating=p.rating, distance_km=km, is_available=p.is_available,
            experience_years=p.experience_years, avg_response_min=p.avg_response_min,
            price_from=p.price_from, is_new=p.is_new,
        ))
    rows = smartmatch.rank(candidates, mode)
    return [(profiles[c.id], crit, scores, c.distance_km) for c, crit, scores in rows]


@require_GET
def categories(request):
    counts = dict(MasterProfile.objects.filter(is_verified=True).values_list("category__slug").annotate(n=Count("id")))
    return ok({
        "categories": [category_json(c, counts.get(c.slug, 0)) for c in Category.objects.all()],
        "districts": list(DISTRICTS),
    })


@require_GET
def masters(request):
    """
    Ustalar ro'yxati SmartMatch bo'yicha.
    Parametrlar: ?category=pipe&district=Chilonzor&mode=bal&q=kran+oqyapti
    """
    district = request.GET.get("district") or DEFAULT_DISTRICT
    mode = request.GET.get("mode") if request.GET.get("mode") in smartmatch.MODES else "bal"
    category = Category.objects.filter(slug=request.GET.get("category")).first()
    guessed = None
    if not category and request.GET.get("q"):
        category = guessed = guess_category(request.GET["q"])

    rows = ranked_masters(district, category, mode)
    return ok({
        "mode": mode,
        "district": district,
        "category": category.slug if category else "",
        "guessed_category": guessed.slug if guessed else "",
        "weights": smartmatch.MODES,
        "masters": [master_json(p, crit, scores, km) for p, crit, scores, km in rows],
    })


@require_GET
def master_detail(request, pk):
    profile = get_object_or_404(MasterProfile.objects.select_related("user", "category"), pk=pk, is_verified=True)
    district = request.GET.get("district") or DEFAULT_DISTRICT
    # Ballni shu kategoriyadagi boshqa ustalar bilan solishtirib hisoblaymiz
    row = next((r for r in ranked_masters(district, profile.category) if r[0].id == profile.id), None)
    data = master_json(profile, row[1], row[2], row[3]) if row else master_json(profile)
    reviews = (profile.orders.filter(review__isnull=False).select_related("review", "client")
               .order_by("-review__created_at")[:10])
    data["reviews"] = [
        {"author": o.client.first_name or o.client.username, "stars": o.review.stars, "text": o.review.text}
        for o in reviews
    ]
    return ok({"master": data})


@require_POST
@role_required("master")
def toggle_available(request):
    """Usta o'zini 'bo'sh' yoki 'band' qilib belgilaydi."""
    profile = request.user.master_profile
    data = read_json(request)
    profile.is_available = bool(data.get("available", not profile.is_available))
    profile.save(update_fields=["is_available"])
    return ok({"available": profile.is_available})

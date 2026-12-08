"""
Toshkent tumanlari va ularning taxminiy markaz koordinatalari.

MVP'da xarita yo'q, shuning uchun mijoz tumanini tanlaydi va masofa
tuman markazidan ustagacha hisoblanadi. Keyingi bosqichda bu joyga
haqiqiy geolokatsiya (xarita) keladi.
"""
import math

DISTRICTS = {
    "Chilonzor": (41.2756, 69.2034),
    "Yunusobod": (41.3640, 69.2847),
    "Mirzo Ulug'bek": (41.3380, 69.3346),
    "Yakkasaroy": (41.2860, 69.2560),
    "Sergeli": (41.2270, 69.2190),
    "Olmazor": (41.3500, 69.2100),
    "Shayxontohur": (41.3260, 69.2280),
    "Mirobod": (41.2950, 69.2800),
    "Yashnobod": (41.2930, 69.3400),
    "Uchtepa": (41.2950, 69.1700),
}

DEFAULT_DISTRICT = "Chilonzor"


def district_coords(name):
    """Tuman nomi bo'yicha (lat, lng). Noma'lum tuman bo'lsa, standart tuman."""
    return DISTRICTS.get(name, DISTRICTS[DEFAULT_DISTRICT])


def distance_km(lat1, lng1, lat2, lng2):
    """Ikki nuqta orasidagi masofa (km), Haversine formulasi."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

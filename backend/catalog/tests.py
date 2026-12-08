"""SmartMatch testlari: python manage.py test"""
from django.test import TestCase

from accounts.models import User
from catalog import smartmatch
from catalog.districts import DISTRICTS
from catalog.models import Category, MasterProfile
from catalog.smartmatch import Candidate, criteria, rank, score


def cand(id, **kw):
    data = dict(rating=4.5, distance_km=2, is_available=True, experience_years=5,
                avg_response_min=10, price_from=100, is_new=False)
    data.update(kw)
    return Candidate(id=id, **data)


class SmartMatchFormulaTests(TestCase):
    def test_weights_sum_to_one(self):
        for mode, weights in smartmatch.MODES.items():
            self.assertAlmostEqual(sum(weights.values()), 1.0, msg=mode)

    def test_balanced_formula_matches_concept(self):
        # R=4.5/5=0.9, Y=1-2/10=0.8, B=1, T=6/15=0.4, V=1-15/30=0.5
        c = cand(1, rating=4.5, distance_km=2, experience_years=6, avg_response_min=15)
        crit = criteria(c, min_price=100)
        expected = 0.35 * 0.9 + 0.25 * 0.8 + 0.20 * 1 + 0.10 * 0.4 + 0.10 * 0.5
        self.assertAlmostEqual(score(crit, "bal"), round(expected, 4))

    def test_distance_over_10_km_gives_zero(self):
        self.assertEqual(criteria(cand(1, distance_km=12), 100)["Y"], 0)

    def test_busy_master_gets_lower_availability(self):
        self.assertEqual(criteria(cand(1, is_available=False), 100)["B"], 0.3)

    def test_criteria_are_between_0_and_1(self):
        c = cand(1, experience_years=40, avg_response_min=90, rating=5)
        for key, value in criteria(c, 100).items():
            self.assertTrue(0 <= value <= 1, key)

    def test_new_master_gets_default_rating_and_bonus(self):
        new = cand(1, rating=0, is_new=True)
        crit = criteria(new, 100)
        self.assertEqual(crit["R"], 0.8)
        self.assertAlmostEqual(score(crit, "bal", is_new=True), round(score(crit, "bal") + 0.05, 4))

    def test_cheap_mode_prefers_lower_price(self):
        cheap, pricey = cand(1, price_from=50), cand(2, price_from=150)
        self.assertEqual(rank([pricey, cheap], "cheap")[0][0].id, 1)

    def test_fast_mode_prefers_closer_master(self):
        near, far = cand(1, distance_km=0.5, rating=4.3), cand(2, distance_km=8, rating=5)
        self.assertEqual(rank([far, near], "fast")[0][0].id, 1)

    def test_best_mode_prefers_rating(self):
        star, near = cand(1, rating=5, distance_km=6), cand(2, rating=4.0, distance_km=0.5)
        self.assertEqual(rank([near, star], "best")[0][0].id, 1)

    def test_one_new_master_in_every_ten(self):
        good = [cand(i, rating=5, distance_km=0.1, experience_years=15) for i in range(1, 13)]
        weak_new = cand(99, rating=0, distance_km=9.5, is_new=True, is_available=False)
        ranked = rank(good + [weak_new])
        top10 = [row[0].id for row in ranked[:10]]
        self.assertIn(99, top10)

    def test_empty_list(self):
        self.assertEqual(rank([]), [])


class MastersApiTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(slug="pipe", name_uz="Santexnik", name_en="Plumber", name_ru="Сантехник",
                                           keywords="kran,suv")
        lat, lng = DISTRICTS["Chilonzor"]

        def master(name, verified=True, north=0.0):
            user = User.objects.create_user(name, password="x123456", role="master", first_name=name)
            return MasterProfile.objects.create(user=user, category=self.cat, district="Chilonzor",
                                                lat=lat + north, lng=lng, is_verified=verified,
                                                rating_sum=45, rating_count=10, completed_orders=20)
        self.near = master("near")
        self.far = master("far", north=0.08)  # ~9 km shimolda
        self.hidden = master("hidden", verified=False)

    def test_only_verified_masters_listed_and_sorted(self):
        data = self.client.get("/api/masters/?district=Chilonzor").json()
        ids = [m["id"] for m in data["masters"]]
        self.assertEqual(ids, [self.near.id, self.far.id])
        self.assertGreater(data["masters"][0]["scores"]["bal"], data["masters"][1]["scores"]["bal"])

    def test_text_search_guesses_category(self):
        data = self.client.get("/api/masters/?q=Oshxonada+kran+oqyapti").json()
        self.assertEqual(data["guessed_category"], "pipe")

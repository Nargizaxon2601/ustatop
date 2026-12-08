import json

from django.test import TestCase

from catalog.models import Category, MasterProfile


class AuthApiTests(TestCase):
    def setUp(self):
        Category.objects.create(slug="el", name_uz="Elektrik", name_en="Electrician", name_ru="Электрик")

    def post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type="application/json")

    def test_register_client_and_login(self):
        r = self.post("/api/auth/register/", {"username": "ali", "password": "secret1", "role": "client"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.get("/api/me/").json()["user"]["role"], "client")
        self.post("/api/auth/logout/", {})
        self.assertIsNone(self.client.get("/api/me/").json()["user"])
        self.assertEqual(self.post("/api/auth/login/", {"username": "ali", "password": "secret1"}).status_code, 200)
        self.assertEqual(self.post("/api/auth/login/", {"username": "ali", "password": "wrong"}).status_code, 400)

    def test_new_master_waits_for_admin_approval(self):
        r = self.post("/api/auth/register/", {"username": "usta1", "password": "secret1", "role": "master",
                                              "category": "el", "district": "Yunusobod"})
        self.assertEqual(r.status_code, 201)
        profile = MasterProfile.objects.get(user__username="usta1")
        self.assertFalse(profile.is_verified)
        self.assertEqual(self.client.get("/api/masters/").json()["masters"], [])

    def test_cannot_register_as_admin(self):
        r = self.post("/api/auth/register/", {"username": "hacker", "password": "secret1", "role": "admin"})
        self.assertEqual(r.status_code, 400)

    def test_admin_api_forbidden_for_client(self):
        self.post("/api/auth/register/", {"username": "ali", "password": "secret1", "role": "client"})
        self.assertEqual(self.client.get("/api/admin/overview/").status_code, 403)

"""Buyurtma holatlari, baho va telefon raqami qoidalari testlari: python manage.py test"""
import json
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from catalog.models import Category, MasterProfile
from orders import workflow
from orders.models import Complaint, Order, Status


class OrderTestBase(TestCase):
    def setUp(self):
        cat = Category.objects.create(slug="pipe", name_uz="Santexnik", name_en="Plumber", name_ru="Сантехник")
        self.client_user = User.objects.create_user("mijoz", password="demo12345", role="client")
        self.master_user = User.objects.create_user("usta", password="demo12345", role="master", phone="+998901112233")
        self.admin_user = User.objects.create_user("boss", password="demo12345", role="admin")
        self.other = User.objects.create_user("begona", password="demo12345", role="client")
        self.profile = MasterProfile.objects.create(user=self.master_user, category=cat, district="Chilonzor",
                                                    lat=41.27, lng=69.2, is_verified=True)
        self.order = Order.objects.create(client=self.client_user, master=self.profile, category=cat,
                                          description="Kran oqyapti", district="Chilonzor", price=80000)

    def act(self, user, action, order=None):
        return workflow.apply_action(order or self.order, action, user)

    def post(self, user, url, data):
        self.client.force_login(user)
        return self.client.post(url, json.dumps(data), content_type="application/json")


class TransitionTests(OrderTestBase):
    def test_happy_path(self):
        for user, action, status in [
            (self.master_user, "accept", Status.ACCEPTED),
            (self.master_user, "on_the_way", Status.ON_THE_WAY),
            (self.master_user, "start", Status.IN_PROGRESS),
            (self.master_user, "finish", Status.FINISHED),
            (self.client_user, "confirm", Status.CONFIRMED),
        ]:
            self.act(user, action)
            self.assertEqual(self.order.status, status)
        self.assertEqual(self.order.logs.count(), 5)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.completed_orders, 1)

    def test_cannot_skip_states(self):
        with self.assertRaises(workflow.TransitionError):
            self.act(self.master_user, "finish")

    def test_client_cannot_accept(self):
        with self.assertRaises(workflow.TransitionError):
            self.act(self.client_user, "accept")

    def test_master_cannot_confirm_own_work(self):
        for a in ["accept", "on_the_way", "start", "finish"]:
            self.act(self.master_user, a)
        with self.assertRaises(workflow.TransitionError):
            self.act(self.master_user, "confirm")

    def test_cannot_cancel_after_work_started(self):
        for a in ["accept", "on_the_way", "start"]:
            self.act(self.master_user, a)
        with self.assertRaises(workflow.TransitionError):
            self.act(self.client_user, "cancel")

    def test_final_states_have_no_actions(self):
        self.act(self.client_user, "cancel")
        self.assertEqual(workflow.allowed_actions(self.order, "client"), [])
        self.assertEqual(workflow.allowed_actions(self.order, "master"), [])

    def test_dispute_creates_complaint_and_admin_resolves(self):
        for a in ["accept", "on_the_way", "start", "finish"]:
            self.act(self.master_user, a)
        workflow.apply_action(self.order, "dispute", self.client_user, note="Kran yana oqyapti")
        self.assertEqual(self.order.status, Status.DISPUTE)
        self.assertEqual(Complaint.objects.filter(state="open").count(), 1)
        with self.assertRaises(workflow.TransitionError):
            self.act(self.client_user, "resolve_confirm")
        self.act(self.admin_user, "resolve_cancel")
        self.assertEqual(self.order.status, Status.CANCELLED)
        self.assertEqual(Complaint.objects.filter(state="open").count(), 0)

    def test_auto_confirm_after_24_hours(self):
        for a in ["accept", "on_the_way", "start", "finish"]:
            self.act(self.master_user, a)
        self.assertEqual(workflow.auto_confirm_overdue(), 0)  # hali erta
        later = timezone.now() + timedelta(hours=25)
        self.assertEqual(workflow.auto_confirm_overdue(now=later), 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Status.CONFIRMED)


class ApiRulesTests(OrderTestBase):
    url = "/api/orders/{}/"

    def get_order(self, user):
        self.client.force_login(user)
        return self.client.get(self.url.format(self.order.id)).json()["order"]

    def test_phone_hidden_until_master_accepts(self):
        self.assertIsNone(self.get_order(self.client_user)["master_phone"])
        self.act(self.master_user, "accept")
        self.assertEqual(self.get_order(self.client_user)["master_phone"], "+998901112233")

    def test_stranger_cannot_see_order(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url.format(self.order.id)).status_code, 404)

    def test_action_endpoint_rejects_wrong_role(self):
        r = self.post(self.client_user, f"/api/orders/{self.order.id}/action/", {"action": "accept"})
        self.assertEqual(r.status_code, 400)
        r = self.post(self.master_user, f"/api/orders/{self.order.id}/action/", {"action": "accept"})
        self.assertEqual(r.json()["order"]["status"], "accepted")

    def test_review_only_after_confirmation_and_once(self):
        url = f"/api/orders/{self.order.id}/review/"
        self.assertEqual(self.post(self.client_user, url, {"stars": 5}).status_code, 400)
        for a in ["accept", "on_the_way", "start", "finish"]:
            self.act(self.master_user, a)
        self.act(self.client_user, "confirm")
        self.assertEqual(self.post(self.client_user, url, {"stars": 4}).status_code, 201)
        self.assertEqual(self.post(self.client_user, url, {"stars": 5}).status_code, 400)
        self.profile.refresh_from_db()
        self.assertEqual((self.profile.rating_count, self.profile.rating), (1, 4.0))

    def test_only_client_creates_orders(self):
        data = {"master_id": self.profile.id, "description": "Rozetka"}
        self.assertEqual(self.post(self.master_user, "/api/orders/", data).status_code, 403)
        self.assertEqual(self.post(self.client_user, "/api/orders/", data).status_code, 201)

    def test_sos_picks_available_master(self):
        r = self.post(self.client_user, "/api/sos/", {"category": "pipe", "district": "Chilonzor"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()["order"]["is_sos"])
        self.profile.is_available = False
        self.profile.save()
        r = self.post(self.client_user, "/api/sos/", {"category": "pipe"})
        self.assertEqual(r.status_code, 404)

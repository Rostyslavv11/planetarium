from datetime import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APIClient

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    Reservation,
    ShowSession,
    ShowTheme,
    Ticket,
)

ASTRONOMY_SHOW_URL = reverse("planetarium:astronomyshow-list")
SHOW_SESSION_URL = reverse("planetarium:showsession-list")
RESERVATION_URL = reverse("planetarium:reservation-list")


def sample_user(**params):
    defaults = {
        "email": "user@example.com",
        "password": "testpass123",
    }
    defaults.update(params)
    return get_user_model().objects.create_user(**defaults)


def sample_staff(**params):
    defaults = {
        "email": "admin@example.com",
        "password": "testpass123",
        "is_staff": True,
    }
    defaults.update(params)
    return get_user_model().objects.create_user(**defaults)


def sample_astronomy_show(**params):
    defaults = {"title": "Sample show", "description": "Sample description"}
    defaults.update(params)
    return AstronomyShow.objects.create(**defaults)


def sample_show_theme(**params):
    defaults = {"name": "Space"}
    defaults.update(params)
    return ShowTheme.objects.create(**defaults)


def sample_planetarium_dome(**params):
    defaults = {"name": "Blue", "rows": 10, "seats_in_row": 12}
    defaults.update(params)
    return PlanetariumDome.objects.create(**defaults)


def sample_show_session(**params):
    astronomy_show = params.pop("astronomy_show", sample_astronomy_show())
    planetarium_dome = params.pop(
        "planetarium_dome",
        sample_planetarium_dome()
    )
    defaults = {
        "show_time": timezone.now(),
        "astronomy_show": astronomy_show,
        "planetarium_dome": planetarium_dome,
    }
    defaults.update(params)
    return ShowSession.objects.create(**defaults)


def sample_reservation(user, **params):
    defaults = {"user": user}
    defaults.update(params)
    return Reservation.objects.create(**defaults)


def sample_ticket(reservation, show_session, **params):
    defaults = {"row": 1, "seat": 1}
    defaults.update(params)
    return Ticket.objects.create(
        reservation=reservation, show_session=show_session, **defaults
    )


class UnauthenticatedPlanetariumApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_auth_required_show_sessions(self):
        res = self.client.get(SHOW_SESSION_URL)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_auth_required_reservations(self):
        res = self.client.get(RESERVATION_URL)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedAstronomyShowApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = sample_user()
        self.client.force_authenticate(self.user)

    def test_astronomy_show_list(self):
        show = sample_astronomy_show()
        theme = sample_show_theme()
        theme.astronomy_show.add(show)

        res = self.client.get(ASTRONOMY_SHOW_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"][0]["id"], show.id)
        self.assertIn(theme.name, res.data["results"][0]["themes"])

    def test_astronomy_show_detail(self):
        show = sample_astronomy_show()
        theme = sample_show_theme()
        theme.astronomy_show.add(show)

        url = reverse("planetarium:astronomyshow-detail", args=[show.id])
        res = self.client.get(url)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["id"], show.id)
        self.assertEqual(res.data["themes"][0]["name"], theme.name)

    def test_filter_astronomy_shows_by_title(self):
        show1 = sample_astronomy_show(title="Galaxy Show")
        show2 = sample_astronomy_show(title="Ocean Show")

        res = self.client.get(ASTRONOMY_SHOW_URL, {"title": "galaxy"})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in res.data["results"]]
        self.assertIn(show1.id, ids)
        self.assertNotIn(show2.id, ids)

    def test_filter_astronomy_shows_by_theme(self):
        show1 = sample_astronomy_show(title="Galaxy Show")
        show2 = sample_astronomy_show(title="Ocean Show")
        theme = sample_show_theme(name="Science")
        theme.astronomy_show.add(show1)

        res = self.client.get(ASTRONOMY_SHOW_URL, {"themes": str(theme.id)})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in res.data["results"]]
        self.assertIn(show1.id, ids)
        self.assertNotIn(show2.id, ids)


class AuthenticatedShowSessionApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = sample_user()
        self.client.force_authenticate(self.user)

    def test_show_session_list(self):
        session = sample_show_session()

        res = self.client.get(SHOW_SESSION_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"][0]["id"], session.id)
        self.assertIn("tickets_available", res.data["results"][0].keys())

    def test_show_session_detail_shows_taken_places(self):
        session = sample_show_session()
        reservation = sample_reservation(self.user)
        sample_ticket(reservation, session)

        url = reverse("planetarium:showsession-detail", args=[session.id])
        res = self.client.get(url)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("taken_places", res.data)
        self.assertEqual(res.data["taken_places"][0]["row"], 1)

    def test_filter_show_sessions_by_date(self):
        show = sample_astronomy_show()
        dome = sample_planetarium_dome()
        session1 = sample_show_session(
            astronomy_show=show,
            planetarium_dome=dome,
            show_time=timezone.make_aware(datetime(2026, 1, 1, 12, 0, 0)),
        )
        session2 = sample_show_session(
            astronomy_show=show,
            planetarium_dome=dome,
            show_time=timezone.make_aware(datetime(2026, 1, 2, 12, 0, 0)),
        )

        res = self.client.get(SHOW_SESSION_URL, {"date": "2026-01-01"})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in res.data["results"]]
        self.assertIn(session1.id, ids)
        self.assertNotIn(session2.id, ids)

    def test_filter_show_sessions_by_astronomy_show(self):
        session1 = sample_show_session()
        session2 = sample_show_session()

        res = self.client.get(
            SHOW_SESSION_URL, {
                "astronomy_show": str(session1.astronomy_show.id)
            }
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in res.data["results"]]
        self.assertIn(session1.id, ids)
        self.assertNotIn(session2.id, ids)


class AuthenticatedReservationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = sample_user()
        self.client.force_authenticate(self.user)

    def test_reservation_list_limited_to_user(self):
        reservation1 = sample_reservation(self.user)
        reservation2 = sample_reservation(
            sample_user(email="other@example.com")
        )
        sample_ticket(reservation1, sample_show_session())
        sample_ticket(reservation2, sample_show_session())

        res = self.client.get(RESERVATION_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data["results"]), 1)
        self.assertEqual(res.data["results"][0]["id"], reservation1.id)

    def test_create_reservation_forbidden_for_non_staff(self):
        session = sample_show_session()
        payload = {
            "tickets": [{"row": 1, "seat": 1, "show_session": session.id}]
        }

        res = self.client.post(RESERVATION_URL, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminReservationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = sample_staff()
        self.client.force_authenticate(self.user)

    def test_create_reservation(self):
        session = sample_show_session()
        payload = {
            "tickets": [{"row": 1, "seat": 1, "show_session": session.id}]
        }

        res = self.client.post(RESERVATION_URL, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["tickets"][0]["row"], 1)
        self.assertEqual(Ticket.objects.count(), 1)

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class ShowSession(models.Model):
    astronomy_show = models.ForeignKey(
        "AstronomyShow",
        on_delete=models.CASCADE,
        related_name="show_sessions"
    )
    planetarium_dome = models.ForeignKey(
        "PlanetariumDome",
        on_delete=models.CASCADE,
        related_name="show_sessions"
    )
    show_time = models.DateTimeField()

    class Meta:
        ordering = ["-show_time"]

    def __str__(self):
        return str(self.astronomy_show)


class PlanetariumDome(models.Model):
    name = models.CharField(max_length=100)
    rows = models.IntegerField()
    seats_in_row = models.IntegerField()

    def __str__(self):
        return self.name


class AstronomyShow(models.Model):
    title = models.CharField(max_length=100)
    description = models.TextField()

    def __str__(self):
        return self.title


class ShowTheme(models.Model):
    name = models.CharField(max_length=100)
    astronomy_show = models.ManyToManyField(
        AstronomyShow,
        related_name="themes"
    )

    def __str__(self):
        return self.name


class Ticket(models.Model):
    row = models.IntegerField()
    seat = models.IntegerField()
    show_session = models.ForeignKey(
        ShowSession, on_delete=models.CASCADE, related_name="tickets"
    )
    reservation = models.ForeignKey(
        "Reservation", on_delete=models.CASCADE, related_name="tickets"
    )

    @staticmethod
    def validate_ticket(row, seat, planetarium_dome, error_to_raise):
        for value, field_name, max_name in [
            (row, "row", "rows"),
            (seat, "seat", "seats_in_row"),
        ]:
            max_value = getattr(planetarium_dome, max_name)
            if not (1 <= value <= max_value):
                raise error_to_raise(
                    {
                        field_name: f"{field_name} "
                        f"number must be in available range: "
                        f"(1, {max_name}): "
                        f"(1, {max_value})"
                    }
                )

    def clean(self):
        if (self.show_session_id is None
                or self.row is None
                or self.seat is None):
            return
        Ticket.validate_ticket(
            self.row,
            self.seat,
            self.show_session.planetarium_dome,
            ValidationError,
        )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Row: {self.row}, Seat: {self.seat}, {self.show_session}"

    class Meta:
        unique_together = ("show_session", "row", "seat")
        ordering = ["row", "seat"]


class Reservation(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reservations"
    )

    class Meta:
        ordering = ["-created_at"]

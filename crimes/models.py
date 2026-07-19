from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class Crime(models.Model):
    """One row per crime record, mirrors the source CSV."""

    report_number = models.IntegerField(unique=True)
    date_reported = models.DateTimeField()
    date_of_occurrence = models.DateTimeField(db_index=True)
    time_of_occurrence = models.DateTimeField(null=True, blank=True)
    city = models.CharField(max_length=100, db_index=True)
    crime_code = models.IntegerField()
    crime_description = models.CharField(max_length=100, db_index=True)
    victim_age = models.IntegerField()
    victim_gender = models.CharField(max_length=5)
    weapon_used = models.CharField(max_length=50, null=True, blank=True)
    crime_domain = models.CharField(max_length=50)
    police_deployed = models.IntegerField()
    case_closed = models.CharField(max_length=3)  # "Yes" / "No"
    date_case_closed = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["city", "date_of_occurrence"]),
        ]

    def __str__(self):
        return f"{self.report_number} - {self.city} - {self.crime_description}"
    
    submitted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(
        max_length=10,
        choices=[("approved","Approved"), ("pending","Pending"), ("rejected", "Rejected")],
        default="approved" # your existing 40,160 CSV rows stay visible
    )


class CityRiskProfile(models.Model):
    """Cached, precomputed risk score per city — recomputed by a management command."""

    ZONE_CHOICES = [("Red", "Red"), ("Yellow", "Yellow"), ("Green", "Green")]

    city = models.CharField(max_length=100, unique=True)
    latitude = models.FloatField()
    longitude = models.FloatField()

    total_crimes = models.IntegerField()
    severity_score = models.FloatField()      # avg severity of crimes in this city (0-1 normalized)
    volume_score = models.FloatField()        # crime count normalized across cities (0-1)
    weapon_rate = models.FloatField()         # % of crimes involving a weapon
    unresolved_rate = models.FloatField()     # % of cases NOT closed
    trend_score = models.FloatField()         # recent 6mo vs previous 6mo % change, normalized (0-1)

    risk_score = models.FloatField(db_index=True)   # final weighted 0-1 score
    zone = models.CharField(max_length=10, choices=ZONE_CHOICES, db_index=True)

    predicted_next_month_crimes = models.FloatField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.city} - {self.zone} ({self.risk_score:.2f})"


class Profile(models.Model):
    ROLE_CHOICES=[
        ("public", "Public"),
        ("police", "Police"),
        ("admin", "admin"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="public")

    def __str__(self):
        return f"{self.user.username} ({self.role})"
    
@receiver(post_save, sender = User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user = instance)
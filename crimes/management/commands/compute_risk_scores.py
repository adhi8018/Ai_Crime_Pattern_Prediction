"""
Usage:
    python manage.py compute_risk_scores

Recomputes CityRiskProfile from whatever is currently in the Crime table.
Run this again any time new crime data is loaded.
"""
from django.core.management.base import BaseCommand

from crimes.models import Crime, CityRiskProfile
from crimes.ml.risk_scoring import build_dataframe_from_queryset, compute_city_profiles


class Command(BaseCommand):
    help = "Recompute per-city risk scores and zones from the Crime table."

    def handle(self, *args, **options):
        df = build_dataframe_from_queryset(Crime.objects.filter(status="approved"))
        if df.empty:
            self.stdout.write(self.style.ERROR(
                "No Crime rows found. Run `python manage.py load_crime_data` first."
            ))
            return

        profiles = compute_city_profiles(df)

        for p in profiles:
            CityRiskProfile.objects.update_or_create(
                city=p["city"],
                defaults={
                    "latitude": p["latitude"],
                    "longitude": p["longitude"],
                    "total_crimes": p["total_crimes"],
                    "severity_score": round(float(p["severity_score"]), 4),
                    "volume_score": round(float(p["volume_score"]), 4),
                    "weapon_rate": p["weapon_rate"],
                    "unresolved_rate": p["unresolved_rate"],
                    "trend_score": round(float(p["trend_score"]), 4),
                    "risk_score": round(float(p["risk_score"]), 4),
                    "zone": str(p["zone"]),
                    "predicted_next_month_crimes": p["predicted_next_month_crimes"],
                },
            )

        self.stdout.write(self.style.SUCCESS(
            f"Computed risk scores for {len(profiles)} cities."
        ))
        for p in sorted(profiles, key=lambda x: -x["risk_score"])[:5]:
            self.stdout.write(f"  {p['city']:<15} risk={p['risk_score']:.3f}  zone={p['zone']}")

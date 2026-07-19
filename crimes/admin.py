from django.contrib import admin
from .models import Crime, CityRiskProfile, Profile


@admin.register(Crime)
class CrimeAdmin(admin.ModelAdmin):
    list_display = (
        "report_number", "city", "crime_description", "crime_domain",
        "date_of_occurrence", "weapon_used", "case_closed",
    )
    list_filter = ("city", "crime_domain", "case_closed", "weapon_used", "status")
    search_fields = ("report_number", "city", "crime_description")


@admin.register(CityRiskProfile)
class CityRiskProfileAdmin(admin.ModelAdmin):
    list_display = (
        "city", "zone", "risk_score", "total_crimes",
        "unresolved_rate", "predicted_next_month_crimes", "updated_at",
    )
    list_filter = ("zone",)
    ordering = ("-risk_score",)

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)
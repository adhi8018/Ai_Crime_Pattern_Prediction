from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.db.models import Count, Avg
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required

from .models import Crime, CityRiskProfile
from .ml.risk_scoring import build_dataframe_from_queryset, compute_city_profiles
from .ml import forecast as fc


@ensure_csrf_cookie
def map_view(request):
    """Renders the main dashboard page with the Leaflet map."""
    return render(request, "map.html")


@require_GET
def city_risk_list(request):
    """GET /api/cities/risk/  -> every city's current risk score + zone, for the map markers."""
    profiles = CityRiskProfile.objects.all().order_by("-risk_score")
    data = [{
        "city": p.city,
        "latitude": p.latitude,
        "longitude": p.longitude,
        "total_crimes": p.total_crimes,
        "risk_score": round(p.risk_score, 3),
        "zone": p.zone,
        "weapon_rate": p.weapon_rate,
        "unresolved_rate": p.unresolved_rate,
        "predicted_next_month_crimes": p.predicted_next_month_crimes,
    } for p in profiles]
    return JsonResponse({"count": len(data), "results": data})

@login_required
@require_GET
def city_stats(request, city):
    """GET /api/city/<city>/stats/  -> crime-type breakdown + monthly trend for one city."""
    qs = Crime.objects.filter(city__iexact=city, status="approved")
    if not qs.exists():
        return JsonResponse({"error": f"No data for city '{city}'"}, status=404)

    profile = CityRiskProfile.objects.filter(city__iexact=city).first()
    is_police = hasattr(request.user, "profile")
    if not is_police:
        return JsonResponse({
            "city" : city,
            "zone" : profile.zone if profile else None,
            "message" : "Full analytics are available to police/admin accounts only.",
        })

    crime_type_breakdown = list(
        qs.values("crime_description")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    weapon_breakdown = list(
        qs.exclude(weapon_used__isnull=True)
        .values("weapon_used")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    avg_age = qs.aggregate(avg_age=Avg("victim_age"))["avg_age"]

    df = build_dataframe_from_queryset(Crime.objects.filter(city__iexact=city))
    monthly = fc.monthly_series(df, city) if not df.empty else None
    monthly_trend = (
        [{"month": str(idx.date()), "count": int(val)} for idx, val in monthly.items()]
        if monthly is not None else []
    )

    return JsonResponse({
        "city": city,
        "total_crimes": qs.count(),
        "avg_victim_age": round(avg_age, 1) if avg_age else None,
        "case_closed_rate": round(qs.filter(case_closed="Yes").count() / qs.count() * 100, 1),
        "risk_score": round(profile.risk_score, 3) if profile else None,
        "zone": profile.zone if profile else None,
        "crime_type_breakdown": crime_type_breakdown,
        "weapon_breakdown": weapon_breakdown,
        "monthly_trend": monthly_trend,
    })


@require_GET
def city_predict(request, city):
    """GET /api/city/<city>/predict/ -> forecasted crime count for next month."""
    profile = get_object_or_404(CityRiskProfile, city__iexact=city)
    return JsonResponse({
        "city": profile.city,
        "predicted_next_month_crimes": profile.predicted_next_month_crimes,
        "current_zone": profile.zone,
        "risk_score": round(profile.risk_score, 3),
    })


@require_POST
def recompute_risk(request):
    """POST /api/recompute/ -> recalculate all risk scores from current DB contents."""
    df = build_dataframe_from_queryset(Crime.objects.all())
    if df.empty:
        return JsonResponse({"error": "No crime data loaded yet."}, status=400)

    profiles = compute_city_profiles(df)
    for p in profiles:
        CityRiskProfile.objects.update_or_create(
            city=p["city"],
            defaults={
                "latitude": p["latitude"],
                "longitude": p["longitude"],
                "total_crimes": p["total_crimes"],
                "severity_score": float(p["severity_score"]),
                "volume_score": float(p["volume_score"]),
                "weapon_rate": p["weapon_rate"],
                "unresolved_rate": p["unresolved_rate"],
                "trend_score": float(p["trend_score"]),
                "risk_score": float(p["risk_score"]),
                "zone": str(p["zone"]),
                "predicted_next_month_crimes": p["predicted_next_month_crimes"],
            },
        )
    return JsonResponse({"message": f"Recomputed risk scores for {len(profiles)} cities."})


def signup_view(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("login")
    else:
        form = UserCreationForm()
    return render(request, "registration/signup.html", {"form" : form})


@login_required
def submit_crime(request):
    if request.method == "POST":
        next_report_number = (Crime.objects.order_by("-report_number").first().report_number or 0) + 1
        Crime.objects.create(
            report_number=next_report_number,
            date_reported=request.POST["date_reported"],
            date_of_occurrence=request.POST["date_of_occurrence"],
            city=request.POST["city"],
            crime_code=0,
            crime_description=request.POST["crime_description"],
            victim_age=request.POST.get("victim_age") or 0,
            victim_gender=request.POST.get("victim_gender", "U"),
            crime_domain="Other Crime",
            police_deployed=0,
            case_closed="No",
            status="pending",
            submitted_by=request.user,
        )
        return redirect("submit_success")
    return render(request, "submit_crime.html")

# @login_required
# def home_view(request):
#     is_police = hasattr(request.user, "profile") and request.user.profile.role in ("police", "admin")
#     return render(request, "home.html", {"is_police": is_police})

@login_required
def submit_success(request):
    return render(request, "submit_success.html")

def landing_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "landing.html")


@login_required
def dashboard_view(request):
    role = request.user.profile.role if hasattr(request.user, "profile") else "public"

    if role == "public":
        my_reports = Crime.objects.filter(submitted_by=request.user).order_by("-date_reported")
        zones = CityRiskProfile.objects.all().order_by("-risk_score")
        return render(request, "dashboard_public.html", {"my_reports": my_reports, "zones": zones})

    # police or admin
    pending = Crime.objects.filter(status="pending").order_by("-date_reported")
    return render(request, "dashboard_police.html", {"pending": pending, "role": role})


@login_required
def approve_crime(request, crime_id):
    role = request.user.profile.role if hasattr(request.user, "profile") else "public"
    if role not in ("police", "admin"):
        return JsonResponse({"error": "Not authorized"}, status=403)
    crime = get_object_or_404(Crime, id=crime_id)
    crime.status = "approved"
    crime.save()
    return redirect("dashboard")


@login_required
def reject_crime(request, crime_id):
    role = request.user.profile.role if hasattr(request.user, "profile") else "public"
    if role not in ("police", "admin"):
        return JsonResponse({"error": "Not authorized"}, status=403)
    crime = get_object_or_404(Crime, id=crime_id)
    crime.status = "rejected"
    crime.save()
    return redirect("dashboard")

@login_required
def my_reports_view(request):
    reports = Crime.objects.filter(submitted_by=request.user).order_by("-date_reported")
    return render(request, "my_reports.html", {"reports": reports})
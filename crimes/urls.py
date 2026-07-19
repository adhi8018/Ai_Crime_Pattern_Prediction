from django.urls import path
from . import views

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("map/", views.map_view, name="map"),
    path("api/cities/risk/", views.city_risk_list, name="city_risk_list"),
    path("api/city/<str:city>/stats/", views.city_stats, name="city_stats"),
    path("api/city/<str:city>/predict/", views.city_predict, name="city_predict"),
    path("api/recompute/", views.recompute_risk, name="recompute_risk"),
    path("signup/", views.signup_view, name="signup"),
    path("submit/", views.submit_crime, name="submit_crime"),
    # path("home/", views.home_view, name="home"),
    path("submit/success/", views.submit_success, name="submit_success"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("crime/<int:crime_id>/approve/", views.approve_crime, name="approve_crime"),
    path("crime/<int:crime_id>/reject/", views.reject_crime, name="reject_crime"),
    path("my-reports/", views.my_reports_view, name="my_reports"),
]

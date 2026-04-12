from django.urls import path
from . import views

# Portal routes (admin subdomain)
portal_urlpatterns = [
    path("", views.land_list, name="portal_land_list"),
    path("add/", views.land_add, name="portal_land_add"),
    path("<int:pk>/", views.land_detail, name="portal_land_detail"),
    path("<int:pk>/log/", views.land_add_log, name="portal_land_add_log"),
    path("<int:pk>/archive/", views.land_archive, name="portal_land_archive"),
]

# Public routes (main domain)
public_urlpatterns = [
    path("verify/", views.land_verify, name="land_verify"),
]

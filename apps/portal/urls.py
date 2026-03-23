from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="portal_dashboard"),
    path("enrollment/", views.enrollment_list, name="portal_enrollment_list"),
    path("enrollment/<int:pk>/", views.enrollment_detail, name="portal_enrollment_detail"),
    path("enrollment/<int:pk>/approve/", views.approve_enrollment, name="portal_approve"),
    path("enrollment/<int:pk>/reject/", views.reject_enrollment, name="portal_reject"),
    path("applications/", views.applications_list, name="portal_applications_list"),
    path("applications/<int:pk>/", views.application_detail, name="portal_application_detail"),
    path("collections/", views.collections_list, name="portal_collections_list"),
    path("remittances/", views.remittances_list, name="portal_remittances_list"),
]

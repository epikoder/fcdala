from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="portal_dashboard"),

    # Enrollment
    path("enrollment/", views.enrollment_list, name="portal_enrollment_list"),
    path("enrollment/<int:pk>/", views.enrollment_detail, name="portal_enrollment_detail"),
    path("enrollment/<int:pk>/approve/", views.approve_enrollment, name="portal_approve"),
    path("enrollment/<int:pk>/reject/", views.reject_enrollment, name="portal_reject"),
    path("enrollment/<int:pk>/archive/", views.archive_enrollment, name="portal_archive_enrollment"),

    # Applications
    path("applications/", views.applications_list, name="portal_applications_list"),
    path("applications/<int:pk>/", views.application_detail, name="portal_application_detail"),
    path("applications/<int:pk>/archive/", views.archive_application, name="portal_archive_application"),

    # Collections
    path("collections/", views.collections_list, name="portal_collections_list"),
    path("collections/<int:pk>/archive/", views.archive_collection, name="portal_archive_collection"),

    # Remittances
    path("remittances/", views.remittances_list, name="portal_remittances_list"),
    path("remittances/<int:pk>/archive/", views.archive_remittance, name="portal_archive_remittance"),

    # Staff Records
    path("staff/", views.staff_list, name="portal_staff_list"),
    path("staff/import/", views.staff_import, name="portal_staff_import"),
    path("staff/<int:pk>/", views.staff_detail, name="portal_staff_detail"),

    # Settings
    path("settings/", views.portal_settings_view, name="portal_settings"),
]

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from apps.accounts.urls import app_urlpatterns
from apps.lands.urls import public_urlpatterns as land_public_urls
from apps.lands.urls import portal_urlpatterns as land_admin_urls
from apps.portal import views as portal_views

urlpatterns = [
    # Staff app
    path("app/", include((app_urlpatterns, "app"))),

    # Admin portal (moved from admin. subdomain)
    path("admin/django-admin/", admin.site.urls),
    path("admin/login/", portal_views.admin_login_view, name="admin_login"),
    path("admin/otp/", portal_views.admin_otp_verify, name="admin_otp_verify"),
    path("admin/logout/", portal_views.admin_logout_view, name="admin_logout"),
    path("admin/lands/", include(land_admin_urls)),
    path("admin/", include("apps.portal.urls")),

    # Public
    path("", include(land_public_urls)),
    path("", include("apps.accounts.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

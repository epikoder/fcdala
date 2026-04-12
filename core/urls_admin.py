from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from apps.portal import views as portal_views
from apps.lands.urls import portal_urlpatterns as land_urls

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("login/", portal_views.admin_login_view, name="admin_login"),
    path("otp/", portal_views.admin_otp_verify, name="admin_otp_verify"),
    path("logout/", portal_views.admin_logout_view, name="admin_logout"),
    path("lands/", include(land_urls)),
    path("", include("apps.portal.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

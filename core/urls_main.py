from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from apps.accounts.urls import app_urlpatterns
from apps.lands.urls import public_urlpatterns as land_public_urls

urlpatterns = [
    path("app/", include((app_urlpatterns, "app"))),
    path("", include(land_public_urls)),
    path("", include("apps.accounts.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

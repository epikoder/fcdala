from django.conf import settings


def project_config(request):
    return {"PROJECT_CONFIG": settings.PROJECT_CONFIG}

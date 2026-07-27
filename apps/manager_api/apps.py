from django.apps import AppConfig


class ManagerApiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.manager_api"
    label = "manager_api"
    verbose_name = "Manager API"

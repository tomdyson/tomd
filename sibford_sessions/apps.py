from django.apps import AppConfig


class SibfordSessionsConfig(AppConfig):
    # Not "sessions": that label belongs to django.contrib.sessions.
    name = "sibford_sessions"
    verbose_name = "Sibford Sessions"
    default_auto_field = "django.db.models.BigAutoField"

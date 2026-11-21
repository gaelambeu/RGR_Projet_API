"""OrderFlow — Configuration de l'app Orders."""
from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Commandes & Paiements"

    def ready(self) -> None:
        """Charge les signaux au démarrage de l'app."""
        from . import signals  # noqa: F401
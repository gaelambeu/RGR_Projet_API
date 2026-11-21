"""
OrderFlow — Modèles du domaine Comptes.

Contient :
- User (custom, AbstractUser) : rôle Admin/Staff/Customer.
- Address : carnet d'adresses du client.
"""

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models, transaction


class User(AbstractUser):
    """
    Utilisateur custom de la plateforme.

    Étend AbstractUser pour conserver username/password/is_staff
    (compatibilité admin Django), et ajoute :
    - un rôle métier (admin/staff/customer)
    - un téléphone
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Administrateur"
        STAFF = "staff", "Employé"
        CUSTOMER = "customer", "Client"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
        help_text="Rôle métier de l'utilisateur.",
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        validators=[
            RegexValidator(
                regex=r"^\+?[0-9 ]{6,20}$",
                message="Numéro de téléphone invalide.",
            )
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_user"
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"

    def __str__(self) -> str:
        return f"{self.username} ({self.get_role_display()})"

    # --- Helpers métier réutilisables dans les vues et permissions ---
    @property
    def is_customer(self) -> bool:
        return self.role == self.Role.CUSTOMER

    @property
    def is_staff_member(self) -> bool:
        """Ne pas confondre avec Django `is_staff` (accès admin)."""
        return self.role == self.Role.STAFF

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN


class Address(models.Model):
    """Adresse de livraison appartenant à un client."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="addresses",
        limit_choices_to={"role": User.Role.CUSTOMER},
    )
    label = models.CharField(
        max_length=50,
        help_text="Ex : Domicile, Bureau.",
    )
    street = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default="France")
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_address"
        verbose_name = "Adresse"
        verbose_name_plural = "Adresses"
        ordering = ["-is_default", "-created_at"]

    def __str__(self) -> str:
        return f"{self.label} — {self.street}, {self.city}"

    def save(self, *args, **kwargs):
        """
        Gère l'unicité du flag is_default par utilisateur.

        Règles :
        - Si c'est la 1ʳᵉ adresse du user, elle devient par défaut.
        - Si is_default=True sur une nouvelle adresse, retire le flag
          des autres adresses du même user.

        Note : on définit self.is_default AVANT super().save() pour éviter
        le piège QuerySet.update() qui ne rafraîchit pas l'instance.
        """
        with transaction.atomic():
            has_other_default = (
                Address.objects.filter(user=self.user, is_default=True)
                .exclude(pk=self.pk)
                .exists()
            )

            if not has_other_default:
                # Première adresse OU aucune autre n'est par défaut
                self.is_default = True
            elif self.is_default:
                # Celle-ci est marquée par défaut → retirer le flag des autres
                Address.objects.filter(user=self.user, is_default=True).exclude(
                    pk=self.pk
                ).update(is_default=False)

            super().save(*args, **kwargs)

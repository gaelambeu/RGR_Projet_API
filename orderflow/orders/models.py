"""
OrderFlow — Modèles du domaine Commandes & Paiements.

Contient :
- Order : commande client (machine à états).
- OrderItem : ligne de commande (relation N↔N Order ↔ Product, avec
  snapshot de prix).
- Payment : paiement associé (OneToOne avec Order).
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction

from accounts.models import Address, User
from catalog.models import Product


class Order(models.Model):
    """
    Commande client.

    Machine à états (R4) :
        pending → paid → shipped → delivered
        pending → cancelled
        paid    → cancelled (uniquement si pas encore shipped)
    """

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        PAID = "paid", "Payée"
        SHIPPED = "shipped", "Expédiée"
        DELIVERED = "delivered", "Livrée"
        CANCELLED = "cancelled", "Annulée"

    # Transitions autorisées : status courant → set(status suivants possibles)
    ALLOWED_TRANSITIONS = {
        Status.PENDING: {Status.PAID, Status.CANCELLED},
        Status.PAID: {Status.SHIPPED, Status.CANCELLED},
        Status.SHIPPED: {Status.DELIVERED},
        Status.DELIVERED: set(),
        Status.CANCELLED: set(),
    }

    reference = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
        help_text="Référence auto-générée : ORD-YYYY-NNNNN.",
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="orders",
        limit_choices_to={"role": User.Role.CUSTOMER},
    )
    shipping_address = models.ForeignKey(
        Address,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "orders_order"
        verbose_name = "Commande"
        verbose_name_plural = "Commandes"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.reference} ({self.get_status_display()})"

    # ------------------ R8 : référence auto ------------------
    def save(self, *args, **kwargs):
        """
        Génère la référence ORD-YYYY-NNNNN si absente.

        Utilise select_for_update pour éviter les collisions en concurrence.
        Note : SQLite ne supporte pas select_for_update de manière bloquante ;
        l'appel est sans effet en dev mais fonctionne sous PostgreSQL.
        """
        if not self.reference:
            with transaction.atomic():
                from django.utils import timezone

                year = self.created_at.year if self.created_at else timezone.now().year
                prefix = f"ORD-{year}-"

                last = (
                    Order.objects.filter(reference__startswith=prefix)
                    .select_for_update()
                    .order_by("-reference")
                    .first()
                )
                counter = int(last.reference.split("-")[-1]) + 1 if last else 1
                self.reference = f"{prefix}{counter:05d}"
        super().save(*args, **kwargs)

    # ------------------ R4 : machine à états ------------------
    def can_transition_to(self, new_status: str) -> bool:
        """Vérifie si la transition est autorisée par la machine à états."""
        return new_status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def transition_to(self, new_status: str) -> None:
        """
        Applique une transition de statut.

        Lève ValidationError si la transition est interdite (→ HTTP 400).
        """
        if not self.can_transition_to(new_status):
            raise ValidationError(
                f"Transition invalide : {self.status} → {new_status}."
            )
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])

    @property
    def is_editable(self) -> bool:
        """R5 : les items ne sont plus modifiables une fois payée."""
        return self.status == self.Status.PENDING


class OrderItem(models.Model):
    """
    Ligne de commande.

    Relation N↔N Order ↔ Product via cette table pivot.
    `unit_price` est un SNAPSHOT du prix au moment de la commande.
    `line_total` est calculé via `compute_line_total()` (appelée par
    `save()` ET par le service de checkout avant `bulk_create`).
    """

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Prix du produit au moment de la commande (snapshot).",
    )
    line_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "orders_orderitem"
        verbose_name = "Ligne de commande"
        verbose_name_plural = "Lignes de commande"
        unique_together = ("order", "product")
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.product.name} ({self.order.reference})"

    # ------------------ R1 : calcul centralisé ------------------
    def compute_line_total(self) -> Decimal:
        """
        Calcule et assigne self.line_total = quantity × unit_price.

        Utilisé par save() ET par le service checkout (avant bulk_create),
        car bulk_create ne déclenche PAS save().
        """
        self.line_total = Decimal(self.quantity) * self.unit_price
        return self.line_total

    def save(self, *args, **kwargs):
        """Calcule line_total avant toute sauvegarde."""
        self.compute_line_total()
        super().save(*args, **kwargs)


class Payment(models.Model):
    """Paiement associé à une commande (1↔1)."""

    class Method(models.TextChoices):
        CARD = "card", "Carte bancaire"
        PAYPAL = "paypal", "PayPal"
        TRANSFER = "transfer", "Virement"

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCESS = "success", "Réussi"
        FAILED = "failed", "Échoué"
        REFUNDED = "refunded", "Remboursé"

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name="payment",
    )
    method = models.CharField(max_length=20, choices=Method.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    transaction_id = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "orders_payment"
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Paiement {self.get_method_display()} — {self.get_status_display()}"
"""
OrderFlow — Modèles du domaine Panier.

Contient :
- Cart : panier persistant d'un utilisateur (OneToOne).
- CartItem : ligne de panier (relation N↔N Cart ↔ Product).
"""
from django.core.validators import MinValueValidator
from django.db import models

from accounts.models import User
from catalog.models import Product


class Cart(models.Model):
    """Panier persistant d'un client."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="cart",
        limit_choices_to={"role": User.Role.CUSTOMER},
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "cart_cart"
        verbose_name = "Panier"
        verbose_name_plural = "Paniers"

    def __str__(self) -> str:
        return f"Panier de {self.user.username}"

    @property
    def total(self) -> float:
        """Total provisoire du panier (non figé)."""
        return sum(item.line_total for item in self.items.all())


class CartItem(models.Model):
    """
    Ligne de panier.

    Relation N↔N Cart ↔ Product via cette table pivot.
    """

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="cart_items",
    )
    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "cart_cartitem"
        verbose_name = "Ligne de panier"
        verbose_name_plural = "Lignes de panier"
        unique_together = ("cart", "product")
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.product.name}"

    @property
    def line_total(self) -> float:
        """R1 : total de la ligne = quantité × prix courant du produit."""
        return float(self.quantity) * float(self.product.price)
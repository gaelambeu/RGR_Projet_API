"""
OrderFlow — Serializers du domaine Panier.

- CartSerializer : lecture seule (cart + items imbriqués + total).
- CartItemSerializer : ajout / modification de ligne.
- CheckoutSerializer : validation de l'endpoint checkout.
"""
from rest_framework import serializers

from .models import Cart, CartItem
from catalog.models import Product


class CartItemSerializer(serializers.ModelSerializer):
    """Ligne de panier. `cart` injecté par la vue (HiddenField)."""

    product_name = serializers.CharField(source="product.name", read_only=True)
    unit_price = serializers.DecimalField(
        source="product.price", max_digits=10, decimal_places=2, read_only=True
    )
    line_total = serializers.ReadOnlyField()

    cart = serializers.HiddenField(default=None)  # injecté par la vue

    class Meta:
        model = CartItem
        fields = (
            "id",
            "cart",
            "product",
            "product_name",
            "quantity",
            "unit_price",
            "line_total",
            "created_at",
        )
        read_only_fields = ("id", "line_total", "created_at")

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("La quantité doit être ≥ 1.")
        return value

    def validate(self, attrs):
        """Vérifie que le produit est actif et en stock suffisant."""
        product = attrs.get("product")
        quantity = attrs.get("quantity", 0)
        if product and not product.is_active:
            raise serializers.ValidationError(
                {"product": "Ce produit n'est plus disponible."}
            )
        if product and quantity > product.stock:
            raise serializers.ValidationError(
                {"quantity": f"Stock insuffisant (disponible : {product.stock})."}
            )
        return attrs


class CartSerializer(serializers.ModelSerializer):
    """Panier avec ses items imbriqués (lecture seule)."""

    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.ReadOnlyField()
    user = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Cart
        fields = ("id", "user", "items", "total", "created_at", "updated_at")
        read_only_fields = fields


class CheckoutSerializer(serializers.Serializer):
    """
    Validation de l'endpoint `/api/cart/checkout/`.

    Le client fournit l'adresse de livraison et (optionnellement) le mode
    de paiement. Le reste est calculé côté serveur.
    """

    shipping_address = serializers.IntegerField()
    payment_method = serializers.ChoiceField(
        choices=["card", "paypal", "transfer"],
        default="card",
    )

    def validate_shipping_address(self, value: int) -> int:
        from accounts.models import Address

        user = self.context["request"].user
        if not Address.objects.filter(pk=value, user=user).exists():
            raise serializers.ValidationError(
                "Adresse de livraison invalide ou ne vous appartient pas."
            )
        return value
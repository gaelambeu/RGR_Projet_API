"""
OrderFlow — Serializers du domaine Commandes & Paiements.

Séparation lecture/écriture :
- OrderSerializer : lecture complète (items imbriqués, total, statut).
- OrderCreateSerializer : création d'une commande (rare, via checkout
  en pratique). `customer` et `total_amount` sont read_only/HiddenField.
- OrderItemSerializer : lecture + création (avec R5 via permission).
- PaymentSerializer : lecture ; la création se fait via /pay/.
"""
from decimal import Decimal

from rest_framework import serializers

from .models import Order, OrderItem, Payment
from catalog.models import Product


# ------------------------------------------------------------------
# OrderItem
# ------------------------------------------------------------------
class OrderItemSerializer(serializers.ModelSerializer):
    """Ligne de commande. R5 (`is_editable`) enforced par permission."""

    product_name = serializers.CharField(source="product.name", read_only=True)
    line_total = serializers.ReadOnlyField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "order",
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
        """Vérifie que le produit est actif au moment de l'ajout."""
        product = attrs.get("product")
        if product and not product.is_active:
            raise serializers.ValidationError(
                {"product": "Ce produit n'est plus disponible."}
            )
        return attrs


# ------------------------------------------------------------------
# Order
# ------------------------------------------------------------------
class OrderSerializer(serializers.ModelSerializer):
    """
    Lecture détaillée d'une commande.

    Tous les champs calculés (reference, total_amount, status) sont
    read_only : impossible pour un client de forger un total ou un statut.
    """

    items = OrderItemSerializer(many=True, read_only=True)
    customer_username = serializers.CharField(
        source="customer.username", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )
    shipping_address_detail = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "reference",
            "customer",
            "customer_username",
            "shipping_address",
            "shipping_address_detail",
            "status",
            "status_display",
            "total_amount",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_shipping_address_detail(self, obj: Order) -> dict:
        addr = obj.shipping_address
        return {
            "label": addr.label,
            "street": addr.street,
            "city": addr.city,
            "postal_code": addr.postal_code,
            "country": addr.country,
        }


class OrderCreateSerializer(serializers.ModelSerializer):
    """
    Création d'une commande (endpoint rare ; en pratique `/cart/checkout/`).

    `customer` et `total_amount` ne sont PAS exposés au client.
    """

    customer = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = Order
        fields = ("id", "reference", "customer", "shipping_address", "status")
        read_only_fields = ("id", "reference", "status")

    def validate_shipping_address(self, value):
        user = self.context["request"].user
        if value.user_id != user.id:
            raise serializers.ValidationError(
                "Cette adresse ne vous appartient pas."
            )
        return value


# ------------------------------------------------------------------
# Payment
# ------------------------------------------------------------------
class PaymentSerializer(serializers.ModelSerializer):
    """Lecture seule : la création passe par `/orders/{id}/pay/`."""

    order_reference = serializers.CharField(source="order.reference", read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id",
            "order",
            "order_reference",
            "method",
            "status",
            "transaction_id",
            "amount",
            "paid_at",
            "created_at",
        )
        read_only_fields = fields
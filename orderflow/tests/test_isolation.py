"""
OrderFlow — Tests pytest : isolation customer (R7).

Vérifie qu'un customer ne peut PAS voir les données d'un autre.
"""
import pytest

from accounts.models import Address
from cart.models import Cart, CartItem
from orders.models import Order

pytestmark = pytest.mark.django_db


class TestAddressIsolation:
    """Address : isolation par customer."""

    def test_customer_only_sees_own_addresses(
        self, customer_client, customer, other_customer
    ):
        Address.objects.create(
            user=customer,
            label="Ma maison",
            street="1 rue A",
            city="Paris",
            postal_code="75001",
        )
        Address.objects.create(
            user=other_customer,
            label="Autre maison",
            street="2 rue B",
            city="Lyon",
            postal_code="69001",
        )

        response = customer_client.get("/api/addresses/")
        assert response.status_code == 200

        # Réponse paginée : dict {count, next, previous, results}
        assert response.data["count"] == 1
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["label"] == "Ma maison"

class TestOrderIsolation:
    """Order : isolation par customer."""

    def test_customer_cannot_see_other_order(
        self, customer_client, customer, other_customer, address, product
    ):
        # Créer une adresse pour other_customer
        addr2 = Address.objects.create(
            user=other_customer,
            label="Autre",
            street="2 rue B",
            city="Lyon",
            postal_code="69001",
        )

        # Commande de other_customer
        order = Order.objects.create(
            customer=other_customer, shipping_address=addr2
        )

        # customer1 essaie d'accéder
        response = customer_client.get(f"/api/orders/{order.pk}/")
        assert response.status_code == 404  # ← filtré par get_queryset


class TestCartIsolation:
    """Cart : isolation par customer."""

    def test_cart_is_per_user(
        self, customer_client, other_customer_client, customer, other_customer, product
    ):
        # customer1 ajoute un produit
        cart1, _ = Cart.objects.get_or_create(user=customer)
        CartItem.objects.create(cart=cart1, product=product, quantity=2)

        # customer2 n'a pas ce produit
        response2 = other_customer_client.get("/api/cart/")
        assert response2.data["items"] == []

        # customer1 voit son produit
        response1 = customer_client.get("/api/cart/")
        assert len(response1.data["items"]) == 1
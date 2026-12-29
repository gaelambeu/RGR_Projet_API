"""
OrderFlow — Tests pytest : panier.
"""
import pytest

from cart.models import Cart, CartItem

pytestmark = pytest.mark.django_db


class TestCartAccess:
    """Accès au panier (GET /api/cart/)."""

    def test_requires_auth(self, api_client):
        response = api_client.get("/api/cart/")
        assert response.status_code == 401

    def test_customer_can_access(self, customer_client):
        response = customer_client.get("/api/cart/")
        assert response.status_code == 200
        assert "items" in response.data
        assert "total" in response.data


class TestCartItem:
    """Ajout/suppression au panier."""

    def test_add_item(self, customer_client, customer, product):
        response = customer_client.post(
            "/api/cart/items/",
            {"product": product.pk, "quantity": 2},
        )
        assert response.status_code == 201
        cart = Cart.objects.get(user=customer)
        assert cart.items.count() == 1
        assert cart.items.first().quantity == 2

    def test_add_item_out_of_stock(self, customer_client, product):
        response = customer_client.post(
            "/api/cart/items/",
            {"product": product.pk, "quantity": 999},
        )
        assert response.status_code == 400

    def test_update_quantity(self, customer_client, customer, product):
        cart, _ = Cart.objects.get_or_create(user=customer)
        item = CartItem.objects.create(cart=cart, product=product, quantity=1)
        response = customer_client.patch(
            f"/api/cart/items/{item.pk}/", {"quantity": 5}
        )
        assert response.status_code == 200
        item.refresh_from_db()
        assert item.quantity == 5

    def test_delete_item(self, customer_client, customer, product):
        cart, _ = Cart.objects.get_or_create(user=customer)
        item = CartItem.objects.create(cart=cart, product=product, quantity=1)
        response = customer_client.delete(f"/api/cart/items/{item.pk}/")
        assert response.status_code == 204
        assert not CartItem.objects.filter(pk=item.pk).exists()
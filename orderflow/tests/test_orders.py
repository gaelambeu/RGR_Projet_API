"""
OrderFlow — Tests pytest : commandes et checkout.
"""
from decimal import Decimal

import pytest

from cart.models import Cart, CartItem
from orders.models import Order

pytestmark = pytest.mark.django_db


class TestCheckout:
    """POST /api/cart/checkout/."""

    def test_checkout_success(self, customer_client, customer, product, address):
        cart, _ = Cart.objects.get_or_create(user=customer)
        CartItem.objects.create(cart=cart, product=product, quantity=2)

        response = customer_client.post(
            "/api/cart/checkout/",
            {"shipping_address": address.pk, "payment_method": "card"},
        )
        assert response.status_code == 201
        assert response.data["status"] == "pending"
        assert float(response.data["total_amount"]) == 1998.0

        # Stock décrémenté
        product.refresh_from_db()
        assert product.stock == 8

        # Panier vidé
        cart.refresh_from_db()
        assert cart.items.count() == 0

    def test_checkout_empty_cart(self, customer_client, address):
        response = customer_client.post(
            "/api/cart/checkout/",
            {"shipping_address": address.pk, "payment_method": "card"},
        )
        assert response.status_code == 400

    def test_checkout_insufficient_stock(self, customer_client, customer, product, address):
        cart, _ = Cart.objects.get_or_create(user=customer)
        # On contourne la validation serializer en créant directement
        CartItem.objects.create(cart=cart, product=product, quantity=999)

        response = customer_client.post(
            "/api/cart/checkout/",
            {"shipping_address": address.pk, "payment_method": "card"},
        )
        assert response.status_code == 400
        assert Order.objects.count() == 0  # rollback


class TestOrderActions:
    """Actions pay / ship / deliver / cancel."""

    def _create_order(self, customer, product, address, qty=1):
        from orders.models import OrderItem

        order = Order.objects.create(customer=customer, shipping_address=address)
        OrderItem.objects.create(
            order=order, product=product, quantity=qty, unit_price=product.price
        )
        order.refresh_from_db()
        return order

    def test_pay_order(self, customer_client, customer, product, address):
        order = self._create_order(customer, product, address)
        response = customer_client.post(f"/api/orders/{order.pk}/pay/")
        assert response.status_code == 200
        assert response.data["status"] == "paid"

    def test_ship_requires_staff(self, customer_client, customer, product, address):
        order = self._create_order(customer, product, address)
        # Payer d'abord
        order.status = "paid"
        order.save()

        response = customer_client.post(f"/api/orders/{order.pk}/ship/")
        assert response.status_code == 403

    def test_ship_by_staff(self, staff_client, customer, product, address):
        order = self._create_order(customer, product, address)
        order.status = "paid"
        order.save()

        response = staff_client.post(f"/api/orders/{order.pk}/ship/")
        assert response.status_code == 200
        assert response.data["status"] == "shipped"

    def test_cancel_pending(self, customer_client, customer, product, address):
        order = self._create_order(customer, product, address)
        response = customer_client.post(f"/api/orders/{order.pk}/cancel/")
        assert response.status_code == 200
        assert response.data["status"] == "cancelled"

    def test_cancel_delivered_forbidden(self, customer_client, customer, product, address):
        order = self._create_order(customer, product, address)
        order.status = "delivered"
        order.save()

        response = customer_client.post(f"/api/orders/{order.pk}/cancel/")
        assert response.status_code == 400
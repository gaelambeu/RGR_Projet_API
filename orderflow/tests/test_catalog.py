"""
OrderFlow — Tests pytest : catalogue.
"""
import pytest

from catalog.models import Product

pytestmark = pytest.mark.django_db


class TestProductList:
    """GET /api/products/ (public)."""

    def test_list_public(self, api_client, product):
        response = api_client.get("/api/products/")
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["sku"] == "IPHONE-15"

    def test_filter_by_category(self, api_client, product, category):
        response = api_client.get(f"/api/products/?category={category.pk}")
        assert response.status_code == 200
        assert response.data["count"] == 1

    def test_filter_by_price(self, api_client, product):
        response = api_client.get("/api/products/?min_price=500&max_price=1500")
        assert response.status_code == 200
        assert response.data["count"] == 1

    def test_search(self, api_client, product):
        response = api_client.get("/api/products/?search=iPhone")
        assert response.status_code == 200
        assert response.data["count"] == 1


class TestProductCreate:
    """POST /api/products/ (staff/admin)."""

    def test_customer_cannot_create(self, customer_client, category):
        response = customer_client.post(
            "/api/products/",
            {
                "name": "Test",
                "sku": "TEST-1",
                "price": "10.00",
                "stock": 5,
                "category": category.pk,
            },
        )
        assert response.status_code == 403

    def test_staff_can_create(self, staff_client, category):
        response = staff_client.post(
            "/api/products/",
            {
                "name": "Test",
                "sku": "TEST-1",
                "price": "10.00",
                "stock": 5,
                "category": category.pk,
            },
        )
        assert response.status_code == 201
        assert Product.objects.filter(sku="TEST-1").exists()


class TestProductDelete:
    """DELETE /api/products/{id}/ (admin uniquement)."""

    def test_staff_cannot_delete(self, staff_client, product):
        response = staff_client.delete(f"/api/products/{product.pk}/")
        assert response.status_code == 403

    def test_admin_can_delete(self, admin_client, product):
        response = admin_client.delete(f"/api/products/{product.pk}/")
        assert response.status_code == 204
        assert not Product.objects.filter(pk=product.pk).exists()
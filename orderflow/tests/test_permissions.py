"""
OrderFlow — Tests pytest : permissions.
"""
import pytest

pytestmark = pytest.mark.django_db


class TestAuthRequired:
    """Endpoints qui nécessitent l'authentification."""

    @pytest.mark.parametrize(
        "url",
        [
            "/api/auth/me/",
            "/api/cart/",
            "/api/addresses/",
            "/api/orders/",
            "/api/payments/",
            "/api/stats/sales/",
            "/api/stats/stock/",
        ],
    )
    def test_requires_auth(self, api_client, url):
        response = api_client.get(url)
        assert response.status_code == 401


class TestPublicEndpoints:
    """Endpoints publics (pas d'auth requise)."""

    @pytest.mark.parametrize(
        "url",
        ["/api/products/", "/api/categories/"],
    )
    def test_public_get(self, api_client, url):
        response = api_client.get(url)
        assert response.status_code == 200


class TestStatsRestricted:
    """Les stats sont réservées au staff/admin."""

    def test_customer_forbidden(self, customer_client):
        response = customer_client.get("/api/stats/sales/")
        assert response.status_code == 403

    def test_staff_allowed(self, staff_client):
        response = staff_client.get("/api/stats/sales/")
        assert response.status_code == 200
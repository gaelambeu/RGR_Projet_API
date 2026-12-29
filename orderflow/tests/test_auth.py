"""
OrderFlow — Tests pytest : authentification.
"""
import pytest

pytestmark = pytest.mark.django_db


class TestRegister:
    """Inscription (POST /api/auth/register/)."""

    def test_register_success(self, api_client):
        response = api_client.post(
            "/api/auth/register/",
            {
                "username": "newuser",
                "email": "new@example.com",
                "password": "SuperPass123!",
                "password_confirm": "SuperPass123!",
            },
        )
        assert response.status_code == 201
        assert response.data["username"] == "newuser"
        assert response.data["role"] == "customer"
        assert "password" not in response.data

    def test_register_password_mismatch(self, api_client):
        response = api_client.post(
            "/api/auth/register/",
            {
                "username": "newuser",
                "email": "new@example.com",
                "password": "SuperPass123!",
                "password_confirm": "OtherPass123!",
            },
        )
        assert response.status_code == 400

    def test_register_forces_customer_role(self, api_client):
        """Un user qui s'inscrit ne peut PAS devenir admin."""
        response = api_client.post(
            "/api/auth/register/",
            {
                "username": "hacker",
                "email": "h@e.com",
                "password": "SuperPass123!",
                "password_confirm": "SuperPass123!",
                "role": "admin",  # tentative d'escalade
            },
        )
        assert response.status_code == 201
        assert response.data["role"] == "customer"  # ← rôle forcé


class TestLogin:
    """Login (POST /api/auth/login/)."""

    def test_login_success(self, api_client, customer):
        response = api_client.post(
            "/api/auth/login/",
            {"username": "customer1", "password": "Pass1234!"},
        )
        assert response.status_code == 200
        assert "access" in response.data
        assert "refresh" in response.data

    def test_login_wrong_password(self, api_client, customer):
        response = api_client.post(
            "/api/auth/login/",
            {"username": "customer1", "password": "wrong"},
        )
        assert response.status_code == 401

    def test_login_unknown_user(self, api_client):
        response = api_client.post(
            "/api/auth/login/",
            {"username": "ghost", "password": "x"},
        )
        assert response.status_code == 401


class TestMe:
    """Profil (GET/PATCH /api/auth/me/)."""

    def test_me_requires_auth(self, api_client):
        response = api_client.get("/api/auth/me/")
        assert response.status_code == 401

    def test_me_returns_profile(self, customer_client, customer):
        response = customer_client.get("/api/auth/me/")
        assert response.status_code == 200
        assert response.data["username"] == "customer1"
        assert response.data["role"] == "customer"

    def test_patch_me_updates_profile(self, customer_client, customer):
        response = customer_client.patch(
            "/api/auth/me/",
            {"first_name": "Alice", "phone": "+33612345678"},
        )
        assert response.status_code == 200
        assert response.data["first_name"] == "Alice"
        assert response.data["phone"] == "+33612345678"
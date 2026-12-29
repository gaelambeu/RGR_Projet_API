"""
OrderFlow — Fixtures pytest partagées.

Convention : pytest injecte les fixtures par leur nom dans les tests.
Exemple :
    def test_foo(customer, api_client):
        ...
"""
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import Address
from catalog.models import Category, Product

User = get_user_model()


# ------------------------------------------------------------------
# Fixtures : utilisateurs
# ------------------------------------------------------------------
@pytest.fixture
def api_client() -> APIClient:
    """Client API anonyme (non authentifié)."""
    return APIClient()


@pytest.fixture
def customer(db) -> User:
    """Un customer authentifié."""
    return User.objects.create_user(
        username="customer1",
        email="customer1@example.com",
        password="Pass1234!",
        role=User.Role.CUSTOMER,
    )


@pytest.fixture
def other_customer(db) -> User:
    """Un autre customer (pour tester l'isolation R7)."""
    return User.objects.create_user(
        username="customer2",
        email="customer2@example.com",
        password="Pass1234!",
        role=User.Role.CUSTOMER,
    )


@pytest.fixture
def staff(db) -> User:
    """Un staff (employé)."""
    return User.objects.create_user(
        username="staff1",
        email="staff1@example.com",
        password="Pass1234!",
        role=User.Role.STAFF,
    )


@pytest.fixture
def admin(db) -> User:
    """Un admin."""
    return User.objects.create_user(
        username="admin1",
        email="admin1@example.com",
        password="Pass1234!",
        role=User.Role.ADMIN,
    )


# ------------------------------------------------------------------
# Fixtures : clients API authentifiés
# ------------------------------------------------------------------
@pytest.fixture
def customer_client(customer) -> APIClient:
    """Client API authentifié en tant que customer."""
    client = APIClient()
    client.force_authenticate(user=customer)
    return client


@pytest.fixture
def other_customer_client(other_customer) -> APIClient:
    """Client API authentifié en tant qu'autre customer."""
    client = APIClient()
    client.force_authenticate(user=other_customer)
    return client


@pytest.fixture
def staff_client(staff) -> APIClient:
    """Client API authentifié en tant que staff."""
    client = APIClient()
    client.force_authenticate(user=staff)
    return client


@pytest.fixture
def admin_client(admin) -> APIClient:
    """Client API authentifié en tant qu'admin."""
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


# ------------------------------------------------------------------
# Fixtures : données métier
# ------------------------------------------------------------------
@pytest.fixture
def category(db) -> Category:
    """Une catégorie de test."""
    return Category.objects.create(name="Smartphones")


@pytest.fixture
def product(db, category) -> Product:
    """Un produit de test (stock 10, prix 999€)."""
    return Product.objects.create(
        name="iPhone 15",
        sku="IPHONE-15",
        price=Decimal("999.00"),
        stock=10,
        category=category,
    )


@pytest.fixture
def address(db, customer) -> Address:
    """Une adresse pour le customer."""
    return Address.objects.create(
        user=customer,
        label="Domicile",
        street="1 rue de la Paix",
        city="Paris",
        postal_code="75001",
    )

# tests/conftest.py

@pytest.fixture
def get_results():
    """Helper : extrait la liste de résultats (paginé ou non)."""
    def _get(response):
        if isinstance(response.data, dict) and "results" in response.data:
            return response.data["results"]
        return response.data
    return _get


def test_list_public(self, api_client, product, get_results):
    response = api_client.get("/api/products/")
    assert response.status_code == 200
    results = get_results(response)
    assert len(results) == 1
    assert results[0]["sku"] == "IPHONE-15"
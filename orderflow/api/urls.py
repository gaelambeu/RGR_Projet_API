"""
OrderFlow — Routeur global DRF.

Toutes les routes de l'API sont enregistrées ici via DefaultRouter,
ce qui génère automatiquement :
- le CRUD standard (GET/POST/PUT/PATCH/DELETE)
- les actions custom (@action)
- le browsable API (interface HTML)
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from accounts.views import AddressViewSet, AuthViewSet
from cart.views import CartItemViewSet, CartViewSet
from catalog.views import CategoryViewSet, ProductViewSet
from orders.views import OrderViewSet, PaymentViewSet
from . import stats

router = DefaultRouter()

# --- Auth ---
router.register(r"auth", AuthViewSet, basename="auth")

# --- Comptes ---
router.register(r"addresses", AddressViewSet, basename="addresses")

# --- Catalogue ---
router.register(r"categories", CategoryViewSet, basename="categories")
router.register(r"products", ProductViewSet, basename="products")

# --- Panier ---
router.register(r"cart", CartViewSet, basename="cart")
router.register(r"cart/items", CartItemViewSet, basename="cart-items")

# --- Commandes ---
router.register(r"orders", OrderViewSet, basename="orders")
router.register(r"payments", PaymentViewSet, basename="payments")

urlpatterns = [
    # Routes JWT (SimpleJWT fournit les vues)
    path("auth/login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/verify/", TokenVerifyView.as_view(), name="token_verify"),
    # Stats
    path("stats/sales/", stats.sales_stats, name="stats-sales"),
    path("stats/stock/", stats.stock_stats, name="stats-stock"),
    # Routes du router
    path("", include(router.urls)),
]
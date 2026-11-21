"""
OrderFlow — Vues du domaine Panier.

- CartViewSet : /api/cart/ (mon panier, lecture seule)
- CartItemViewSet : /api/cart/items/ (ajout, modification, suppression)
- Action checkout : POST /api/cart/checkout/
"""
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from api.permissions import IsCustomer
from orders.serializers import OrderSerializer
from .models import Cart, CartItem
from .serializers import (
    CartItemSerializer,
    CartSerializer,
    CheckoutSerializer,
)
from .services import checkout


class CartViewSet(viewsets.GenericViewSet):
    """
    Panier courant de l'utilisateur authentifié.

    Route : /api/cart/
    - GET  /api/cart/         (mon panier)
    - POST /api/cart/checkout/ (transformer en commande)
    """

    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = CartSerializer

    def get_queryset(self):
        """R7 : isolation customer."""
        return Cart.objects.filter(user=self.request.user).prefetch_related(
            "items__product"
        )

    def list(self, request):
        """Mon panier."""
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

    @extend_schema(
        request=CheckoutSerializer,
        responses={201: OrderSerializer},
        description="Transforme le panier en commande (transaction atomique).",
    )
    @action(detail=False, methods=["post"], url_path="checkout")
    def checkout_action(self, request):
        """Transforme le panier en commande."""
        serializer = CheckoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        cart, _ = Cart.objects.get_or_create(user=request.user)
        try:
            order = checkout(
                cart=cart,
                shipping_address_id=serializer.validated_data["shipping_address"],
                payment_method=serializer.validated_data["payment_method"],
            )
        except Exception as exc:
            return Response(
                {"error": str(exc), "details": exc.detail if hasattr(exc, "detail") else {}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )


class CartItemViewSet(viewsets.ModelViewSet):
    """
    Lignes du panier.

    Route : /api/cart/items/
    """

    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated, IsCustomer]
    http_method_names = ["post", "patch", "delete"]  # pas de GET (on passe par /cart/)

    def get_queryset(self):
        """R7 : isolation customer."""
        return CartItem.objects.filter(cart__user=self.request.user).select_related(
            "product", "cart"
        )

    def perform_create(self, serializer):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        serializer.save(cart=cart)
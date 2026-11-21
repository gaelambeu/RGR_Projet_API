"""
OrderFlow — Vues du domaine Commandes & Paiements.

- OrderViewSet : CRUD commande + actions pay/ship/deliver/cancel
- PaymentViewSet : lecture seule
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from api.permissions import (
    IsAdminOrReadOnly,
    IsOwnerOrStaff,
    IsStaffOrAdmin,
)
from .models import Order, Payment
from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    PaymentSerializer,
)
from . import services


class OrderViewSet(viewsets.ModelViewSet):
    """
    CRUD commandes + actions métier.

    Routes :
    - GET    /api/orders/              (mes commandes / toutes pour staff)
    - POST   /api/orders/              (création rare)
    - GET    /api/orders/{id}/         (détail)
    - PATCH  /api/orders/{id}/         (modifier adresse si pending)
    - DELETE /api/orders/{id}/         (annuler si pending)
    - POST   /api/orders/{id}/pay/     (payer)
    - POST   /api/orders/{id}/ship/    (expédier, staff)
    - POST   /api/orders/{id}/deliver/ (livrer, staff)
    - POST   /api/orders/{id}/cancel/  (annuler)
    """

    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        """R7 : isolation customer, staff/admin voient tout."""
        user = self.request.user
        qs = Order.objects.select_related("customer", "shipping_address").prefetch_related("items__product")
        if getattr(user, "role", None) in ("admin", "staff"):
            return qs
        return qs.filter(customer=user)

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        return OrderSerializer

    def get_permissions(self):
        """Permissions fines selon l'action."""
        if self.action == "ship" or self.action == "deliver":
            return [IsStaffOrAdmin()]
        if self.action in ("update", "partial_update"):
            from api.permissions import IsOwnerOrStaff

            return [IsAuthenticated(), IsOwnerOrStaff()]
        return [IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        """Annulation (= transition cancel) au lieu de suppression réelle."""
        order = self.get_object()
        if order.customer != request.user and getattr(request.user, "role", None) not in ("admin", "staff"):
            return Response(
                {"error": "Non autorisé."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            services.cancel_order(order=order)
        except Exception as exc:
            return Response(
                {"error": str(exc), "details": getattr(exc, "detail", {})},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------
    # Actions métier
    # ------------------------------------------------------------------
    @extend_schema(
        request=None,
        responses={200: OrderSerializer},
        description="Payer la commande (pending → paid).",
    )
    @action(detail=True, methods=["post"], url_path="pay")
    def pay(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.pay_order(order=order, payment_method="card")
        except Exception as exc:
            return Response(
                {"error": str(exc), "details": getattr(exc, "detail", {})},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OrderSerializer(order).data)

    @extend_schema(
        request=None,
        responses={200: OrderSerializer},
        description="Expédier la commande (paid → shipped, staff).",
    )
    @action(detail=True, methods=["post"], url_path="ship", permission_classes=[IsStaffOrAdmin])
    def ship(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.ship_order(order=order)
        except Exception as exc:
            return Response(
                {"error": str(exc), "details": getattr(exc, "detail", {})},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OrderSerializer(order).data)

    @extend_schema(
        request=None,
        responses={200: OrderSerializer},
        description="Livrer la commande (shipped → delivered, staff).",
    )
    @action(detail=True, methods=["post"], url_path="deliver", permission_classes=[IsStaffOrAdmin])
    def deliver(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.deliver_order(order=order)
        except Exception as exc:
            return Response(
                {"error": str(exc), "details": getattr(exc, "detail", {})},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OrderSerializer(order).data)

    @extend_schema(
        request=None,
        responses={200: OrderSerializer},
        description="Annuler la commande (pending/paid → cancelled).",
    )
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.cancel_order(order=order)
        except Exception as exc:
            return Response(
                {"error": str(exc), "details": getattr(exc, "detail", {})},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OrderSerializer(order).data)


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Lecture seule des paiements.

    Route : /api/payments/
    """

    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrStaff]

    def get_queryset(self):
        """R7 : isolation customer."""
        user = self.request.user
        qs = Payment.objects.select_related("order__customer")
        if getattr(user, "role", None) == "admin":
            return qs
        return qs.filter(order__customer=user)
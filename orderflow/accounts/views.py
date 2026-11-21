"""
OrderFlow — Vues du domaine Comptes.

- AuthViewSet : /api/auth/register/ (inscription)
- UserViewSet : /api/auth/me/ (profil courant)
- AddressViewSet : /api/addresses/ (CRUD adresse, isolation customer)
"""
from django.contrib.auth import get_user_model
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from api.permissions import IsCustomer
from .models import Address
from .serializers import (
    AddressSerializer,
    UserCreateSerializer,
    UserSerializer,
)

User = get_user_model()


class AuthViewSet(viewsets.GenericViewSet):
    """
    Endpoints d'inscription et profil courant.

    Routes :
    - POST /api/auth/register/   (inscription, public)
    - GET  /api/auth/me/         (profil, authentifié)
    - PATCH /api/auth/me/        (mise à jour profil, authentifié)
    """

    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [AllowAny]

    def get_permissions(self):
        if self.action == "register":
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action == "register":
            return UserCreateSerializer
        return UserSerializer

    @extend_schema(
        request=UserCreateSerializer,
        responses={201: UserSerializer},
        description="Inscription d'un nouveau client. Le rôle est forcé à 'customer'.",
    )
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def register(self, request):
        """Inscription d'un nouveau client."""
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            UserSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        request=None,
        responses={200: UserSerializer},
        description="Récupère ou met à jour le profil de l'utilisateur courant.",
    )
    @action(detail=False, methods=["get", "patch"], permission_classes=[IsAuthenticated])
    def me(self, request):
        """Profil courant : GET ou PATCH."""
        if request.method == "PATCH":
            serializer = UserSerializer(
                request.user, data=request.data, partial=True
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(UserSerializer(request.user).data)


class AddressViewSet(viewsets.ModelViewSet):
    """
    CRUD adresse. Un customer ne voit que ses adresses.

    Route : /api/addresses/
    """

    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated, IsCustomer]

    def get_queryset(self):
        """R7 : isolation customer."""
        user = self.request.user
        if getattr(user, "role", None) == "admin":
            return Address.objects.all().select_related("user")
        return Address.objects.filter(user=user).select_related("user")